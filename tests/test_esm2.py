"""Offline unit contracts; no torch/transformers or weights required."""
from sagapep.artifact_names import artifact_path
from contextlib import contextmanager
from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
from sklearn.model_selection import RepeatedKFold
from sklearn.preprocessing import StandardScaler

from sagapep import esm2
from sagapep.cli import main as cli_main
from sagapep.config import DataConfig, FrameworkConfig, TrainingConfig
from sagapep.data import prepare_data
from sagapep.ga import GAConfig
from sagapep.optimization import PersistedPredictor
from sagapep.registry import ModelCatalog
from sagapep.representations import ESM2, canonical_descriptors
from sagapep.surrogates import SurrogateConfig, fit_surrogate, repeated_cv
from sagapep.surrogates import configuration_seed
from sagapep.workflow import run_pipeline


class Tensor(np.ndarray):
    def __new__(cls, values):
        return np.asarray(values).view(cls)

    def unsqueeze(self, axis):
        return Tensor(np.expand_dims(self, axis))

    def to(self, device=None, *, dtype=None):
        return Tensor(np.asarray(self, dtype=dtype))

    def sum(self, dim=None):
        return Tensor(np.asarray(self).sum(axis=dim))

    def cpu(self):
        return self

    def numpy(self):
        return np.asarray(self)


class Tokenizer:
    def __init__(self):
        self.calls = []

    def __call__(self, sequences, **kwargs):
        self.calls.append(kwargs)
        rows = [[1, *[3 + ord(s) % 20 for s in sequence], 2] for sequence in sequences]
        masks = [[1] * len(row) for row in rows]
        if kwargs['padding'] == 'max_length':
            rows = [r + [0] * (50 - len(r)) for r in rows]
            masks = [m + [0] * (50 - len(m)) for m in masks]
            return {'input_ids': Tensor(rows), 'attention_mask': Tensor(masks)}
        return {'input_ids': rows, 'attention_mask': masks}


class Encoder:
    def __init__(self, runtime):
        self.runtime = runtime
        self.calls = []
        self.frozen = False
        self.evaluation = False

    def requires_grad_(self, value):
        self.frozen = not value

    def to(self, device):
        self.device = device

    def eval(self):
        self.evaluation = True

    def __call__(self, input_ids, attention_mask, **kwargs):
        assert self.runtime.inference and self.frozen and self.evaluation
        assert kwargs == {'output_attentions': False, 'output_hidden_states': False, 'return_dict': True}
        self.calls.append(np.asarray(input_ids).copy())
        # Padding hidden states deliberately nonzero: only mask removes them.
        values = np.where(np.asarray(input_ids) == 0, 10000., input_ids).astype(np.float32)
        return SimpleNamespace(last_hidden_state=Tensor(np.repeat(values[..., None], 320, axis=2)))


@contextmanager
def fake_backend():
    esm2._extractor.cache_clear()
    esm2._instances.clear()
    runtime = SimpleNamespace(inference=False)
    tokenizer = Tokenizer()
    encoder = Encoder(runtime)
    config = SimpleNamespace(_commit_hash='a' * 40, hidden_size=320, num_hidden_layers=6, model_type='esm')
    torch = ModuleType('torch')
    torch.float32 = np.float32
    torch.Tensor = Tensor
    torch.device = str
    torch.cuda = SimpleNamespace(is_available=lambda: False)

    @contextmanager
    def inference_mode():
        runtime.inference = True
        try:
            yield
        finally:
            runtime.inference = False

    torch.inference_mode = inference_mode
    transformers = ModuleType('transformers')
    from unittest.mock import Mock
    transformers.AutoConfig = SimpleNamespace(from_pretrained=Mock(return_value=config))
    transformers.AutoTokenizer = SimpleNamespace(from_pretrained=Mock(return_value=tokenizer))
    transformers.AutoModel = SimpleNamespace(from_pretrained=Mock(return_value=encoder))
    with patch.dict(sys.modules, {'torch': torch, 'transformers': transformers}), patch.object(esm2, 'version', return_value='unit-fixture'):
        yield SimpleNamespace(tokenizer=tokenizer, encoder=encoder, config=config, transformers=transformers)
    esm2._extractor.cache_clear()
    esm2._instances.clear()


