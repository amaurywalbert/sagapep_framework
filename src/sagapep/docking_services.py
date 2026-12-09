"""Read-only planning and portable, consistent exports of the docking repository."""
from __future__ import annotations
from .artifact_names import write_markdown

import json
import math
from pathlib import Path
import re
import sqlite3
from contextlib import closing
from hashlib import sha256

import pandas as pd

from .artifacts import file_digest, new_experiment, now, write_json
from .docking_repository import DockingRepository, protocol_document, sequence
from .external_import import read_csv
from .artifact_names import identified_run, artifact_path, begin_artifacts, manifest_path


def candidates(experiment):
    experiment = Path(experiment).resolve()
    meta_path, top_path = artifact_path(experiment, 'experiment.json'), artifact_path(experiment, 'top10_by_model.csv')
    metadata = json.loads(meta_path.read_text(encoding='utf-8'))
    top = read_csv(top_path)
    required = {'peptide', 'model_id', 'rank', 'predicted_score'}
    if (not required <= set(top) or top.duplicated(['model_id', 'peptide']).any()
            or top.duplicated(['model_id', 'rank']).any()):
        raise ValueError('Top 10 inválido: colunas ausentes ou pares modelo/sequência duplicados.')
    if set(top.model_id) - set(metadata['model_ids']):
        raise ValueError('Modelo do Top 10 ausente no experimento.')
    origins = []
    hashes = file_digest(meta_path), file_digest(top_path)
    for row in top.to_dict('records'):
        sequence(row['peptide'])
        rank, score = float(row['rank']), float(row['predicted_score'])
        if not math.isfinite(rank) or rank % 1 or not 1 <= rank <= 10 or not math.isfinite(score):
            raise ValueError('Rank ou previsão inválidos no Top 10.')
        origins.append({'peptide': row['peptide'], 'experiment_id': metadata['experiment_id'],
            'experiment_path': str(experiment), 'experiment_sha256': hashes[0], 'source_sha256': hashes[1],
            'model_id': row['model_id'], 'representation': row.get('representation', row.get('descriptors', '')),
            'rank': int(rank), 'predicted_score': score, 'selected_at': metadata.get('created_at', now())})
    return origins


def _export_pending_by_model(output, model_ids, origins, pending):
    """Filter the existing pending set by recorded Top 10 associations, never reclassify."""
    directory = (output / 'docking_pending_by_model')
    models = dict.fromkeys(model_ids)
    sequences = {model_id: {} for model_id in models}
    for origin in sorted(origins, key=lambda item: item['rank']):
        if origin['peptide'] in pending:
            sequences[origin['model_id']].setdefault(origin['peptide'], None)
    if not any(sequences.values()):
        return []
    directory.mkdir()
    reserved = {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}
    used, exports = set(), []
    for model_id in models:
        selected = list(sequences[model_id])
        if not selected:
            continue
        stem = re.sub(r'[^A-Za-z0-9_-]+', '_', model_id).strip('_')[:100] or 'model'
        if stem.upper() in reserved:
            stem = '_' + stem
        name = stem
        suffix = sha256(model_id.encode('utf-8')).hexdigest()[:12]
        counter = 0
        while name.casefold() in used:
            counter += 1
            name = f'{stem}__{suffix}' + (f'_{counter}' if counter > 1 else '')
        used.add(name.casefold())
        path = artifact_path(directory, name + '.txt', write=True, verify=False)
        path.write_text(''.join(peptide + '\n' for peptide in selected), encoding='utf-8', newline='\n')
        exports.append({'model_id': model_id, 'path': path.relative_to(output).as_posix(),
                        'n_sequences': len(selected), 'sha256': file_digest(path)})
    return exports


