"""Generated sequence artifacts, integrity contracts and read-only dataset catalog."""
from .artifact_names import write_markdown
from collections import Counter
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import pandas as pd
import scipy

from .artifacts import digest, file_digest, now, versions
from .dataset_sampling import sample_sequences
from .descriptors import AMINO_ACIDS
from .artifact_names import identified_run, artifact_path, begin_artifacts, artifact_directories, artifact_record

SEQUENCE_COLUMN = 'peptide_fasta_sequence'
TARGET_COLUMN = 'best_docking_score'


def dataset_id(value):
    reserved = {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}
    if (not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}', value)
            or value.upper() in reserved):
        raise ValueError('ID exige 1–80 letras ASCII, números, _ ou -, sem nomes reservados.')
    return value


def manifest_path(root, identifier):
    return artifact_path(artifact_path((Path(root) / 'pending'), dataset_id(identifier), write=True, verify=False), 'manifest.json', write=True, verify=False)


def save_manifest(path, manifest):
    # The checksum detects accidental edits, not adversarial forgery.
    payload = dict(manifest)
    payload.pop('manifest_sha256', None)
    # JSON object keys are strings on disk; normalize before sorting/hashing
    # (otherwise lengths 1..10 sort differently before and after serialization).
    payload = json.loads(json.dumps(payload, ensure_ascii=False, allow_nan=False))
    payload['manifest_sha256'] = digest(payload)
    temporary = Path(path).with_suffix('.json.tmp')
    with temporary.open('x', encoding='utf-8') as stream:
        json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write('\n')
    temporary.replace(path)


def load_manifest(path):
    path = Path(path)
    manifest = json.loads(path.read_text(encoding='utf-8'))
    content = dict(manifest)
    expected = content.pop('manifest_sha256')
    if digest(content) != expected:
        raise ValueError('Integridade do manifesto inválida.')
    dataset_id(manifest['dataset_id'])
    if manifest['state'] not in ('PENDING', 'PARTIAL', 'READY'):
        raise ValueError('Estado de dataset inválido.')
    return manifest


def read_pending(root, identifier):
    path = manifest_path(root, identifier)
    path = artifact_path(path.parent, path.name)
    manifest = load_manifest(path)
    for name, expected in manifest['files'].items():
        candidate = artifact_path(manifest_path(root, identifier).parent, name).resolve()
        if not candidate.is_relative_to(manifest_path(root, identifier).parent.resolve()) or file_digest(candidate) != expected:
            raise ValueError(f'Integridade inválida: {name}')
    frame = pd.read_csv(artifact_path(manifest_path(root, identifier).parent, 'sequences.csv'), keep_default_na=False)
    sequences = frame[SEQUENCE_COLUMN].tolist()
    if (len(sequences) != manifest['expected_count'] or len(set(sequences)) != len(sequences)
            or any(not s or set(s) - set(AMINO_ACIDS) for s in sequences)
            or dict(Counter(map(len, sequences))) != {int(k): v for k, v in manifest['distribution'].items() if v}):
        raise ValueError('Sequências divergem do manifesto ou contêm duplicatas.')
    if manifest['state'] == 'READY':
        ready_source(artifact_path((Path(root) / 'datasets'), identifier + '.csv', write=True, verify=False))
    return manifest_path(root, identifier), manifest, sequences


def export_sequences(sequences, output, identifier, *, method='SEM_MODELO'):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    begin_artifacts(output, dataset=identifier, stage='geracao_dataset', algorithm='SEM_MODELO',
                    representation='sequencias', run_id=identifier, configuration={'sampling_method': method})
    pd.DataFrame({SEQUENCE_COLUMN: sequences}).to_csv(artifact_path(output, 'sequences.csv', write=True, verify=False), index=False)
    (artifact_path(output, 'pending.fasta', write=True, verify=False)).write_text(''.join(f'>{identifier}_{i}\n{s}\n' for i, s in enumerate(sequences, 1)), encoding='utf-8')
    (artifact_path(output, 'sequences.txt', write=True, verify=False)).write_text(''.join(s + '\n' for s in sequences), encoding='utf-8')
    return {name: file_digest(artifact_path(output, name)) for name in ('sequences.csv','pending.fasta','sequences.txt')}


@identified_run('geracao_dataset')
def generate_dataset(identifier, config, root=Path('data'), *, protocol=None):
    identifier = dataset_id(identifier)
    # Validate ALL configuration and generation before creating definitive files.
    if protocol is not None:
        from .docking_repository import protocol_document
        protocol = protocol_document(protocol)[0]
    root = Path(root)
    destinations = [((root / 'pending') / identifier), artifact_path((root / 'datasets'), identifier + '.csv', write=True, verify=False),
                    artifact_path((root / 'manifests'), identifier + '.json', write=True, verify=False)]
    if any(p.exists() for p in destinations):
        raise FileExistsError('ID já utilizado; escolha outro dataset_id. Nenhum arquivo sobrescrito.')
    sequences, metadata = sample_sequences(config)
    output = destinations[0]
    files = export_sequences(sequences, output, identifier, method=config.method)
    composition = Counter(''.join(sequences))
    report = ('# Sequências pendentes de docking\n\n'
        f'Dataset: {identifier}; método: {config.method}; seed: {config.seed}.\n\n'
        'Sem scores; submissão manual. Reprodução do procedimento metodológico publicado '
        'quando preset=article-296; não recupera comprovadamente as sequências dos autores.\n\n'
        '| Comprimento | Quantidade |\n| --- | ---: |\n' +
        '\n'.join(f'| {k} | {v} |' for k, v in metadata['distribution'].items()) +
        '\n\n| Aminoácido | Contagem |\n| --- | ---: |\n' +
        '\n'.join(f'| {aa} | {composition[aa]} |' for aa in AMINO_ACIDS) + '\n')
    write_markdown(artifact_path(output, 'report.md', write=True, verify=False), report)
    files['report.md'] = file_digest(artifact_path(output, 'report.md'))
    manifest = {**metadata, 'schema_version': 1, 'dataset_id': identifier, 'created_at': now(),
        'method': config.method, 'seed': config.seed, 'alphabet': AMINO_ACIDS,
        'expected_count': config.size, 'obtained_count': len(sequences), 'state': 'PENDING',
        'objective': 'minimize', 'versions': {**versions(), 'scipy': scipy.__version__},
        'files': files, 'protocol': protocol, 'imports': [], 'references': [],
        'collisions': sum(r['collisions'] for r in metadata['sampling_audit'].values()),
        'regenerations': sum(max(0, r['attempts'] - 1) for r in metadata['sampling_audit'].values())}
    save_manifest(artifact_path(output, 'manifest.json', write=True, verify=False), manifest)
    return output


