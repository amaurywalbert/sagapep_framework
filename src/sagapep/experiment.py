"""Orquestra a reprodução, auditoria de atributos e relatório científico."""

from __future__ import annotations

from dataclasses import asdict
from itertools import combinations
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler

from sagapep import experiment

from .descriptors import descriptor_names, transform_sequences
from .ga import GAConfig, GeneticAlgorithm
from .surrogates import SurrogateConfig, configuration_seed, fit_surrogate, repeated_cv

SEQUENCE_COLUMN = "peptide_fasta_sequence"
TARGET_COLUMN = "best_docking_score"

MODELS = ("BR", "RF", "KNN", "SVM", "MLP")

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

# As quatro configurações escolhidas na seção 4.2 para orientar o AG.
PUBLISHED_CONFIGURATIONS = (
    SurrogateConfig("BR_AAL", "BR", ("AAL",)),
    SurrogateConfig("RF_AAC", "RF", ("AAC",)),
    SurrogateConfig("BR_AAL_CKSAAGP_k1", "BR", ("AAL", "CKSAAGP:1")),
    SurrogateConfig("RF_AAC_AAL", "RF", ("AAC", "AAL")),
)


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
    scaled_train = StandardScaler().fit_transform(X_train)
    scaled_candidates = StandardScaler().fit(X_train).transform(X_candidates)
    neighbors = NearestNeighbors(n_neighbors=2).fit(scaled_train)
    train_distances = neighbors.kneighbors(scaled_train)[0][:, 1]
    candidate_distances = NearestNeighbors(n_neighbors=1).fit(scaled_train).kneighbors(scaled_candidates)[0][:, 0]
    return candidate_distances, train_distances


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
                f"Nota de auditoria: {config.name} atingiu o limite publicado de "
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
    """Executa as quatro configurações selecionadas na seção 4.2 da dissertação."""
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
    feature_cache: dict[tuple[str, ...], np.ndarray] = {}
    cv_summary = pd.DataFrame()
    cv_folds = pd.DataFrame()
    cv_predictions = pd.DataFrame()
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
                # As mesmas 100 dobras são usadas em todas as configurações. Isso
                # torna comparáveis as tabelas e faz k=5/k=1 coincidir nos
                # experimentos principal e de apêndice, como na monografia.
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
    configuration_details = pd.DataFrame([
        {
            "config": config.name,
            "model": config.model,
            "descriptors": _feature_set_label(config.descriptors),
            "model_training_seed": configuration_seed(seed, config, purpose="model"),
            "ga_run_1_seed": configuration_seed(seed, config, purpose="ga", run=1),
        }
        for config in PUBLISHED_CONFIGURATIONS
    ])
    configuration_details.to_csv(output_dir / "configuration_details.csv", index=False)
    for config in PUBLISHED_CONFIGURATIONS:
        if config.descriptors not in feature_cache:
            feature_cache[config.descriptors] = transform_sequences(data[SEQUENCE_COLUMN], config.descriptors)
        X = feature_cache[config.descriptors]
        model = fit_surrogate(
            X, y, config, random_state=configuration_seed(seed, config, purpose="model")
        )

        def predict_many(sequences: list[str], *, model=model, descriptors=config.descriptors) -> np.ndarray:
            return model.predict(transform_sequences(sequences, descriptors))

        for run in range(1, runs + 1):
            run_seed = configuration_seed(seed, config, purpose="ga", run=run)
            ga = GeneticAlgorithm(ga_config, predict_many, seed=run_seed)
            final, history = ga.run()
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
    runs_frame = pd.concat(all_runs, ignore_index=True)
    candidates = deduplicate_candidates(pd.concat(all_candidates, ignore_index=True))
    # OOD é sinalização, não uma estimativa de incerteza nem prova de afinidade.
    for config in PUBLISHED_CONFIGURATIONS:
        mask = candidates.config.eq(config.name)
        X_train = transform_sequences(data[SEQUENCE_COLUMN], config.descriptors)
        X_candidate = transform_sequences(candidates.loc[mask, "peptide"], config.descriptors)
        distances, reference = _domain_distances(X_train, X_candidate)
        candidates.loc[mask, "nearest_feature_distance"] = distances
        candidates.loc[mask, "distance_percentile_vs_training"] = [float((reference <= value).mean()) for value in distances]
    seen = set(data[SEQUENCE_COLUMN])
    candidates["seen_in_training"] = candidates.peptide.isin(seen)
    candidates["improvement_vs_best_training_predicted"] = audit["best_observed_docking_score"] - candidates.predicted_score
    candidates["requires_external_docking"] = True
    runs_frame.to_csv(output_dir / "ga_runs.csv", index=False)
    pd.concat(all_history, ignore_index=True).to_csv(output_dir / "ga_history.csv", index=False)
    candidates.sort_values(["config", "run", "predicted_score"]).to_csv(output_dir / "ga_candidates.csv", index=False)
    if include_cv:
        cv_summary.to_csv(output_dir / "surrogate_cv_summary.csv", index=False)
        cv_folds.to_csv(output_dir / "surrogate_cv_folds.csv", index=False)
        cv_predictions.to_csv(output_dir / "surrogate_cv_predictions.csv", index=False)
    _write_scientific_report(output_dir, audit, validation, runs_frame, candidates, cv_summary, perf_counter() - start, ga_config)
    return {"output_dir": output_dir, "report": output_dir / "scientific_interpretation.md"}