def fixture_csv(root):
    source = artifact_path(root, 'sample.csv')
    pd.DataFrame({'sequence': ['AA', 'AC', 'AD', 'AE', 'AF', 'AG', 'AH', 'AI', 'AK', 'AL', 'AM', 'AN'],
                  'target': np.arange(12, dtype=float) - 20}).to_csv(source, index=False)
    return DataConfig(path=str(source), sequence_column='sequence', target_column='target', dataset_id='esm2_fixture')


class ExtractionTests(unittest.TestCase):
    def test_atomic_cache_failure_leaves_no_partial_file(self):
        with TemporaryDirectory() as tmp, fake_backend():
            extractor = esm2.ESM2Extractor({'cache_dir': tmp})
            with patch.object(esm2.np, 'savez', side_effect=OSError('disk fixture')):
                with self.assertRaisesRegex(OSError, 'disk fixture'):
                    extractor.transform(['AA'])
            self.assertFalse(list(Path(tmp).rglob('*.npz')))
            self.assertFalse(list(Path(tmp).rglob('*.tmp')))

    def test_masked_pooling_includes_specials_excludes_padding(self):
        hidden = Tensor([[[1., 10.], [4., 40.], [7., 70.], [10000., 10000.]]])
        actual = esm2.masked_mean(hidden, Tensor([[1, 1, 1, 0]]))
        np.testing.assert_array_equal(actual, [[4., 40.]])

    def test_fixed_padding_order_duplicates_batch_freeze_and_reuse(self):
        with TemporaryDirectory() as tmp, fake_backend() as backend:
            options = {'cache_dir': tmp, 'batch_size': 2}
            extractor = esm2.get_extractor(options)
            self.assertIsNone(extractor._model)
            sequences = ['AC', 'A' * 48, 'CD', 'AC', 'DE']
            values = extractor.transform(sequences)
            self.assertEqual(values.shape, (5, 320))
            self.assertTrue(np.isfinite(values).all())
            np.testing.assert_array_equal(values[0], values[3])
            self.assertEqual([len(b) for b in backend.encoder.calls], [2, 2])
            expected = (1 + 3 + ord('A') % 20 + 3 + ord('C') % 20 + 2) / 4
            np.testing.assert_allclose(values[0], expected)
            self.assertIs(esm2.get_extractor(options, extractor.contract), extractor)
            self.assertEqual(backend.transformers.AutoModel.from_pretrained.call_count, 1)
            self.assertEqual(backend.transformers.AutoTokenizer.from_pretrained.call_args.kwargs['revision'], 'a' * 40)
            self.assertEqual(backend.transformers.AutoModel.from_pretrained.call_args.kwargs['revision'], 'a' * 40)
            self.assertEqual(extractor.runtime['device_used'], 'cpu')
            for call in backend.tokenizer.calls:
                self.assertEqual(call['max_length'], 50)
                self.assertIs(call['truncation'], False)
                self.assertTrue(call['add_special_tokens'])
            padded = [c for c in backend.tokenizer.calls if c['padding'] == 'max_length']
            self.assertEqual(len(padded), 2)
            self.assertEqual(extractor.transform([]).shape, (0, 320))

    def test_lengths_and_invalid_inputs_fail_before_encoder_even_in_later_batch(self):
        with TemporaryDirectory() as tmp, fake_backend() as backend:
            extractor = esm2.ESM2Extractor({'cache_dir': tmp, 'batch_size': 1})
            for values in (['AA', 'A' * 49], [''], ['AX'], ['A C']):
                with self.subTest(values=values), self.assertRaises(ValueError):
                    extractor.transform(values)
            self.assertEqual(len(backend.encoder.calls), 0)

    def test_cache_survives_new_instance_and_invalidates_revision_and_detects_corruption(self):
        with TemporaryDirectory() as tmp, fake_backend() as backend:
            options = {'cache_dir': tmp}
            first = esm2.ESM2Extractor(options)
            expected = first.transform(['AA', 'AC', 'AA'])
            other = esm2.ESM2Extractor(options, first.contract)
            np.testing.assert_array_equal(other.transform(['AA', 'AC', 'AA']), expected)
            self.assertIsNone(other._model)
            self.assertEqual(len(backend.encoder.calls), 1)
            backend.config._commit_hash = 'b' * 40
            changed = esm2.ESM2Extractor(options)
            changed.transform(['AA'])
            self.assertEqual(len(backend.encoder.calls), 2)
            self.assertEqual(len(list(Path(tmp).glob('*'))), 2)
            cache_root = artifact_path(Path(tmp), esm2.digest({**first.contract, 'device_used': 'cpu'}))
            path = next(cache_root.glob('*.npz'))
            with np.load(path, allow_pickle=False) as stored:
                key = str(stored['key'])
            np.savez(path, vector=np.full(320, np.nan, dtype=np.float32), key=key, sha256='bad')
            backend.config._commit_hash = first.contract['revision']
            with self.assertRaisesRegex(ValueError, 'Cache ESM-2 inválido'):
                esm2.ESM2Extractor(options).transform(['AA', 'AC'])
            self.assertFalse(list(Path(tmp).rglob('*.tmp')))

    def test_profile_cannot_change_and_checkpoint_dimensions_checked(self):
        with self.assertRaises(ValueError):
            canonical_descriptors(['esm2_vinicius', 'AAC'])
        with self.assertRaises(TypeError):
            esm2.ESM2Options(max_length=60)
        with fake_backend() as backend:
            backend.config.hidden_size = 640
            with self.assertRaisesRegex(ValueError, '320'):
                esm2.ESM2Extractor().transform(['AA'])

    def test_persisted_contract_rejects_dependency_drift_and_cuda_is_optional(self):
        with fake_backend():
            extractor = esm2.ESM2Extractor({'device': 'auto'})
            contract = extractor.contract
            self.assertEqual(extractor.runtime['device_used'], 'cpu')
            contract['dependencies']['torch'] = 'different-version'
            with self.assertRaisesRegex(ValueError, 'Runtime ESM-2 diverge'):
                esm2.ESM2Extractor(contract=contract).contract
            with self.assertRaisesRegex(ValueError, 'CUDA solicitada'):
                esm2.ESM2Extractor({'device': 'cuda'}).contract

    def test_missing_optional_dependencies_has_actionable_error(self):
        with patch.dict(sys.modules, {'torch': None}):
            with self.assertRaisesRegex(ValueError, 'pip install'):
                esm2.ESM2Extractor().transform(['AA'])


