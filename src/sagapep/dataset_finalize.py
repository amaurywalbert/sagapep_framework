"""Dataset coverage and publication through the existing docking repository."""
from .artifact_names import artifact_path
import math
import json
from pathlib import Path
import shutil

import pandas as pd

from .artifacts import file_digest, now
from .dataset_builder import (SEQUENCE_COLUMN, TARGET_COLUMN, export_sequences,
                              read_pending, save_manifest)
from .docking_repository import DockingRepository, protocol_document
from .external_import import import_poses
from .artifact_names import identified_run, publish_artifacts, begin_artifacts


def _protocol(manifest, supplied):
    chosen = supplied if supplied is not None else manifest.get('protocol')
    if chosen is None:
        raise ValueError('Declare um protocolo e uma campanha antes de consultar resultados.')
    document, fingerprint, scope, _ = protocol_document(chosen)
    if document.get('reference_definition', 'rank1') != 'rank1':
        raise ValueError('Dataset Builder exige definição de referência rank1.')
    if document.get('objective', 'minimize') != 'minimize':
        raise ValueError('Dataset Builder exige objective=minimize nesta versão.')
    if manifest.get('protocol') is not None:
        previous, old_hash, old_scope, _ = protocol_document(manifest['protocol'])
        if ((fingerprint, scope, document.get('campaign_id')) !=
                (old_hash, old_scope, previous.get('campaign_id'))):
            raise ValueError('Protocolo/campanha diverge do dataset; crie outro ID.')
    return document


def _coverage(repo, sequences, document):
    protocol = repo.protocol(document)
    if protocol and document.get('campaign_id'):
        if json.loads(protocol['parameters_json']).get('campaign_id') != document['campaign_id']:
            raise ValueError('Campanha das avaliações diverge da declaração do dataset.')
    rows = []
    for sequence in sequences:
        evaluation, state = repo.reference(sequence, protocol)
        pid = protocol['protocol_id'] if protocol else -1
        active = repo.rows('''SELECT s.submission_id,s.status FROM submissions s JOIN peptides p USING(peptide_id)
            WHERE p.sequence=? AND s.protocol_id=? AND s.status IN ('PLANNED','SUBMITTED','REVIEW_REQUIRED')''', (sequence, pid))
        if evaluation is None and state == 'NEW' and active:
            state = 'REVIEW_REQUIRED' if any(r['status'] == 'REVIEW_REQUIRED' for r in active) else 'SUBMITTED'
        if state == 'NEW' and repo.rows('''SELECT 1 FROM docking_evaluations e JOIN peptides p USING(peptide_id)
                WHERE p.sequence=? AND e.protocol_id<>?''', (sequence, pid)):
            state = 'OTHER_PROTOCOL'
        rows.append({'sequence': sequence, 'status': state,
                     'evaluation_id': evaluation['evaluation_id'] if evaluation else None})
    return rows


def dataset_status(identifier, root=Path('data'), *, database=None, protocol=None):
    _, manifest, sequences = read_pending(root, identifier)
    if manifest['state'] == 'READY':
        _protocol(manifest, protocol)
        used = {r['sequence']: r['evaluation_id'] for r in manifest['references']}
        rows = [{'sequence': s, 'status': 'AVAILABLE', 'evaluation_id': used[s]} for s in sequences]
    elif protocol is None and manifest.get('protocol') is None:
        rows = [{'sequence': s, 'status': 'NEW', 'evaluation_id': None} for s in sequences]
    else:
        document = _protocol(manifest, protocol)
        repository = (DockingRepository(database, readonly=True) if database is not None and Path(database).is_file()
                      else DockingRepository(':memory:'))
        with repository as repo, repo.transaction(write=False):
            rows = _coverage(repo, sequences, document)
    available = sum(row['status'] == 'AVAILABLE' for row in rows)
    touched = any(row['status'] in ('AVAILABLE', 'REVIEW_REQUIRED') for row in rows)
    state = 'READY' if manifest['state'] == 'READY' else 'PARTIAL' if touched else 'PENDING'
    return {'dataset_id': identifier, 'state': state, 'recorded_state': manifest['state'],
            'expected': len(sequences), 'available': available,
            'ready_to_finalize': available == len(sequences), 'sequences': rows}


