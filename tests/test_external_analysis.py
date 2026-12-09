"""Numerical exploration is additive, auditable, and independent of protocol certification."""
from sagapep.artifact_names import artifact_path
from contextlib import ExitStack, redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from sagapep.artifacts import file_digest, write_json
from sagapep.cli import main
from sagapep.docking_repository import DockingRepository
from sagapep.external_analysis import add_analysis, exploratory_figures, numerical_metrics
from sagapep.external_validation import predictive_metrics, validate_external
from sagapep.interactive_workflows import database_validation
from test_docking_repository import experiment, bundle


def pairs(predicted, observed, sequences=None):
    n = len(predicted)
    return pd.DataFrame(dict(peptide=sequences or [str(i) for i in range(n)], predicted_score=predicted,
        observed_docking_score=observed, exploratory_absolute_error=np.abs(np.array(predicted) - np.array(observed)),
        length=[3] * n, nearest_feature_distance=np.arange(n), distance_percentile_vs_training=np.arange(n),
        domain_margin=np.arange(n), first_recorded_generation=[np.nan] * n))


class NumericalAnalysisTests(unittest.TestCase):
    def test_independent_errors_and_historical_function(self):
        p, o = [3., 1., 2.], [-3., -1., -4.]
        result = numerical_metrics(pairs(p, o), objective='minimize', k=2, relevance_threshold=None)
        self.assertAlmostEqual(result['rmse'], np.sqrt(76 / 3))
        self.assertAlmostEqual(result['mae'], 14 / 3)
        self.assertAlmostEqual(result['bias'], 14 / 3)
        self.assertAlmostEqual(result['mse'], 76 / 3)
        old = predictive_metrics(p, o, k=2)
        for key in ('rmse', 'mae', 'bias', 'r2', 'pearson', 'spearman', 'kendall', 'selection_regret'):
            self.assertEqual(result[key], old[key])

    def test_top_k_overlap_and_objective(self):
        for objective, expected in [('minimize', 1), ('maximize', 1)]:
            result = numerical_metrics(pairs([1, 2, 3], [3, 2, 1]), objective=objective, k=2, relevance_threshold=None)
            self.assertEqual(result['top_k_overlap_count'], expected)
            self.assertEqual(result['top_k_overlap_fraction'], .5)
            self.assertAlmostEqual(result['top_k_jaccard'], 1 / 3)
            self.assertEqual(result['selection_regret'], 2)
            self.assertTrue(np.isnan(result['precision_at_k']))
            self.assertIn('limiar explícito', json.loads(result['undefined_reasons'])['precision_at_k'])

    def test_ties_are_sequence_sorted_even_if_input_is_shuffled(self):
        f = pairs([1, 1, 1], [2, 3, 1], ['BB', 'CC', 'AA'])
        for ordered in (f, f.iloc[::-1]):
            result = numerical_metrics(ordered, objective='minimize', k=1, relevance_threshold=1)
            self.assertEqual(result['top_k_overlap_fraction'], 1)
            self.assertEqual(result['selection_regret'], 0)
            self.assertEqual(result['precision_at_k'], 1)

    def test_constant_predictions_keep_errors_and_r2_not_correlations(self):
        result = numerical_metrics(pairs([1, 1, 1], [1, 2, 3]), objective='minimize', k=2, relevance_threshold=None)
        self.assertTrue(np.isfinite(result['rmse']))
        self.assertTrue(np.isfinite(result['r2']))
        for name in ('pearson', 'spearman', 'kendall'):
            self.assertTrue(np.isnan(result[name]))
            self.assertIn('constante', json.loads(result['undefined_reasons'])[name])

    def test_constant_observations_and_small_samples_are_not_filled_with_zero(self):
        for p, o in (([1], [2]), ([1, 2], [3, 3]), ([], [])):
            result = numerical_metrics(pairs(p, o), objective='minimize', k=10, relevance_threshold=2)
            for name in ('r2', 'pearson', 'spearman', 'kendall', 'top_k_overlap_fraction', 'precision_at_k'):
                self.assertTrue(np.isnan(result[name]))
                self.assertIn(name, json.loads(result['undefined_reasons']))
            if p:
                self.assertTrue(np.isfinite(result['rmse']))

    def test_explicit_threshold_obeys_maximization(self):
        result = numerical_metrics(pairs([3, 2, 1], [3, 1, 2]), objective='maximize', k=2, relevance_threshold=2)
        self.assertEqual(result['precision_at_k'], .5)


class ExploratoryIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.exp = experiment(cls.root, sequences=('AAG', 'GAA', 'AAA', 'WWW', 'RR'))
        evaluations = pd.read_csv(artifact_path(cls.exp, 'ga_evaluations.csv'))
        evaluations['predicted_score'] = [3., 1., 2., 0., 4., 1., 1., 1., 1., 1.]
        evaluations['within_applicability_domain'] = ~evaluations.peptide.eq('WWW')
        duplicate = evaluations.loc[evaluations.peptide.eq('AAG')].assign(run=2)
        pd.concat([evaluations, duplicate]).to_csv(artifact_path(cls.exp, 'ga_evaluations.csv'), index=False)
        evaluations.loc[evaluations.peptide.isin(['AAG', 'GAA', 'AAA'])].to_csv(artifact_path(cls.exp, 'top10_by_model.csv'), index=False)
        cls.source = artifact_path(cls.root, 'docking.csv')
        pd.DataFrame(dict(peptide=['AAG', 'GAA', 'WWW'], rank=1, docking_score=[-3., -1., -4.])).to_csv(cls.source, index=False)
        cls.doc = dict(method='HPEPDOCK', scoring_function='ITScore', verification_status='UNVERIFIED', campaign_id='test_only')
        cls.protocol = artifact_path(cls.root, 'protocol.json')
        write_json(cls.protocol, cls.doc)
        cls.database = artifact_path(cls.root, 'db.sqlite')
        with DockingRepository(cls.database) as repo:
            repo.import_file(cls.source, cls.doc)
        protected = [p for p in cls.root.rglob('*') if p.is_file()]
        cls.before = {p: file_digest(p) for p in protected}
        from sagapep.reporting import plt
        original_close = plt.close
        cls.figure_labels = []
        def capture(figure):
            if hasattr(figure, 'axes') and figure.axes:
                axis = figure.axes[0]
                cls.figure_labels.append((axis.get_title(), [t.get_text() for t in axis.get_yticklabels()]))
            original_close(figure)
        with cls.guards(), patch.object(plt, 'close', side_effect=capture), redirect_stdout(StringIO()):
            cls.direct = validate_external(cls.exp, [cls.source], (cls.root / 'direct'), protocol_path=cls.protocol,
                analysis_mode='exploratory', k=2, status=lambda _: None)['output_dir']
            cls.sql = validate_external(cls.exp, [], (cls.root / 'sql'), database=cls.database, protocol_path=cls.protocol,
                analysis_mode='exploratory', k=2, status=lambda _: None)['output_dir']
            cls.strict = validate_external(cls.exp, [cls.source], (cls.root / 'strict'), protocol_path=cls.protocol,
                status=lambda _: None)['output_dir']

    @classmethod
    def guards(cls):
        stack = ExitStack()
        stack.enter_context(patch('sagapep.registry.ModelCatalog.load', side_effect=lambda m: bundle(cls.root, m)))
        for target in ('sagapep.registry.ModelBundle.predict', 'sagapep.training.fit_surrogate',
                       'sagapep.domain.ApplicabilityDomain.fit', 'sagapep.ga.GeneticAlgorithm.run'):
            stack.enter_context(patch(target, side_effect=AssertionError('scientific execution forbidden')))
        return stack

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def metrics(self, folder=None):
        return pd.read_csv(artifact_path(folder or self.direct, 'external_validation_metrics.csv'))

    def test_unverified_calculates_exploration_but_not_formal_metrics(self):
        m = self.metrics()
        self.assertTrue(m.exploratory_rmse.notna().all())
        self.assertTrue(m.rmse.isna().all())
        self.assertFalse(m.comparable.any())
        self.assertTrue(m.n_exploratory.eq(3).all())
        self.assertTrue(m.n_comparable.eq(0).all())
        self.assertTrue(m.interpretation_level.str.contains('não comprovada').all())

    def test_strict_default_keeps_protocol_gate(self):
        m = self.metrics(self.strict)
        self.assertTrue(m.rmse.isna().all())
        self.assertTrue(m.exploratory_rmse.isna().all())
        self.assertTrue(m.analysis_mode.eq('strict').all())
        self.assertTrue(m.n.eq(0).all())

    def test_no_protocol_database_models_or_predictions_are_modified(self):
        self.assertEqual(self.before, {p: file_digest(p) for p in self.before})
        self.assertEqual(json.loads(self.protocol.read_text()), self.doc)
        with DockingRepository(self.database, readonly=True) as repo:
            self.assertEqual(repo.rows('SELECT verification_status FROM docking_protocols')[0]['verification_status'], 'UNVERIFIED')

    def test_top10_and_all_have_distinct_populations_and_coverage(self):
        m = self.metrics()
        t = pd.read_csv(artifact_path(self.direct, 'external_validation_top10_metrics.csv'))
        self.assertTrue(m.n_docked_all.eq(3).all())
        self.assertTrue(m.n_docked_top10.eq(2).all())
        self.assertTrue(m.n_evaluated_unique.eq(5).all())
        self.assertTrue(m.coverage.eq(3 / 5).all())
        np.testing.assert_allclose(m.top10_coverage, 2 / 3)
        self.assertTrue(t.n_exploratory.eq(2).all())
        self.assertFalse(m.exploratory_rmse.equals(t.exploratory_rmse))

    def test_repetitions_missing_docking_and_outside_domain(self):
        p = pd.read_csv(artifact_path(self.direct, 'external_validation_peptides.csv'))
        self.assertEqual(len(p), 6)
        self.assertFalse(p.peptide.isin(['AAA', 'RR']).any())
        self.assertFalse(p.duplicated(['model_id', 'peptide']).any())
        rejected = p.loc[p.peptide.eq('WWW')]
        self.assertFalse(rejected.within_applicability_domain.any())
        self.assertTrue(rejected.exploratory_eligible.all())
        self.assertFalse(rejected.comparison_eligible.any())
        np.testing.assert_allclose(rejected.exploratory_squared_error, rejected.exploratory_signed_error ** 2)

    def test_constant_model_keeps_valid_pngs_and_undefined_correlations(self):
        m = self.metrics().set_index('model_id').loc['m2']
        self.assertTrue(np.isnan(m.exploratory_pearson))
        self.assertTrue(np.isfinite(m.exploratory_rmse))
        for path in (self.direct / 'figures').glob('*.png'):
            self.assertEqual(path.read_bytes()[:8], b'\x89PNG\r\n\x1a\n')
            self.assertGreater(path.stat().st_size, 1000)
        self.assertEqual(len(list((self.direct / 'figures').glob('*.png'))), 24)

    def test_sqlite_and_files_match_csvs_and_figures_exactly(self):
        for name in ('peptides', 'poses', 'metrics', 'top10_metrics', 'groups', 'top10_models_rmse'):
            a = pd.read_csv(artifact_path(self.direct, f'external_validation_{name}.csv'))
            b = pd.read_csv(artifact_path(self.sql, f'external_validation_{name}.csv'))
            if name == 'poses':
                self.assertLessEqual(set(b) - set(a), {'evaluation_id', 'protocol_id', 'protocol_fingerprint', 'job_id'})
                b = b[a.columns]
            pd.testing.assert_frame_equal(a, b, check_exact=True)
        for a in (self.direct / 'figures').glob('*.png'):
            from sagapep.artifact_names import artifact_record
            self.assertEqual(file_digest(a), file_digest(artifact_path(self.sql,artifact_record(a)['role'])))

    def test_json_markdown_and_snapshot_are_auditable(self):
        manifest = json.loads((artifact_path(self.sql, 'external_validation.json')).read_text())
        self.assertEqual(manifest['analysis_mode'], 'exploratory')
        self.assertFalse(manifest['comparable'])
        self.assertEqual(manifest['counts']['exploratory_pairs'], 6)
        self.assertGreater(manifest['calculated_exploratory_metrics'], 0)
        report = (artifact_path(self.sql, 'external_validation_report.md')).read_text(encoding='utf-8')
        self.assertLess(report.index('Resultados exploratórios'), report.index('Validação formal'))
        self.assertIn('limiar explícito', report)
        snapshot = self.sql / 'database_snapshot'
        snap = json.loads((artifact_path(snapshot, 'manifest.json')).read_text())
        self.assertEqual(snap['analysis_mode'], 'exploratory')
        self.assertEqual(snap['k'], 2)
        for name, digest in snap['files'].items():
            self.assertEqual(file_digest(artifact_path(snapshot, name)), digest)
        selection = json.loads((artifact_path(snapshot, 'selection.json')).read_text())
        self.assertEqual(len(selection['evaluations']), 3)
        self.assertEqual(json.loads(selection['protocol']['parameters_json']), self.doc)

    def test_model_ranking_is_additional_and_uses_only_all_candidate_metrics(self):
        m = self.metrics()
        ranked = pd.read_csv(artifact_path(self.direct, 'external_validation_top10_models_rmse.csv'))
        expected = m.sort_values(['exploratory_rmse', 'config', 'model_id'], kind='stable')
        self.assertEqual(ranked.model_id.tolist(), expected.model_id.tolist())
        np.testing.assert_array_equal(ranked.exploratory_rmse, expected.exploratory_rmse)
        np.testing.assert_array_equal(ranked.n_exploratory, [3, 3])
        peptide_top = pd.read_csv(artifact_path(self.direct, 'external_validation_top10_metrics.csv'))
        self.assertTrue(peptide_top.n_exploratory.eq(2).all())
        self.assertTrue((artifact_path(self.direct, 'figures/top10_exploratory_models_rmse.png')).is_file())

    def test_descriptions_reports_and_strict_mode_preserve_ids(self):
        for folder in (self.direct, self.sql, self.strict):
            for name in ('metrics', 'top10_metrics', 'peptides'):
                frame = pd.read_csv(artifact_path(folder, f'external_validation_{name}.csv'))
                self.assertTrue({'config', 'algorithm', 'representation', 'model_label', 'model_id'} <= set(frame))
                self.assertEqual(set(frame.model_id), {'m1', 'm2'})
                self.assertTrue(frame.model_label.str.startswith('BR — AAC').all())
            report = (artifact_path(folder, 'external_validation_report.md')).read_text(encoding='utf-8')
            self.assertIn('Referência dos modelos', report)
            self.assertIn('hyperparameters', report)
            jobs = pd.read_csv(artifact_path(folder, 'external_validation_jobs.csv'))
            self.assertTrue(jobs.matched_model_labels.str.contains('BR — AAC').all())
        report = (artifact_path(self.direct, 'external_validation_report.md')).read_text(encoding='utf-8')
        self.assertIn('Top 10 modelos surrogate — menor RMSE exploratório', report)
        self.assertIn('[CSV do ranking](' + artifact_path(self.direct,'external_validation_top10_models_rmse.csv').name + ')', report)
        self.assertFalse((artifact_path(self.strict, 'external_validation_top10_models_rmse.csv')).exists())
        self.assertFalse((artifact_path(self.strict, 'figures/top10_exploratory_models_rmse.png')).exists())

    def test_readable_labels_in_individual_and_aggregated_exploratory_figures(self):
        individual = [title for title, _ in self.figure_labels if '[m1]' in title or '[m2]' in title]
        self.assertEqual(len(individual), 32)  # eight per model, in both file and SQLite runs
        self.assertTrue(all(title.startswith('BR — AAC') for title in individual))
        aggregates = [labels for title, labels in self.figure_labels if title.startswith(
            ('RMSE por modelo', 'MAE por modelo', 'TOP_K_OVERLAP_FRACTION por modelo', 'Cobertura de docking por modelo'))]
        self.assertEqual(len(aggregates), 8)
        self.assertTrue(all(label.startswith('BR — AAC') for labels in aggregates for label in labels))

    def test_provenance_is_preserved_without_repeated_pandas_deepcopy(self):
        class Audit(dict):
            def __deepcopy__(self, memo):
                raise AssertionError('Pandas must not repeatedly clone immutable selection provenance')
        original = DockingRepository.selected_poses
        def selected(repo, *args, **kwargs):
            poses, warnings = original(repo, *args, **kwargs)
            poses.attrs['database_snapshot'] = Audit(poses.attrs['database_snapshot'])
            return poses, warnings
        with self.guards(), patch.object(DockingRepository, 'selected_poses', new=selected):
            result = validate_external(self.exp, [], (self.root / 'provenance_once'), database=self.database,
                protocol_path=self.protocol, status=lambda _: None)
        selection = json.loads((artifact_path(result['output_dir'], 'database_snapshot/selection.json')).read_text())
        self.assertEqual(len(selection['evaluations']), 3)
        self.assertEqual(json.loads(selection['protocol']['parameters_json']), self.doc)

    def test_menu_default_and_cli_exploratory_equivalence(self):
        menu_root = (self.root / 'menu')
        # One registered protocol: Enter reuses its exact stored definition.
        values = [str(self.database), str(self.exp), '', '', 's', '', '', '2', '', str(menu_root), 's']
        with self.guards(), patch('builtins.input', side_effect=values), redirect_stdout(StringIO()) as printed:
            database_validation()
        output = next(menu_root.iterdir())
        pd.testing.assert_frame_equal(self.metrics(output), self.metrics(self.sql), check_exact=True)
        ranking = 'external_validation_top10_models_rmse.csv'
        pd.testing.assert_frame_equal(pd.read_csv(artifact_path(output, ranking)), pd.read_csv(artifact_path(self.sql, ranking)), check_exact=True)
        self.assertIn('Único protocolo cadastrado', printed.getvalue())
        self.assertIn('pares modelo/sequência recuperáveis: 6', printed.getvalue())
        self.assertIn('gráficos gerados', printed.getvalue())
        self.assertEqual(self.before, {p: file_digest(p) for p in self.before})

    def test_invalid_mode_fails_before_any_write(self):
        output = (self.root / 'invalid_mode')
        with self.assertRaisesRegex(ValueError, 'Modo de análise'):
            validate_external(self.exp, [self.source], output, analysis_mode='unknown')
        self.assertFalse(output.exists())

    def test_preflight_counts_respect_explicit_model_scope_and_cancel(self):
        path = artifact_path(self.root, 'scoped.sqlite')
        source = artifact_path(self.root, 'scoped.csv')
        pd.read_csv(self.source).assign(model_id='m1').to_csv(source, index=False)
        with DockingRepository(path) as repo:
            repo.import_file(source, self.doc)
        before = file_digest(path)
        with patch('builtins.input', side_effect=[str(path), str(self.exp), '', '', 'n', 'n']), patch(
                'sagapep.cli.main') as execute, redirect_stdout(StringIO()) as printed:
            database_validation()
        execute.assert_not_called()
        self.assertIn('Modelos associados: 1; pares modelo/sequência recuperáveis: 3', printed.getvalue())
        self.assertEqual(file_digest(path), before)

    def test_absent_top10_is_unknown_and_figures_explain_missing_attributes(self):
        p = pd.read_csv(artifact_path(self.direct, 'external_validation_peptides.csv'))
        p['is_top10_candidate'] = pd.NA
        m, t = add_analysis(p, self.metrics(), None, mode='exploratory', comparable=False,
                            objective='minimize', k=2, relevance_threshold=None)
        self.assertTrue(m.n_docked_top10.isna().all())
        self.assertFalse(m.top10_available.any())
        self.assertTrue(t.validation_status.eq('top10_unavailable').all())
        self.assertIn('top10_by_model.csv ausente', t.undefined_reasons.iloc[0])
        # No pairs: rendering records a reason for every unavailable per-model diagnostic.
        p['exploratory_eligible'] = False
        from sagapep.external_analysis import grouped_metrics
        destination = (self.root / 'skipped_figures')
        destination.mkdir()
        ((destination / 'figures')).mkdir()
        absent = m.iloc[:1].assign(model_id='no_docking', n_exploratory=0, n_docked=0, coverage=0)
        m = pd.concat([m, absent], ignore_index=True)
        _, audit = exploratory_figures(destination, p, m, grouped_metrics(m))
        skipped = [row for row in audit if row['status'] == 'skipped']
        self.assertGreater(len(skipped), 0)
        self.assertTrue(all(row['reason'] for row in skipped))
        self.assertEqual(len([row for row in skipped if row['figure'].startswith('exploratory_model_3_')]), 8)

    def test_confirmed_protocol_keeps_official_formulas_and_domain_filter_in_both_modes(self):
        path = artifact_path(self.root, 'confirmed.json')
        write_json(path, {**self.doc, 'comparable_to_training': True, 'reference_definition': 'rank1',
            'target_column': 'best_docking_score', 'objective': 'minimize',
            'comparability_evidence': 'Explicit synthetic test-only equivalence contract.'})
        outputs = []
        with self.guards(), patch('sagapep.external_validation._figures', return_value=[]), patch(
                'sagapep.external_analysis.exploratory_figures', return_value=([], [])):
            for mode in ('strict', 'exploratory'):
                result = validate_external(self.exp, [self.source], artifact_path(self.root, 'confirmed_' + mode),
                    protocol_path=path, analysis_mode=mode, k=2, status=lambda _: None)
                outputs.append(pd.read_csv(artifact_path(result['output_dir'], 'external_validation_metrics.csv')))
        for frame in outputs:
            self.assertTrue(frame.comparable.all())
            self.assertTrue(frame.n.eq(2).all())
            model = frame.set_index('model_id').loc['m1']
            self.assertAlmostEqual(model.rmse, np.sqrt(20))
            self.assertEqual(model.mae, 4)
            self.assertEqual(model.bias, 4)
            self.assertEqual(model.r2, -19)
        for column in ('rmse', 'mae', 'bias', 'r2', 'pearson', 'spearman', 'kendall', 'selection_regret', 'n'):
            pd.testing.assert_series_equal(outputs[0][column], outputs[1][column], check_exact=True)


if __name__ == '__main__':
    unittest.main()
