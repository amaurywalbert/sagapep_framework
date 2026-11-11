"""Read-only discovery using exact recorded sequences, never archive names."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from .artifact_names import artifact_path, experiment_directories

REQUIRED_ARTIFACTS = ("experiment.json", "selected_surrogates.csv", "ga_evaluations.csv",
                      "ga_history.csv", "applicability_domain.csv")


def find_experiments(poses: pd.DataFrame, search_root: Path) -> list[Path]:
    """Return every complete experiment matching every externally scoped peptide.

    A repeated sequence is not evidence for choosing the newest experiment. The
    caller must resolve multiple candidates explicitly. No estimators are loaded.
    """
    root = Path(search_root).resolve()
    if not root.is_dir():
        raise ValueError(f"Raiz de busca inexistente: {root}. Informe --search-root ou --experiment.")
    requested = poses[[c for c in ("peptide", "model_id", "experiment_id") if c in poses]].drop_duplicates()
    matches = []
    for directory in experiment_directories(root):
        manifest = artifact_path(directory, 'experiment.json')
        if not all(artifact_path(directory, name).is_file() for name in REQUIRED_ARTIFACTS):
            continue
        try:
            meta = json.loads(manifest.read_text(encoding="utf-8"))
            if "experiment_id" in requested and set(requested.experiment_id) - {"", meta["experiment_id"]}:
                continue
            selected = pd.read_csv(artifact_path(directory, "selected_surrogates.csv"), usecols=["model_id"], keep_default_na=False)
            valid = set(selected.model_id)
            if valid != set(meta["model_ids"]) or selected.model_id.duplicated().any():
                continue
            if "model_id" in requested and set(requested.model_id) - {""} - valid:
                continue
            recorded = set()
            for chunk in pd.read_csv(artifact_path(directory, "ga_evaluations.csv"), usecols=["peptide", "model_id"],
                                     keep_default_na=False, chunksize=100000):
                subset = chunk.loc[chunk.peptide.isin(requested.peptide) & chunk.model_id.isin(valid)]
                recorded.update(zip(subset.peptide, subset.model_id))
            sequences = {s for s, _ in recorded}
            if all((row.peptide, row.model_id) in recorded if getattr(row, "model_id", "")
                   else row.peptide in sequences for row in requested.itertuples()):
                matches.append(directory)
        except (ValueError, KeyError, TypeError, OSError):
            # Incomplete/unreadable artifacts are not candidates. An explicit
            # --experiment retains the backend's detailed contract diagnostics.
            continue
    return matches


def resolve_experiment(poses: pd.DataFrame, search_root: Path) -> Path:
    matches = find_experiments(poses, search_root)
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise ValueError("Nenhum experimento completo corresponde a todas as sequências/IDs. "
                         "Informe --experiment ou --search-root; arquivos de experimentos diferentes devem ser validados separadamente.")
    paths = "\n".join(f"  {path}" for path in matches)
    raise ValueError(f"Associação ambígua: {len(matches)} experimentos correspondem. Escolha --experiment:\n{paths}")