@identified_run('docking_exportacao')
def export_pending(identifier, output, root=Path('data'), *, database=None, protocol=None):
    status = dataset_status(identifier, root, database=database, protocol=protocol)
    source_manifest, manifest, _ = read_pending(root, identifier)
    declared = _protocol(manifest, protocol) if protocol is not None or manifest.get('protocol') else None
    sequences = [r['sequence'] for r in status['sequences'] if r['status'] in ('NEW', 'OTHER_PROTOCOL')]
    files = export_sequences(sequences, output, identifier)
    save_manifest(artifact_path(Path(output), 'export.json', write=True, verify=False), {**{k: v for k, v in status.items() if k != 'sequences'},
        'created_at': now(), 'files': files, 'exported_count': len(sequences),
        'protocol': declared, 'source_manifest_sha256': file_digest(source_manifest),
        'sequence_status': status['sequences'], 'submission_registered': False})
    return {'output': str(output), 'count': len(sequences), 'status': status}


def import_results(identifier, files, database, root=Path('data'), *, protocol=None,
                   mapping_path=None, expected_poses=None):
    path, manifest, sequences = read_pending(root, identifier)
    if manifest['state'] == 'READY':
        raise ValueError('Dataset READY é imutável; use outro ID para novas avaliações.')
    document = _protocol(manifest, protocol)
    if not files:
        raise ValueError('Forneça ao menos um arquivo de resultados.')
    # Preflight EVERY file with the same parser before mutating SQLite. Never
    # associate by row position or accept unexpected sequences in a dataset import.
    validated = []
    mapping_hash = file_digest(mapping_path) if mapping_path else None
    for source in files:
        source = Path(source).resolve()
        before = file_digest(source)
        poses, _ = import_poses([source], mapping_path=mapping_path, expected_poses=expected_poses,
                                separate_jobs=True, min_residues=1)
        unexpected = set(poses.peptide) - set(sequences)
        if unexpected:
            raise ValueError(f'Resultados inesperados para este dataset: {sorted(unexpected)}')
        if file_digest(source) != before:
            raise ValueError('Fonte mudou durante a leitura.')
        if mapping_path and file_digest(mapping_path) != mapping_hash:
            raise ValueError('Mapeamento mudou durante a leitura.')
        validated.append((source, before))
    records = []
    begin_artifacts(path.parent, dataset=identifier, stage='docking_importacao', representation='sequencias',
                    run_id=identifier, configuration=manifest)
    with DockingRepository(database) as repo:
        registered = repo.protocol(document)
        if registered and document.get('campaign_id'):
            if json.loads(registered['parameters_json']).get('campaign_id') != document['campaign_id']:
                raise ValueError('Campanha das avaliações diverge da declaração do dataset.')
        for source, expected_hash in validated:
            directory = artifact_path((path.parent / 'imports'), expected_hash, write=True, verify=False)
            directory.mkdir(parents=True, exist_ok=True)
            preserved = artifact_path(directory, source.name, write=True, verify=False)
            if not preserved.exists():
                with source.open('rb') as incoming, preserved.open('xb') as destination:
                    shutil.copyfileobj(incoming, destination)
            if file_digest(preserved) != expected_hash:
                raise ValueError('Cópia preservada não corresponde à fonte validada.')
            mapping = None
            if mapping_path:
                mapping = artifact_path(directory, 'mapping_' + mapping_hash + '.csv', write=True, verify=False)
                if not mapping.exists():
                    with Path(mapping_path).open('rb') as incoming, mapping.open('xb') as destination:
                        shutil.copyfileobj(incoming, destination)
                if file_digest(mapping) != mapping_hash:
                    raise ValueError('Mapeamento preservado inválido.')
                manifest['files'][mapping.relative_to(path.parent).as_posix()] = mapping_hash
            result = repo.import_file(preserved, document, mapping_path=mapping,
                                      expected_poses=expected_poses, min_residues=1)
            relative = preserved.relative_to(path.parent).as_posix()
            manifest['files'][relative] = expected_hash
            record = {'source': str(source), 'preserved': relative, 'sha256': expected_hash, **result}
            if not any(r['sha256'] == expected_hash for r in manifest['imports']):
                manifest['imports'].append(record)
            records.append(record)
            manifest['protocol'] = document
            manifest['state'] = 'PARTIAL'
            save_manifest(path, manifest)
            publish_artifacts(path.parent, dataset=identifier, stage='docking_importacao',
                representation='sequencias', run_id=identifier, configuration=manifest,
                inputs=[{'path': str(source), 'sha256': expected_hash}, {'database': str(database)}])
    return records