@identified_run('docking_plano')
def plan_docking(experiment, database, supplied_protocol, output_root=Path('results/docking_plans')):
    origins = candidates(experiment)
    _, fingerprint, _, _ = protocol_document(supplied_protocol)
    root, experiment = Path(output_root).resolve(), Path(experiment).resolve()
    model_ids = json.loads(artifact_path(experiment, 'experiment.json').read_text(encoding='utf-8'))['model_ids']
    if root == experiment or experiment in root.parents:
        raise ValueError('Saída deve ficar fora do experimento original.')
    # No database file is created by planning. Missing databases mean an empty registry.
    repository = DockingRepository(database, readonly=True) if Path(database).is_file() else DockingRepository(':memory:')
    rows = []
    with repository as repo, repo.transaction(write=False):
        protocol = repo.protocol(supplied_protocol)
        for peptide in dict.fromkeys(o['peptide'] for o in origins):
            associated = [o for o in origins if o['peptide'] == peptide]
            evaluation, classification = repo.reference(peptide, protocol)
            pid = protocol['protocol_id'] if protocol else -1
            active = repo.rows('''SELECT s.* FROM submissions s JOIN peptides p USING(peptide_id)
                WHERE p.sequence=? AND s.protocol_id=? AND s.status IN ('PLANNED','SUBMITTED','REVIEW_REQUIRED')''', (peptide, pid))
            if classification != 'REVIEW_REQUIRED' and active:
                classification = 'REVIEW_REQUIRED' if any(s['status'] == 'REVIEW_REQUIRED' for s in active) else 'SUBMITTED'
            if classification == 'NEW' and repo.rows('''SELECT 1 FROM docking_evaluations e
                    JOIN peptides p USING(peptide_id) WHERE p.sequence=? AND e.protocol_id<>?''', (peptide, pid)):
                classification = 'OTHER_PROTOCOL'
            rows.append({'peptide': peptide, 'status': classification, 'experiment_id': associated[0]['experiment_id'],
                'model_ids': ';'.join(o['model_id'] for o in associated), 'associations_json': json.dumps(associated, ensure_ascii=False),
                'protocol_id': protocol['protocol_id'] if protocol else '', 'protocol_fingerprint': fingerprint,
                'evaluation_id': evaluation['evaluation_id'] if evaluation else '',
                'reference_score': evaluation['reference_score'] if evaluation else '',
                'submission_ids': ';'.join(str(s['submission_id']) for s in active),
                'submission_states': ';'.join(s['status'] for s in active)})
    columns = ['peptide', 'status', 'experiment_id', 'model_ids', 'associations_json', 'protocol_id',
               'protocol_fingerprint', 'evaluation_id', 'reference_score', 'submission_ids', 'submission_states']
    frame = pd.DataFrame(rows, columns=columns)
    pending = frame.loc[frame.status.isin(['NEW', 'OTHER_PROTOCOL'])]
    available = frame.loc[frame.status.eq('AVAILABLE')]
    output = new_experiment(root, 'docking_plan')
    meta = json.loads(artifact_path(experiment, 'experiment.json').read_text(encoding='utf-8'))
    selected_path = artifact_path(experiment, 'selected_surrogates.csv')
    selected = read_csv(selected_path) if selected_path.is_file() else pd.DataFrame()
    algorithms = selected['algorithm' if 'algorithm' in selected else 'model'].tolist() if 'algorithm' in selected or 'model' in selected else 'SEM_MODELO'
    representations = selected['representation' if 'representation' in selected else 'descriptors'].tolist() if 'representation' in selected or 'descriptors' in selected else list(dict.fromkeys(o['representation'] for o in origins if o['representation'])) or 'SEM_REPRESENTACAO'
    begin_artifacts(output, dataset=meta.get('dataset', {}).get('dataset_id', 'BASE_NAO_INFORMADA'), stage='docking_plano',
                    algorithm=algorithms, representation=representations, run_id=output.name,
                    configuration={'model_sources': selected.to_dict('records')}, parent_run_id=meta['experiment_id'])
    for name, table in [('docking_plan', frame), ('docking_pending', pending), ('docking_available', available)]:
        table.to_csv(artifact_path(output, name + '.csv', write=True, verify=False), index=False)
    fasta = ''.join(f">candidate_{i} experiment={r.experiment_id} models={r.model_ids} protocol={fingerprint}\n{r.peptide}\n"
                    for i, r in enumerate(pending.itertuples(), 1))
    (artifact_path(output, 'docking_pending.fasta', write=True, verify=False)).write_text(fasta, encoding='utf-8')
    by_model = _export_pending_by_model(output, model_ids, origins, set(pending.peptide))
    report = artifact_path(output, 'docking_plan_report.md', write=True, verify=False)
    # JSON-escaped labels keep unusual persisted IDs from breaking the Markdown table.
    model_table = '\n'.join(f"| {json.dumps(item['model_id'], ensure_ascii=False)[1:-1].replace('|', '&#124;').replace('<', '&lt;').replace('>', '&gt;').replace('`', '&#96;')} | {item['n_sequences']} | `{item['path']}` |"
                            for item in by_model)
    model_summary = ('| Modelo | Candidatos pendentes | Arquivo TXT |\n| --- | ---: | --- |\n' + model_table
                     if by_model else 'Nenhum modelo possui peptídeos pendentes de docking.')
    write_markdown(report, '# Planejamento de docking\n\n' +
        f'Experimento: {experiment}\n\nProtocolo: {fingerprint}\n\n' +
        frame.status.value_counts().to_string() + '\n\n' +
        'Exportar não registra submissão. PLANNED também bloqueia exportação repetida e aparece como SUBMITTED com seu estado explícito.\n'
        'Somente NEW e OTHER_PROTOCOL entram no FASTA. Registre o envio com docking-submit.\n\n'
        '## Pendentes por modelo\n\n'
        + model_summary + '\n\n'
        'Os TXT preservam o ranking Top 10 e incluem somente modelos com peptídeos pendentes.\n'
        'Uma sequência compartilhada aparece em cada modelo correspondente. Para submeter candidatos de vários modelos juntos, '
        'use docking_pending.fasta, que mantém as sequências únicas.\n')
    from .artifact_names import manifest_path
    files = {p.name: file_digest(p) for p in sorted(output.iterdir()) if p.is_file() and p != manifest_path(output)}
    files.update({item['path']: item['sha256'] for item in by_model})
    write_json(artifact_path(output, 'docking_plan_manifest.json', write=True, verify=False), {'created_at': now(), 'origins': origins,
        'protocol': protocol_document(supplied_protocol)[0], 'database': str(Path(database).resolve()),
        'files': files, 'pending_by_model': by_model})
    return {'output_dir': output, 'report': report, 'pending_by_model': by_model, 'pending_count': len(pending)}


