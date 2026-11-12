"""Persistence contracts and scientific equivalence with the frozen file workflow."""
from sagapep.artifact_names import artifact_path
from contextlib import closing, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from sagapep.artifacts import file_digest, write_json
from sagapep.cli import main
from sagapep.docking_repository import DockingRepository, protocol_document
from sagapep.docking_schema import APPLICATION_ID
from sagapep.docking_services import backup_repository, candidates, export_repository, plan_docking, repository_info
from sagapep.external_import import import_poses, read_csv
from sagapep.external_validation import validate_external
from sagapep.ga import GAConfig, GeneticAlgorithm
from sagapep.interactive import main as interactive_main
from sagapep.registry import ModelBundle
from test_hpepdock_import import FIXTURE, REFERENCE, package
from interactive_test_support import terminal_answers


def protocol(**changes):
    # Explicitly synthetic evidence: these settings do not describe the real server campaign.
    return dict(method='HPEPDOCK', scoring_function='ITScore', target_name='synthetic target',
        software_version='fixture-1', receptor_sha256='a' * 64, receptor_chain='A',
        receptor_preparation='synthetic fixture', binding_site='unrestricted, synthetic',
        peptide_preparation='synthetic conformers', parameters={'fixture': True},
        verification_status='VERIFIED', verification_evidence='Synthetic test declaration only.', **changes)


def experiment(root, sequences=('PYRYFRYFPF', 'PYRYFRYFGF', 'AAG', 'GAA')):
    directory = (root / 'experiment')
    directory.mkdir()
    write_json(artifact_path(directory, 'experiment.json'), {'experiment_id': 'fixture_exp', 'model_ids': ['m1', 'm2'],
        'created_at': '2026-10-21T00:00:00+00:00', 'dataset_fingerprint': 'fixture_hash',
        'dataset': {'objective': 'minimize', 'target_column': 'best_docking_score'}})
    rows = [dict(model_id=m, peptide=s, rank=i + 1, predicted_score=-240. + i,
        descriptors='AAC', run=1, fitness_used=-240. + i, within_applicability_domain=True,
        nearest_feature_distance=float(i), distance_percentile_vs_training=i / 10)
        for m in ('m1', 'm2') for i, s in enumerate(sequences)]
    pd.DataFrame(rows).to_csv(artifact_path(directory, 'top10_by_model.csv'), index=False)
    pd.DataFrame(rows).to_csv(artifact_path(directory, 'ga_evaluations.csv'), index=False)
    pd.DataFrame({'model_id': ['m1', 'm2']}).to_csv(artifact_path(directory, 'selected_surrogates.csv'), index=False)
    pd.DataFrame([dict(model_id=m, run=1, generation=0, best_peptide=sequences[0]) for m in ('m1', 'm2')]).to_csv(artifact_path(directory, 'ga_history.csv'), index=False)
    pd.DataFrame([dict(model_id=m, nearest_feature_distance_threshold=20., threshold_percentile=95.) for m in ('m1', 'm2')]).to_csv(artifact_path(directory, 'applicability_domain.csv'), index=False)
    for m in ('m1', 'm2'):
        model = artifact_path((root / 'models'), m)
        model.mkdir(parents=True)
        for name in ('model.joblib', 'metadata.json'):
            (artifact_path(model, name)).write_text('Frozen test artifact; loader mocked.', encoding='utf-8')
    return directory


def bundle(root, model_id):
    return ModelBundle(None, None, dict(model_id=model_id, dataset_id='fixture', dataset_fingerprint='fixture_hash',
        objective='minimize', target_column='best_docking_score', algorithm='BR', representation='AAC',
        training_id='frozen_training', rmse_mean=10., training_artifacts=str((root / 'training')),
        dataset_artifacts=str((root / 'dataset'))), None, (), np.array([-200., -240.]))


class RepositoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.path = artifact_path(self.root, 'registry.sqlite')
        self.repo = DockingRepository(self.path)
        self.protocol = protocol()
        self.archive = package(artifact_path(self.root, 'one.tar.gz'))

    def tearDown(self):
        self.repo.close()
        self.temp.cleanup()

    def load(self, path=None, document=None):
        return self.repo.import_file(path or self.archive, document or self.protocol)

    def test_creation_reopen_integrity_exact_sequences_and_foreign_keys(self):
        with self.repo.transaction():
            ids = [self.repo.peptide(s) for s in ('AAG', 'GAA', 'AAG', 'NA')]
        self.assertEqual(ids[0], ids[2])
        self.assertNotEqual(ids[0], ids[1])
        for bad in ('aag', 'AX', ' AAG', 'A'):
            with self.assertRaises(ValueError):
                self.repo.peptide(bad)
        with self.assertRaises(sqlite3.IntegrityError), self.repo.transaction():
            self.repo.connection.execute('INSERT INTO evaluation_sources VALUES (999,999)')
        with DockingRepository(self.path, readonly=True) as again:
            self.assertEqual(again.counts()['peptides'], 3)
            self.assertEqual(again.integrity()['integrity_check'], ['ok'])

    def test_schema_version_and_unrelated_databases_are_refused_without_mutation(self):
        for app_id, version, table in ((APPLICATION_ID, 99, False), (0, 0, True), (13, 1, False)):
            path = artifact_path(self.root, f'incompatible_{app_id}.sqlite')
            with closing(sqlite3.connect(path)) as db:
                db.execute(f'PRAGMA application_id={app_id}')
                db.execute(f'PRAGMA user_version={version}')
                if table:
                    db.execute('CREATE TABLE valuable(value TEXT)')
            before = file_digest(path)
            with self.assertRaisesRegex(ValueError, 'incompatível'):
                DockingRepository(path)
            self.assertEqual(file_digest(path), before)

    def test_missing_readonly_database_is_not_created(self):
        path = artifact_path(self.root, 'missing.sqlite')
        with self.assertRaises(FileNotFoundError):
            DockingRepository(path, readonly=True)
        self.assertFalse(path.exists())

    def test_real_reference_import_all_poses_rank_one_and_idempotence(self):
        before = file_digest(REFERENCE)
        result = self.load(REFERENCE)
        self.assertEqual((result['new_peptides'], result['new_evaluations'], result['new_poses']), (10, 10, 1000))
        p = self.repo.protocol(self.protocol)
        for s, score in [('PYRYFRYFPF', -242.056), ('PYRYFRYFGF', -251.078)]:
            ref, state = self.repo.reference(s, p)
            self.assertEqual(state, 'AVAILABLE')
            self.assertEqual(ref['reference_score'], score)
            self.assertEqual(ref['n_poses'], 100)
        clone = artifact_path(self.root, 'renamed.tar.gz')
        shutil.copyfile(REFERENCE, clone)
        self.assertEqual(self.load(REFERENCE)['status'], 'DUPLICATE')
        self.assertEqual(self.load(clone)['status'], 'DUPLICATE')
        self.assertEqual(self.repo.counts()['docking_poses'], 1000)
        self.assertEqual(self.repo.counts()['import_history'], 3)
        self.assertEqual(file_digest(REFERENCE), before)

    def test_same_job_equivalent_records_new_bytes_do_not_duplicate(self):
        self.load()
        other = package(artifact_path(self.root, 'repacked.tar.gz'), '\n'.join(reversed(FIXTURE.splitlines())))
        result = self.load(other)
        self.assertEqual(result['new_evaluations'], 0)
        self.assertEqual(result['existing_records'], 6)
        self.assertEqual(self.repo.counts()['evaluation_sources'], 4)

    def test_conflicting_job_rolls_back_all_new_data_and_logs_failure(self):
        self.load()
        before = self.repo.counts()
        other = package(artifact_path(self.root, 'conflict.tar.gz'), FIXTURE.replace('-242.056', '-1.0'))
        with self.assertRaisesRegex(ValueError, 'conflitante'):
            self.load(other)
        after = self.repo.counts()
        for table in ('peptides', 'docking_jobs', 'docking_evaluations', 'docking_poses'):
            self.assertEqual(before[table], after[table])
        self.assertEqual(self.repo.rows('SELECT import_status FROM import_history ORDER BY import_id')[-1]['import_status'], 'FAILED')
        self.assertEqual(self.repo.integrity()['integrity_check'], ['ok'])

    def test_identity_conflict_same_job_is_refused(self):
        self.load()
        other = package(artifact_path(self.root, 'conflict.tar.gz'), FIXTURE.replace('PYRYFRYFPF', 'AAG'))
        with self.assertRaisesRegex(ValueError, 'Identidade'):
            self.load(other)
        self.assertEqual(self.repo.counts()['peptides'], 2)

    def test_distinct_jobs_preserve_replicas_and_explicit_reference_history(self):
        self.load()
        self.load(package(artifact_path(self.root, 'replica.tar.gz'), FIXTURE.replace('-242.056', '-240.0'), job='job2'))
        p = self.repo.protocol(self.protocol)
        self.assertEqual(self.repo.counts()['peptides'], 2)
        self.assertEqual(self.repo.counts()['docking_evaluations'], 4)
        self.assertEqual(self.repo.reference('PYRYFRYFPF', p), (None, 'REVIEW_REQUIRED'))
        ids = self.repo.rows('SELECT evaluation_id FROM docking_evaluations WHERE peptide_id=(SELECT peptide_id FROM peptides WHERE sequence=?) ORDER BY evaluation_id', ('PYRYFRYFPF',))
        for item in ids:
            self.repo.select_reference(item['evaluation_id'], 'Explicit fixture choice.')
            self.assertEqual(self.repo.reference('PYRYFRYFPF', p)[0]['evaluation_id'], item['evaluation_id'])
        self.assertEqual(self.repo.counts()['reference_history'], 2)

    def test_multijob_archive_preserves_independent_evaluations(self):
        extras = {'job2/hpepdock_all.out': FIXTURE}
        packed = package(artifact_path(self.root, 'multi.tar.gz'), extras=extras)
        with self.assertRaisesRegex(ValueError, 'duplicada'):
            import_poses([packed])
        result = self.load(packed)
        self.assertEqual(result['new_evaluations'], 4)
        self.assertEqual(result['new_peptides'], 2)

    def test_raw_out_without_explicit_job_uses_content_identity(self):
        first, second = artifact_path(self.root, 'first.out'), artifact_path(self.root, 'second.out')
        first.write_text(FIXTURE, encoding='utf-8')
        second.write_text(FIXTURE.replace('-242.056', '-240.0'), encoding='utf-8')
        self.load(first)
        self.load(second)
        self.assertEqual(self.repo.counts()['docking_evaluations'], 4)
        self.assertTrue(all(j['external_job_id'].startswith('content:') for j in self.repo.rows('SELECT * FROM docking_jobs')))

    def test_whole_file_rolls_back_new_sequence_before_later_conflict(self):
        self.load()
        rows = [dict(peptide='AAG', rank=1, docking_score=-20., job_id='job1', method='HPEPDOCK', scoring_function='ITScore'),
                dict(peptide='PYRYFRYFPF', rank=1, docking_score=-1., job_id='job1', method='HPEPDOCK', scoring_function='ITScore')]
        path = artifact_path(self.root, 'partial-conflict.csv')
        pd.DataFrame(rows).to_csv(path, index=False)
        with self.assertRaisesRegex(ValueError, 'conflitante'):
            self.load(path)
        self.assertFalse(self.repo.rows("SELECT * FROM peptides WHERE sequence='AAG'"))
        self.assertEqual(self.repo.counts()['docking_poses'], 6)

    def test_invalid_poses_duplicate_ranks_and_nonfinite_scores_preserve_valid_records(self):
        self.load()
        for content in (FIXTURE.replace('-242.056', 'nan'), FIXTURE.replace('-242.056', '1e999'),
                        FIXTURE + FIXTURE.splitlines()[0], FIXTURE.replace('1 2 peptide_1', '1 4 peptide_1')):
            packed = package(artifact_path(self.root, 'invalid.tar.gz'), content, job='badjob')
            with self.subTest(content=content), self.assertRaises(ValueError):
                self.load(packed)
        self.assertEqual(self.repo.counts()['docking_evaluations'], 2)
        self.assertEqual(self.repo.counts()['docking_poses'], 6)

    def test_protocol_fingerprint_includes_preparations_parameters_site_and_version(self):
        a = protocol_document(self.protocol)[1]
        self.assertEqual(a, protocol_document(dict(reversed(list(self.protocol.items()))))[1])
        for key, value in [('receptor_preparation', 'other'), ('binding_site', 'restricted'),
                           ('software_version', 'other'), ('peptide_preparation', 'other'),
                           ('parameters', {'fixture': False})]:
            self.assertNotEqual(a, protocol_document({**self.protocol, key: value})[1])
        self.assertEqual(a, protocol_document({**self.protocol, 'comparability_evidence': 'other'})[1])
        with self.assertRaisesRegex(ValueError, 'configurações'):
            protocol_document({'verification_status': 'VERIFIED'})

    def test_different_protocols_are_not_reused_or_relabelled(self):
        self.load()
        other = {**self.protocol, 'target_name': 'other target'}
        self.assertIsNone(self.repo.protocol(other))
        with self.assertRaisesRegex(ValueError, 'outro protocolo'):
            self.load(document=other)
        self.assertEqual(self.repo.counts()['docking_protocols'], 1)
        self.load(package(artifact_path(self.root, 'other.tar.gz'), job='other_job'), other)
        self.assertEqual(self.repo.counts()['docking_protocols'], 2)

    def test_unverified_protocol_requires_explicit_same_campaign_for_reuse(self):
        incomplete = {'method': 'HPEPDOCK', 'scoring_function': 'ITScore'}
        self.load(document=incomplete)
        self.assertEqual(self.repo.reference('PYRYFRYFPF', self.repo.protocol(incomplete))[1], 'REVIEW_REQUIRED')
        scoped = {**incomplete, 'campaign_id': 'campaign_a'}
        self.load(package(artifact_path(self.root, 'scoped.tar.gz'), job='scoped_job'), scoped)
        self.assertEqual(self.repo.reference('PYRYFRYFPF', self.repo.protocol(scoped))[1], 'AVAILABLE')
        self.assertIsNone(self.repo.protocol({**scoped, 'campaign_id': 'campaign_b'}))

    def test_database_constraints_reject_invalid_rank_and_nonfinite_score(self):
        self.load()
        eid = self.repo.rows('SELECT evaluation_id FROM docking_evaluations')[0]['evaluation_id']
        for rank, score in ((0, 1.), (101, 1.), (1.5, 1.), (4, float('inf')), (4, float('nan'))):
            with self.subTest(rank=rank, score=score), self.assertRaises(sqlite3.IntegrityError), self.repo.transaction():
                self.repo.connection.execute('INSERT INTO docking_poses VALUES(NULL,?,?,?,?,?)', (eid, rank, score, '', '{}'))

    def test_query_detects_tampered_scientific_rows_before_validation(self):
        self.load()
        with self.repo.transaction():
            self.repo.connection.execute('UPDATE docking_poses SET docking_score=-1 WHERE rank=1')
        with self.assertRaisesRegex(ValueError, 'Integridade dos dados'):
            self.repo.selected_poses(['PYRYFRYFPF'], self.protocol)

    def test_submission_states_complete_only_matching_job_and_preserve_history(self):
        ids = self.repo.register_submissions(['PYRYFRYFPF'], self.protocol, external_job_id='job1', reason='Manual submission.')
        with self.assertRaisesRegex(ValueError, 'ativa'):
            self.repo.register_submissions(['PYRYFRYFPF'], self.protocol, reason='Duplicate.')
        with self.assertRaisesRegex(ValueError, 'válida'):
            self.repo.update_submission(ids[0], 'COMPLETED', 'No result yet.')
        self.load()
        self.assertEqual(self.repo.rows('SELECT status FROM submissions')[0]['status'], 'COMPLETED')
        self.assertEqual(self.repo.counts()['submission_history'], 2)
        self.repo.register_submissions(['PYRYFRYFPF'], {**self.protocol, 'target_name': 'other'}, reason='Other target.')
        self.assertEqual(self.repo.counts()['submissions'], 2)

    def test_missing_job_can_be_attached_explicitly_and_unknown_id_is_rejected(self):
        sid = self.repo.register_submissions(['AAG'], self.protocol, status='PLANNED', reason='Plan.')[0]
        self.repo.update_submission(sid, 'SUBMITTED', 'Sent manually.', external_job_id='manual_job')
        self.assertIsNotNone(self.repo.rows('SELECT job_id FROM submissions')[0]['job_id'])
        with self.assertRaisesRegex(ValueError, 'trocar'):
            self.repo.update_submission(sid, 'SUBMITTED', 'Wrong.', external_job_id='different')
        with self.assertRaisesRegex(ValueError, 'encontrada'):
            self.repo.update_submission(999, 'FAILED', 'No such ID.')

    def test_backup_export_restore_and_hashes_preserve_all_tables(self):
        self.load()
        backup = backup_repository(self.repo, (self.root / 'backups'))
        export = export_repository(self.repo, (self.root / 'exports'))
        for output in (backup, export):
            manifest = json.loads((artifact_path(output, 'manifest.json')).read_text(encoding='utf-8'))
            self.assertEqual(manifest['counts'], self.repo.counts())
            for name, digest in manifest['files'].items():
                self.assertEqual(file_digest(artifact_path(output, name)), digest)
        restored = artifact_path(self.root, 'restored.sqlite')
        shutil.copyfile(artifact_path(backup, 'docking_registry.sqlite'), restored)
        with DockingRepository(restored, readonly=True) as copy:
            for table in self.repo.tables():
                self.assertEqual(copy.rows(f'SELECT * FROM {table}'), self.repo.rows(f'SELECT * FROM {table}'))

    def test_online_backup_ignores_other_connections_uncommitted_writes(self):
        self.load()
        with DockingRepository(self.path) as writer, writer.transaction():
            writer.peptide('AAA')
            backup = backup_repository(self.repo, (self.root / 'online'))
            with DockingRepository(artifact_path(backup, 'docking_registry.sqlite'), readonly=True) as copy:
                self.assertEqual(copy.counts()['peptides'], 2)
        self.assertEqual(self.repo.counts()['peptides'], 3)

    def test_planner_deduplicates_exact_sequences_preserves_models_and_does_not_write(self):
        exp = experiment(self.root)
        self.load()
        self.repo.register_submissions(['AAG'], self.protocol, reason='Submitted manually.')
        before, top_before = file_digest(self.path), file_digest(artifact_path(exp, 'top10_by_model.csv'))
        result = plan_docking(exp, self.path, self.protocol, (self.root / 'plans'))
        frame = read_csv(artifact_path(result['output_dir'], 'docking_plan.csv')).set_index('peptide')
        self.assertEqual(len(frame), 4)
        self.assertEqual(frame.loc['PYRYFRYFPF', 'status'], 'AVAILABLE')
        self.assertEqual(frame.loc['AAG', 'status'], 'SUBMITTED')
        self.assertEqual(frame.loc['GAA', 'status'], 'NEW')
        self.assertTrue(frame.model_ids.eq('m1;m2').all())
        self.assertEqual(read_csv(artifact_path(result['output_dir'], 'docking_pending.csv')).peptide.tolist(), ['GAA'])
        self.assertIn('\nGAA\n', (artifact_path(result['output_dir'], 'docking_pending.fasta')).read_text())
        self.assertEqual(file_digest(self.path), before)
        self.assertEqual(file_digest(artifact_path(exp, 'top10_by_model.csv')), top_before)

    def test_plan_other_protocol_ambiguous_replicas_and_missing_database(self):
        exp = experiment(self.root)
        self.load()
        other = plan_docking(exp, self.path, {**self.protocol, 'target_name': 'other'}, (self.root / 'plans'))
        frame = read_csv(artifact_path(other['output_dir'], 'docking_plan.csv')).set_index('peptide')
        self.assertEqual(frame.loc['PYRYFRYFPF', 'status'], 'OTHER_PROTOCOL')
        self.load(package(artifact_path(self.root, 'replica.tar.gz'), job='job2'))
        ambiguous = plan_docking(exp, self.path, self.protocol, (self.root / 'plans'))
        self.assertEqual(len(read_csv(artifact_path(ambiguous['output_dir'], 'docking_pending.csv'))), 2)
        path = artifact_path(self.root, 'does-not-exist.sqlite')
        missing = plan_docking(exp, path, self.protocol, (self.root / 'plans'))
        self.assertTrue(read_csv(artifact_path(missing['output_dir'], 'docking_plan.csv')).status.eq('NEW').all())
        self.assertFalse(path.exists())

    def test_planned_and_review_states_block_reexport_while_failed_can_retry(self):
        exp = experiment(self.root)
        sid = self.repo.register_submissions(['AAG'], self.protocol, status='PLANNED', reason='Reserved.')[0]
        other = self.repo.register_submissions(['GAA'], self.protocol, status='REVIEW_REQUIRED', reason='Needs review.')[0]
        plan = plan_docking(exp, self.path, self.protocol, (self.root / 'plans'))
        frame = read_csv(artifact_path(plan['output_dir'], 'docking_plan.csv')).set_index('peptide')
        self.assertEqual(frame.loc['AAG', 'status'], 'SUBMITTED')
        self.assertEqual(frame.loc['AAG', 'submission_states'], 'PLANNED')
        self.assertEqual(frame.loc['GAA', 'status'], 'REVIEW_REQUIRED')
        self.repo.update_submission(sid, 'FAILED', 'Retry permitted.')
        self.repo.update_submission(other, 'FAILED', 'Resolved as failed.')
        retried = plan_docking(exp, self.path, self.protocol, (self.root / 'plans'))
        self.assertEqual(len(read_csv(artifact_path(retried['output_dir'], 'docking_pending.csv'))), 4)

    def test_candidate_origins_registered_explicitly_with_submission(self):
        exp = experiment(self.root)
        origins = candidates(exp)
        self.repo.register_submissions(['AAG', 'GAA'], self.protocol, status='PLANNED', reason='Plan.',
            origins=[o for o in origins if o['peptide'] in ('AAG', 'GAA')])
        self.assertEqual(self.repo.counts()['candidate_origins'], 4)
        info = repository_info(self.repo, peptide='AAG', target='synthetic target', state='PLANNED')
        self.assertEqual(len(info['submissions']), 1)
        self.assertEqual(info['submissions'][0]['sequence'], 'AAG')

    def test_genetic_search_determinism_is_independent_of_registry_operations(self):
        config = GAConfig(population_size=8, tournament_size=2, generations=3)
        score = lambda seq: np.array([-s.count('W') for s in seq], dtype=float)
        a = GeneticAlgorithm(config, score, seed=9).run()
        self.load()
        b = GeneticAlgorithm(config, score, seed=9).run()
        for expected, actual in zip(a, b):
            pd.testing.assert_frame_equal(expected, actual, check_exact=True)


