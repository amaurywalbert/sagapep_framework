"""Orquestra os experimentos, auditoria e relatório técnico SAGAPEP."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import blake2b
from itertools import combinations
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from sagapep import experiment

from .descriptors import descriptor_names, transform_sequences
from .figures import create_experiment_figures
from .ga import GAConfig, GeneticAlgorithm
from .surrogates import SurrogateConfig, configuration_seed, fit_surrogate, repeated_cv

SEQUENCE_COLUMN = "peptide_fasta_sequence"
TARGET_COLUMN = "best_docking_score"

#MODELS = ("BR", "RF", "KNN", "SVM", "MLP")
MODELS = ("BR", "RF", "KNN", "SVM")

SINGLE_FEATURE_SETS = (
    ("AAC", ("AAC",)),
    ("AAL", ("AAL",)),
    ("CKSNAP_k5", ("CKSNAP:5",)),
    ("CKSAAGP_k1", ("CKSAAGP:1",)),
)
HYBRID_FEATURE_SETS = tuple(
    (f"{left_label}+{right_label}", left_descriptors + right_descriptors)
    for (left_label, left_descriptors), (right_label, right_descriptors)
    in combinations(SINGLE_FEATURE_SETS, 2)
)
CKSNAP_K_FEATURE_SETS = tuple((f"CKSNAP_k{k}", (f"CKSNAP:{k}",)) for k in range(1, 6))
CKSAAGP_K_FEATURE_SETS = tuple((f"CKSAAGP_k{k}", (f"CKSAAGP:{k}",)) for k in range(1, 6))


def _experiment_configurations(
    feature_sets: tuple[tuple[str, tuple[str, ...]], ...],
) -> tuple[SurrogateConfig, ...]:
    return tuple(
        SurrogateConfig(f"{model}_{label.replace('+', '_')}", model, descriptors)
        for label, descriptors in feature_sets
        for model in MODELS
    )


SURROGATE_EXPERIMENTS = {
    "single_descriptors": _experiment_configurations(SINGLE_FEATURE_SETS),
    "hybrid_descriptors": _experiment_configurations(HYBRID_FEATURE_SETS),
    "cksnap_k_sweep": _experiment_configurations(CKSNAP_K_FEATURE_SETS),
    "cksaagp_k_sweep": _experiment_configurations(CKSAAGP_K_FEATURE_SETS),
}

# Configurações usadas apenas quando a CV é pulada em um smoke test. A execução
# integral escolhe dinamicamente quatro configurações por RMSE.
SMOKE_CONFIGURATIONS = (
    SurrogateConfig("BR_AAL", "BR", ("AAL",)),
    SurrogateConfig("RF_AAC", "RF", ("AAC",)),
    SurrogateConfig("BR_AAL_CKSAAGP_k1", "BR", ("AAL", "CKSAAGP:1")),
    SurrogateConfig("RF_AAC_AAL", "RF", ("AAC", "AAL")),
)


def select_top_surrogates(cv_summary: pd.DataFrame) -> tuple[tuple[SurrogateConfig, ...], pd.DataFrame]:
    """Select the two lowest-RMSE simple and hybrid configurations.

    Selection occurs only after the complete CV grid has been evaluated, so the
    AG is guided by the observed predictive performance of this execution rather
    than by a fixed, historical set of models.
    """
    source_groups = (("simples", "single_descriptors"), ("híbridos", "hybrid_descriptors"))
    config_by_name = {
        config.name: config
        for experiment in ("single_descriptors", "hybrid_descriptors")
        for config in SURROGATE_EXPERIMENTS[experiment]
    }
    selected_frames: list[pd.DataFrame] = []
    for selection_group, experiment_name in source_groups:
        ranked = cv_summary.loc[cv_summary.experiment.eq(experiment_name)].sort_values(
            ["rmse_mean", "rmse_std", "config"], kind="stable"
        ).head(2).copy()
        if len(ranked) != 2:
            raise ValueError(f"A CV não produziu duas configurações para atributos {selection_group}.")
        ranked.insert(0, "selection_group", selection_group)
        ranked.insert(1, "selection_rank", range(1, len(ranked) + 1))
        selected_frames.append(ranked)
    selected = pd.concat(selected_frames, ignore_index=True)
    return tuple(config_by_name[name] for name in selected.config), selected


def _descriptor_label(descriptor: str) -> str:
    name, _, suffix = descriptor.partition(":")
    return f"{name}_k{suffix}" if suffix else name


def _feature_set_label(descriptors: tuple[str, ...]) -> str:
    return "+".join(_descriptor_label(descriptor) for descriptor in descriptors)


def load_data(path: Path) -> pd.DataFrame:
    data = pd.read_csv(path)
    required = {SEQUENCE_COLUMN, TARGET_COLUMN}
    if missing := required - set(data):
        raise ValueError(f"Colunas ausentes em {path}: {sorted(missing)}")
    data = data[[SEQUENCE_COLUMN, TARGET_COLUMN]].copy()
    data[SEQUENCE_COLUMN] = data[SEQUENCE_COLUMN].astype(str).str.strip().str.upper()
    if data.empty or data.isna().any().any():
        raise ValueError("A base está vazia ou contém valores ausentes nas colunas essenciais.")
    # A transformação abaixo também valida alfabeto e comprimentos.
    transform_sequences(data[SEQUENCE_COLUMN], ("AAC",))
    return data


def audit_data(data: pd.DataFrame) -> dict[str, float | int]:
    lengths = data[SEQUENCE_COLUMN].str.len()
    scores = data[TARGET_COLUMN]
    return {
        "n_rows": len(data),
        "n_unique_sequences": int(data[SEQUENCE_COLUMN].nunique()),
        "duplicate_rows": int(data.duplicated().sum()),
        "duplicate_sequences": int(data[SEQUENCE_COLUMN].duplicated().sum()),
        "min_length": int(lengths.min()),
        "max_length": int(lengths.max()),
        "mean_length": float(lengths.mean()),
        "mean_docking_score": float(scores.mean()),
        "best_observed_docking_score": float(scores.min()),
        "worst_observed_docking_score": float(scores.max()),
    }


def deduplicate_candidates(candidates: pd.DataFrame) -> pd.DataFrame:
    """Keep the best occurrence of each peptide within a model configuration.

    GA populations can contain the same sequence many times, and the same best
    sequence can recur across independent runs.  Those repetitions are useful
    evidence of convergence, but they must not occupy multiple rows in a
    candidate result table.  ``occurrences`` and ``runs_found`` preserve that
    evidence without duplicating the candidate itself.
    """
    keys = ["config", "model", "descriptors", "peptide"]
    if candidates.empty:
        return candidates.copy()
    missing = set(keys) - set(candidates.columns)
    if missing:
        raise ValueError(f"Colunas ausentes para deduplicar candidatos: {sorted(missing)}")
    ordered = candidates.sort_values(["predicted_score", "run"], kind="stable")
    counts = ordered.groupby(keys, as_index=False).agg(
        occurrences=("peptide", "size"),
        runs_found=("run", "nunique"),
    )
    best = ordered.drop_duplicates(keys, keep="first")
    return best.merge(counts, on=keys, how="left", validate="one_to_one")


def deduplicate_descriptor_equivalents(
    candidates: pd.DataFrame,
    configurations: tuple[SurrogateConfig, ...],
) -> pd.DataFrame:
    """Keep one candidate for each distinct surrogate input vector.

    A sequence-level de-duplication is not enough for composition descriptors:
    for example, ``AAC`` deliberately maps any permutation with the same amino
    acid counts to the exact same vector.  A deterministic surrogate must then
    return the same score.  Reporting all such aliases as independent
    candidates would overstate the diversity of an AG result.
    """
    if candidates.empty:
        return candidates.copy()
    configuration_by_name = {config.name: config for config in configurations}
    frames: list[pd.DataFrame] = []
    for config_name, frame in candidates.groupby("config", sort=False):
        config = configuration_by_name.get(config_name)
        if config is None:
            raise ValueError(f"Configuração de candidato desconhecida: {config_name}")
        frame = frame.copy()
        features = transform_sequences(frame.peptide, config.descriptors)
        frame["_descriptor_profile"] = [
            blake2b(
                np.ascontiguousarray(np.round(vector, 12), dtype=np.float64).tobytes(),
                digest_size=12,
            ).hexdigest()
            for vector in features
        ]
        keys = ["config", "model", "descriptors", "_descriptor_profile"]
        ordered = frame.sort_values(["predicted_score", "run", "peptide"], kind="stable")
        evidence = ordered.groupby(keys, as_index=False).agg(
            descriptor_profile_sequences=("peptide", "nunique"),
            descriptor_profile_occurrences=("occurrences", "sum"),
        )
        best = ordered.drop_duplicates(keys, keep="first")
        frames.append(
            best.merge(evidence, on=keys, how="left", validate="one_to_one").drop(
                columns="_descriptor_profile"
            )
        )
    return pd.concat(frames, ignore_index=True)


def unique_peptide_ranking(candidates: pd.DataFrame) -> pd.DataFrame:
    """Return one reportable row per sequence across all configurations."""
    if candidates.empty:
        return candidates.copy()
    ordered = candidates.sort_values("predicted_score", kind="stable")
    evidence = candidates.groupby("peptide", as_index=False).agg(
        configurations_found=("config", "nunique"),
        models_found=("model", "nunique"),
        runs_found_total=("runs_found", "sum"),
    )
    best = ordered.drop_duplicates("peptide", keep="first")
    return best.merge(evidence, on="peptide", how="left", validate="one_to_one")


def validate_stored_descriptors(data: pd.DataFrame, processed_dir: Path) -> pd.DataFrame:
    """Compara as features recalculadas às CSVs fornecidas, sem sobrescrevê-las."""
    checks = {
        "AAC": ("AAC", processed_dir / "base_uesb_AAC.csv"),
        "AAL": ("AAL", processed_dir / "base_uesb_AAL.csv"),
        "CKSAAGP_k1": ("CKSAAGP:1", processed_dir / "base_uesb_CKSAAGP_k1.csv"),
    }
    checks.update({
        f"CKSNAP_k{k}": (f"CKSNAP:{k}", processed_dir / f"base_uesb_CKSNAP_k{k}.csv")
        for k in range(1, 6)
    })
    rows = []
    for label, (descriptor, path) in checks.items():
        if not path.exists():
            rows.append({"descriptor": label, "source": str(path), "status": "missing", "max_abs_difference": np.nan})
            continue
        stored = pd.read_csv(path)
        columns = descriptor_names(descriptor)
        if stored[SEQUENCE_COLUMN].tolist() != data[SEQUENCE_COLUMN].tolist():
            rows.append({"descriptor": label, "source": str(path), "status": "sequence_order_mismatch", "max_abs_difference": np.nan})
            continue
        calculated = transform_sequences(data[SEQUENCE_COLUMN], (descriptor,))
        maximum = float(np.abs(calculated - stored[columns].to_numpy(float)).max())
        rows.append({"descriptor": label, "source": str(path), "status": "ok" if maximum < 1e-12 else "different", "max_abs_difference": maximum})
    return pd.DataFrame(rows)


def _domain_distances(X_train: np.ndarray, X_candidates: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    domain = ApplicabilityDomain.fit(X_train)
    return domain.distances(X_candidates), domain.training_distances


@dataclass
class ApplicabilityDomain:
    """Nearest-neighbour applicability domain in standardized feature space."""

    scaler: StandardScaler
    neighbors: NearestNeighbors
    training_distances: np.ndarray
    threshold: float
    threshold_percentile: float = 95.0

    @classmethod
    def fit(cls, X_train: np.ndarray, *, threshold_percentile: float = 95.0) -> "ApplicabilityDomain":
        if not 0.0 < threshold_percentile <= 100.0:
            raise ValueError("O percentil do domínio de aplicabilidade deve estar entre 0 e 100.")
        scaler = StandardScaler().fit(X_train)
        scaled_train = scaler.transform(X_train)
        neighbors = NearestNeighbors(n_neighbors=2).fit(scaled_train)
        training_distances = neighbors.kneighbors(scaled_train)[0][:, 1]
        return cls(
            scaler=scaler,
            neighbors=NearestNeighbors(n_neighbors=1).fit(scaled_train),
            training_distances=training_distances,
            threshold=float(np.percentile(training_distances, threshold_percentile)),
            threshold_percentile=threshold_percentile,
        )

    def distances(self, X_candidates: np.ndarray) -> np.ndarray:
        return self.neighbors.kneighbors(self.scaler.transform(X_candidates))[0][:, 0]

    def percentiles(self, distances: np.ndarray) -> np.ndarray:
        reference = np.sort(self.training_distances)
        return np.searchsorted(reference, distances, side="right") / len(reference)


class DomainConstrainedPredictor:
    """Use surrogate predictions only inside the observed descriptor domain.

    Outside the domain, an intentionally poor fitness prevents the GA from
    optimizing a numerical extrapolation.  The raw prediction is retained only
    for candidates that pass the same domain test.
    """

    def __init__(
        self,
        model: object,
        descriptors: tuple[str, ...],
        X_train: np.ndarray,
        y_train: np.ndarray,
    ) -> None:
        self.model = model
        self.descriptors = descriptors
        self.domain = ApplicabilityDomain.fit(X_train)
        span = max(float(np.ptp(y_train)), 1.0)
        self.rejection_fitness = float(np.max(y_train) + span)
        self.evaluated = 0
        self.accepted = 0

    def assess(self, sequences: list[str] | pd.Series) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        features = transform_sequences(sequences, self.descriptors)
        raw_scores = np.asarray(self.model.predict(features), dtype=float)
        distances = self.domain.distances(features)
        percentiles = self.domain.percentiles(distances)
        accepted = distances <= self.domain.threshold
        return raw_scores, distances, percentiles, accepted

    def __call__(self, sequences: list[str]) -> np.ndarray:
        raw_scores, _, _, accepted = self.assess(sequences)
        self.evaluated += len(sequences)
        self.accepted += int(accepted.sum())
        return np.where(accepted, raw_scores, self.rejection_fitness)

    def audit_row(self, config: SurrogateConfig) -> dict[str, float | int | str]:
        return {
            "config": config.name,
            "model": config.model,
            "descriptors": _feature_set_label(config.descriptors),
            "threshold_percentile": self.domain.threshold_percentile,
            "nearest_feature_distance_threshold": self.domain.threshold,
            "evaluated_by_ga": self.evaluated,
            "accepted_by_domain": self.accepted,
            "rejected_by_domain": self.evaluated - self.accepted,
            "acceptance_rate": self.accepted / self.evaluated if self.evaluated else np.nan,
            "rejection_fitness": self.rejection_fitness,
        }


def _evaluate_surrogates(
    sequences: pd.Series,
    y: np.ndarray,
    configurations: tuple[SurrogateConfig, ...],
    *,
    experiment: str,
    random_state: int,
    feature_cache: dict[tuple[str, ...], np.ndarray],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Executa uma família completa de CV 10x10 e preserva métricas por dobra."""
    summaries: list[dict[str, float | int | str]] = []
    all_folds: list[pd.DataFrame] = []
    all_predictions: list[pd.DataFrame] = []


    for i, config in enumerate(configurations, start=1):
        print(f"[{i}/{len(configurations)}] Executando experimento '{experiment}' "
              f"com modelo {config.model} e descritores {config.descriptors}")
        
        if config.descriptors not in feature_cache:
            feature_cache[config.descriptors] = transform_sequences(sequences, config.descriptors)
        X = feature_cache[config.descriptors]
        folds, predictions = repeated_cv(X, y, config, random_state=random_state)
        descriptor_label = _feature_set_label(config.descriptors)
        metadata = {
            "experiment": experiment,
            "config": config.name,
            "model": config.model,
            "descriptors": descriptor_label,
            "features": X.shape[1],
        }
        summaries.append({
            **metadata,
            "rmse_mean": float(folds.rmse.mean()),
            "rmse_std": float(folds.rmse.std(ddof=1)),
            "mae_mean": float(folds.mae.mean()),
            "mae_std": float(folds.mae.std(ddof=1)),
            "r2_mean": float(folds.r2.mean()),
            "r2_std": float(folds.r2.std(ddof=1)),
            "seconds_total": float(folds.seconds.sum()),
            "mlp_max_iter_reached_folds": int(
                folds.fit_status.eq("maximum_iterations_reached").sum()
            ),
        })
        max_iter_reached = int(folds.fit_status.eq("maximum_iterations_reached").sum())
        if max_iter_reached:
            print(
                f"Nota de auditoria: {config.name} atingiu o limite de "
                f"300 épocas do MLP em {max_iter_reached}/{len(folds)} dobra(s). "
                "As previsões foram mantidas e o status foi salvo no CSV."
            )
        all_folds.append(folds.assign(**metadata))
        all_predictions.append(predictions.assign(**metadata))
    return (
        pd.DataFrame(summaries),
        pd.concat(all_folds, ignore_index=True),
        pd.concat(all_predictions, ignore_index=True),
    )


