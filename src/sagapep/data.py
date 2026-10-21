"""Module 1: audited CSV cleaning and content-addressed feature extraction."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

from .artifacts import digest, file_digest, now, versions, write_json
from .config import ALL_DESCRIPTORS, DataConfig, label
from .descriptors import (AMINO_ACIDS, DESCRIPTOR_VERSION, canonical_descriptors,
                          feature_names, transform_sequences)


def extractor_signature() -> str:
    # Changing implementation invalidates caches AND prevents silently loading stale features.
    return digest({"version": DESCRIPTOR_VERSION,
                   "source": file_digest(Path(__file__).with_name("descriptors.py"))})


def safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.+-]", "_", value)[:100]


@dataclass
class PreparedDataset:
    directory: Path
    config: DataConfig
    fingerprint: str
    frame: pd.DataFrame

    @classmethod
    def load(cls, directory: Path) -> "PreparedDataset":
        directory = Path(directory)
        manifest = json.loads((directory / "dataset.json").read_text(encoding="utf-8"))
        if manifest["extractor_signature"] != extractor_signature():
            raise ValueError("A implementação dos descritores mudou; prepare os dados novamente.")
        if file_digest(directory / "cleaned_data.csv") != manifest["cleaned_sha256"]:
            raise ValueError("Dados preparados foram alterados após a auditoria.")
        return cls(directory, DataConfig(**manifest["config"]), manifest["fingerprint"],
                   pd.read_csv(directory / "cleaned_data.csv", keep_default_na=False, float_precision="round_trip"))

    def features(self, descriptors: tuple[str, ...]) -> np.ndarray:
        descriptors = canonical_descriptors(descriptors)
        names = feature_names(descriptors)
        key = digest({"data": self.fingerprint, "descriptors": descriptors, "names": names,
                      "extractor": extractor_signature()})
        path = self.directory / f"{safe_name(self.config.dataset_id)}_{label(descriptors)}_{key[:16]}.csv"
        metadata_path = path.with_suffix(".json")
        if path.exists() and metadata_path.exists():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            if metadata["key"] == key and metadata["sha256"] == file_digest(path):
                stored = pd.read_csv(path, keep_default_na=False, float_precision="round_trip")
                if stored.columns.tolist() == ["sequence", "target", *names] and stored.sequence.tolist() == self.frame.sequence.tolist():
                    return stored[names].to_numpy(float)
            raise ValueError(f"Cache de atributos inconsistente: {path}")
        values = transform_sequences(self.frame.sequence, descriptors)
        pd.concat([self.frame[["sequence", "target"]], pd.DataFrame(values, columns=names)], axis=1).to_csv(path, index=False)
        write_json(metadata_path, {"key": key, "sha256": file_digest(path), "descriptors": descriptors,
                                   "feature_names": names, "rows": len(values)})
        return values


def prepare_data(config: DataConfig, root: Path,
                 descriptor_sets: tuple[tuple[str, ...], ...] | None = None) -> PreparedDataset:
    """Normalize case/edge spaces, drop exact duplicates; never average conflicting labels."""
    source = Path(config.path).resolve()
    raw = pd.read_csv(source)
    missing = {config.sequence_column, config.target_column} - set(raw)
    if missing:
        raise ValueError(f"Colunas ausentes no CSV: {sorted(missing)}")
    # Pandas interprets valid peptides such as NA/NaN as missing by default.
    # Preserve literals only where this collides with the canonical alphabet.
    # Revision 2 changes the cache identity only for affected sources, keeping
    # existing fingerprints/catalog selection for the unchanged baseline data.
    literal = pd.read_csv(source, usecols=[config.sequence_column],
                          converters={config.sequence_column: str})[config.sequence_column]
    canonical = literal.str.strip().str.upper().map(lambda s: len(s) >= 2 and not set(s) - set(AMINO_ACIDS))
    collisions = raw[config.sequence_column].isna() & canonical
    if collisions.any():
        raw[config.sequence_column] = raw[config.sequence_column].astype(object)
        raw.loc[collisions, config.sequence_column] = literal.loc[collisions]
    identity = {"source_sha256": file_digest(source), "config": asdict(config),
                "extractor_signature": extractor_signature(), "cleaning_version": 2 if collisions.any() else 1}
    fingerprint = digest(identity)
    directory = Path(root) / f"{safe_name(config.dataset_id)}_{fingerprint[:20]}"
    if (directory / "dataset.json").exists():
        prepared = PreparedDataset.load(directory)
    else:
        directory.mkdir(parents=True, exist_ok=True)
        if raw.empty:
            raise ValueError("O CSV não contém observações.")
        rows, audit = [], []
        for index, record in raw.iterrows():
            original = record[config.sequence_column]
            target = pd.to_numeric(record[config.target_column], errors="coerce")
            sequence = "" if pd.isna(original) else str(original).strip().upper()
            reasons = []
            if not sequence:
                reasons.append("missing_sequence")
            elif len(sequence) < 2 or set(sequence) - set(AMINO_ACIDS):
                reasons.append("invalid_sequence")
            if pd.isna(target) or not np.isfinite(target):
                reasons.append("invalid_target")
            row = {"source_row": int(index) + 2, "original_sequence": original,
                   "sequence": sequence, "target": float(target)}
            if reasons:
                audit.append({**row, "action": "excluded", "reason": ";".join(reasons)})
            else:
                rows.append(row)
                if str(original) != sequence:
                    audit.append({**row, "action": "corrected", "reason": "trim_and_uppercase"})
        valid = pd.DataFrame(rows, columns=["source_row", "original_sequence", "sequence", "target"])
        conflicts = valid.groupby("sequence").target.nunique()
        conflict_mask = valid.sequence.isin(conflicts[conflicts > 1].index)
        for row in valid.loc[conflict_mask].to_dict("records"):
            audit.append({**row, "action": "excluded" if config.conflict_policy == "drop" else "error", "reason": "conflicting_targets"})
        valid = valid.loc[~conflict_mask]
        duplicates = valid.duplicated("sequence")
        for row in valid.loc[duplicates].to_dict("records"):
            audit.append({**row, "action": "excluded", "reason": "duplicate_sequence_and_target"})
        valid = valid.loc[~duplicates].reset_index(drop=True)
        audit_frame = pd.DataFrame(audit, columns=[*valid.columns, "action", "reason"])
        audit_frame.to_csv(directory / "validation_log.csv", index=False)
        if (config.invalid_policy == "error" and any(r["action"] == "excluded" and r["reason"] not in {"conflicting_targets", "duplicate_sequence_and_target"} for r in audit)) or (conflict_mask.any() and config.conflict_policy == "error"):
            raise ValueError(f"Inconsistências no CSV; consulte {directory / 'validation_log.csv'}.")
        if len(valid) < 2:
            raise ValueError("Restaram menos de duas sequências válidas e distintas.")
        valid.to_csv(directory / "cleaned_data.csv", index=False)
        pd.DataFrame([{"dataset_id": config.dataset_id, "rows_input": len(raw), "rows_clean": len(valid),
            "rows_excluded": len(raw) - len(valid), "logged_events": len(audit),
            "min_length": int(valid.sequence.str.len().min()), "max_length": int(valid.sequence.str.len().max()),
            "mean_length": float(valid.sequence.str.len().mean()), "target_min": float(valid.target.min()),
            "target_max": float(valid.target.max()), "target_mean": float(valid.target.mean()),
            "objective": config.objective}]).to_csv(directory / "data_audit.csv", index=False)
        write_json(directory / "dataset.json", {**identity, "fingerprint": fingerprint,
            "source_path": str(source), "created_at": now(), "rows_input": len(raw), "rows_clean": len(valid),
            "cleaned_sha256": file_digest(directory / "cleaned_data.csv"), "versions": versions()})
        prepared = PreparedDataset.load(directory)
    for descriptors in (descriptor_sets if descriptor_sets is not None else tuple((d,) for d in ALL_DESCRIPTORS)):
        prepared.features(descriptors)
    return prepared
