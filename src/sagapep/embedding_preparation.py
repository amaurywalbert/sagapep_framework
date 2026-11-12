"""Audited label-optional preparation using the existing frozen ESM extractor."""
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import tempfile

import numpy as np
import pandas as pd

from .artifact_names import artifact_path, atomic_json, publish_artifacts, begin_artifacts, manifest_path
from .artifacts import digest, file_digest, new_experiment, now, versions
from .descriptors import _validate_sequence
from .representations import esm2_extractor


def sequence_input(config, id_column=None):
    source = Path(config.path).resolve()
    source_hash = file_digest(source)
    raw = pd.read_csv(source, keep_default_na=False, dtype=str)
    if config.sequence_column not in raw:
        raise ValueError(f'Coluna de sequência ausente: {config.sequence_column}')
    if raw.empty:
        raise ValueError('A base não contém sequências.')
    if id_column and id_column not in raw:
        raise ValueError(f'Coluna de identificador ausente: {id_column}')
    id_column = id_column or next((c for c in ('sequence_id', 'peptide_id', 'id', 'identifier') if c in raw), None)
    sequences = []
    for i, value in enumerate(raw[config.sequence_column], 2):
        try:
            sequences.append(_validate_sequence(value))
        except ValueError as error:
            raise ValueError(f'Linha CSV {i}: {error}') from error
    labels = raw[config.target_column] if config.target_column in raw else pd.Series([''] * len(raw))
    rows = pd.DataFrame({'matrix_position': np.arange(len(raw)), 'source_row': np.arange(len(raw)) + 2,
        'sequence_id': raw[id_column] if id_column else [f'{source_hash[:12]}_row{i}' for i in range(2, len(raw) + 2)],
        'original_sequence': raw[config.sequence_column], 'sequence': sequences, 'target': labels})
    if file_digest(source) != source_hash:
        raise ValueError('Fonte mudou durante a leitura.')
    return rows, source_hash, id_column


def cache_status(extractor, sequences):
    identity = {**extractor.contract, 'device_used': extractor.runtime['device_used']}
    root = artifact_path(Path(extractor.options.cache_dir), digest(identity), write=True, verify=False)
    unique = list(dict.fromkeys(sequences))
    hits = sum(artifact_path(root, digest({'sequence': s, 'representation': identity}) + '.npz', verify=False).is_file() for s in unique)
    return {'rows': len(sequences), 'unique_sequences': len(unique), 'cached_unique': hits,
            'new_unique': len(unique) - hits, 'duplicate_rows': len(sequences) - len(unique)}


def publish_cache(extractor, sequences):
    """Identified shared views use links, never one cache per dataset."""
    identity = {**extractor.contract, 'device_used': extractor.runtime['device_used']}
    root = artifact_path(Path(extractor.options.cache_dir), digest(identity), write=True, verify=False)
    files = [digest({'sequence': s, 'representation': identity}) + '.npz' for s in dict.fromkeys(sequences)]
    if not files:
        return
    if not manifest_path(root).is_file():
        return  # Historical shared caches are read in place, never automatically republished.
    if json.loads(manifest_path(root).read_text(encoding='utf-8')).get('schema_version') != 2:
        return
    publish_artifacts(root, dataset='compartilhado', algorithm='sem_modelo', representation='esm2_vinicius',
        stage='cache', run_id=digest(identity), configuration=identity, files=files)


@dataclass
class EmbeddingPreparation:
    directory: Path
    metadata: dict
    rows: pd.DataFrame
    values: np.ndarray

    @classmethod
    def load(cls, directory):
        from .esm2 import validate_contract
        directory = Path(directory).resolve()
        metadata = json.loads(artifact_path(directory, 'preparation.json').read_text(encoding='utf-8'))
        validate_contract(metadata['representation_contract'])
        paths = {role: artifact_path(directory, role) for role in ('embeddings.npz', 'sequence_rows.csv')}
        for role, path in paths.items():
            if file_digest(path) != metadata['files'][role]:
                raise ValueError(f'Preparação alterada/incompleta: {path}')
        rows = pd.read_csv(paths['sequence_rows.csv'], keep_default_na=False, dtype={'sequence_id': str, 'target': str})
        with np.load(paths['embeddings.npz'], allow_pickle=False) as data:
            values = data['embeddings'].copy()
            if (values.shape != (len(rows), 320) or values.dtype != np.float32 or not np.isfinite(values).all()
                    or not np.array_equal(data['positions'], rows.matrix_position.to_numpy())
                    or data['sequences'].tolist() != rows.sequence.tolist()
                    or data['identifiers'].tolist() != rows.sequence_id.tolist()):
                raise ValueError('Matriz, identificadores, sequências ou posições incompatíveis.')
        if rows.matrix_position.tolist() != list(range(len(rows))):
            raise ValueError('Posições da matriz fora de ordem.')
        return cls(directory, metadata, rows, values)

    def for_sequences(self, sequences):
        mapping = {}
        for sequence, vector in zip(self.rows.sequence, self.values):
            if sequence in mapping and not np.array_equal(mapping[sequence], vector):
                raise ValueError('Embeddings de sequências duplicadas divergentes.')
            mapping[sequence] = vector
        try:
            return np.vstack([mapping[s] for s in sequences])
        except KeyError as error:
            raise ValueError(f'Sequência ausente da matriz persistida: {error}') from error