class PipelineTests(unittest.TestCase):
    def test_cli_and_menu_route_the_new_representation(self):
        from sagapep.interactive import DESCRIPTOR_OPTIONS, _select_descriptor_sets
        with TemporaryDirectory() as tmp, fake_backend():
            root = Path(tmp)
            config = fixture_csv(root)
            common = ['--data', config.path, '--sequence-column', 'sequence', '--target-column', 'target',
                '--output', str((root / 'run')), '--esm-cache-dir', str((root / 'cache')),
                '--esm-batch-size', '2', '--esm-device', 'cpu']
            with patch('builtins.print'):
                cli_main(['prepare', *common, '--representations', ESM2])
                cli_main(['train', *common, '--representations', ESM2, '--algorithms', 'BR',
                    '--cv-splits', '2', '--cv-repeats', '1', '--test-fraction', '.25',
                    '--paired-representation-seeds'])
                cli_main(['ga', *common, '--all-trained', '--runs', '1', '--generations', '1',
                    '--population-size', '4', '--tournament-size', '2'])
            entries = ModelCatalog(((root / 'run') / 'models')).entries()
            self.assertEqual(entries[0]['descriptors'], [ESM2])
            self.assertTrue(entries[0]['paired_representation_seeds'])
            with patch('builtins.input', side_effect=['1', str(len(DESCRIPTOR_OPTIONS))]), patch('builtins.print'):
                self.assertEqual(_select_descriptor_sets(), ((ESM2,),))

    def test_paired_seeds_are_explicit_and_baseline_default_is_preserved(self):
        baseline = SurrogateConfig('baseline', 'RF', ('AAC',))
        embedding = replace(baseline, descriptors=(ESM2,))
        for purpose in ('model', 'ga'):
            self.assertNotEqual(configuration_seed(42, baseline, purpose=purpose),
                                configuration_seed(42, embedding, purpose=purpose))
            self.assertEqual(configuration_seed(42, baseline, purpose=purpose, pair_representations=True),
                             configuration_seed(42, embedding, purpose=purpose, pair_representations=True))

    def test_scaler_fits_only_training_rows_in_each_fold_all_families(self):
        rng = np.random.default_rng(7)
        X = rng.normal(size=(12, 320)) * 10 + np.arange(12)[:, None] * 100
        y = np.arange(12.)
        config = SurrogateConfig('ESM', 'BR', (ESM2,))
        captured = []
        original = StandardScaler.fit

        def fit(scaler, values, *args, **kwargs):
            captured.append(values.copy())
            return original(scaler, values, *args, **kwargs)

        with patch.object(StandardScaler, 'fit', fit):
            repeated_cv(X, y, config, random_state=11, n_splits=3, n_repeats=1, verbose=False)
        expected = [X[train] for train, _ in RepeatedKFold(n_splits=3, n_repeats=1, random_state=11).split(X)]
        self.assertEqual(len(captured), 3)
        for actual, train in zip(captured, expected):
            np.testing.assert_array_equal(actual, train)
        for algorithm, params in [('BR', {}), ('RF', {'n_estimators': 2}), ('KNN', {'n_neighbors': 2}),
                                  ('SVR', {}), ('MLP', {'hidden_layer_sizes': [2], 'max_iter': 2})]:
            with self.subTest(algorithm=algorithm):
                model = fit_surrogate(X[:8], y[:8], replace(config, model=algorithm, hyperparameters=params))
                np.testing.assert_allclose(model.named_steps['scale'].mean_, X[:8].mean(axis=0))
                self.assertEqual(list(model.named_steps), ['scale', 'model'])
                self.assertTrue(np.isfinite(model.predict(X[8:])).all())

    def test_persist_reload_and_full_ga_smoke_use_same_raw_representation(self):
        with TemporaryDirectory() as tmp, fake_backend() as backend:
            root = Path(tmp)
            options = {'cache_dir': str((root / 'cache')), 'batch_size': 3}
            cfg = FrameworkConfig(data=fixture_csv(root), output=str((root / 'run')),
                training=TrainingConfig(models=('BR',), descriptor_sets=((ESM2,),), esm2_options=options,
                                        n_splits=2, n_repeats=1, test_fraction=.25),
                ga=GAConfig(population_size=4, tournament_size=2, generations=2), runs=1, default_selection=False)
            result = run_pipeline(cfg, status=lambda _: None)
            catalog = ModelCatalog(result['catalog'])
            metadata = catalog.entries()[0]
            bundle = catalog.load(metadata['model_id'])
            self.assertEqual(metadata['representation_contract']['revision'], 'a' * 40)
            self.assertEqual(metadata['final_fit_rows'], 12)
            self.assertEqual(metadata['test_rows'], 3)
            X = bundle.transform(['AA', 'AC', 'AA'])
            np.testing.assert_allclose(bundle.predict(['AA', 'AC', 'AA']), bundle.estimator.predict(X))
            predictor = PersistedPredictor(bundle)
            predictor(['AA', 'AC', 'AA'])
            self.assertEqual(len(predictor.records), 2)
            for i, s in enumerate(['AA', 'AC']):
                self.assertAlmostEqual(predictor.records[s]['predicted_score'], bundle.estimator.predict(X)[i])
            calls = len(backend.encoder.calls)
            predictor(['AA', 'AC'])
            bundle.predict(['AA', 'AC'])
            self.assertEqual(len(backend.encoder.calls), calls)
            self.assertEqual(backend.transformers.AutoModel.from_pretrained.call_count, 1)
            self.assertTrue((artifact_path(result['output_dir'], 'ga_evaluations.csv')).exists())
            metadata['representation_contract']['truncation'] = True
            with self.assertRaisesRegex(ValueError, 'Contrato científico'):
                esm2.validate_contract(metadata['representation_contract'])

    def test_baseline_without_optional_imports(self):
        code = '''
import sys, importlib.abc
class NoESM(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'torch', 'transformers'}:
            raise ModuleNotFoundError(fullname)
sys.meta_path.insert(0, NoESM())
import numpy as np
from sagapep.surrogates import SurrogateConfig, fit_surrogate
from sagapep.descriptors import transform_sequences
from sagapep.registry import ModelCatalog
X = transform_sequences(['AA', 'AC', 'AD', 'AE'], ('AAC',))
m = fit_surrogate(X, np.arange(4.), SurrogateConfig('baseline', 'BR', ('AAC',)))
assert list(m.named_steps) == ['normalize', 'model']
assert np.isfinite(m.predict(X)).all()
assert 'torch' not in sys.modules and 'transformers' not in sys.modules
'''
        result = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


