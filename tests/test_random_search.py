"""Protocol invariants, controlled-time search, and compatible persisted models."""
from sagapep.artifact_names import artifact_path
from dataclasses import replace
from io import StringIO
from contextlib import redirect_stdout
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
from sklearn.model_selection import RepeatedKFold
from sklearn.preprocessing import StandardScaler

from sagapep.config import DataConfig, TrainingConfig, FrameworkConfig
from sagapep.data import prepare_data
from sagapep.registry import ModelCatalog
from sagapep.surrogates import SurrogateConfig, CVInterrupted, CVFailed, fit_surrogate, repeated_cv
from sagapep.training import train_models
from sagapep.tuning import (SPACES, PROFILE, MLP_FIXED, build_profile_model, random_search,
                            sample_parameters, validate_parameters)
from sagapep.tuned_training import training_plan


class Clock:
    value = 0.
    def __call__(self):
        return self.value
    def advance(self, seconds):
        self.value += seconds


def fixture(root, count=48):
    import itertools
    source = artifact_path(root, 'synthetic.csv')
    seq = [''.join(s) for s in itertools.islice(itertools.product('ACDE', repeat=4), count)]
    pd.DataFrame({'seq': seq, 'score': np.arange(count) * .1 + np.sin(np.arange(count))}).to_csv(source, index=False)
    return prepare_data(DataConfig(path=str(source), dataset_id='synthetic', sequence_column='seq',
                                   target_column='score'), (root / 'datasets'), (('AAC',),))


class SearchSpaceTests(unittest.TestCase):
    def test_spaces_bounds_types_and_reproducible_sampling(self):
        for model in SPACES:
            first, second = np.random.default_rng(19), np.random.default_rng(19)
            observed = [sample_parameters(model, first) for _ in range(250)]
            self.assertEqual(observed, [sample_parameters(model, second) for _ in range(250)])
            for parameters in observed:
                validate_parameters(model, parameters)
            for key, definition in SPACES[model].items():
                kind, *values = definition
                if kind.endswith('integer') or kind == 'integer':
                    self.assertTrue(all(type(p[key]) is int for p in observed))
            if model == 'RF':
                self.assertIn(10, [p['n_estimators'] for p in observed])
                self.assertGreater(sum(p['n_estimators'] <= 30 for p in observed), 80)
        self.assertEqual(sample_parameters('BR', np.random.default_rng(1)), {})

    def test_invalid_values_and_data_are_never_silently_clipped(self):
        for model, change in [('RF', {'max_features': 14}), ('RF', {'max_depth': True}),
                              ('KNN', {'n_neighbors': 1.0}), ('SVR', {'C': float('nan')}),
                              ('MLP', {'hidden_layer_sizes': (4.,)})]:
            parameters = sample_parameters(model, np.random.default_rng(5))
            with self.subTest(model=model, change=change), self.assertRaises(ValueError):
                validate_parameters(model, {**parameters, **change})
        rf = sample_parameters('RF', np.random.default_rng(1))
        with self.assertRaisesRegex(ValueError, 'dimensão'):
            validate_parameters('RF', {**rf, 'max_features': 13}, features=10)
        with self.assertRaisesRegex(ValueError, 'menor treino'):
            validate_parameters('KNN', {'n_neighbors': 20}, min_train_rows=19)
        with self.assertRaisesRegex(ValueError, 'early stopping'):
            validate_parameters('MLP', sample_parameters('MLP', np.random.default_rng(2)), min_train_rows=10)

    def test_profile_defaults_do_not_inherit_historical_estimators(self):
        for model in SPACES:
            parameters = sample_parameters(model, np.random.default_rng(7))
            pipeline = build_profile_model(model, parameters, random_state=43)
            self.assertIsInstance(pipeline.named_steps['scale'], StandardScaler)
            estimator = pipeline.named_steps['model']
            if model == 'BR':
                from sklearn.linear_model import BayesianRidge
                self.assertEqual(estimator.get_params(), BayesianRidge().get_params())
                self.assertNotIn('normalize', pipeline.named_steps)
            if model == 'MLP':
                from sklearn.neural_network import MLPRegressor
                for key, value in MLP_FIXED.items():
                    self.assertEqual(estimator.get_params()[key], value)
                self.assertEqual(estimator.max_iter, MLPRegressor().max_iter)
            if model == 'RF':
                self.assertIsNone(estimator.n_jobs)
        X = np.arange(240.).reshape(12, 20)
        old = fit_surrogate(X, np.arange(12.), SurrogateConfig('old', 'BR', ('AAC',)))
        self.assertIn('normalize', old.named_steps)

    def test_configuration_defaults_preserve_history_and_reject_bad_protocol(self):
        self.assertEqual(TrainingConfig().test_fraction, 0.)
        self.assertEqual(TrainingConfig(profile=PROFILE).test_fraction, .1)
        self.assertEqual(TrainingConfig(profile=PROFILE).search_seconds, 300)
        for values in ({'search_seconds': 0}, {'search_seconds': float('inf')}, {'sampling_seed': True},
                       {'search_threads': 0}, {'test_fraction': 0}, {'hyperparameters': {'RF': {'max_depth': 3}}},
                       {'models': ('SVM', 'SVR')}):
            with self.subTest(values=values), self.assertRaises(ValueError):
                TrainingConfig(profile=PROFILE, **values)
        c = TrainingConfig(profile=PROFILE, models=('BR',), descriptor_sets=(('AAC',),))
        self.assertEqual(training_plan('random', c)['grid_scope'], 'customized')


