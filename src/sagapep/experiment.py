"""Orquestra os experimentos, auditoria e relatório técnico SAGAPEP."""

from __future__ import annotations

from hashlib import blake2b
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd


from .descriptors import descriptor_names, transform_sequences
from .ga import GAConfig
from .surrogates import SurrogateConfig
from .config import DEFAULT_MODELS, PRIMARY_DESCRIPTORS, label as _feature_set_label

SEQUENCE_COLUMN = "peptide_fasta_sequence"
TARGET_COLUMN = "best_docking_score"

MODELS = DEFAULT_MODELS

SINGLE_FEATURE_SETS = tuple((_feature_set_label((d,)), (d,)) for d in PRIMARY_DESCRIPTORS)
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


def load_data(path: Path) -> pd.DataFrame:
    data = pd.read_csv(path)
    required = {SEQUENCE_COLUMN, TARGET_COLUMN}
    if missing := required - set(data):
        raise ValueError(f"Colunas ausentes em {path}: {sorted(missing)}")
    data = data[[SEQUENCE_COLUMN, TARGET_COLUMN]].copy()
    if data.empty or data.isna().any().any():
        raise ValueError("A base está vazia ou contém valores ausentes nas colunas essenciais.")
    data[SEQUENCE_COLUMN] = data[SEQUENCE_COLUMN].astype(str).str.strip().str.upper()
    data[TARGET_COLUMN] = pd.to_numeric(data[TARGET_COLUMN], errors="coerce")
    if not np.isfinite(data[TARGET_COLUMN].to_numpy(float)).all():
        raise ValueError("A base contém alvos não numéricos ou não finitos.")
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


def deduplicate_candidates(candidates: pd.DataFrame, *, objective: str = "minimize") -> pd.DataFrame:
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
    ordered = candidates.sort_values(["predicted_score", "run"], ascending=[objective == "minimize", True], kind="stable")
    counts = ordered.groupby(keys, as_index=False).agg(
        occurrences=("peptide", "size"),
        runs_found=("run", "nunique"),
    )
    best = ordered.drop_duplicates(keys, keep="first")
    return best.merge(counts, on=keys, how="left", validate="one_to_one")


def deduplicate_descriptor_equivalents(
    candidates: pd.DataFrame,
    configurations: tuple[SurrogateConfig, ...],
    *, objective: str = "minimize",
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
        ordered = frame.sort_values(["predicted_score", "run", "peptide"], ascending=[objective == "minimize", True, True], kind="stable")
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


def unique_peptide_ranking(candidates: pd.DataFrame, *, objective: str = "minimize") -> pd.DataFrame:
    """Return one reportable row per sequence across all configurations."""
    if candidates.empty:
        return candidates.copy()
    ordered = candidates.sort_values("predicted_score", ascending=objective == "minimize", kind="stable")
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


# Re-export the original public domain API for existing callers.
from .domain import ApplicabilityDomain, DomainConstrainedPredictor, _domain_distances


def run_reproduction(
    data_path: Path, output_dir: Path, *, runs: int = 10, seed: int = 42,
    include_cv: bool = True, ga_config: GAConfig = GAConfig(),
) -> dict[str, Path]:
    """Compatibility entry point; defaults reproduce the original grid and operators."""
    from .config import DataConfig, FrameworkConfig, TrainingConfig
    from .workflow import run_pipeline
    descriptor_sets = tuple(dict.fromkeys(c.descriptors for cs in SURROGATE_EXPERIMENTS.values() for c in cs))
    models = MODELS
    if not include_cv:
        # A Cartesian expansion is unnecessary for the four historical smoke guides.
        from .legacy import run_smoke
        return run_smoke(data_path, output_dir, runs=runs, seed=seed, ga_config=ga_config)
    config = FrameworkConfig(data=DataConfig(path=str(data_path)),
        training=TrainingConfig(models=models, descriptor_sets=descriptor_sets, seed=seed),
        ga=ga_config, runs=runs, seed=seed, output=str(output_dir.parent / 'artifacts'))
    return run_pipeline(config, output_dir=output_dir)
