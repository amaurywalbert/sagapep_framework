"""Transactional docking storage, independent of training, inference and genetic search."""
from __future__ import annotations
from .artifact_names import artifact_path, filename

from contextlib import closing, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

import pandas as pd

from .artifacts import file_digest, now
from .descriptors import AMINO_ACIDS
from .docking_schema import APPLICATION_ID, MIGRATIONS, SCHEMA_VERSION
from .external_import import import_poses

_HISTORICAL_DATABASE = Path('storage/docking_registry.sqlite')
DEFAULT_DATABASE = (_HISTORICAL_DATABASE if _HISTORICAL_DATABASE.exists() else
    Path('storage') / filename(dataset='COMPARTILHADA', algorithm='SEM_MODELO',
        representation='SEM_REPRESENTACAO', stage='docking', content='banco', details='catalogo',
        run_id='operacional', configuration={'scope':'docking_repository'}, extension='sqlite'))
STATES = ('PLANNED', 'SUBMITTED', 'COMPLETED', 'FAILED', 'REVIEW_REQUIRED')
CONTROL_FIELDS = {'verification_status', 'verification_evidence', 'campaign_id',
                  'comparable_to_training', 'comparability_evidence', 'reference_definition',
                  'target_column', 'objective'}
VERIFIED_FIELDS = ('method', 'software_version', 'scoring_function', 'target_name',
                   'receptor_sha256', 'receptor_chain', 'receptor_preparation',
                   'binding_site', 'peptide_preparation')


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)


def checksum(value):
    return sha256(canonical(value).encode('utf-8')).hexdigest()


def sequence(value, *, min_residues=2):
    if not isinstance(value, str) or len(value) < min_residues or set(value) - set(AMINO_ACIDS):
        raise ValueError('Sequência deve usar exatamente o alfabeto canônico em maiúsculas.')
    return value


def protocol_document(supplied):
    document = (json.loads(Path(supplied).read_text(encoding='utf-8-sig'))
                if not isinstance(supplied, dict) else dict(supplied))
    if not isinstance(document, dict):
        raise ValueError('O protocolo JSON deve conter um objeto.')
    canonical(document)  # reject NaN and other non-JSON values
    status = document.get('verification_status', 'UNVERIFIED')
    if status not in ('VERIFIED', 'UNVERIFIED'):
        raise ValueError('verification_status deve ser VERIFIED ou UNVERIFIED.')
    for key in ('method', 'scoring_function', 'target_name', 'campaign_id', 'source_origin'):
        if key in document and (not isinstance(document[key], str) or not document[key].strip()):
            raise ValueError(f'Campo de protocolo inválido: {key}')
    if status == 'VERIFIED':
        missing = [key for key in VERIFIED_FIELDS + ('parameters', 'verification_evidence')
                   if key not in document or document[key] is None or document[key] == '']
        if missing or not isinstance(document.get('parameters'), dict):
            raise ValueError(f'Protocolo verificado exige configurações documentadas: {missing}')
        receptor_hash = document['receptor_sha256']
        if not isinstance(receptor_hash, str) or len(receptor_hash) != 64 or set(receptor_hash) - set('0123456789abcdef'):
            raise ValueError('receptor_sha256 deve ser SHA-256 hexadecimal minúsculo.')
    identity = {key: value for key, value in document.items() if key not in CONTROL_FIELDS}
    fingerprint = checksum(identity)
    # Unverified protocols never acquire global equivalence by identical missing fields.
    scope = 'global' if status == 'VERIFIED' else 'campaign:' + document.get('campaign_id', '')
    return document, fingerprint, scope, status