def ready_source(path):
    """Return managed provenance only for published datasets; reject staging inputs."""
    path = Path(path).resolve()
    record = artifact_record(path)
    if (path.name == 'sequences.csv' or (record or {}).get('role') == 'sequences.csv') and artifact_path(path.parent, 'manifest.json').is_file():
        raise ValueError('Sequências PENDING/PARTIAL não são dados de treinamento.')
    identifier = record['dataset'][0] if record and len(record['dataset']) == 1 else path.stem
    manifest = artifact_path(path.parent.parent / 'manifests', identifier + '.json')
    pending = artifact_path(path.parent.parent / 'pending' / identifier, 'manifest.json')
    if path.parent.name == 'datasets' and pending.is_file() and not manifest.is_file():
        raise ValueError('Dataset gerado ainda não possui publicação READY íntegra.')
    if path.parent.name != 'datasets' or not manifest.is_file():
        return None
    metadata = load_manifest(manifest)
    if (metadata['state'] != 'READY' or metadata['final_sha256'] != file_digest(path)
            or metadata['dataset_id'] != identifier):
        raise ValueError('Dataset gerado sem publicação READY íntegra.')
    return metadata


def audit_dataset(path, *, sequence_column=SEQUENCE_COLUMN, target_column=TARGET_COLUMN,
                  include_duplicates=False):
    """Use the existing strict preparation service without modifying the source."""
    from .config import DataConfig
    from .data import prepare_data
    before = file_digest(path)
    managed = ready_source(path)
    identifier = managed['dataset_id'] if managed else Path(path).stem
    with TemporaryDirectory() as directory:
        prepared = prepare_data(DataConfig(path=str(path), dataset_id=identifier,
            sequence_column=sequence_column, target_column=target_column,
            invalid_policy='error', conflict_policy='error', allow_singletons=True), Path(directory), ())
        audit = pd.read_csv(artifact_path(prepared.directory, 'data_audit.csv')).iloc[0].to_dict()
        log = pd.read_csv(artifact_path(prepared.directory, 'validation_log.csv'))
        excluded = log.loc[log.action.eq('excluded')]
        duplicate_rows = int(excluded.reason.eq('duplicate_sequence_and_target').sum())
        duplicates_only = len(excluded) == duplicate_rows == int(audit['rows_input'] - audit['rows_clean'])
        if audit['rows_input'] != audit['rows_clean'] and not (include_duplicates and duplicates_only):
            raise ValueError('Dataset externo contém duplicatas ou linhas excluídas; consulte prepare explicitamente.')
    if file_digest(path) != before:
        raise ValueError('Fonte mudou durante a auditoria.')
    result = {'dataset_id': identifier, 'path': str(Path(path)), 'sha256': before,
            'rows': int(audit['rows_input'] if duplicate_rows else audit['rows_clean']), 'min_length': int(audit['min_length']),
            'max_length': int(audit['max_length']),
            'monomers': int(prepared.frame.sequence.str.len().eq(1).sum()),
            'state': 'READY' if ready_source(path) else 'EXTERNAL_VALID'}
    if duplicate_rows:
        result.update(state='EXTERNAL_WITH_DUPLICATES', rows_prepared=int(audit['rows_clean']),
            duplicate_rows=duplicate_rows,
            warnings=[f'{duplicate_rows} duplicata(s) idêntica(s): origem preservada; preparação supervisionada usa {int(audit["rows_clean"])} sequências.'],
            duplicate_audit=[{'source_row':int(r.source_row), 'sequence':str(r.sequence), 'target':float(r.target),
                             'reason':str(r.reason)} for r in excluded.itertuples()])
    return result


def discover_datasets(root=Path('data'), *, include_duplicates=False):
    root = Path(root)
    records = []
    for path in sorted([*root.glob('*.csv'), *((root / 'datasets')).glob('*.csv')]):
        try:
            records.append(audit_dataset(path, include_duplicates=include_duplicates))
        except (OSError, ValueError, KeyError, TypeError):
            continue
    for directory in artifact_directories(root / 'pending', 'manifest.json', recursive=False):
        path = artifact_path(directory, 'manifest.json')
        try:
            _, manifest, _ = read_pending(root, path.parent.name)
            if manifest['state'] != 'READY':
                records.append({'dataset_id': manifest['dataset_id'], 'path': str(path.parent),
                                'state': manifest['state'], 'rows': manifest['obtained_count']})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return records