class TimeAndCVTests(unittest.TestCase):
    def setUp(self):
        self.X = np.arange(800.).reshape(40, 20)
        self.y = np.sin(np.arange(40))
        self.splits = list(RepeatedKFold(n_splits=2, n_repeats=1, random_state=7).split(self.X))
        self.surrogate = SurrogateConfig('KNN_AAC', 'KNN', ('AAC',))

    def search(self, **options):
        return random_search(self.X, self.y, self.surrogate, splits=self.splits,
            n_splits=2, n_repeats=1, budget_seconds=1.3, sampling_seed=4, estimator_seed=5, **options)

    def test_soft_budget_retains_complete_candidate_and_excludes_partial(self):
        clock = Clock()
        original = fit_surrogate
        def timed(*args, **kwargs):
            result = original(*args, **kwargs)
            clock.advance(.5)
            return result
        states = []
        with patch('sagapep.surrogates.fit_surrogate', side_effect=timed):
            result = self.search(clock=clock, sampler=lambda *a: {'n_neighbors': 1},
                                 checkpoint=lambda t: states.append(t['state']))
        self.assertEqual([t['state'] for t in result['trials']], ['completed', 'interrupted'])
        self.assertEqual(result['best']['trial'], 1)
        self.assertEqual(result['trials'][1]['completed_folds'], 1)
        self.assertIsNone(result['trials'][1]['selection_rmse_mean'])
        self.assertAlmostEqual(result['overrun_seconds'], .2)
        self.assertEqual(states, ['running', 'completed', 'running', 'interrupted'])
        self.assertEqual(result['completed_trials'], 1)

    def test_complete_last_fold_can_overrun_and_still_is_comparable(self):
        clock = Clock()
        def evaluator(*args, **kwargs):
            clock.advance(2.)
            folds = pd.DataFrame({'rmse': [1., 2.], 'mae': [1., 1.], 'r2': [.2, .3]})
            return folds, pd.DataFrame()
        with patch('sagapep.tuning.repeated_cv', side_effect=evaluator):
            result = self.search(clock=clock, sampler=lambda *a: {'n_neighbors': 1})
        self.assertEqual(result['completed_trials'], 1)
        self.assertEqual(result['best']['score'], 1.5)
        self.assertAlmostEqual(result['overrun_seconds'], .7)

    def test_failure_invalid_and_no_completed_candidate_have_no_fallback(self):
        for state in ('failed', 'invalid', 'interrupted'):
            clock = Clock()
            def sample(*args):
                if state == 'invalid':
                    clock.advance(2.)
                    return {'n_neighbors': 21}
                return {'n_neighbors': 1}
            def evaluate(*args, **kwargs):
                clock.advance(2.)
                if state == 'interrupted':
                    raise CVInterrupted([], [], 'budget')
                raise CVFailed([{'fold': 1}], [], 'fixture failure')
            with patch('sagapep.tuning.repeated_cv', side_effect=evaluate):
                result = self.search(clock=clock, sampler=sample)
            self.assertEqual(result['trials'][0]['state'], state)
            self.assertIsNone(result['best'])
            self.assertEqual(result['status'], 'no_completed_candidate')

    def test_user_interrupt_is_checkpointed_and_cancels_grid(self):
        clock = Clock()
        with patch('sagapep.tuning.repeated_cv', side_effect=CVInterrupted([], [], 'user_interrupt')):
            result = self.search(clock=clock, sampler=lambda *a: {'n_neighbors': 1})
        self.assertTrue(result['cancelled'])
        self.assertEqual(result['status'], 'interrupted')

    def test_missing_and_present_warnings_form_strict_json_checkpoints(self):
        clock = Clock()
        def evaluator(*args, **kwargs):
            clock.advance(2.)
            return pd.DataFrame({'rmse':[1.,2.], 'mae':[1.,2.], 'r2':[.1,.2],
                                 'convergence_warning':[None,'did not converge']}), pd.DataFrame()
        with patch('sagapep.tuning.repeated_cv', side_effect=evaluator):
            result = self.search(clock=clock, sampler=lambda *a: {'n_neighbors':1})
        json.dumps(result['trials'], allow_nan=False)
        self.assertIsNone(result['trials'][0]['fold_metrics'][0]['convergence_warning'])

    def test_br_is_not_a_random_search(self):
        with patch('sagapep.tuning.sample_parameters', side_effect=AssertionError('BR sampling')):
            result = random_search(self.X, self.y, replace(self.surrogate, model='BR'), splits=self.splits,
                n_splits=2, n_repeats=1, budget_seconds=.001, sampling_seed=5, estimator_seed=6)
        self.assertEqual(result['status'], 'not_applicable')
        self.assertIsNone(result['requested_seconds'])
        self.assertEqual(len(result['trials']), 1)

    def test_cv_scalers_only_see_fold_training_and_controlled_seed(self):
        seen = []
        original = StandardScaler.fit
        def spy(scaler, X, *args, **kwargs):
            seen.append(np.array(X))
            return original(scaler, X, *args, **kwargs)
        with patch.object(StandardScaler, 'fit', spy):
            folds, predictions = repeated_cv(self.X, self.y, replace(self.surrogate, model='BR'),
                training_profile=PROFILE, splits=self.splits, n_splits=2, n_repeats=1,
                estimator_seed=10, verbose=False)
        for actual, (train, _) in zip(seen, self.splits):
            np.testing.assert_array_equal(actual, self.X[train])
        self.assertEqual(len(folds), 2)
        self.assertEqual(len(predictions), 40)

    def test_exact_10_by_10_cv_uses_100_shared_folds(self):
        splits = list(RepeatedKFold(n_splits=10, n_repeats=10, random_state=8).split(self.X))
        folds, predictions = repeated_cv(self.X, self.y, replace(self.surrogate, model='BR'),
            training_profile=PROFILE, splits=splits, n_splits=10, n_repeats=10, verbose=False)
        self.assertEqual(len(folds), 100)
        self.assertEqual(len(predictions), 400)
        self.assertTrue(predictions.groupby('row').size().eq(10).all())


