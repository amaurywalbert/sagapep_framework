"""Module 1: audited CSV cleaning and content-addressed feature extraction."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field, replace
import json
from pathlib import Path
import re

import numpy as np
import pandas as pd

from .artifacts import digest, file_digest, now, versions, write_json
from .config import ALL_DESCRIPTORS, DataConfig, label
from .descriptors import (AMINO_ACIDS, DESCRIPTOR_VERSION,
                          feature_names, transform_sequences)
from .descriptor_policy import policy_contract, validate_contract, transform_sequences as transform_with_policy
from .representations import canonical_descriptors, is_esm2, esm2_extractor
from .artifact_names import artifact_path, publish_artifacts, begin_artifacts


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
    transformation_contract: dict = field(default_factory=dict)
    embedding_preparation: str | None = None

    @classmethod
    def load(cls, directory: Path) -> "PreparedDataset":
        directory = Path(directory)
        if artifact_path(directory, 'preparation.json').is_file():
            from .embedding_preparation import EmbeddingPreparation
            preparation = EmbeddingPreparation.load(directory)
            relative = preparation.metadata.get('prepared_dataset')
            if not relative:
                raise ValueError('Embeddings sem dataset supervisionado válido: treinamento exige scores observados. '
                    'A matriz permanece disponível para inferência/análise. ' + (preparation.metadata.get('supervised_preparation_error') or ''))
            prepared = cls.load((directory / relative).resolve())
            if prepared.fingerprint != preparation.metadata['prepared_fingerprint']:
                raise ValueError('Dataset supervisionado diverge da preparação de embeddings.')
            dataset_metadata = json.loads(artifact_path(prepared.directory, 'dataset.json').read_text(encoding='utf-8'))
            if dataset_metadata['source_sha256'] != preparation.metadata['source_sha256']:
                raise ValueError('Fonte supervisionada diverge da matriz persistida.')
            prepared.embedding_preparation = str(directory.resolve())
            return prepared
        manifest = json.loads(artifact_path(directory, "dataset.json").read_text(encoding="utf-8"))
        if manifest["extractor_signature"] != extractor_signature():
            raise ValueError("A implementação dos descritores mudou; prepare os dados novamente.")
        if file_digest(artifact_path(directory, "cleaned_data.csv")) != manifest["cleaned_sha256"]:
            raise ValueError("Dados preparados foram alterados após a auditoria.")
        contract = validate_contract(manifest.get('transformation_contract', {}))
        return cls(directory, DataConfig(**manifest["config"]), manifest["fingerprint"],
                   pd.read_csv(artifact_path(directory, "cleaned_data.csv"), keep_default_na=False, float_precision="round_trip"), contract)

    def features(self, descriptors: tuple[str, ...], *, esm2_options=None) -> np.ndarray:
        descriptors = canonical_descriptors(descriptors)
        if is_esm2(descriptors):
            if self.embedding_preparation:
                from .embedding_preparation import EmbeddingPreparation
                return EmbeddingPreparation.load(self.embedding_preparation).for_sequences(self.frame.sequence)
            extractor = esm2_extractor(esm2_options)
            values = extractor.transform(self.frame.sequence)
            from .embedding_preparation import publish_cache
            publish_cache(extractor, self.frame.sequence)
            write_json(artifact_path(self.directory, 'esm2_vinicius.json', write=True, verify=False), {
                'representation_contract': extractor.contract, 'runtime': extractor.runtime,
                'dataset_fingerprint': self.fingerprint, 'rows': len(values),
                'cache_values': 'before_StandardScaler'})
            publish_artifacts(self.directory, dataset=self.config.dataset_id, representation='esm2_vinicius',
                stage='preparacao', run_id='dataset_' + self.fingerprint[:20], files=['esm2_vinicius.json'],
                configuration={'dataset_fingerprint': self.fingerprint, 'contract': extractor.contract})
            return values
        contract = validate_contract(self.transformation_contract)
        if not contract and self.frame.sequence.str.len().eq(1).any() and any(d != 'AAC' for d in descriptors):
            raise ValueError('Dataset preparado com contrato histórico; prepare novamente para habilitar zero_vector.')
        names = feature_names(descriptors)
        identity = {"data": self.fingerprint, "descriptors": descriptors, "names": names,
                    "extractor": extractor_signature()}
        if contract:
            identity['transformation_contract'] = contract
        key = digest(identity)
        role = f"{safe_name(self.config.dataset_id)}_{label(descriptors)}_{key[:16]}.csv"
        ctx = {'representation': label(descriptors), 'stage': 'cache_descritores'}
        path = artifact_path(self.directory, role, verify=False, context=ctx)
        metadata_path = artifact_path(self.directory, str(Path(role).with_suffix('.json')), verify=False, context=ctx)
        if path.exists() and metadata_path.exists():
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            if (metadata["key"] == key and metadata["sha256"] == file_digest(path)
                    and metadata.get('transformation_contract', {}) == contract):
                stored = pd.read_csv(path, keep_default_na=False, float_precision="round_trip")
                if stored.columns.tolist() == ["sequence", "target", *names] and stored.sequence.tolist() == self.frame.sequence.tolist():
                    return stored[names].to_numpy(float)
            raise ValueError(f"Cache de atributos inconsistente: {path}")
        begin_artifacts(self.directory, dataset=self.config.dataset_id, stage='preparacao', run_id='dataset_' + self.fingerprint[:20])
        path = artifact_path(self.directory, role, write=True, verify=False, context=ctx)
        metadata_path = artifact_path(self.directory, str(Path(role).with_suffix('.json')), write=True, verify=False, context=ctx)
        values = (transform_with_policy(self.frame.sequence, descriptors,
                    singleton_pair_policy=contract['singleton_pair_policy']) if contract
                  else transform_sequences(self.frame.sequence, descriptors))
        pd.concat([self.frame[["sequence", "target"]], pd.DataFrame(values, columns=names)], axis=1).to_csv(path, index=False)
        write_json(metadata_path, {"key": key, "sha256": file_digest(path), "descriptors": descriptors,
                                   "feature_names": names, "rows": len(values),
                                   **({'transformation_contract': contract} if contract else {})})
        publish_artifacts(self.directory, dataset=self.config.dataset_id, stage='cache_descritores',
            representation=label(descriptors), run_id='dataset_' + self.fingerprint[:20],
            configuration=identity, files=[path.name, metadata_path.name])
        return values


def prepare_data(config: DataConfig, root: Path,
                 descriptor_sets: tuple[tuple[str, ...], ...] | None = None, *, esm2_options=None) -> PreparedDataset:
    """Normalize case/edge spaces, drop exact duplicates; never average conflicting labels."""
    source = Path(config.path).resolve()
    from .dataset_builder import ready_source
    managed = ready_source(source)
    if managed is not None:
        if config.objective != managed['objective']:
            raise ValueError('Objetivo diverge do manifesto do dataset READY.')
        config = replace(config, allow_singletons=True)
    source_hash = file_digest(source)
    minimum = 1 if config.allow_singletons else 2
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
    canonical = literal.str.strip().str.upper().map(lambda s: len(s) >= minimum and not set(s) - set(AMINO_ACIDS))
    collisions = raw[config.sequence_column].isna() & canonical
    if collisions.any():
        raw[config.sequence_column] = raw[config.sequence_column].astype(object)
        raw.loc[collisions, config.sequence_column] = literal.loc[collisions]
    config_identity = asdict(config)
    if not config.allow_singletons:
        config_identity.pop('allow_singletons')  # preserve historical fingerprints
    identity = {"source_sha256": source_hash, "config": config_identity,
                "extractor_signature": extractor_signature(), "cleaning_version": 2 if collisions.any() else 1}
    if managed is not None:
        identity['dataset_provenance'] = digest({'protocol': managed['protocol'], 'references': managed['references']})
        if len(raw) != managed['expected_count']:
            raise ValueError('Quantidade diverge do manifesto READY.')
    if file_digest(source) != source_hash:
        raise ValueError('Fonte mudou durante a leitura.')
    numeric_targets = pd.to_numeric(raw[config.target_column], errors='coerce')
    if config.allow_singletons and (canonical & literal.str.strip().str.len().eq(1)
                                   & np.isfinite(numeric_targets)).any():
        identity['transformation_contract'] = policy_contract()
    fingerprint = digest(identity)
    directory = artifact_path(Path(root), f"{safe_name(config.dataset_id)}_{fingerprint[:20]}", write=True, verify=False)
    created = not artifact_path(directory, 'dataset.json').exists()
    if not created:
        prepared = PreparedDataset.load(directory)
    else:
        directory.mkdir(parents=True, exist_ok=True)
        begin_artifacts(directory, dataset=config.dataset_id, stage='preparacao',
                        run_id='dataset_' + fingerprint[:20], configuration={'data': asdict(config), 'fingerprint': fingerprint},
                        representation=[label(s) for s in (descriptor_sets or ())] or 'SEM_REPRESENTACAO')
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
            elif len(sequence) < minimum or set(sequence) - set(AMINO_ACIDS):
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
        audit_frame.to_csv(artifact_path(directory, "validation_log.csv", write=True, verify=False), index=False)
        if (config.invalid_policy == "error" and any(r["action"] == "excluded" and r["reason"] not in {"conflicting_targets", "duplicate_sequence_and_target"} for r in audit)) or (conflict_mask.any() and config.conflict_policy == "error"):
            raise ValueError(f"Inconsistências no CSV; consulte {artifact_path(directory, 'validation_log.csv', write=True, verify=False)}.")
        if len(valid) < 2:
            raise ValueError("Restaram menos de duas sequências válidas e distintas.")
        valid.to_csv(artifact_path(directory, "cleaned_data.csv", write=True, verify=False), index=False)
        pd.DataFrame([{"dataset_id": config.dataset_id, "rows_input": len(raw), "rows_clean": len(valid),
            "rows_excluded": len(raw) - len(valid), "logged_events": len(audit),
            "min_length": int(valid.sequence.str.len().min()), "max_length": int(valid.sequence.str.len().max()),
            "mean_length": float(valid.sequence.str.len().mean()), "target_min": float(valid.target.min()),
            "target_max": float(valid.target.max()), "target_mean": float(valid.target.mean()),
            "objective": config.objective}]).to_csv(artifact_path(directory, "data_audit.csv", write=True, verify=False), index=False)
        write_json(artifact_path(directory, "dataset.json", write=True, verify=False), {**identity, "fingerprint": fingerprint,
            "source_path": str(source), "created_at": now(), "rows_input": len(raw), "rows_clean": len(valid),
            "cleaned_sha256": file_digest(artifact_path(directory, 'cleaned_data.csv')), "versions": versions()})
        prepared = PreparedDataset.load(directory)
    for descriptors in (descriptor_sets if descriptor_sets is not None else tuple((d,) for d in ALL_DESCRIPTORS)):
        if is_esm2(descriptors):
            prepared.features(descriptors, esm2_options=esm2_options)
        else:
            prepared.features(descriptors)
    if created:
        publish_artifacts(prepared.directory, dataset=config.dataset_id, stage='preparacao',
            representation=[label(s) for s in (descriptor_sets if descriptor_sets is not None else tuple((d,) for d in ALL_DESCRIPTORS))] or 'sem_representacao',
            run_id='dataset_' + fingerprint[:20], configuration={'data': asdict(config), 'fingerprint': fingerprint,
                'transformation_contract': prepared.transformation_contract}, inputs=[{'path': str(source), 'sha256': source_hash}])
    return prepared