def _rmse_table(summary: pd.DataFrame, experiment: str, *, index: str, columns: str) -> str:
    """Formata a média e o desvio de RMSE como nas tabelas da monografia."""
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
    elapsed: float,
    ga_config: GAConfig,
) -> None:
    summary = runs.groupby("config", as_index=False).agg(
        mean_best_predicted_score=("predicted_score", "mean"),
        std_best_predicted_score=("predicted_score", "std"),
        best_predicted_score=("predicted_score", "min"),
        unique_best_sequences=("best_peptide", "nunique"),
    ).sort_values("mean_best_predicted_score")
    top = unique_peptide_ranking(candidates).head(10)
    lines = [
        "# Reprodução SAGAPEP: interpretação científica",
        "",
        "## Escopo e rastreabilidade",
        "",
        "Esta execução reproduz o fluxo computacional da dissertação: descritores de sequência, surrogate supervisionado por scores de docking e busca por AG. Ela **não** reproduz HPEPDOCK/PEP-FOLD3 nem constitui validação biológica; candidatos novos exigem docking externo e ensaio experimental.",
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
            "A reprodução executa todas as 100 configurações de validação cruzada repetida 10 x 10: Tabela 2 (20), Tabela 3 (30) e os apêndices de `k` para CKSNAP e CKSAAGP (25 cada). Os CSVs por experimento preservam as métricas por dobra e as previsões fora da dobra.",
            "",
            "### Tabela 2 - descritores individuais",
            "",
            _rmse_table(cv_summary, "single_descriptors", index="model", columns="descriptors"),
            "",
            "### Tabela 3 - descritores híbridos",
            "",
            _rmse_table(cv_summary, "hybrid_descriptors", index="descriptors", columns="model"),
            "",
            "### Apêndice - CKSNAP por k",
            "",
            _rmse_table(cv_summary, "cksnap_k_sweep", index="model", columns="descriptors"),
            "",
            "### Apêndice - CKSAAGP por k",
            "",
            _rmse_table(cv_summary, "cksaagp_k_sweep", index="model", columns="descriptors"),
            "",
            "RMSE mede erro em kcal/mol sob validação cruzada. Um RMSE baixo melhora a triagem, mas não garante que extremos otimizados pelo AG sejam corretos: a busca tende a explorar erros sistemáticos do surrogate.",
            "Para o MLP, `mlp_max_iter_reached_folds` registra as dobras em que o otimizador alcançou as 300 épocas definidas na monografia antes do critério interno de convergência. É uma nota de auditoria, não uma exceção: as previsões seguem disponíveis nos CSVs.",
            "",
        ])
    lines.extend([
        "## Resultado da busca (previsões, não docking)",
        "",
        summary.round(3).to_markdown(index=False),
        "",
        "Os valores acima são previsões do modelo treinado em toda a base. Não devem ser comparados diretamente aos valores de referência da dissertação como se fossem uma replicação exata: sementes, versões de scikit-learn e a ausência das sequências confidenciais/publicadas mudam a trajetória do AG.",
        "",
        "### Dez candidatos com melhor score previsto (sem duplicatas)",
        "",
        top[["config", "peptide", "length", "predicted_score", "seen_in_training", "nearest_feature_distance", "distance_percentile_vs_training", "runs_found_total"]].round(3).to_markdown(index=False),
        "",
        "Cada sequência aparece uma única vez; `runs_found_total` registra em quantas execuções ela reapareceu.",
        "",
        "## Leitura científica e limites",
        "",
        "1. A otimização minimiza o score previsto porque, no conjunto, valores mais negativos representam melhor energia de interação. Isso é um critério de triagem, não evidência de bloqueio de Spike ou eficácia antiviral.",
        "2. `distance_percentile_vs_training` alto sinaliza que a representação do candidato está distante da vizinhança da base. É uma bandeira de extrapolação; não é uma incerteza calibrada.",
        "3. AAC perde a ordem dos resíduos e AAL/CK capturam apenas relações locais. Logo, sequências diferentes podem ser indistinguíveis para um descritor, e diversidade de sequência não implica diversidade estrutural ou funcional.",
        "4. A base tem apenas {n_rows} exemplos e {duplicate_sequences} sequência repetida(s). Para uma avaliação mais conservadora, deduplique sequências antes da CV e reporte um split por grupos/por similaridade de sequência.".format(**audit),
        "5. Antes de priorizar síntese, filtre toxicidade, hemólise, solubilidade, estabilidade/proteases, imunogenicidade e similaridade com peptídeos humanos; em seguida gere conformações, faça docking no sítio ACE2--Spike e valide in vitro. O modelo aqui não avalia esses desfechos.",
        "",
        "## Arquivos produzidos",
        "",
        "- `data_audit.csv`: consistência da base.",
        "- `descriptor_validation.csv`: equivalência com os descritores pré-processados.",
        "- `single_descriptors_*`, `hybrid_descriptors_*`, `cksnap_k_sweep_*` e `cksaagp_k_sweep_*`: reprodução das Tabelas 2, 3, 8 e 9, com resumos e métricas por dobra.",
        "- `surrogate_cv_summary.csv`, `surrogate_cv_folds.csv` e `surrogate_cv_predictions.csv`: consolidação auditável da avaliação preditiva.",
        "- `ga_runs.csv`, `ga_history.csv` e `ga_candidates.csv`: rastreabilidade completa das buscas e bandeiras de extrapolação.",
    ])
    (output_dir / "scientific_interpretation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