class ProfileIntegrationTests(unittest.TestCase):
    def test_transient_windows_checkpoint_lock_retries_without_losing_previous(self):
        from sagapep.tuned_training import atomic_json
        with TemporaryDirectory() as tmp:
            path = artifact_path(Path(tmp), 'checkpoint.json')
            path.write_text('{"old":true}',encoding='utf-8')
            error = PermissionError('temporary scanner lock')
            error.winerror = 32
            original = Path.replace
            calls = []
            def locked_once(source, destination):
                calls.append(1)
                if len(calls) == 1:
                    self.assertIn('old', path.read_text())
                    raise error
                return original(source,destination)
            with patch.object(Path,'replace',locked_once), patch('sagapep.tuned_training.sleep'):
                atomic_json(path,{'new':True})
            self.assertEqual(json.loads(path.read_text()),{'new':True})
            self.assertEqual(len(calls),2)

    def test_persisted_estimator_ad_targets_and_test_are_development_only(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            dataset = fixture(root)
            config = TrainingConfig(profile=PROFILE, models=('BR',), descriptor_sets=(('AAC',),),
                                    n_splits=2, n_repeats=1, paired_representation_seeds=True)
            catalog = ModelCatalog((root / 'models'))
            result = train_models(dataset, config, catalog, root, status=lambda s: None)
            self.assertEqual(len(result['model_ids']), 1)
            bundle = catalog.load(result['model_ids'][0])
            metadata = bundle.metadata
            split = json.loads((artifact_path(result['output_dir'], 'split_and_folds.json')).read_text())
            dev, test = np.array(split['development_rows']), np.array(split['test_rows'])
            self.assertFalse(set(dev) & set(test))
            self.assertEqual(len(dev) + len(test), len(dataset.frame))
            self.assertEqual(metadata['fit_scope'], 'development_only')
            self.assertTrue(metadata['paired_representation_seeds'])
            self.assertEqual(metadata['final_fit_rows'], len(dev))
            np.testing.assert_array_equal(bundle.training_targets, dataset.frame.target.iloc[dev])
            self.assertEqual(bundle.training_sequences, tuple(dataset.frame.sequence.iloc[dev]))
            X = dataset.features(('AAC',))
            np.testing.assert_allclose(bundle.estimator.named_steps['scale'].mean_, X[dev].mean(axis=0))
            np.testing.assert_allclose(bundle.domain.scaler.mean_, X[dev].mean(axis=0))
            recorded = pd.read_csv(artifact_path(result['output_dir'], 'BR_AAC_test_predictions.csv'))
            np.testing.assert_allclose(recorded.predicted, bundle.predict(recorded.sequence))
            report = catalog.diagnose(dataset.fingerprint, dataset=dataset, verify=True)
            self.assertEqual(report['compatible'], 1)
            self.assertEqual([b.metadata['model_id'] for b in catalog.select(dataset.fingerprint,
                             model_ids=result['model_ids'], dataset=dataset)], result['model_ids'])
            all_models = catalog.select(dataset.fingerprint, default=False, dataset=dataset)
            self.assertEqual(len(all_models), 1)
            self.assertTrue((artifact_path(result['output_dir'], 'artifact_manifest.json')).is_file())

    def test_test_targets_cannot_change_cv_selection(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            dataset = fixture(root)
            config = TrainingConfig(profile=PROFILE, models=('BR',), descriptor_sets=(('AAC',),),
                                    n_splits=2, n_repeats=1)
            a = train_models(dataset, config, ModelCatalog((root / 'a/models')), (root / 'a'), status=lambda s: None)
            split = json.loads((artifact_path(a['output_dir'], 'split_and_folds.json')).read_text())
            frame = dataset.frame.copy()
            frame.loc[split['test_rows'], 'target'] += 100000
            changed = replace(dataset, frame=frame)
            b = train_models(changed, config, ModelCatalog((root / 'b/models')), (root / 'b'), status=lambda s: None)
            sa, sb = (pd.read_csv(r['summary']) for r in (a, b))
            self.assertEqual(sa.rmse_mean.iloc[0], sb.rmse_mean.iloc[0])
            self.assertNotEqual(sa.test_rmse.iloc[0], sb.test_rmse.iloc[0])
            self.assertEqual(json.loads((artifact_path(a['output_dir'], 'split_and_folds.json')).read_text()),
                             json.loads((artifact_path(b['output_dir'], 'split_and_folds.json')).read_text()))

    def test_small_mlp_data_has_no_candidate_and_does_not_disable_early_stop(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            dataset = fixture(root, count=16)
            config = TrainingConfig(profile=PROFILE, models=('MLP',), descriptor_sets=(('AAC',),),
                                    n_splits=2, n_repeats=1, search_seconds=.1, test_fraction=.2)
            result = train_models(dataset, config, ModelCatalog((root / 'models')), root, status=lambda s: None)
            self.assertFalse(result['model_ids'])
            report = (artifact_path(result['output_dir'], 'training_report.md')).read_text(encoding='utf-8')
            self.assertIn('Nenhum candidato', report)
            trial = json.loads(artifact_path(result['output_dir'] / 'searches/MLP_AAC', 'trial_000001.json').read_text())
            self.assertEqual(trial['state'], 'invalid')
            self.assertIn('early stopping', trial['error'])


class TrainingInterfaceTests(unittest.TestCase):
    def test_cli_json_equivalence_and_no_automatic_ga(self):
        from sagapep.cli import main
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            dataset = fixture(root)
            common = ['--data', dataset.config.path, '--dataset-id', dataset.config.dataset_id,
                      '--sequence-column', 'seq', '--target-column', 'score',
                      '--output', str((root / 'cli')), '--representations', 'AAC', '--algorithms', 'BR']
            with patch('sagapep.cli.optimize', side_effect=AssertionError('independent training ran GA')), redirect_stdout(StringIO()):
                main(['train', *common, '--training-profile', PROFILE, '--cv-splits', '2', '--cv-repeats', '1',
                      '--split-seed', '8', '--cv-seed', '9', '--sampling-seed', '10', '--estimator-seed', '11'])
            metadata = ModelCatalog((root / 'cli/models')).entries()[0]
            self.assertEqual(metadata['seeds'], {'split':8, 'cv':9, 'sampling':10, 'estimator':11})
            self.assertEqual(metadata['test_rows'], 5)
            payload = {'data': {'path':dataset.config.path,'dataset_id':dataset.config.dataset_id,
                        'sequence_column':'seq','target_column':'score'},
                       'training': {'profile':PROFILE, 'models':['BR'], 'descriptor_sets':[['AAC']],
                        'n_splits':2,'n_repeats':1,'split_seed':8,'cv_seed':9,'sampling_seed':10,'estimator_seed':11},
                       'output':str((root / 'json'))}
            config_path = artifact_path(root, 'configuration.json')
            config_path.write_text(json.dumps(payload),encoding='utf-8')
            with patch('sagapep.cli.optimize', side_effect=AssertionError('independent training ran GA')), redirect_stdout(StringIO()):
                main(['train', '--config', str(config_path)])
            other = ModelCatalog((root / 'json/models')).entries()[0]
            self.assertEqual(metadata['split_id'], other['split_id'])
            self.assertEqual(metadata['rmse_mean'], other['rmse_mean'])

    def test_menu_profile_and_advanced_budget_reach_cli_with_preview(self):
        from sagapep.interactive_workflows import data_operation
        values = ['data.csv','','','','','1','1','1','2','s','','','','2','1','.2',
                  '.5','1','8','9','10','11','42','s']
        out = StringIO()
        with patch('builtins.input',side_effect=values), patch('sagapep.cli.main') as run, redirect_stdout(out):
            data_operation('3')
        argv = run.call_args.args[0]
        self.assertEqual(argv[0], 'train')
        for flag, value in [('--training-profile',PROFILE),('--search-seconds','0.5'),
                            ('--split-seed','8'),('--estimator-seed','11')]:
            self.assertEqual(argv[argv.index(flag)+1], value)
        self.assertIn('"searches": 0', out.getvalue())  # chosen BR only
        self.assertIn('"grid_scope": "customized"', out.getvalue())

    def test_full_preset_and_customized_subset_are_explicit(self):
        from sagapep.tuning import PAPER_MODELS, PAPER_REPRESENTATIONS
        c = TrainingConfig(profile=PROFILE, models=PAPER_MODELS, descriptor_sets=PAPER_REPRESENTATIONS)
        plan = training_plan('uesb', c)
        self.assertEqual(plan['grid_scope'],'full_paper_preset')
        self.assertEqual(plan['searches'],20)
        self.assertEqual(plan['default_br_evaluations'],5)
        self.assertEqual(training_plan('uesb',replace(c,search_seconds=.1))['grid_scope'],'customized')


if __name__ == '__main__':
    unittest.main()