def repository_info(repo, *, peptide=None, protocol_id=None, target=None, state=None):
    with repo.transaction(write=False):
        conditions, values = [], []
        for expression, value in [('p.sequence=?', peptide), ('e.protocol_id=?', protocol_id), ('d.target_name=?', target)]:
            if value is not None:
                conditions.append(expression)
                values.append(value)
        where = ' WHERE ' + ' AND '.join(conditions) if conditions else ''
        evaluations = repo.rows('''SELECT e.*,p.sequence,d.protocol_fingerprint,d.target_name,
            d.verification_status,j.external_job_id FROM docking_evaluations e
            JOIN peptides p USING(peptide_id) JOIN docking_protocols d USING(protocol_id)
            JOIN docking_jobs j USING(job_id)''' + where + ' ORDER BY evaluation_id', values)
        submissions = repo.rows('''SELECT s.*,p.sequence,d.target_name FROM submissions s
            JOIN peptides p USING(peptide_id) JOIN docking_protocols d USING(protocol_id) ORDER BY submission_id''')
        submissions = [s for s in submissions if (not peptide or s['sequence'] == peptide)
            and (protocol_id is None or s['protocol_id'] == protocol_id) and (not state or s['status'] == state)
            and (not target or s['target_name'] == target)]
        conflicts = repo.rows('''SELECT p.sequence,e.protocol_id,count(*) AS n_evaluations,
            r.evaluation_id AS selected_evaluation_id FROM docking_evaluations e
            JOIN peptides p USING(peptide_id) LEFT JOIN reference_selections r
            ON r.peptide_id=e.peptide_id AND r.protocol_id=e.protocol_id
            GROUP BY e.peptide_id,e.protocol_id HAVING count(*)>1''')
        return {'integrity': repo.integrity(), 'counts': repo.counts(), 'evaluations': evaluations,
            'protocols': repo.rows('SELECT * FROM docking_protocols ORDER BY protocol_id'),
            'peptides': repo.rows('SELECT * FROM peptides ORDER BY sequence') if not peptide else repo.rows('SELECT * FROM peptides WHERE sequence=?', (peptide,)),
            'submissions': submissions, 'replicas': conflicts,
            'imports': repo.rows('SELECT * FROM import_history ORDER BY import_id'),
            'candidate_origins': repo.rows('''SELECT o.*,p.sequence FROM candidate_origins o JOIN peptides p USING(peptide_id)''')}


@identified_run('docking_backup')
def backup_repository(repo, output_root):
    output = new_experiment(Path(output_root), 'docking_backup')
    begin_artifacts(output, dataset='COMPARTILHADA', stage='docking_backup', run_id=output.name)
    destination = artifact_path(output, 'docking_registry.sqlite', write=True, verify=False)
    with closing(sqlite3.connect(destination)) as target:
        repo.connection.backup(target)
    with DockingRepository(destination, readonly=True) as backup:
        integrity, counts = backup.integrity(), backup.counts()
    write_json(artifact_path(output, 'manifest.json', write=True, verify=False), {'created_at': now(), 'source': str(repo.path.resolve()),
        'counts': counts, 'integrity': integrity, 'files': {destination.name: file_digest(destination)}})
    return output


@identified_run('docking_exportacao')
def export_repository(repo, output_root):
    output = new_experiment(Path(output_root), 'docking_export')
    begin_artifacts(output, dataset='COMPARTILHADA', stage='docking_export', run_id=output.name)
    with repo.transaction(write=False):
        counts, integrity = repo.counts(), repo.integrity()
        for table in repo.tables():
            pd.read_sql_query(f'SELECT * FROM {table} ORDER BY rowid', repo.connection).to_csv(artifact_path(output, table + '.csv', write=True, verify=False), index=False)
    write_json(artifact_path(output, 'manifest.json', write=True, verify=False), {'created_at': now(), 'source': str(repo.path.resolve()),
        'counts': counts, 'integrity': integrity, 'files': {p.name: file_digest(p) for p in sorted(output.iterdir()) if p != manifest_path(output)}})
    return output