@unittest.skipUnless(os.environ.get('SAGAPEP_ESM2_INTEGRATION') == '1', 'opt-in: pesos reais ESM-2 em CPU')
class RealCPUIntegrationTests(unittest.TestCase):
    def test_real_weights_padding_pooling_and_pipeline(self):
        import torch
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            options = {'device': 'cpu', 'batch_size': 2, 'cache_dir': str((root / 'cache'))}
            extractor = esm2.get_extractor(options)
            sequences = ['ACD', 'G', 'ACD', 'A' * 48]
            X = extractor.transform(sequences)
            self.assertEqual(X.shape, (4, 320))
            np.testing.assert_array_equal(X[0], X[2])
            self.assertTrue(np.isfinite(X).all())
            self.assertFalse(any(p.requires_grad for p in extractor._model.parameters()))
            self.assertFalse(extractor._model.training)
            tokens = extractor._tokens(['ACD'], padded=True)
            self.assertEqual(tokens['input_ids'].shape, (1, 50))
            self.assertEqual(tokens['attention_mask'].sum().item(), 5)
            with torch.inference_mode():
                hidden = extractor._model(**tokens).last_hidden_state
                manual = hidden[0, tokens['attention_mask'][0].bool()].mean(dim=0).numpy()
            np.testing.assert_allclose(X[0], manual, atol=2e-6, rtol=2e-5)
            with self.assertRaisesRegex(ValueError, '51 tokens'):
                extractor.transform(['A' * 49])
            # Complete reduced software smoke, using real embeddings and synthetic labels.
            cfg = FrameworkConfig(data=fixture_csv(root), output=str((root / 'real_run')),
                training=TrainingConfig(models=('BR',), descriptor_sets=((ESM2,),), esm2_options=options,
                                        n_splits=2, n_repeats=1, test_fraction=.25),
                ga=GAConfig(population_size=4, tournament_size=2, generations=1), runs=1, default_selection=False)
            result = run_pipeline(cfg, status=lambda _: None)
            catalog = ModelCatalog(result['catalog'])
            bundle = catalog.load(catalog.entries()[0]['model_id'])
            self.assertTrue(np.isfinite(bundle.predict(['AA', 'AC'])).all())


if __name__ == '__main__':
    unittest.main()