def run_reproduction(
    data_path: Path,
    output_dir: Path,
    *,
    runs: int = 10,
    seed: int = 42,
    include_cv: bool = True,
    ga_config: GAConfig = GAConfig(),
) -> dict[str, Path]:
    """Avalia a grade e guia o AG pelos melhores surrogates desta execução."""
    output_dir.mkdir(parents=True, exist_ok=True)
    data = load_data(data_path)
    audit = audit_data(data)
    pd.DataFrame([audit]).to_csv(output_dir / "data_audit.csv", index=False)
    validation = validate_stored_descriptors(data, data_path.parent / "processed")
    validation.to_csv(output_dir / "descriptor_validation.csv", index=False)
    y = data[TARGET_COLUMN].to_numpy(float)
    all_runs: list[pd.DataFrame] = []
    all_history: list[pd.DataFrame] = []
    all_candidates: list[pd.DataFrame] = []
    domain_rows: list[dict[str, float | int | str]] = []
    feature_cache: dict[tuple[str, ...], np.ndarray] = {}
    cv_summary = pd.DataFrame()
    cv_folds = pd.DataFrame()
    cv_predictions = pd.DataFrame()
    selected_surrogates = pd.DataFrame()
    start = perf_counter()
    if include_cv:
        summaries: list[pd.DataFrame] = []
        folds_by_experiment: list[pd.DataFrame] = []
        predictions_by_experiment: list[pd.DataFrame] = []
        for experiment, configurations in SURROGATE_EXPERIMENTS.items():
            summary, folds, predictions = _evaluate_surrogates(
                data[SEQUENCE_COLUMN],
                y,
                configurations,
                experiment=experiment,
                # As mesmas dobras são usadas em todas as configurações para que
                # seus RMSEs sejam diretamente comparáveis na seleção automática.
                random_state=seed,
                feature_cache=feature_cache,
            )
            summary.to_csv(output_dir / f"{experiment}_summary.csv", index=False)
            folds.to_csv(output_dir / f"{experiment}_folds.csv", index=False)
            summaries.append(summary)
            folds_by_experiment.append(folds)
            predictions_by_experiment.append(predictions)
        cv_summary = pd.concat(summaries, ignore_index=True)
        cv_folds = pd.concat(folds_by_experiment, ignore_index=True)
        cv_predictions = pd.concat(predictions_by_experiment, ignore_index=True)
        selected_configurations, selected_surrogates = select_top_surrogates(cv_summary)
    else:
        # ``--skip-cv`` é reservado a checagem de integração; ele não é uma
        # execução integral nem produz uma seleção baseada em desempenho.
        selected_configurations = SMOKE_CONFIGURATIONS
        selected_surrogates = pd.DataFrame([
            {
                "selection_group": "smoke",
                "selection_rank": index,
                "config": config.name,
                "model": config.model,
                "descriptors": _feature_set_label(config.descriptors),
                "selection_method": "cv_skipped",
            }
            for index, config in enumerate(selected_configurations, start=1)
        ])
    selected_surrogates.to_csv(output_dir / "selected_surrogates.csv", index=False)
    configuration_details = pd.DataFrame([
        {
            "config": config.name,
            "model": config.model,
            "descriptors": _feature_set_label(config.descriptors),
            "model_training_seed": configuration_seed(seed, config, purpose="model"),
            "ga_run_1_seed": configuration_seed(seed, config, purpose="ga", run=1),
        }
        for config in selected_configurations
    ])
    configuration_details.to_csv(output_dir / "configuration_details.csv", index=False)
    for config in selected_configurations:
        if config.descriptors not in feature_cache:
            feature_cache[config.descriptors] = transform_sequences(data[SEQUENCE_COLUMN], config.descriptors)
        X = feature_cache[config.descriptors]
        model = fit_surrogate(
            X, y, config, random_state=configuration_seed(seed, config, purpose="model")
        )

        predictor = DomainConstrainedPredictor(model, config.descriptors, X, y)

        for run in range(1, runs + 1):
            run_seed = configuration_seed(seed, config, purpose="ga", run=run)
            ga = GeneticAlgorithm(ga_config, predictor, seed=run_seed)
            final, history = ga.run()
            raw_scores, _, _, accepted = predictor.assess(final.peptide)
            final = final.loc[accepted].copy()
            if final.empty:
                raise RuntimeError(
                    f"O AG não encontrou candidato dentro do domínio de aplicabilidade para {config.name}. "
                    "Aumente o tamanho da população ou reveja a representação."
                )
            final["predicted_score"] = raw_scores[accepted]
            final = final.sort_values("predicted_score", kind="stable").reset_index(drop=True)
            best = final.iloc[0]
            all_runs.append(pd.DataFrame([{
                "config": config.name,
                "model": config.model,
                "descriptors": _feature_set_label(config.descriptors),
                "run": run,
                "seed": run_seed,
                "best_peptide": best.peptide,
                "predicted_score": best.predicted_score,
                "length": best.length,
                **ga.metadata(),
            }]))
            history["config"] = config.name
            history["run"] = run
            all_history.append(history)
            all_candidates.append(final.head(10).assign(
                config=config.name,
                run=run,
                model=config.model,
                descriptors=_feature_set_label(config.descriptors),
            ))
        domain_rows.append(predictor.audit_row(config))
    runs_frame = pd.concat(all_runs, ignore_index=True)
    candidates_by_configuration = deduplicate_descriptor_equivalents(
        deduplicate_candidates(pd.concat(all_candidates, ignore_index=True)), selected_configurations
    )
    for config in selected_configurations:
        mask = candidates_by_configuration.config.eq(config.name)
        X_train = transform_sequences(data[SEQUENCE_COLUMN], config.descriptors)
        X_candidate = transform_sequences(candidates_by_configuration.loc[mask, "peptide"], config.descriptors)
        distances, reference = _domain_distances(X_train, X_candidate)
        candidates_by_configuration.loc[mask, "nearest_feature_distance"] = distances
        candidates_by_configuration.loc[mask, "distance_percentile_vs_training"] = [float((reference <= value).mean()) for value in distances]
        candidates_by_configuration.loc[mask, "within_applicability_domain"] = distances <= np.percentile(reference, 95)
    seen = set(data[SEQUENCE_COLUMN])
    candidates_by_configuration["seen_in_training"] = candidates_by_configuration.peptide.isin(seen)
    candidates_by_configuration["improvement_vs_best_training_predicted"] = audit["best_observed_docking_score"] - candidates_by_configuration.predicted_score
    candidates_by_configuration["requires_external_docking"] = True
    candidates = unique_peptide_ranking(candidates_by_configuration)
    runs_frame.to_csv(output_dir / "ga_runs.csv", index=False)
    pd.concat(all_history, ignore_index=True).to_csv(output_dir / "ga_history.csv", index=False)
    pd.DataFrame(domain_rows).to_csv(output_dir / "applicability_domain.csv", index=False)
    candidates.sort_values("predicted_score", kind="stable").to_csv(output_dir / "ga_candidates.csv", index=False)
    if include_cv:
        cv_summary.to_csv(output_dir / "surrogate_cv_summary.csv", index=False)
        cv_folds.to_csv(output_dir / "surrogate_cv_folds.csv", index=False)
        cv_predictions.to_csv(output_dir / "surrogate_cv_predictions.csv", index=False)
    figures = create_experiment_figures(
        output_dir,
        training_scores=data[TARGET_COLUMN],
        training_lengths=data[SEQUENCE_COLUMN].str.len(),
        selected=selected_surrogates,
        history=pd.concat(all_history, ignore_index=True),
        candidates_by_configuration=candidates_by_configuration,
    )
    _write_scientific_report(
        output_dir, audit, validation, runs_frame, candidates, cv_summary,
        selected_surrogates, pd.DataFrame(domain_rows), perf_counter() - start, ga_config,
    )
    return {
        "output_dir": output_dir,
        "report": output_dir / "scientific_interpretation.md",
        "selected_surrogates": output_dir / "selected_surrogates.csv",
        "figures_dir": figures["figures_dir"],
    }


