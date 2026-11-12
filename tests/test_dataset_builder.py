"""Synthetic software fixtures only: no real docking or biological measurements."""
from sagapep.artifact_names import artifact_path
from collections import Counter
from contextlib import closing, redirect_stdout
from dataclasses import asdict
from io import StringIO
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from sagapep.artifacts import digest, file_digest
from sagapep.cli import main
from sagapep.config import DataConfig, TrainingConfig
from sagapep.data import extractor_signature, prepare_data
from sagapep.dataset_builder import (audit_dataset, discover_datasets, generate_dataset,
    load_manifest, read_pending, SEQUENCE_COLUMN, TARGET_COLUMN)
from sagapep.dataset_finalize import dataset_status, export_pending, finalize_dataset, import_results
from sagapep.dataset_sampling import ARTICLE_296, SamplingConfig, discretize, sample_sequences
from sagapep.descriptors import AMINO_ACIDS
from sagapep.docking_repository import DockingRepository
from sagapep.docking_schema import APPLICATION_ID, MIGRATIONS
from sagapep.external_import import import_poses
from sagapep.ga import GAConfig
from sagapep.interactive import main as interactive_main
from sagapep.optimization import optimize
from sagapep.registry import ModelCatalog
from sagapep.training import train_models

PROTOCOL = {'method': 'HPEPDOCK', 'scoring_function': 'ITScore', 'target_name': 'synthetic fixture',
            'campaign_id': 'synthetic-only', 'verification_status': 'UNVERIFIED', 'reference_definition': 'rank1'}