def prepare_embeddings(config, root, *, esm2_options=None, id_column=None, status=print):
    """Generate before-scaler rows, preserving order/IDs/duplicates and real labels."""
    from .data import prepare_data
    rows, source_hash, id_column = sequence_input(config, id_column)
    extractor = esm2_extractor(esm2_options)
    stats = cache_status(extractor, rows.sequence.tolist())
    output = new_experiment((Path(root) / 'preparations'), 'preparation')
    run_id = output.name
    begin_artifacts(output, dataset=config.dataset_id, stage='preparacao', representation='esm2_vinicius',
                    run_id=run_id, configuration=asdict(config))
    status(f"Base: {config.dataset_id}; checkpoint: {extractor.contract['checkpoint']}; sequências: {len(rows)}.")
    status(f'Embeddings brutos e associação de linhas: {output.resolve()}; cache compartilhado: {extractor.options.cache_dir}.')
    values = extractor.transform(rows.sequence)
    publish_cache(extractor, rows.sequence)
    # Values include no scaler/statistics, and contain no fabricated labels.
    with tempfile.NamedTemporaryFile(dir=output, suffix='.tmp', delete=False) as stream:
        temporary = Path(stream.name)
        try:
            np.savez_compressed(stream, embeddings=values,
                positions=rows.matrix_position.to_numpy(), sequences=rows.sequence.to_numpy(dtype=str),
                identifiers=rows.sequence_id.to_numpy(dtype=str))
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, artifact_path(output, 'embeddings.npz', write=True, verify=False))
    finally:
        temporary.unlink(missing_ok=True)
    rows.to_csv(artifact_path(output, 'sequence_rows.csv', write=True, verify=False), index=False)
    labels = pd.to_numeric(rows.target, errors='coerce')
    labeled_rows = int(np.isfinite(labels).sum())
    prepared = None
    supervised_error = None
    if labeled_rows >= 2 and rows.loc[np.isfinite(labels), 'sequence'].nunique() >= 2:
        # Reuse exactly the historical supervised cleaning/fingerprint contract.
        try:
            prepared = prepare_data(config, (Path(root) / 'datasets'), ())
        except ValueError as error:
            supervised_error = str(error)
            status(f'Embeddings gerados; preparação supervisionada indisponível: {error}')
    if prepared is not None:
        atomic_json(artifact_path(prepared.directory, 'esm2_vinicius.json', write=True, verify=False), {
            'representation_contract': extractor.contract, 'runtime': extractor.runtime,
            'dataset_fingerprint': prepared.fingerprint, 'rows': len(prepared.frame),
            'cache_values': 'before_StandardScaler', 'embedding_preparation': str(output.resolve())})
        publish_artifacts(prepared.directory, dataset=config.dataset_id, representation='esm2_vinicius',
            stage='preparacao', run_id='dataset_' + prepared.fingerprint[:20], files=['esm2_vinicius.json'],
            configuration={'dataset_fingerprint': prepared.fingerprint, 'contract': extractor.contract},
            inputs=[{'preparation': str(output.resolve()), 'source_sha256': source_hash}])
    metadata = {'schema_version': 1, 'kind': 'sequence_embeddings', 'run_id': run_id,
        'created_at': now(), 'config': asdict(config), 'id_column': id_column,
        'source_path': str(Path(config.path).resolve()), 'source_sha256': source_hash,
        'rows': len(rows), 'labeled_rows': labeled_rows, 'shape': list(values.shape), 'cache': stats,
        'representation_contract': extractor.contract, 'representation_runtime': extractor.runtime,
        'values': 'before_StandardScaler', 'versions': versions(),
        'prepared_dataset': os.path.relpath(prepared.directory.resolve(), output.resolve()).replace('\\', '/') if prepared else None,
        'prepared_fingerprint': prepared.fingerprint if prepared else None,
        'supervised_preparation_error': supervised_error,
        'files': {name: file_digest(artifact_path(output, name)) for name in ('embeddings.npz', 'sequence_rows.csv')}}
    atomic_json(artifact_path(output, 'preparation.json', write=True, verify=False), metadata)
    publish_artifacts(output, dataset=config.dataset_id, representation='esm2_vinicius', stage='preparacao',
        run_id=run_id, configuration=metadata, inputs=[{'path': metadata['source_path'], 'sha256': source_hash}])
    status(f"Concluído: matriz {len(rows)} × 320; cache: {stats['cached_unique']} sequências únicas reaproveitadas, "
           f"{stats['new_unique']} calculadas; {stats['duplicate_rows']} linhas duplicadas preservadas.")
    status(f'Use esta pasta em --prepared: {output.resolve()}.' if prepared else
           f'Embeddings prontos: {output.resolve()}. Treinamento exige scores observados; nenhum rótulo foi inventado.')
    return EmbeddingPreparation.load(output)