class DockingRepository:
    """One connection per operation; readers use URI mode=ro and a consistent snapshot.

    Writers acquire BEGIN IMMEDIATE before making decisions. No WAL sidecars or long
    lived global connection. SQLite's online backup also works while writers exist.
    """
    def __init__(self, path=DEFAULT_DATABASE, *, readonly=False, migration_backup=None):
        self.path = Path(path)
        self.readonly = readonly
        if readonly:
            if not self.path.is_file():
                raise FileNotFoundError(f'Banco inexistente: {self.path}; use docking-init ou docking-import.')
            target = self.path.resolve().as_uri() + '?mode=ro'
        else:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            target = str(self.path)
        self.connection = sqlite3.connect(target, uri=readonly, isolation_level=None, timeout=10)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute('PRAGMA foreign_keys=ON')
        self.connection.execute('PRAGMA busy_timeout=10000')
        try:
            self._backup_before_migration(migration_backup)
            self._open_schema()
        except BaseException:
            self.close()
            raise

    def _backup_before_migration(self, destination):
        version = self.connection.execute('PRAGMA user_version').fetchone()[0]
        app = self.connection.execute('PRAGMA application_id').fetchone()[0]
        if self.readonly or app != APPLICATION_ID or not 0 < version < SCHEMA_VERSION:
            return
        if destination is None:
            raise ValueError('Migração exige backup prévio: docking-init --backup-dir PASTA.')
        from .artifacts import new_experiment, write_json
        directory = new_experiment(Path(destination), 'pre_migration')
        from .artifact_names import begin_artifacts
        begin_artifacts(directory, dataset='COMPARTILHADA', stage='docking_backup', run_id=directory.name)
        backup = artifact_path(directory, 'docking_registry.sqlite', write=True, verify=False)
        with closing(sqlite3.connect(backup)) as target:
            self.connection.backup(target)
            if target.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or target.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('Backup inválido; migração não executada.')
        write_json(artifact_path(directory, 'manifest.json', write=True, verify=False), {'source': str(self.path.resolve()),
            'schema_version': version, 'created_at': now(), 'files': {backup.name: file_digest(backup)}})
        from .artifact_names import publish_artifacts
        publish_artifacts(directory, dataset='multibase', stage='backup_migracao', run_id=directory.name,
            configuration={'source': str(self.path.resolve()), 'schema_version': version})

    def _open_schema(self):
        # SQLite requires disabling FK enforcement BEFORE the transaction that
        # rebuilds a referenced table. foreign_key_check runs before commit.
        if not self.readonly:
            self.connection.execute('PRAGMA foreign_keys=OFF')
        try:
            self._migrate_schema()
        finally:
            self.connection.execute('PRAGMA foreign_keys=ON')

    def _migrate_schema(self):
        with self.transaction(write=not self.readonly):
            app = self.connection.execute('PRAGMA application_id').fetchone()[0]
            version = self.connection.execute('PRAGMA user_version').fetchone()[0]
            tables = self.connection.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            if app != APPLICATION_ID and (tables or app or version):
                raise ValueError('Banco incompatível: identidade SAGAPEP ausente; nenhum dado foi migrado.')
            if version > SCHEMA_VERSION:
                raise ValueError('Banco incompatível: versão de esquema mais recente que esta implementação.')
            if self.readonly and (version != SCHEMA_VERSION or app != APPLICATION_ID):
                raise ValueError('Esquema requer migração explícita com docking-init; faça backup primeiro.')
            for target in range(version + 1, SCHEMA_VERSION + 1):
                for statement in MIGRATIONS[target]:
                    self.connection.execute(statement)
                self.connection.execute(f'PRAGMA user_version={target}')
            if not self.readonly:
                self.connection.execute(f'PRAGMA application_id={APPLICATION_ID}')
            required = {'peptides', 'docking_protocols', 'docking_jobs', 'docking_evaluations',
                        'docking_poses', 'import_history', 'evaluation_sources', 'reference_selections',
                        'reference_history', 'candidate_origins', 'submissions', 'submission_history'}
            if not required <= set(self.tables()):
                raise ValueError('Banco incompatível: tabelas obrigatórias ausentes.')
            if self.connection.execute('PRAGMA foreign_key_check').fetchall():
                raise ValueError('Migração violou relações; transação revertida.')

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        self.connection.close()

    @contextmanager
    def transaction(self, *, write=True):
        if write and self.readonly:
            raise ValueError('Conexão somente leitura.')
        self.connection.execute('BEGIN IMMEDIATE' if write else 'BEGIN')
        try:
            yield
            self.connection.execute('COMMIT')
        except BaseException:
            self.connection.execute('ROLLBACK')
            raise

    def rows(self, sql, parameters=()):
        return [dict(row) for row in self.connection.execute(sql, parameters)]

    def integrity(self):
        checks = [row[0] for row in self.connection.execute('PRAGMA integrity_check')]
        foreign = self.rows('PRAGMA foreign_key_check')
        if checks != ['ok'] or foreign:
            raise ValueError(f'Integridade inválida: {checks}; chaves estrangeiras: {foreign}')
        return {'integrity_check': checks, 'foreign_key_check': foreign, 'schema_version': SCHEMA_VERSION}

    def counts(self):
        return {table: self.connection.execute(f'SELECT count(*) FROM {table}').fetchone()[0]
                for table in self.tables()}

    def tables(self):
        return [r['name'] for r in self.rows("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]

    def protocol(self, supplied, *, create=False):
        doc, fingerprint, scope, status = protocol_document(supplied)
        found = self.rows('SELECT * FROM docking_protocols WHERE protocol_fingerprint=? AND scope=?', (fingerprint, scope))
        if found:
            return found[0]
        if not create:
            return None
        cursor = self.connection.execute('''INSERT INTO docking_protocols
            (protocol_fingerprint,scope,method,scoring_function,target_name,verification_status,parameters_json,created_at)
            VALUES (?,?,?,?,?,?,?,?)''', (fingerprint, scope, doc.get('method', 'unknown'),
            doc.get('scoring_function', 'unknown'), doc.get('target_name', 'unknown'), status, canonical(doc), now()))
        return self.rows('SELECT * FROM docking_protocols WHERE protocol_id=?', (cursor.lastrowid,))[0]

    def peptide(self, value, *, min_residues=2):
        sequence(value, min_residues=min_residues)
        self.connection.execute('INSERT OR IGNORE INTO peptides(sequence,length,created_at) VALUES (?,?,?)', (value, len(value), now()))
        return self.connection.execute('SELECT peptide_id FROM peptides WHERE sequence=?', (value,)).fetchone()[0]

    def job(self, protocol, external_job_id, method, *, status='SUBMITTED', scope=None):
        # External identifiers are scoped to their declared provider, never globally.
        method = json.loads(protocol['parameters_json']).get('source_origin', method)
        scope = scope or protocol['scope']
        found = self.rows('SELECT * FROM docking_jobs WHERE source_method=? AND external_job_id=? AND scope=?',
                          (method, external_job_id, scope))
        if found:
            if found[0]['protocol_id'] != protocol['protocol_id']:
                raise ValueError('Mesmo job declarado sob protocolos diferentes; revisão necessária.')
            return found[0]['job_id']
        return self.connection.execute('''INSERT INTO docking_jobs
            (external_job_id,protocol_id,source_method,scope,status,submitted_at,created_at) VALUES (?,?,?,?,?,?,?)''',
            (external_job_id, protocol['protocol_id'], method, scope, status, now() if status == 'SUBMITTED' else None, now())).lastrowid

    def _history(self, path, digest, protocol_id, status, counts, details):
        return self.connection.execute('''INSERT INTO import_history
            (source_filename,source_sha256,protocol_id,imported_at,import_status,
             n_new_peptides,n_new_evaluations,n_new_poses,n_existing_records,details_json)
            VALUES (?,?,?,?,?,?,?,?,?,?)''', (str(path), digest, protocol_id, now(), status,
                *counts, canonical(details))).lastrowid

    def import_file(self, path, supplied_protocol, *, mapping_path=None, expected_poses=None, min_residues=2):
        path = Path(path).resolve()
        source_hash = file_digest(path)
        doc, _, _, _ = protocol_document(supplied_protocol)
        try:
            # Keep parser safety, identity and per-evaluation duplicate checks intact.
            poses, notices = import_poses([path], mapping_path=mapping_path,
                                         expected_poses=expected_poses, separate_jobs=True, min_residues=min_residues)
            if path.suffix.lower() in ('.out', '.pdb'):
                # A parent directory used by the direct parser is not a server job ID.
                poses['job_id'] = ''
            if file_digest(path) != source_hash:
                raise ValueError('Arquivo mudou durante a leitura.')
            with self.transaction():
                protocol = self.protocol(doc, create=True)
                pid = protocol['protocol_id']
                for column in ('method', 'scoring_function'):
                    if column in poses and doc.get(column) and set(poses[column]) - {'', doc[column]}:
                        raise ValueError(f'{column} diverge do protocolo.')
                previous = self.rows("SELECT * FROM import_history WHERE source_sha256=? AND import_status='IMPORTED'", (source_hash,))
                if previous:
                    if any(item['protocol_id'] != pid for item in previous):
                        raise ValueError('Conteúdo já importado sob outro protocolo; revisão necessária.')
                    mapping_hash = file_digest(mapping_path) if mapping_path else None
                    if any(json.loads(item['details_json']).get('mapping_sha256') != mapping_hash for item in previous):
                        raise ValueError('Conteúdo já importado com outro mapeamento; revisão necessária.')
                    self._history(path, source_hash, pid, 'DUPLICATE', (0, 0, 0, len(poses)), {'original_import_id': previous[0]['import_id']})
                    return dict(status='DUPLICATE', new_peptides=0, new_evaluations=0, new_poses=0, existing_records=len(poses))
                before = self.connection.execute('SELECT count(*) FROM peptides').fetchone()[0]
                evaluations, new_evaluations, new_poses, existing = [], 0, 0, 0
                for external_id, job_poses in poses.groupby('job_id', sort=True):
                    external_id = str(external_id) or 'content:' + source_hash
                    methods = set(job_poses['method']) - {''} if 'method' in job_poses else set()
                    if len(methods) > 1:
                        raise ValueError('Métodos divergentes no mesmo job.')
                    method = next(iter(methods), doc.get('method', 'unknown'))
                    jid = self.job(protocol, external_id, method, status='COMPLETED')
                    # Native ligand identifiers cannot be reassigned to another sequence.
                    prior = self.rows('''SELECT p.sequence, d.data_json FROM docking_poses d
                        JOIN docking_evaluations e USING(evaluation_id) JOIN peptides p USING(peptide_id)
                        WHERE e.job_id=? AND d.rank=1''', (jid,))
                    for item in prior:
                        old = json.loads(item['data_json'])
                        for column in ('hpepdock_peptide_id', 'ligand_file'):
                            if old.get(column, '') != '' and column in job_poses:
                                if set(job_poses.loc[job_poses[column].astype(str).eq(str(old[column])), 'peptide']) - {item['sequence']}:
                                    raise ValueError('Identidade do ligante conflita no mesmo job.')
                    for peptide, frame in job_poses.groupby('peptide', sort=True):
                        peptide_id = self.peptide(peptide, min_residues=min_residues)
                        # to_dict preserves round-trip binary floats; normalize numpy scalar types via JSON.
                        records = json.loads(json.dumps(frame.sort_values('rank').to_dict('records'), allow_nan=False))
                        scientific = [{k: v for k, v in row.items() if k not in ('source', 'job_id')} for row in records]
                        content_hash = checksum(scientific)
                        found = self.rows('SELECT * FROM docking_evaluations WHERE peptide_id=? AND job_id=?', (peptide_id, jid))
                        if found:
                            if found[0]['content_sha256'] != content_hash:
                                raise ValueError('Resultado conflitante do mesmo job; importação revertida.')
                            eid = found[0]['evaluation_id']
                            existing += len(records)
                        else:
                            rank1 = next(row for row in records if row['rank'] == 1)
                            eid = self.connection.execute('''INSERT INTO docking_evaluations
                                (peptide_id,protocol_id,job_id,reference_score,reference_rank,n_poses,content_sha256,created_at)
                                VALUES (?,?,?,?,1,?,?,?)''', (peptide_id, pid, jid, rank1['docking_score'], len(records), content_hash, now())).lastrowid
                            self.connection.executemany('''INSERT INTO docking_poses
                                (evaluation_id,rank,docking_score,ligand_file,data_json) VALUES (?,?,?,?,?)''',
                                [(eid, row['rank'], row['docking_score'], row.get('ligand_file', ''), canonical(row)) for row in records])
                            new_evaluations += 1
                            new_poses += len(records)
                        evaluations.append(eid)
                        # Only a submitted job with the same identity can be completed automatically.
                        matching = self.rows('''SELECT submission_id FROM submissions
                            WHERE peptide_id=? AND protocol_id=? AND job_id=? AND status IN ('SUBMITTED','PLANNED')''', (peptide_id, pid, jid))
                        for item in matching:
                            self._submission_state(item['submission_id'], 'COMPLETED', 'Resultado válido importado para este job.')
                    self.connection.execute("UPDATE docking_jobs SET status='COMPLETED',completed_at=? WHERE job_id=?", (now(), jid))
                new_peptides = self.connection.execute('SELECT count(*) FROM peptides').fetchone()[0] - before
                iid = self._history(path, source_hash, pid, 'IMPORTED', (new_peptides, new_evaluations, new_poses, existing),
                    {'import_audit': poses.attrs.get('import_audit', []), 'warnings': notices,
                     'mapping_sha256': file_digest(mapping_path) if mapping_path else None})
                self.connection.executemany('INSERT INTO evaluation_sources VALUES (?,?)', [(eid, iid) for eid in evaluations])
                return dict(status='IMPORTED', new_peptides=new_peptides, new_evaluations=new_evaluations,
                            new_poses=new_poses, existing_records=existing)
        except (ValueError, OSError, sqlite3.Error) as error:
            with self.transaction():
                self._history(path, source_hash, None, 'FAILED', (0, 0, 0, 0), {'error': str(error), 'declared_protocol': doc})
            raise

    def reference(self, peptide, protocol):
        if protocol is None:
            return None, 'NEW'
        rows = self.rows('''SELECT e.* FROM docking_evaluations e JOIN peptides p USING(peptide_id)
            WHERE p.sequence=? AND e.protocol_id=? ORDER BY evaluation_id''', (peptide, protocol['protocol_id']))
        if not rows:
            return None, 'NEW'
        if protocol['verification_status'] != 'VERIFIED' and protocol['scope'] == 'campaign:':
            return None, 'REVIEW_REQUIRED'
        if len(rows) == 1:
            return rows[0], 'AVAILABLE'
        selection = self.rows('SELECT evaluation_id FROM reference_selections WHERE peptide_id=? AND protocol_id=?',
                              (rows[0]['peptide_id'], protocol['protocol_id']))
        if selection:
            return next(row for row in rows if row['evaluation_id'] == selection[0]['evaluation_id']), 'AVAILABLE'
        return None, 'REVIEW_REQUIRED'

    def select_reference(self, evaluation_id, reason):
        if not reason.strip():
            raise ValueError('Informe a justificativa da seleção de referência.')
        with self.transaction():
            found = self.rows('SELECT * FROM docking_evaluations WHERE evaluation_id=?', (evaluation_id,))
            if not found:
                raise ValueError('Avaliação não encontrada.')
            row = found[0]
            self.connection.execute('''INSERT INTO reference_selections VALUES (?,?,?,?,?)
                ON CONFLICT(peptide_id,protocol_id) DO UPDATE SET evaluation_id=excluded.evaluation_id,
                reason=excluded.reason,selected_at=excluded.selected_at''',
                (row['peptide_id'], row['protocol_id'], evaluation_id, reason, now()))
            self.connection.execute('INSERT INTO reference_history(evaluation_id,reason,selected_at) VALUES (?,?,?)', (evaluation_id, reason, now()))

    def _submission_state(self, submission_id, status, reason):
        self.connection.execute('UPDATE submissions SET status=?,updated_at=? WHERE submission_id=?', (status, now(), submission_id))
        self.connection.execute('INSERT INTO submission_history(submission_id,status,reason,recorded_at) VALUES (?,?,?,?)',
                                (submission_id, status, reason, now()))

    def register_submissions(self, peptides, supplied_protocol, *, status='SUBMITTED', external_job_id=None, reason, origins=(), min_residues=2):
        if status not in STATES or not reason.strip() or not peptides:
            raise ValueError('Informe sequências, estado válido e justificativa.')
        if status == 'COMPLETED':
            raise ValueError('COMPLETED exige resultado válido importado.')
        with self.transaction():
            protocol = self.protocol(supplied_protocol, create=True)
            jid = self.job(protocol, external_job_id, protocol['method'], status=status) if external_job_id else None
            ids = []
            for peptide in dict.fromkeys(peptides):
                peptide_id = self.peptide(peptide, min_residues=min_residues)
                active = self.rows("SELECT submission_id FROM submissions WHERE peptide_id=? AND protocol_id=? AND status IN ('PLANNED','SUBMITTED','REVIEW_REQUIRED')", (peptide_id, protocol['protocol_id']))
                if active:
                    raise ValueError('Submissão ativa já registrada; utilize docking-status.')
                sid = self.connection.execute('''INSERT INTO submissions
                    (peptide_id,protocol_id,job_id,campaign_id,status,created_at,updated_at) VALUES (?,?,?,?,?,?,?)''',
                    (peptide_id, protocol['protocol_id'], jid, protocol['scope'], status, now(), now())).lastrowid
                self._submission_state(sid, status, reason)
                ids.append(sid)
            for origin in origins:
                self.connection.execute('''INSERT OR IGNORE INTO candidate_origins
                    (peptide_id,experiment_id,experiment_path,experiment_sha256,source_sha256,model_id,representation,rank,predicted_score,selected_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?)''', (self.peptide(origin['peptide']), *[origin[k] for k in
                    ('experiment_id', 'experiment_path', 'experiment_sha256', 'source_sha256', 'model_id', 'representation', 'rank', 'predicted_score', 'selected_at')]))
            return ids

    def update_submission(self, submission_id, status, reason, *, external_job_id=None):
        if status not in STATES or not reason.strip():
            raise ValueError('Estado ou justificativa inválidos.')
        with self.transaction():
            found = self.rows('SELECT * FROM submissions WHERE submission_id=?', (submission_id,))
            if not found:
                raise ValueError('Submissão não encontrada.')
            row = found[0]
            protocol = self.rows('SELECT * FROM docking_protocols WHERE protocol_id=?', (row['protocol_id'],))[0]
            if external_job_id:
                jid = self.job(protocol, external_job_id, protocol['method'])
                if row['job_id'] and row['job_id'] != jid:
                    raise ValueError('Não é permitido trocar um job registrado; registre nova submissão.')
                self.connection.execute('UPDATE submissions SET job_id=? WHERE submission_id=?', (jid, submission_id))
                row['job_id'] = jid
            if status == 'COMPLETED' and not self.rows('SELECT 1 FROM docking_evaluations WHERE peptide_id=? AND protocol_id=? AND job_id=?',
                    (row['peptide_id'], row['protocol_id'], row['job_id'])):
                raise ValueError('COMPLETED exige avaliação válida do mesmo job.')
            self._submission_state(submission_id, status, reason)

    def selected_poses(self, peptides, supplied_protocol, *, expected_poses=None):
        if expected_poses is not None and (not isinstance(expected_poses, int) or not 1 <= expected_poses <= 100):
            raise ValueError('expected_poses deve ser inteiro entre 1 e 100.')
        records, used, excluded = [], [], []
        with self.transaction(write=False):
            protocol = self.protocol(supplied_protocol)
            for peptide in sorted(set(peptides)):
                evaluation, state = self.reference(peptide, protocol)
                if evaluation is None:
                    excluded.append({'peptide': peptide, 'status': state})
                    continue
                eid = evaluation['evaluation_id']
                poses = self.rows('SELECT * FROM docking_poses WHERE evaluation_id=? ORDER BY rank', (eid,))
                stored = [json.loads(pose['data_json']) for pose in poses]
                scientific = [{k: v for k, v in row.items() if k not in ('source', 'job_id')} for row in stored]
                if (checksum(scientific) != evaluation['content_sha256']
                        or len(poses) != evaluation['n_poses']
                        or [p['rank'] for p in poses] != list(range(1, len(poses) + 1))
                        or poses[0]['docking_score'] != evaluation['reference_score']
                        or any(row['peptide'] != peptide or row['rank'] != pose['rank']
                               or row['docking_score'] != pose['docking_score'] for row, pose in zip(stored, poses))):
                    raise ValueError(f'Integridade dos dados da avaliação {eid} diverge do conteúdo importado.')
                if expected_poses is not None and len(poses) != expected_poses:
                    raise ValueError(f'Número de poses divergente: {peptide}')
                for row in stored:
                    records.append({**row, 'evaluation_id': eid,
                                    'protocol_id': protocol['protocol_id'], 'protocol_fingerprint': protocol['protocol_fingerprint']})
                used.append({**evaluation, 'sequence': peptide,
                    'job': self.rows('SELECT * FROM docking_jobs WHERE job_id=?', (evaluation['job_id'],))[0],
                    'sources': self.rows('''SELECT h.* FROM import_history h JOIN evaluation_sources s USING(import_id)
                        WHERE s.evaluation_id=? ORDER BY import_id''', (eid,)),
                    'reference_selection': self.rows('SELECT * FROM reference_selections WHERE peptide_id=? AND protocol_id=?',
                                                     (evaluation['peptide_id'], evaluation['protocol_id']))})
            snapshot = {'queried_at': now(), 'database': str(self.path.resolve()), 'schema_version': SCHEMA_VERSION,
                        'protocol': protocol, 'evaluations': used, 'excluded': excluded}
        if not records:
            raise ValueError('Nenhum resultado de referência elegível para este protocolo/campanha; consulte docking-info e as seleções de réplicas.')
        frame = pd.DataFrame(records).sort_values(['peptide', 'rank'], kind='stable')
        frame.attrs['database_snapshot'] = snapshot
        return frame, [f"{len(excluded)} sequências sem referência elegível no banco."] if excluded else []