class DatabaseValidationTests(unittest.TestCase):
    def test_real_file_and_database_scientific_outputs_figures_and_immutable_snapshot(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = artifact_path(root, 'original.tar.gz')
            shutil.copyfile(REFERENCE, source)
            imported, _ = import_poses([source])
            exp = experiment(root, imported.peptide.drop_duplicates().tolist())
            doc = protocol()
            doc.update(comparable_to_training=True, reference_definition='rank1', target_column='best_docking_score',
                objective='minimize', comparability_evidence='Synthetic comparison contract, not a scientific claim about training.')
            protocol_path = artifact_path(root, 'protocol.json')
            write_json(protocol_path, doc)
            path = artifact_path(root, 'db.sqlite')
            with DockingRepository(path) as repo:
                repo.import_file(source, doc)
            original = {p: file_digest(p) for p in root.rglob('*') if p.is_file()}
            with patch('sagapep.registry.ModelCatalog.load', side_effect=lambda m: bundle(root, m)), patch.object(
                    ModelBundle, 'predict', side_effect=AssertionError('prediction prohibited')), patch(
                    'sagapep.training.fit_surrogate', side_effect=AssertionError('training prohibited')):
                direct_messages = []
                direct = validate_external(exp, [source], (root / 'validations'), protocol_path=protocol_path, k=3, relevance_threshold=-240., status=direct_messages.append)
                source.unlink()  # all SQLite queries must work without source archives
                database = validate_external(exp, [], (root / 'validations'), database=path,
                    protocol_path=protocol_path, k=3, relevance_threshold=-240., status=lambda _: None)
            self.assertEqual([line.split(']')[0] + ']' for line in direct_messages if line.startswith('[')],
                             [f'[{i}/5]' for i in range(1, 6)])
            for name in ('external_validation_peptides.csv', 'external_validation_metrics.csv', 'external_validation_jobs.csv'):
                pd.testing.assert_frame_equal(read_csv(artifact_path(direct['output_dir'], name)), read_csv(artifact_path(database['output_dir'], name)), check_exact=True)
            poses_a, poses_b = [read_csv(artifact_path(r['output_dir'], 'external_validation_poses.csv')) for r in (direct, database)]
            pd.testing.assert_frame_equal(poses_a, poses_b[poses_a.columns], check_dtype=False, check_exact=True)
            for figure in ((direct['output_dir'] / 'figures')).glob('*.png'):
                from sagapep.artifact_names import artifact_record
                self.assertEqual(file_digest(figure), file_digest(artifact_path(database['output_dir'], artifact_record(figure)['role'])))
            snapshot = (database['output_dir'] / 'database_snapshot')
            before = {p: file_digest(p) for p in database['output_dir'].rglob('*') if p.is_file()}
            with DockingRepository(path) as repo:
                repo.import_file(package(artifact_path(root, 'replica.tar.gz'), job='other_job'), doc)
                for row in repo.rows('SELECT evaluation_id FROM docking_evaluations ORDER BY evaluation_id DESC LIMIT 2'):
                    repo.select_reference(row['evaluation_id'], 'Later selection must not alter snapshot.')
            self.assertEqual(before, {p: file_digest(p) for p in before})
            manifest = json.loads((artifact_path(snapshot, 'manifest.json')).read_text(encoding='utf-8'))
            for name, digest in manifest['files'].items():
                self.assertEqual(file_digest(artifact_path(snapshot, name)), digest)
            selection = json.loads((artifact_path(snapshot, 'selection.json')).read_text(encoding='utf-8'))
            self.assertEqual(len(selection['evaluations']), 10)
            self.assertEqual(sum(e['n_poses'] for e in selection['evaluations']), 1000)
            self.assertTrue(all(e['sources'] for e in selection['evaluations']))
            self.assertEqual({p: h for p, h in original.items() if p not in (source, path)},
                             {p: file_digest(p) for p in original if p not in (source, path)})

    def test_partial_coverage_ambiguous_replicas_unverified_and_absent_results(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            exp = experiment(root)
            doc = {'method': 'HPEPDOCK', 'scoring_function': 'ITScore', 'campaign_id': 'synthetic'}
            protocol_path = artifact_path(root, 'protocol.json')
            write_json(protocol_path, doc)
            path = artifact_path(root, 'db.sqlite')
            with DockingRepository(path) as repo:
                repo.import_file(package(artifact_path(root, 'one.tar.gz')), doc)
            messages = []
            with patch('sagapep.registry.ModelCatalog.load', side_effect=lambda m: bundle(root, m)):
                result = validate_external(exp, [], (root / 'validation'), database=path, protocol_path=protocol_path, status=messages.append)
            self.assertEqual([line.split(']')[0] + ']' for line in messages if line.startswith('[')],
                             [f'[{i}/6]' for i in range(1, 7)])
            self.assertTrue(any('Modelos carregados: 2/2' in line for line in messages))
            self.assertTrue(any('Modelos processados: 2/2' in line for line in messages))
            self.assertTrue(any('Tempo total de validação' in line for line in messages))
            metrics = pd.read_csv(artifact_path(result['output_dir'], 'external_validation_metrics.csv'))
            self.assertTrue(metrics.coverage.eq(.5).all())
            self.assertTrue(metrics.rmse.isna().all())
            self.assertTrue(metrics.validation_status.eq('protocol_required').all())
            with DockingRepository(path) as repo:
                repo.import_file(package(artifact_path(root, 'two.tar.gz'), job='job2'), doc)
                with self.assertRaisesRegex(ValueError, 'Nenhum resultado'):
                    repo.selected_poses(['PYRYFRYFPF'], doc)
                with self.assertRaisesRegex(ValueError, 'Nenhum resultado'):
                    repo.selected_poses(['AAG'], doc)


class DockingInterfaceTests(unittest.TestCase):
    def test_sqlite_validation_menu_routes_to_same_cli_and_cancel_is_readonly(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            exp = experiment(root)
            doc = artifact_path(root, 'protocol.json')
            write_json(doc, protocol())
            database, output = artifact_path(root, 'db.sqlite'), (root / 'output')
            for answer in ('n', 's'):
                values = ['6', '3', str(database), str(exp), str(doc), '2', 's', '', '', '', '', str(output), answer]
                with patch('builtins.input', side_effect=terminal_answers(values)), patch('sagapep.cli.main') as execute, redirect_stdout(StringIO()):
                    interactive_main()
                if answer == 's':
                    execute.assert_called_once_with(['validate-external', '--experiment', str(exp),
                        '--database', str(database), '--protocol', str(doc), '--analysis-mode', 'strict', '--output', str(output)])
                else:
                    execute.assert_not_called()
            self.assertFalse(database.exists())
            self.assertFalse(output.exists())

    def test_cli_full_flow_and_mutually_exclusive_sources(self):
        with TemporaryDirectory() as tmp, redirect_stdout(StringIO()) as printed:
            root = Path(tmp)
            path = artifact_path(root, 'db.sqlite')
            doc = artifact_path(root, 'protocol.json')
            write_json(doc, protocol())
            args = ['--database', str(path)]
            main(['docking-init', *args])
            main(['docking-submit', *args, '--protocol', str(doc), '--sequences', 'PYRYFRYFPF', '--external-job-id', 'job1', '--reason', 'Sent manually.'])
            main(['docking-import', *args, '--protocol', str(doc), '--files', str(package(artifact_path(root, 'one.tar.gz')))])
            main(['docking-status', *args, '--submission-id', '1', '--status', 'COMPLETED', '--reason', 'Verified.'])
            main(['docking-select-reference', *args, '--evaluation-id', '1', '--reason', 'Explicit.'])
            main(['docking-info', *args, '--sequence', 'PYRYFRYFPF', '--status', 'COMPLETED'])
            main(['docking-backup', *args, '--output', str((root / 'backups'))])
            main(['docking-export', *args, '--output', str((root / 'exports'))])
            self.assertIn('COMPLETED', printed.getvalue())
            with redirect_stdout(StringIO()), patch('sys.stderr', new_callable=StringIO), self.assertRaises(SystemExit) as error:
                main(['validate-external', '--files', 'one.csv', '--database', str(path)])
            self.assertEqual(error.exception.code, 2)

    def test_menu_preserves_cancel_and_returns_to_main_without_creating_database(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = artifact_path(root, 'protocol.json')
            write_json(doc, protocol())
            path = artifact_path(root, 'cancelled.sqlite')
            answers = ['7', '2', str(path), str(REFERENCE), 'n', str(doc), 'n', 'n', '0', '0']
            with patch('builtins.input', side_effect=terminal_answers(answers)), patch('sagapep.cli.main') as execute, redirect_stdout(StringIO()) as printed:
                interactive_main()
            execute.assert_not_called()
            self.assertFalse(path.exists())
            self.assertIn('7 — Gerenciar banco de peptídeos e docking', printed.getvalue())


if __name__ == '__main__':
    unittest.main()