def _rmse_table(summary: pd.DataFrame, experiment: str, *, index: str, columns: str) -> str:
    """Formata a média e o desvio de RMSE por família de descritores."""
    table = summary.loc[summary.experiment.eq(experiment), [index, columns, "rmse_mean", "rmse_std"]].copy()
    table["RMSE (média ± desvio)"] = table.apply(
        lambda row: f"{row.rmse_mean:.3f} ± {row.rmse_std:.3f}", axis=1
    )
    return table.pivot(index=index, columns=columns, values="RMSE (média ± desvio)").to_markdown()


def _write_scientific_report(
    output_dir: Path,
    audit: dict[str, float | int],
    validation: pd.DataFrame,
    runs: pd.DataFrame,
    candidates: pd.DataFrame,
    cv_summary: pd.DataFrame,
    selected_surrogates: pd.DataFrame,
    applicability_domain: pd.DataFrame,
    elapsed: float,
    ga_config: GAConfig,
) -> None:
    summary = runs.groupby("config", as_index=False).agg(
        mean_best_predicted_score=("predicted_score", "mean"),
        std_best_predicted_score=("predicted_score", "std"),
        best_predicted_score=("predicted_score", "min"),
        unique_best_sequences=("best_peptide", "nunique"),
    ).sort_values("mean_best_predicted_score")
    top = candidates.sort_values("predicted_score", kind="stable").head(10)
    lines = [
        "# Relatório técnico SAGAPEP",
        "",
        "## Escopo e rastreabilidade",
        "",
        "Esta execução usa descritores de sequência, surrogates supervisionados por scores de docking e busca por algoritmo genético. Os quatro modelos que guiam o AG são escolhidos nesta própria execução pelo menor RMSE da validação cruzada: dois com atributos simples e dois com atributos híbridos.",
        "",
        "- Base: {n_rows} linhas, {n_unique_sequences} sequências únicas, comprimento {min_length}-{max_length} (média {mean_length:.2f}).".format(**audit),
        "- Energia observada: média {mean_docking_score:.3f}; melhor score de docking da base {best_observed_docking_score:.3f} kcal/mol (valores mais negativos são melhores neste conjunto).".format(**audit),
        f"- AG: `{asdict(ga_config)}`; {len(runs)} execuções em {elapsed:.1f} s.",
        "",
        "## Integridade da implementação",
        "",
        validation.to_markdown(index=False),
        "",
        "`ok` significa que as features recalculadas coincidem com as CSVs pré-processadas fornecidas. Essa checagem é importante porque AAL usa contagens brutas; normalizá-lo alteraria o experimento.",
        "",
        "## Desempenho do surrogate",
        "",
    ]
    if not cv_summary.empty:
        lines.extend([
            "A grade de modelos foi avaliada por validação cruzada repetida. Os CSVs preservam métricas por dobra e previsões fora da dobra; os quatro surrogates abaixo são os únicos que orientaram o AG.",
            "",
            "### Surrogates selecionados para o AG",
            "",
            selected_surrogates[["selection_group", "selection_rank", "config", "model", "descriptors", "rmse_mean", "rmse_std", "mae_mean", "r2_mean"]].round(4).to_markdown(index=False),
            "",
            "### Atributos simples",
            "",
            _rmse_table(cv_summary, "single_descriptors", index="model", columns="descriptors"),
            "",
            "### Atributos híbridos",
            "",
            _rmse_table(cv_summary, "hybrid_descriptors", index="descriptors", columns="model"),
            "",
            "### Variações de CKSNAP",
            "",
            _rmse_table(cv_summary, "cksnap_k_sweep", index="model", columns="descriptors"),
            "",
            "### Variações de CKSAAGP",
            "",
            _rmse_table(cv_summary, "cksaagp_k_sweep", index="model", columns="descriptors"),
            "",
            "RMSE mede erro em kcal/mol sob validação cruzada. Um RMSE baixo melhora a triagem, mas não garante que extremos otimizados pelo AG sejam corretos: a busca tende a explorar erros sistemáticos do surrogate.",
            "Para o MLP, `mlp_max_iter_reached_folds` registra as dobras em que o otimizador alcançou o limite de 300 épocas antes do critério interno de convergência. É uma nota de auditoria, não uma exceção: as previsões seguem disponíveis nos CSVs.",
            "",
        ])
    lines.extend([
        "## Resultado da busca (previsões, não docking)",
        "",
        summary.round(3).to_markdown(index=False),
        "",
        "Os valores acima são previsões dos modelos treinados em toda a base. Eles servem para priorização computacional e não substituem docking externo ou validação experimental.",
        "",
        "### Domínio de aplicabilidade do AG",
        "",
        applicability_domain[[
            "config", "nearest_feature_distance_threshold", "evaluated_by_ga",
            "accepted_by_domain", "rejected_by_domain", "acceptance_rate",
        ]].round(3).to_markdown(index=False),
        "",
        "O AG só aceita uma previsão como aptidão quando a distância ao vizinho mais próximo no espaço de descritores normalizado está no máximo no percentil 95 das distâncias vizinho-a-vizinho do treino. Candidatos fora desse domínio recebem uma aptidão propositalmente ruim e não aparecem no ranking. Isso impede que a busca premie extrapolações numéricas, em particular do BR com CKSNAP.",
        "",
        "### Dez candidatos com melhor score previsto (sem duplicatas)",
        "",
        top[["config", "peptide", "length", "predicted_score", "seen_in_training", "nearest_feature_distance", "distance_percentile_vs_training", "descriptor_profile_sequences", "runs_found_total"]].round(3).to_markdown(index=False),
        "",
        "Cada sequência aparece uma única vez; candidatos que geram o mesmo vetor de descritores para o mesmo surrogate também são condensados. `descriptor_profile_sequences` mostra quantas sequências equivalentes foram condensadas e `runs_found_total` registra em quantas execuções a sequência representativa reapareceu.",
        "",
        "## Figuras da execução",
        "",
        "- `figures/figura_08_distribuicao_treinamento.png`: distribuição dos dados usados no treinamento.",
        "- `figures/figura_15_convergencia_ag.png`: convergência do AG para os quatro surrogates selecionados.",
        "- `figures/figura_16_scores_treino_e_candidatos.png`: distribuição dos scores de docking observados e das previsões dos candidatos.",
        "- `figures/figura_17_ranking_treino_e_candidatos.png`: ranking dos melhores scores observados no treino e previstos pelo AG.",
        "",
        "## Leitura científica e limites",
        "",
        "1. A otimização minimiza o score previsto porque, no conjunto, valores mais negativos representam melhor energia de interação. Isso é um critério de triagem, não evidência de bloqueio de Spike ou eficácia antiviral.",
        "2. `distance_percentile_vs_training` alto sinaliza que a representação do candidato está distante da vizinhança da base. O ranking contém apenas candidatos até o limiar de 95%; isto não transforma a distância em incerteza calibrada.",
        "3. AAC perde a ordem dos resíduos e AAL/CK capturam apenas relações locais. Logo, sequências diferentes podem ser indistinguíveis para um descritor, e diversidade de sequência não implica diversidade estrutural ou funcional.",
        "4. A base tem apenas {n_rows} exemplos e {duplicate_sequences} sequência repetida(s). Para uma avaliação mais conservadora, deduplique sequências antes da CV e reporte um split por grupos/por similaridade de sequência.".format(**audit),
        "5. Antes de priorizar síntese, filtre toxicidade, hemólise, solubilidade, estabilidade/proteases, imunogenicidade e similaridade com peptídeos humanos; em seguida gere conformações, faça docking no sítio ACE2--Spike e valide in vitro. O modelo aqui não avalia esses desfechos.",
        "",
        "## Arquivos produzidos",
        "",
        "- `data_audit.csv`: consistência da base.",
        "- `descriptor_validation.csv`: equivalência com os descritores pré-processados.",
        "- `single_descriptors_*`, `hybrid_descriptors_*`, `cksnap_k_sweep_*` e `cksaagp_k_sweep_*`: métricas por família de descritores.",
        "- `surrogate_cv_summary.csv`, `surrogate_cv_folds.csv` e `surrogate_cv_predictions.csv`: consolidação auditável da avaliação preditiva.",
        "- `selected_surrogates.csv`: ranking que determinou os quatro guias do AG.",
        "- `applicability_domain.csv`: limiar de domínio, avaliações aceitas e rejeitadas por surrogate.",
        "- `ga_runs.csv`, `ga_history.csv` e `ga_candidates.csv`: rastreabilidade completa das buscas e candidatos globais sem repetição de sequência ou perfil de descritores.",
    ])
    (output_dir / "scientific_interpretation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
