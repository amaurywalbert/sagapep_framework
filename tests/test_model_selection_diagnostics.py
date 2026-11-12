"""Selection/diagnostic regression fixtures are synthetic, never operational models."""
from sagapep.artifact_names import artifact_path
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from sagapep.artifacts import file_digest, write_json
from sagapep.cli import main as cli_main
from sagapep.config import DataConfig, TrainingConfig
from sagapep.data import prepare_data
from sagapep.descriptors import AMINO_ACIDS
from sagapep.interactive_workflows import catalog_arguments
from sagapep.registry import ModelBundle, ModelCatalog
from sagapep.training import train_models


class SelectionDiagnosticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.base = Path(cls.temp.name)
        cls.source = artifact_path(cls.base, 'base_lhs.csv')
        sequences = list(AMINO_ACIDS) + ['AA', 'AC', 'AD', 'AE', 'AF', 'AG', 'AH', 'AI', 'AK', 'AL', 'NA', 'NAN']
        pd.DataFrame({'peptide_fasta_sequence': sequences, 'best_docking_score': np.arange(32) / 10 - 10}).to_csv(cls.source, index=False)
        cls.options = {'path': str(cls.source), 'dataset_id': 'base_lhs', 'allow_singletons': True}
        cls.prepared = prepare_data(DataConfig(**cls.options), cls.base / 'prepared', ())
        seed_catalog = ModelCatalog(cls.base / 'seed_models')
        result = train_models(cls.prepared, TrainingConfig(models=('BR',), n_splits=2, n_repeats=1,
            descriptor_sets=(('AAC',), ('AAL',), ('AAC', 'AAL'), ('AAC', 'CKSAAGP:1'))),
            seed_catalog, cls.base / 'training', status=lambda _: None)
        cls.template = ModelCatalog(cls.base / 'template')
        for group, date in (('old', '2020-01-01'), ('new', '2021-01-01')):
            for i, mid in enumerate(result['model_ids']):
                original = seed_catalog.load(mid)
                meta = {**original.metadata, 'model_id': f'{group}_{i}', 'training_id': f'training_{group}',
                        'created_at': date, 'synthetic_fixture': True}
                cls.template.save(ModelBundle(original.estimator, original.config, meta, original.domain,
                    original.training_sequences, original.training_targets))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        self.temp_case = TemporaryDirectory(dir=self.base)
        self.addCleanup(self.temp_case.cleanup)
        self.root = Path(self.temp_case.name)
        shutil.copytree(self.template.root, (self.root / 'models'))
        self.catalog = ModelCatalog((self.root / 'models'))

    def test_three_selection_modes_and_explicit_training_never_mix_automatic_groups(self):
        fp = self.prepared.fingerprint
        automatic = self.catalog.select(fp, dataset=self.prepared)
        self.assertEqual({b.metadata['model_id'] for b in automatic}, {f'new_{i}' for i in range(4)})
        self.assertEqual(len(self.catalog.select(fp, model_ids=('old_2',), default=False, dataset=self.prepared)), 1)
        all_latest = self.catalog.select(fp, default=False, dataset=self.prepared)
        self.assertEqual({b.metadata['training_id'] for b in all_latest}, {'training_new'})
        all_old = self.catalog.select(fp, default=False, training_id='training_old', dataset=self.prepared)
        self.assertEqual({b.metadata['model_id'] for b in all_old}, {f'old_{i}' for i in range(4)})
        with self.assertRaisesRegex(ValueError, 'Treinamento missing'):
            self.catalog.select(fp, default=False, training_id='missing', dataset=self.prepared)
        single = [self.catalog.entries()[0]]
        with patch.object(self.catalog, 'entries', return_value=single), self.assertRaisesRegex(ValueError, 'dois modelos simples'):
            self.catalog.select(fp, dataset=self.prepared)

    def test_diagnosis_verifies_fingerprint_contract_features_versions_and_artifacts(self):
        repeated = prepare_data(DataConfig(**self.options), (self.root / 'repeated'), ())
        self.assertEqual(repeated.fingerprint, self.prepared.fingerprint)
        self.assertEqual(int(repeated.frame.sequence.str.len().eq(1).sum()), 20)
        before = {p: file_digest(p) for p in self.catalog.root.rglob('*') if p.is_file()}
        report = self.catalog.diagnose(repeated.fingerprint, dataset=repeated, verify=True)
        self.assertEqual((report['registered'], report['associated'], report['compatible']), (8, 8, 8))
        self.assertEqual(len(report['trainings']), 2)
        self.assertTrue(all(row['artifact_integrity'] and row['load_and_inference'] for row in report['models']))
        self.assertEqual(before, {p: file_digest(p) for p in self.catalog.root.rglob('*') if p.is_file()})

    def test_each_incompatible_criterion_is_explained_and_cannot_be_selected(self):
        for change, expected in (({'dataset_fingerprint': 'other'}, 'dataset_fingerprint'),
            ({'extractor_signature': 'other'}, 'extractor_signature'),
            ({'versions': {'scikit-learn': 'incompatible-fixture'}}, 'sklearn_version'),
            ({'transformation_contract': {}}, 'transformation_contract'),
            ({'transformation_contract': {'version': 'unknown'}}, 'transformation_contract'),
            ({'feature_names': ['wrong']}, 'feature_names'), ({'objective': 'maximize'}, 'objective'),
            ({'dataset_id': 'base_uesb'}, 'dataset_id')):
            with self.subTest(expected=expected):
                rows = [{**entry, **deepcopy(change)} for entry in self.catalog.entries()]
                with patch.object(self.catalog, 'entries', return_value=rows):
                    report = self.catalog.diagnose(self.prepared.fingerprint, dataset=self.prepared)
                    self.assertEqual(report['compatible'], 0)
                    self.assertEqual(report['exclusions'][expected], 8)
                    with self.assertRaisesRegex(ValueError, expected):
                        self.catalog.select(self.prepared.fingerprint, model_ids=('new_0',), default=False, dataset=self.prepared)

    def test_incompatible_sklearn_never_unpickles_and_reports_active_python(self):
        rows = [{**entry, 'versions': {'scikit-learn': 'fixture-other'}} for entry in self.catalog.entries()]
        with patch.object(self.catalog, 'entries', return_value=rows), patch('sagapep.registry.joblib.load', side_effect=AssertionError('unsafe load')):
            report = self.catalog.diagnose(self.prepared.fingerprint, dataset=self.prepared, verify=True)
            self.assertEqual(report['compatible'], 0)
            self.assertTrue(all(row['artifact_integrity'] for row in report['models']))
            with self.assertRaises(ValueError) as error:
                self.catalog.select(self.prepared.fingerprint, default=False, dataset=self.prepared)
        self.assertIn('fixture-other', str(error.exception))
        self.assertIn('Python ativo', str(error.exception))
        self.assertNotIn('Execute o módulo train primeiro', str(error.exception))
        metadata_path = artifact_path((self.catalog.root / 'new_0'), 'metadata.json')
        metadata = json.loads(metadata_path.read_text())
        metadata['versions']['scikit-learn'] = 'fixture-other'
        write_json(metadata_path, metadata)
        from sagapep.artifact_names import publish_artifacts
        publish_artifacts(metadata_path.parent,dataset='base_lhs',stage='treinamento')
        with patch('sagapep.registry.joblib.load', side_effect=AssertionError('unsafe direct load')):
            with self.assertRaisesRegex(ValueError, 'registrado=fixture-other'):
                self.catalog.load('new_0')

    def test_missing_corrupt_artifact_and_metadata_are_specific_failures(self):
        path = artifact_path((self.catalog.root / 'new_0'), 'model.joblib')
        path.write_bytes(path.read_bytes() + b'synthetic-corruption')
        report = self.catalog.diagnose(self.prepared.fingerprint, dataset=self.prepared, verify=True)
        self.assertEqual(report['exclusions']['artifact_integrity'], 1)
        with self.assertRaisesRegex(ValueError, 'alterad[ao]'):
            self.catalog.select(self.prepared.fingerprint, model_ids=('new_0',), dataset=self.prepared)
        path.unlink()
        index = json.loads((artifact_path(path.parent, 'artifact_manifest.json')).read_text(encoding='utf-8'))
        identified = next(a['path'] for a in index['artifacts'] if a['role'] == 'model.joblib')
        self.assertEqual(path, artifact_path(path.parent, identified))
        with self.assertRaisesRegex(ValueError, 'ausente'):
            self.catalog.load('new_0')
        (artifact_path((self.catalog.root / 'new_1'), 'metadata.json')).write_text('{invalid', encoding='utf-8')
        report = self.catalog.diagnose(self.prepared.fingerprint, dataset=self.prepared, verify=True)
        self.assertEqual(report['registered'], 8)
        self.assertEqual(report['exclusions']['metadata'], 1)
        self.assertEqual(report['compatible'], 6)
        with self.assertRaisesRegex(ValueError, 'ID não cadastrado'):
            self.catalog.select(self.prepared.fingerprint, model_ids=('unknown',), dataset=self.prepared)

    def test_legacy_dataset_identity_stays_separate_without_assigning_zero_vector(self):
        source = artifact_path(self.root, 'base_uesb_fixture.csv')
        pd.DataFrame({'peptide_fasta_sequence': ['AA', 'AC', 'AG', 'AT', 'NA', 'NAN'],
                      'best_docking_score': [-1., -2., -3., -4., -5., -6.]}).to_csv(source, index=False)
        legacy = prepare_data(DataConfig(path=str(source), dataset_id='base_uesb'), (self.root / 'legacy_prepared'), ())
        result = train_models(legacy, TrainingConfig(models=('BR',), descriptor_sets=(('AAC',),), n_splits=2, n_repeats=1),
            self.catalog, (self.root / 'legacy_training'), status=lambda _: None)
        self.assertEqual(legacy.transformation_contract, {})
        selected = self.catalog.select(legacy.fingerprint, model_ids=tuple(result['model_ids']), dataset=legacy)
        self.assertEqual(len(selected), 1)
        self.assertNotIn('transformation_contract', selected[0].metadata)
        self.assertTrue(np.isfinite(selected[0].predict(['AA', 'NA'])).all())
        report = self.catalog.diagnose(self.prepared.fingerprint, dataset=self.prepared)
        self.assertEqual((report['registered'], report['associated'], report['compatible']), (9, 8, 8))

    def test_menu_training_choice_and_cli_use_identical_selection(self):
        with redirect_stdout(StringIO()) as output, patch('builtins.input', side_effect=['3', '2']):
            arguments = catalog_arguments(self.catalog.root, self.options)
        self.assertEqual(arguments, ['--all-trained', '--training-id', 'training_old'])
        self.assertIn('Modelos cadastrados: 8', output.getvalue())
        self.assertIn('compatíveis pelos metadados: 8', output.getvalue())
        choices = []
        def preview(prepared, catalog, root, **options):
            bundles = catalog.select(prepared.fingerprint, model_ids=options['model_ids'],
                default=options['default_selection'], training_id=options.get('training_id'), dataset=prepared)
            choices.append([b.metadata['model_id'] for b in bundles])
            return {'report': artifact_path(self.root, 'synthetic_report.md')}
        common = ['ga', '--data', str(self.source), '--dataset-id', 'base_lhs', '--allow-singletons',
            '--catalog', str(self.catalog.root), '--output', str((self.root / 'cli'))]
        with redirect_stdout(StringIO()), patch('sagapep.cli.optimize', side_effect=preview):
            cli_main(common + arguments)
            cli_main(common + ['--all-trained', '--training-id', 'training_old'])
        self.assertEqual(choices, [[f'old_{i}' for i in range(4)]] * 2)

    def test_cli_diagnosis_and_reduced_ga_produce_auditable_artifacts(self):
        with redirect_stdout(StringIO()):
            cli_main(['models', '--diagnose', '--verify-models', '--data', str(self.source), '--dataset-id', 'base_lhs',
                '--allow-singletons', '--catalog', str(self.catalog.root), '--output', str((self.root / 'diagnosis'))])
            cli_main(['ga', '--data', str(self.source), '--dataset-id', 'base_lhs', '--allow-singletons',
                '--catalog', str(self.catalog.root), '--model-ids', 'new_0', '--output', str((self.root / 'ga')),
                '--runs', '1', '--generations', '2', '--population-size', '6', '--seed', '42'])
        folder = next((self.root / 'diagnosis').iterdir())
        report = json.loads(artifact_path(folder,'diagnosis.json').read_text())
        self.assertEqual(report['compatible'], 8)
        experiment = next(((self.root / 'ga')).glob('optimization_*'))
        self.assertTrue((artifact_path(experiment, 'experiment_report.md')).is_file())
        evaluations = pd.read_csv(artifact_path(experiment, 'ga_evaluations.csv'))
        self.assertTrue(np.isfinite(evaluations.predicted_score).all())
        self.assertTrue(evaluations.peptide.str.len().ge(2).all())