class SamplingTests(unittest.TestCase):
    def test_article_distribution_both_methods_and_determinism(self):
        for method in ('lhs', 'random'):
            config = SamplingConfig(method=method, preset='article-296')
            sequences, audit = sample_sequences(config)
            self.assertEqual(Counter(map(len, sequences)), ARTICLE_296)
            self.assertEqual(len(set(sequences)), 296)
            self.assertEqual(sequences[:20], list(AMINO_ACIDS))
            self.assertEqual((sequences, audit), sample_sequences(config))
            other, _ = sample_sequences(SamplingConfig(method=method, preset='article-296', seed=43))
            self.assertNotEqual(sequences[20:], other[20:])
            self.assertTrue(all(not set(s) - set(AMINO_ACIDS) for s in sequences))

    def test_floor_discretization_and_invalid_points(self):
        self.assertEqual(discretize([[0, .05, .999999], [.1, .5, .95]]), ['ACY', 'DMY'])
        for points in ([[1]], [[-0.1]], [[np.nan]], [0, 1]):
            with self.assertRaises(ValueError):
                discretize(points)

    def test_custom_uniform_and_explicit_allocation(self):
        for method in ('lhs', 'random'):
            sequences, _ = sample_sequences(SamplingConfig(method=method, size=11, min_residues=2, max_residues=4))
            self.assertEqual(Counter(map(len, sequences)), {2: 4, 3: 4, 4: 3})
            sequences, _ = sample_sequences(SamplingConfig(method=method, size=8, min_residues=1,
                max_residues=3, allocation={1: 2, 3: 6}))
            self.assertEqual(Counter(map(len, sequences)), {1: 2, 3: 6})

    def test_random_saturation_terminates_and_large_integer_space(self):
        for length, size in ((1, 20), (2, 400), (30, 100)):
            sequences, _ = sample_sequences(SamplingConfig(method='random', size=size,
                min_residues=length, max_residues=length))
            self.assertEqual(len(set(sequences)), size)

    def test_default_uniform_saturates_monomers_before_redistribution(self):
        sequences, _ = sample_sequences(SamplingConfig(method='random'))
        self.assertEqual(len(sequences), 296)
        self.assertEqual(Counter(map(len, sequences))[1], 20)
        self.assertLessEqual(max(Counter(map(len, sequences))[k] for k in range(2, 11)) -
                             min(Counter(map(len, sequences))[k] for k in range(2, 11)), 1)

    def test_invalid_configuration(self):
        for changes in ({'size': 0}, {'seed': -1}, {'min_residues': 0}, {'method': 'lhs-esm2'},
            {'size': 21, 'max_residues': 1}, {'size': 1.5}, {'allocation': {1: 5}},
            {'preset': 'article-296', 'size': 300}, {'min_residues': 5, 'max_residues': 4},
            {'size': 22, 'allocation': {1: 22}}, {'max_attempts': 0}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                sample_sequences(SamplingConfig(**changes))

    def test_lhs_rejects_whole_blocks_and_records_collisions(self):
        with patch('sagapep.dataset_sampling.discretize', side_effect=[['AA', 'AA'], ['AA', 'AC']]):
            sequences, metadata = sample_sequences(SamplingConfig(size=2, min_residues=2, max_residues=2))
        self.assertEqual(sequences, ['AA', 'AC'])
        self.assertEqual(metadata['sampling_audit']['2']['attempts'], 2)
        self.assertEqual(metadata['sampling_audit']['2']['collisions'], 1)
        with patch('sagapep.dataset_sampling.discretize', return_value=['AA', 'AA']), self.assertRaisesRegex(ValueError, 'Nenhum fallback'):
            sample_sequences(SamplingConfig(size=2, min_residues=2, max_residues=2, max_attempts=2))

    def test_lhs_has_one_point_per_stratum(self):
        from sagapep import dataset_sampling
        original, blocks = dataset_sampling.discretize, []
        def capture(points):
            blocks.append(points.copy())
            return original(points)
        with patch.object(dataset_sampling, 'discretize', side_effect=capture):
            sample_sequences(SamplingConfig(preset='article-296'))
        for block in blocks:
            for column in block.T:
                self.assertEqual(sorted(np.floor(len(block) * column).astype(int)), list(range(len(block))))


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.database = artifact_path(self.root, 'docking.sqlite')
        self.output = generate_dataset('fixture', SamplingConfig(method='random', size=12,
            min_residues=1, max_residues=3), self.root)
        self.sequences = read_pending(self.root, 'fixture')[2]

    def results(self, name, sequences, *, job='job1', offset=0):
        path = artifact_path(self.root, name + '.csv')
        pd.DataFrame([{'peptide': s, 'rank': rank, 'docking_score': -10. - i - offset if rank == 1 else -999.,
                       'job_id': job} for i, s in enumerate(reversed(sequences)) for rank in (1, 2)]).to_csv(path, index=False)
        return path

    def load(self, path, **kwargs):
        return import_results('fixture', [path], self.database, self.root, protocol=PROTOCOL, **kwargs)

    def test_pending_files_no_scores_no_database_and_exclusive_id(self):
        self.assertFalse(self.database.exists())
        self.assertEqual(pd.read_csv(artifact_path(self.output, 'sequences.csv')).columns.tolist(), [SEQUENCE_COLUMN])
        self.assertEqual((artifact_path(self.output, 'pending.fasta')).read_text().count('>'), 12)
        status = dataset_status('fixture', self.root)
        self.assertEqual(status['state'], 'PENDING')
        with self.assertRaises(FileExistsError):
            generate_dataset('fixture', SamplingConfig(), self.root)
        with self.assertRaisesRegex(ValueError, 'PENDING'):
            prepare_data(DataConfig(path=str(artifact_path(self.output, 'sequences.csv'))), (self.root / 'prepared'), ())

    def test_invalid_ids_and_impossible_generation_leave_no_files(self):
        for identifier in ('../escape', '.', 'CON', 'a/b', 'a b'):
            with self.assertRaises(ValueError):
                generate_dataset(identifier, SamplingConfig(), self.root)
        with self.assertRaises(ValueError):
            generate_dataset('impossible', SamplingConfig(size=21, max_residues=1), self.root)
        self.assertFalse((((self.root / 'pending') / 'impossible')).exists())

    def test_article_manifests_round_trip_two_digit_lengths(self):
        for method in ('lhs', 'random'):
            generate_dataset(method + '_article', SamplingConfig(method=method, preset='article-296'), self.root)
            _, metadata, sequences = read_pending(self.root, method + '_article')
            self.assertEqual(len(sequences), 296)
            self.assertEqual(metadata['distribution'], {str(k): v for k, v in ARTICLE_296.items()})

    def test_partial_incremental_idempotent_finalized_rank1_exact_identity(self):
        first = self.results('part1', self.sequences[:5])
        self.load(first)
        repeated = self.load(first)
        self.assertEqual(repeated[0]['status'], 'DUPLICATE')
        status = dataset_status('fixture', self.root, database=self.database)
        self.assertEqual((status['state'], status['available']), ('PARTIAL', 5))
        with self.assertRaisesRegex(ValueError, 'Cobertura'):
            finalize_dataset('fixture', self.database, self.root)
        self.assertFalse((artifact_path((self.root / 'datasets'), 'fixture.csv')).exists())
        exported = (self.root / 'export')
        result = export_pending('fixture', exported, self.root, database=self.database)
        self.assertEqual(result['count'], 7)
        self.assertEqual(set(pd.read_csv(artifact_path(exported, 'sequences.csv'), keep_default_na=False)[SEQUENCE_COLUMN]), set(self.sequences[5:]))
        with self.assertRaises(FileExistsError):
            export_pending('fixture', exported, self.root, database=self.database)
        self.load(self.results('part2', self.sequences[5:], job='job2'))
        self.assertEqual(dataset_status('fixture', self.root, database=self.database)['state'], 'PARTIAL')
        final = finalize_dataset('fixture', self.database, self.root)
        frame = pd.read_csv(final, keep_default_na=False)
        self.assertEqual(frame.columns.tolist(), [SEQUENCE_COLUMN, TARGET_COLUMN])
        self.assertEqual(frame[SEQUENCE_COLUMN].tolist(), self.sequences)
        self.assertTrue(frame[TARGET_COLUMN].gt(-999).all())
        self.assertEqual(dataset_status('fixture', self.root, database=self.database)['state'], 'READY')
        manifest = load_manifest(artifact_path((self.root / 'manifests'), 'fixture.json'))
        self.assertEqual(len(manifest['references']), 12)
        self.assertEqual(len(manifest['imports']), 2)
        self.assertEqual(manifest['final_sha256'], file_digest(final))
        with self.assertRaises(FileExistsError):
            finalize_dataset('fixture', self.database, self.root)

    def test_ambiguous_replicates_need_explicit_reference(self):
        self.load(self.results('first', self.sequences))
        self.load(self.results('replica', self.sequences, job='replica', offset=100))
        status = dataset_status('fixture', self.root, database=self.database)
        self.assertEqual(status['available'], 0)
        self.assertTrue(all(row['status'] == 'REVIEW_REQUIRED' for row in status['sequences']))
        with self.assertRaises(ValueError):
            finalize_dataset('fixture', self.database, self.root)
        with DockingRepository(self.database) as repo:
            ids = repo.rows('SELECT min(evaluation_id) AS eid FROM docking_evaluations GROUP BY peptide_id')
            for row in ids:
                repo.select_reference(row['eid'], 'Explicit synthetic fixture selection; first job, not best score.')
        final = finalize_dataset('fixture', self.database, self.root)
        self.assertTrue(pd.read_csv(final)[TARGET_COLUMN].gt(-100).all())

    def test_protocol_campaign_mismatch_and_other_protocol_not_mixed(self):
        self.load(self.results('first', self.sequences[:5]))
        other = {**PROTOCOL, 'campaign_id': 'other'}
        with self.assertRaisesRegex(ValueError, 'diverge'):
            dataset_status('fixture', self.root, database=self.database, protocol=other)
        with DockingRepository(self.database) as repo:
            repo.import_file(self.results('other', self.sequences[5:]), other, min_residues=1)
        self.assertEqual(dataset_status('fixture', self.root, database=self.database)['available'], 5)
        with self.assertRaises(ValueError):
            finalize_dataset('fixture', self.database, self.root)
        for changes in ({'objective': 'maximize'}, {'reference_definition': 'minimum'}):
            with self.assertRaises(ValueError):
                dataset_status('fixture', self.root, database=self.database, protocol={**PROTOCOL, **changes})

    def test_ready_snapshot_survives_database_removal(self):
        self.load(self.results('complete', self.sequences))
        finalize_dataset('fixture', self.database, self.root)
        self.database.unlink()
        status = dataset_status('fixture', self.root)
        self.assertEqual((status['state'], status['available']), ('READY', 12))

    def test_interrupted_publication_cannot_be_discovered_as_external(self):
        destination = artifact_path((self.root / 'datasets'), 'fixture.csv')
        destination.parent.mkdir()
        pd.DataFrame({SEQUENCE_COLUMN: self.sequences, TARGET_COLUMN: range(12)}).to_csv(destination, index=False)
        with self.assertRaisesRegex(ValueError, 'READY'):
            prepare_data(DataConfig(path=str(destination)), (self.root / 'prepared'), ())
        self.assertFalse(any(row['path'] == str(destination) for row in discover_datasets(self.root)))

    def test_mapping_change_during_preflight_is_rejected_before_database(self):
        mapping = artifact_path(self.root, 'mapping.csv')
        mapping.write_text('peptide_id,peptide\np1,' + self.sequences[0] + '\n')
        source = artifact_path(self.root, 'mapped_scores.csv')
        source.write_text('peptide_id,docking_score\np1,-10\n')
        original = import_poses
        def mutate(*args, **kwargs):
            result = original(*args, **kwargs)
            mapping.write_text('peptide_id,peptide\np1,WWWW\n')
            return result
        with patch('sagapep.dataset_finalize.import_poses', side_effect=mutate), self.assertRaisesRegex(ValueError, 'Mapeamento mudou'):
            self.load(source, mapping_path=mapping)
        self.assertFalse(self.database.exists())

    def test_plan_excludes_active_submissions_without_mutating_database(self):
        with DockingRepository(self.database) as repo:
            repo.register_submissions(self.sequences[:1], PROTOCOL, reason='Synthetic submission only', min_residues=1)
        before = file_digest(self.database)
        result = export_pending('fixture', (self.root / 'plan'), self.root, database=self.database, protocol=PROTOCOL)
        self.assertEqual(result['count'], 11)
        self.assertEqual(file_digest(self.database), before)
        self.assertEqual(result['status']['sequences'][0]['status'], 'SUBMITTED')

    def test_unexpected_nonfinite_conflicts_rejected(self):
        with self.assertRaisesRegex(ValueError, 'inesperados'):
            self.load(self.results('unexpected', ['WWWW']))
        self.assertFalse(self.database.exists())
        invalid = self.results('nonfinite', self.sequences)
        invalid.write_text(invalid.read_text().replace('-10.0', 'inf'))
        with self.assertRaises(ValueError):
            self.load(invalid)
        self.load(self.results('good', self.sequences))
        with self.assertRaisesRegex(ValueError, 'conflitante'):
            self.load(self.results('conflict', self.sequences, offset=10))
        self.assertEqual(dataset_status('fixture', self.root, database=self.database)['available'], 12)

    def test_hashes_and_original_copy_integrity(self):
        original = self.results('original', self.sequences)
        self.load(original)
        original.unlink()
        read_pending(self.root, 'fixture')  # preserved independent copy
        path, manifest, _ = read_pending(self.root, 'fixture')
        (artifact_path(path.parent, manifest['imports'][0]['preserved'])).write_text('modified')
        with self.assertRaisesRegex(ValueError, 'Integridade'):
            finalize_dataset('fixture', self.database, self.root)

    def test_manifest_and_sequence_hash_tampering(self):
        manifest = artifact_path(self.output, 'manifest.json')
        text = manifest.read_text()
        manifest.write_text(text.replace('"seed": 42', '"seed": 43'))
        with self.assertRaisesRegex(ValueError, 'Integridade'):
            read_pending(self.root, 'fixture')
        manifest.write_text(text)
        (artifact_path(self.output, 'sequences.csv')).write_text(SEQUENCE_COLUMN + '\nA\nA\n')
        with self.assertRaises(ValueError):
            read_pending(self.root, 'fixture')

    def test_native_unitary_parser_opt_in(self):
        source = artifact_path(self.root, 'native.out')
        source.write_text('1 1 peptide_1.pdb -10.0 A\n')
        with self.assertRaises(ValueError):
            import_poses([source])
        poses, _ = import_poses([source], min_residues=1)
        self.assertEqual(poses.peptide.tolist(), ['A'])
        with DockingRepository(self.database) as repo:
            repo.import_file(source, PROTOCOL, min_residues=1)
            self.assertEqual(repo.integrity()['foreign_key_check'], [])

    def test_discovery_and_external_literals_mapping_and_strict_audit(self):
        external = artifact_path(self.root, 'external.csv')
        external.write_text(SEQUENCE_COLUMN + ',' + TARGET_COLUMN + '\nNA,-1\nNAN,-2\nA,-3\n')
        self.assertEqual(audit_dataset(external)['rows'], 3)
        prepared = prepare_data(DataConfig(path=str(external), allow_singletons=True), (self.root / 'prepared'), (('AAC',),))
        self.assertEqual(prepared.frame.sequence.tolist(), ['NA', 'NAN', 'A'])
        before = file_digest(external)
        records = discover_datasets(self.root)
        self.assertEqual({r['dataset_id'] for r in records}, {'fixture', 'external'})
        self.assertEqual(file_digest(external), before)
        for directory in ('processed', 'pending', 'operational'):
            (artifact_path(self.root, directory)).mkdir(exist_ok=True)
            (artifact_path(artifact_path(self.root, directory), 'hidden.csv')).write_bytes(external.read_bytes())
        self.assertEqual(len(discover_datasets(self.root)), 2)
        external.write_text(external.read_text() + 'A,-3\n')
        with self.assertRaises(ValueError):
            audit_dataset(external)
        mapped = artifact_path(self.root, 'mapped.csv')
        mapped.write_text('seq,value\nNA,-1\nNAN,-2\n')
        self.assertEqual(audit_dataset(mapped, sequence_column='seq', target_column='value')['rows'], 2)

    def test_ready_dataset_training_and_ga_with_singleton_pair_policy(self):
        self.load(self.results('complete', self.sequences))
        final = finalize_dataset('fixture', self.database, self.root)
        prepared = prepare_data(DataConfig(path=str(final), dataset_id='fixture'), (self.root / 'prepared'), (('AAC',),))
        self.assertEqual(len(prepared.frame), 12)
        self.assertTrue(np.isfinite(prepared.features(('AAC',))).all())
        pairs = prepared.features(('AAL',))
        np.testing.assert_array_equal(pairs[prepared.frame.sequence.str.len().eq(1)], 0.)
        catalog = ModelCatalog((self.root / 'models'))
        trained = train_models(prepared, TrainingConfig(models=('BR',), descriptor_sets=(('AAC',),),
            n_splits=2, n_repeats=1), catalog, (self.root / 'training'), status=lambda _: None)
        result = optimize(prepared, catalog, (self.root / 'ga'), model_ids=tuple(trained['model_ids']),
            ga_config=GAConfig(population_size=6, tournament_size=2, generations=1), runs=1, status=lambda _: None)
        self.assertTrue(result['report'].is_file())
        all_features = prepare_data(DataConfig(path=str(final)), (self.root / 'pairs'))
        self.assertEqual(len(all_features.frame), 12)
        final.write_text(final.read_text() + 'WW,-3\n')
        with self.assertRaisesRegex(ValueError, 'íntegra'):
            prepare_data(DataConfig(path=str(final)), (self.root / 'tampered'), ())

    def test_historical_fingerprint_preserved(self):
        config = DataConfig(path=str(artifact_path(Path(__file__).resolve().parents[1], 'data/base_uesb.csv')))
        prepared = prepare_data(config, (self.root / 'historical'), ())
        identity = asdict(config)
        identity.pop('allow_singletons')
        expected = digest({'source_sha256': file_digest(Path(config.path)), 'config': identity,
                           'extractor_signature': extractor_signature(), 'cleaning_version': 1})
        self.assertEqual(prepared.fingerprint, expected)

    def test_cli_lifecycle_and_menu_cancel(self):
        protocol = artifact_path(self.root, 'protocol.json')
        protocol.write_text(json.dumps(PROTOCOL))
        with redirect_stdout(StringIO()) as output:
            main(['dataset-status', '--root', str(self.root), '--dataset-id', 'fixture'])
        self.assertEqual(json.loads(output.getvalue())['state'], 'PENDING')
        with redirect_stdout(StringIO()), patch('builtins.input', side_effect=['8', str(self.root), '2', '0', '0']):
            interactive_main()
        with redirect_stdout(StringIO()), patch('builtins.input', side_effect=[
                '8', str(self.root), '1', 'cancelled', 'random', 'article-296', '42', '296', '1', '10', '', 'n', '0', '0']):
            interactive_main()
        self.assertFalse((((self.root / 'pending') / 'cancelled')).exists())

    def test_cli_generate_import_finalize_and_prepare(self):
        protocol = artifact_path(self.root, 'protocol.json')
        protocol.write_text(json.dumps(PROTOCOL))
        with redirect_stdout(StringIO()):
            main(['dataset-generate', '--root', str(self.root), '--dataset-id', 'cli_fixture',
                  '--method', 'lhs', '--size', '4', '--min-residues', '1', '--max-residues', '2'])
            sequences = read_pending(self.root, 'cli_fixture')[2]
            source = self.results('cli_scores', sequences)
            main(['dataset-import', '--root', str(self.root), '--dataset-id', 'cli_fixture',
                  '--database', str(self.database), '--protocol', str(protocol), '--files', str(source)])
            main(['dataset-finalize', '--root', str(self.root), '--dataset-id', 'cli_fixture',
                  '--database', str(self.database)])
            main(['prepare', '--data', str(artifact_path((self.root / 'datasets'), 'cli_fixture.csv')),
                  '--representations', 'AAC', '--output', str((self.root / 'cli_prepared'))])
        self.assertTrue((artifact_path((self.root / 'manifests'), 'cli_fixture.json')).is_file())

    def test_menu_preserves_external_monomers_and_explains_zero_vector(self):
        source = artifact_path(self.root, 'external.csv')
        source.write_text(SEQUENCE_COLUMN + ',' + TARGET_COLUMN + '\nA,-1\nNA,-2\n')
        answers = ['2', str(source), '', '', '', '', '', 'n', 's', '0']
        with redirect_stdout(StringIO()) as output, patch('builtins.input', side_effect=answers), patch('sagapep.cli.main') as execute:
            interactive_main()
        self.assertIn('--allow-singletons', execute.call_args.args[0])
        self.assertIn('Monômeros detectados', output.getvalue())
        self.assertIn('zero_vector', output.getvalue())


class MigrationTests(unittest.TestCase):
    def test_populated_v1_backup_required_and_relations_preserved(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            current, legacy = artifact_path(root, 'current.sqlite'), artifact_path(root, 'legacy.sqlite')
            source = artifact_path(root, 'synthetic.csv')
            source.write_text('peptide,docking_score\nAA,-10\nAC,-20\n')
            with DockingRepository(current) as repo:
                repo.import_file(source, PROTOCOL)
                eid = repo.rows('SELECT evaluation_id FROM docking_evaluations')[0]['evaluation_id']
                repo.select_reference(eid, 'Synthetic selection')
                repo.register_submissions(['AA'], PROTOCOL, reason='Synthetic manual declaration')
                contents = {table: repo.rows('SELECT * FROM ' + table) for table in repo.tables()}
            with closing(sqlite3.connect(legacy)) as connection, connection:
                for statement in MIGRATIONS[1]:
                    connection.execute(statement)
                for table, rows in contents.items():
                    for row in rows:
                        connection.execute('INSERT INTO ' + table + ' VALUES (' + ','.join('?' for _ in row) + ')', tuple(row.values()))
                connection.execute(f'PRAGMA application_id={APPLICATION_ID}')
                connection.execute('PRAGMA user_version=1')
            before = file_digest(legacy)
            with self.assertRaisesRegex(ValueError, 'backup'):
                DockingRepository(legacy)
            self.assertEqual(file_digest(legacy), before)
            with DockingRepository(legacy, migration_backup=(root / 'backups')) as repo:
                self.assertEqual(repo.integrity()['schema_version'], 2)
                for table, rows in contents.items():
                    self.assertEqual(repo.rows('SELECT * FROM ' + table), rows)
                with repo.transaction():
                    repo.peptide('A', min_residues=1)
                with self.assertRaises(sqlite3.IntegrityError), repo.transaction():
                    repo.connection.execute('INSERT INTO evaluation_sources VALUES (999,999)')
            backup = next(((root / 'backups')).glob('*/*.sqlite'))
            with closing(sqlite3.connect(backup)) as connection:
                self.assertEqual(connection.execute('PRAGMA user_version').fetchone()[0], 1)
                self.assertEqual(connection.execute('SELECT count(*) FROM peptides').fetchone()[0], 2)