def finalize_dataset(identifier, database, root=Path('data'), *, protocol=None):
    path, manifest, sequences = read_pending(root, identifier)
    if manifest['state'] == 'READY':
        raise FileExistsError('Dataset já finalizado; publicação imutável.')
    document = _protocol(manifest, protocol)
    root = Path(root)
    final = artifact_path((root / 'datasets'), identifier + '.csv', write=True, verify=False)
    published = artifact_path((root / 'manifests'), identifier + '.json', write=True, verify=False)
    if final.exists() or published.exists():
        raise FileExistsError('Destino de publicação existente; nenhum arquivo sobrescrito.')
    with DockingRepository(database, readonly=True) as repo:
        # selected_poses uses its own consistent read transaction and verifies
        # evaluation hashes, rank continuity, exact sequence and rank-1 score.
        frame, _ = repo.selected_poses(sequences, document)
        snapshot = frame.attrs['database_snapshot']
    references = snapshot['evaluations']
    by_sequence = {r['sequence']: r for r in references}
    if snapshot['excluded'] or set(by_sequence) != set(sequences):
        raise ValueError('Cobertura incompleta ou ambígua; finalize somente todas as sequências esperadas.')
    if document.get('campaign_id'):
        stored_document = json.loads(snapshot['protocol']['parameters_json'])
        if stored_document.get('campaign_id') != document['campaign_id']:
            raise ValueError('Campanha das avaliações diverge da declaração do dataset.')
    scores = [by_sequence[s]['reference_score'] for s in sequences]
    if not all(math.isfinite(score) for score in scores):
        raise ValueError('Scores de referência não finitos.')
    final.parent.mkdir(parents=True, exist_ok=True)
    published.parent.mkdir(parents=True, exist_ok=True)
    begin_artifacts(final.parent, dataset='MULTIBASE', stage='finalizacao_dataset',
                    representation='sequencias', run_id='catalogo_datasets')
    begin_artifacts(published.parent, dataset='MULTIBASE', stage='finalizacao_dataset',
                    representation='sequencias', run_id='catalogo_manifestos')
    file_context = {'dataset': identifier, 'algorithm': 'SEM_MODELO',
                    'representation': 'sequencias', 'run_id': identifier}
    final = artifact_path(final.parent, identifier + '.csv', write=True, verify=False, context=file_context)
    published = artifact_path(published.parent, identifier + '.json', write=True, verify=False, context=file_context)
    # Exclusive creation prevents replacement of previous datasets, including
    # concurrent publication. The READY manifest is the publication commit marker.
    with final.open('x', encoding='utf-8', newline='') as stream:
        pd.DataFrame({SEQUENCE_COLUMN: sequences, TARGET_COLUMN: scores}).to_csv(stream, index=False)
    result = {**manifest, 'state': 'READY', 'finalized_at': now(), 'protocol': document,
              'references': references, 'database_snapshot': snapshot, 'final_sha256': file_digest(final),
              'final_csv': str(final.resolve())}
    with published.open('x', encoding='utf-8'):
        pass
    save_manifest(published, result)
    publish_artifacts(final.parent, dataset='MULTIBASE', stage='finalizacao_dataset')
    publish_artifacts(published.parent, dataset='MULTIBASE', stage='finalizacao_dataset')
    save_manifest(path, result)
    snapshot = artifact_path(path.parent, 'final_dataset.csv', write=True, verify=False)
    with final.open('rb') as source, snapshot.open('xb') as destination:
        shutil.copyfileobj(source, destination)
    publish_artifacts(path.parent, dataset=identifier, stage='finalizacao_dataset',
        representation='sequencias', run_id=identifier, configuration=result,
        inputs=[{'path': str(final.resolve()), 'sha256': result['final_sha256']}])
    return final
