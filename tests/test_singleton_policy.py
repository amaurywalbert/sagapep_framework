"""Synthetic software fixtures for the author-confirmed singleton pair policy."""
from sagapep.artifact_names import artifact_path
from contextlib import redirect_stdout
from dataclasses import asdict
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from sagapep.artifacts import digest, file_digest
from sagapep.config import ALL_DESCRIPTORS, DEFAULT_SETS, DataConfig, TrainingConfig
from sagapep.data import PreparedDataset, extractor_signature, prepare_data
from sagapep.descriptor_policy import ZERO_VECTOR, policy_contract, transform_sequences, validate_contract
from sagapep.descriptors import AMINO_ACIDS, feature_names, transform_sequences as historical_transform
from sagapep.ga import GAConfig
from sagapep.interactive import main as interactive_main
from sagapep.optimization import PersistedPredictor, optimize
from sagapep.registry import ModelCatalog
from sagapep.training import train_models

ROOT = Path(__file__).resolve().parents[1]
MONOMERS = list(AMINO_ACIDS)
LONGER = ['AA', 'AC', 'AD', 'AE', 'AF', 'AG', 'AH', 'AI', 'AK', 'AL', 'NA', 'NAN']


class TransformationTests(unittest.TestCase):
    def test_all_twenty_monomers_all_k_values_and_hybrids(self):
        for representation in (*DEFAULT_SETS, ('AAC', 'AAL'), ('AAC', 'CKSAAGP:1'), ('AAL', 'CKSNAP:5')):
            with self.subTest(representation=representation):
                values = transform_sequences(MONOMERS, representation, singleton_pair_policy=ZERO_VECTOR)
                self.assertEqual(values.shape, (20, len(feature_names(representation))))
                self.assertTrue(np.isfinite(values).all())
                offset = 0
                for descriptor in representation:
                    width = len(feature_names((descriptor,)))
                    expected = np.eye(20) if descriptor == 'AAC' else np.zeros((20, width))
                    np.testing.assert_array_equal(values[:, offset:offset + width], expected)
                    offset += width

    def test_longer_sequences_exactly_preserve_historical_outputs_and_order(self):
        sequences = [*LONGER, 'RFGYGYGPY', 'W', 'AAAA', 'C']
        for representation in (*DEFAULT_SETS, ('AAC', 'AAL', 'CKSAAGP:5')):
            actual = transform_sequences(sequences, representation, singleton_pair_policy=ZERO_VECTOR)
            mask = [i for i, sequence in enumerate(sequences) if len(sequence) >= 2]
            expected = historical_transform([sequences[i] for i in mask], representation)
            np.testing.assert_array_equal(actual[mask], expected)
        self.assertEqual(transform_sequences([], ('AAL',), singleton_pair_policy=ZERO_VECTOR).shape, (0, 400))

    def test_invalid_sequences_descriptors_and_policies_never_become_zeros(self):
        for sequence in ('', ' ', 'AX', 'A?', 'B', None, []):
            with self.subTest(sequence=sequence), self.assertRaises(ValueError):
                transform_sequences([sequence], ('AAL',), singleton_pair_policy=ZERO_VECTOR)
        for descriptor in ('CKSNAP:0', 'CKSNAP:6', 'CKSAAGP:0', 'CKSAAGP:6', 'AAC:2'):
            with self.assertRaises(ValueError):
                transform_sequences(['A'], (descriptor,), singleton_pair_policy=ZERO_VECTOR)
        with self.assertRaises(ValueError):
            transform_sequences(['A'], ('AAL',), singleton_pair_policy='other')
        with self.assertRaises(ValueError):
            transform_sequences(['A'], ('AAL',))  # legacy policy is still restrictive
        for contract in (None, {'singleton_pair_policy': ZERO_VECTOR}, {**policy_contract(), 'version': 'unknown'}):
            with self.assertRaises(ValueError):
                validate_contract(contract)


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = artifact_path(self.root, 'synthetic.csv')
        self.sequences = MONOMERS + LONGER
        # Explicitly synthetic scores: these values are not real docking results.
        pd.DataFrame({'peptide_fasta_sequence': self.sequences,
            'best_docking_score': [-20. + i / 4 for i in range(len(self.sequences))]}).to_csv(self.source, index=False)
        self.config = DataConfig(path=str(self.source), dataset_id='synthetic', allow_singletons=True,
                                 invalid_policy='error')

    def prepare(self, sets=None):
        return prepare_data(self.config, (self.root / 'prepared'), sets)

    def test_preparation_cache_round_trip_signatures_and_hybrid_concatenation(self):
        source_hash = file_digest(self.source)
        prepared = self.prepare()
        self.assertEqual(prepared.frame.sequence.tolist(), self.sequences)
        self.assertEqual(prepared.transformation_contract, policy_contract())
        for representation in DEFAULT_SETS:
            actual = prepared.features(representation)
            self.assertEqual(actual.shape[0], 32)
            np.testing.assert_array_equal(actual,
                transform_sequences(self.sequences, representation, singleton_pair_policy=ZERO_VECTOR))
        stamps = {p.name: p.stat().st_mtime_ns for p in prepared.directory.iterdir()}
        with patch('sagapep.data.transform_with_policy', side_effect=AssertionError('unexpected cache miss')):
            restored = PreparedDataset.load(prepared.directory)
            for representation in DEFAULT_SETS:
                np.testing.assert_array_equal(restored.features(representation), prepared.features(representation))
            self.assertEqual(self.prepare(()).fingerprint, prepared.fingerprint)
        self.assertEqual(stamps, {p.name: p.stat().st_mtime_ns for p in prepared.directory.iterdir()})
        self.assertEqual(source_hash, file_digest(self.source))
        metadata = json.loads((artifact_path(prepared.directory, 'dataset.json')).read_text())
        identity = {k: metadata[k] for k in ('source_sha256', 'config', 'extractor_signature', 'cleaning_version')}
        self.assertNotEqual(prepared.fingerprint, digest(identity))
        for invalid in ({**policy_contract(), 'source_sha256': '0' * 64}, {'singleton_pair_policy': 'other'}):
            prepared.transformation_contract = invalid
            with self.assertRaises(ValueError):
                prepared.features(('AAC',))

    def test_external_admission_remains_explicit_and_legacy_cache_remains_legacy(self):
        legacy = prepare_data(DataConfig(path=str(self.source)), (self.root / 'legacy'), ())
        self.assertEqual(legacy.frame.sequence.tolist(), LONGER)
        self.assertEqual(legacy.transformation_contract, {})
        new = self.prepare(())
        # Emulate a pre-policy prepared dataset containing AAC monomers. Its old
        # contract must not acquire new pair semantics just by loading this code.
        old = PreparedDataset((self.root / 'old_cache'), self.config, 'legacy-fixture', new.frame)
        old.directory.mkdir()
        np.testing.assert_array_equal(old.features(('AAC',)), historical_transform(self.sequences, ('AAC',)))
        with self.assertRaisesRegex(ValueError, 'histórico'):
            old.features(('AAL',))

    def test_baseline_original_fingerprint_and_every_descriptor_are_exact(self):
        source = artifact_path(ROOT, 'data/base_uesb.csv')
        config = DataConfig(path=str(source))
        prepared = prepare_data(config, (self.root / 'baseline'))
        identity_config = asdict(config)
        identity_config.pop('allow_singletons')
        self.assertEqual(prepared.fingerprint, digest({'source_sha256': file_digest(source),
            'config': identity_config, 'extractor_signature': extractor_signature(), 'cleaning_version': 1}))
        self.assertEqual(prepared.transformation_contract, {})
        for descriptor in ALL_DESCRIPTORS:
            np.testing.assert_array_equal(prepared.features((descriptor,)),
                historical_transform(prepared.frame.sequence, (descriptor,)))

    def test_all_surrogates_persist_predict_pairs_hybrids_and_ga(self):
        prepared = self.prepare(())
        config = TrainingConfig(models=('BR', 'RF', 'KNN', 'SVM', 'MLP'),
            descriptor_sets=(('AAL',), ('AAC', 'CKSAAGP:1'), ('CKSNAP:5',)),
            hyperparameters={'RF': {'n_estimators': 3}, 'MLP': {'hidden_layer_sizes': [4], 'max_iter': 2}},
            n_splits=2, n_repeats=1, test_fraction=.25)
        catalog = ModelCatalog((self.root / 'models'))
        predictions = {}
        save = catalog.save
        def capture(bundle):
            predictions[bundle.metadata['model_id']] = bundle.predict(self.sequences)
            return save(bundle)
        with patch.object(catalog, 'save', side_effect=capture):
            result = train_models(prepared, config, catalog, (self.root / 'training'), status=lambda _: None)
        self.assertEqual(len(result['model_ids']), 15)
        for model_id in result['model_ids']:
            bundle = catalog.load(model_id)
            self.assertEqual(bundle.metadata['transformation_contract'], policy_contract())
            self.assertEqual(bundle.metadata['final_fit_rows'], 32)
            np.testing.assert_array_equal(bundle.predict(self.sequences), predictions[model_id])
            np.testing.assert_array_equal(bundle.transform(self.sequences), prepared.features(bundle.config.descriptors))
            predictor = PersistedPredictor(bundle)
            predictor(self.sequences)
            np.testing.assert_array_equal([predictor.records[s]['predicted_score'] for s in self.sequences], predictions[model_id])
        first = result['model_ids'][0]  # BR/AAL, explicit ID; no model-selection change
        optimized = optimize(prepared, catalog, (self.root / 'optimization'), model_ids=(first,),
            ga_config=GAConfig(population_size=6, tournament_size=2, generations=1), runs=1, status=lambda _: None)
        evaluations = pd.read_csv(artifact_path(optimized['output_dir'], 'ga_evaluations.csv'))
        self.assertTrue(evaluations.peptide.str.len().ge(2).all())
        bundle = catalog.load(first)
        bundle.metadata['transformation_contract'] = {**policy_contract(), 'source_sha256': '0' * 64}
        with self.assertRaises(ValueError):
            bundle.predict(['AA'])

    def test_legacy_pair_model_remains_loadable_and_rejects_singletons(self):
        legacy = prepare_data(DataConfig(path=str(self.source)), (self.root / 'old'), ())
        catalog = ModelCatalog((self.root / 'legacy_models'))
        result = train_models(legacy, TrainingConfig(models=('BR',), descriptor_sets=(('AAL',),),
            n_splits=2, n_repeats=1), catalog, (self.root / 'legacy_training'), status=lambda _: None)
        bundle = catalog.load(result['model_ids'][0])
        self.assertNotIn('transformation_contract', bundle.metadata)
        expected = bundle.estimator.predict(historical_transform(LONGER, ('AAL',)))
        np.testing.assert_array_equal(bundle.predict(LONGER), expected)
        with self.assertRaises(ValueError):
            bundle.predict(['A'])

    def test_invalid_preparation_input_is_rejected_and_never_zero_filled(self):
        self.source.write_text('peptide_fasta_sequence,best_docking_score\nAX,-1\n,-2\nA,-3\nAA,-4\n')
        with self.assertRaisesRegex(ValueError, 'Inconsistências'):
            self.prepare()

    def test_menu_two_default_representations_success_and_cancel(self):
        output = (self.root / 'menu_output')
        answers = ['2', str(self.source), '', '', '', '', '', 's', str(output), '', '', '', 's', '0']
        with redirect_stdout(StringIO()) as terminal, patch('builtins.input', side_effect=answers):
            interactive_main()
        self.assertIn('Política de representação: zero_vector', terminal.getvalue())
        self.assertIn('20 sequências', terminal.getvalue())
        self.assertNotIn('descritores de pares são incompatíveis', terminal.getvalue())
        self.assertIn('Operação concluída', terminal.getvalue())
        from sagapep.artifact_names import artifact_directories
        manifests = [artifact_path(p, 'dataset.json') for p in artifact_directories(output / 'datasets', 'dataset.json', recursive=False)]
        self.assertEqual(len(manifests), 1)
        prepared = PreparedDataset.load(manifests[0].parent)
        self.assertEqual(len(prepared.frame), 32)
        for descriptor in ALL_DESCRIPTORS:
            self.assertTrue(np.isfinite(prepared.features((descriptor,))).all())
        before = {p: p.stat().st_mtime_ns for p in self.root.rglob('*') if p.is_file()}
        with redirect_stdout(StringIO()), patch('builtins.input', side_effect=[
                '2', str(self.source), '', '', '', '', '', 'n', 'n', '0']):
            interactive_main()
        self.assertEqual(before, {p: p.stat().st_mtime_ns for p in self.root.rglob('*') if p.is_file()})
