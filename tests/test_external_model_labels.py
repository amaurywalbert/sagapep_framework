"""Presentation and model ranking do not recalculate scientific quantities."""
from sagapep.artifact_names import artifact_path
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from sagapep.external_analysis import TOP_MODEL_COLUMNS, top10_exploratory_models, top10_models_figure
from sagapep.external_labels import (annotate_models, display_model_labels, format_model_label,
                                     model_descriptions, model_reference, model_table)


def metrics(values):
    return pd.DataFrame([dict(model_id=f'model_{i:02}', algorithm='RF', representation='AAC+AAL',
        config=f'config_{i:02}', exploratory_rmse=value, n_exploratory=12,
        analysis_mode='exploratory', interpretation_level='EXPLORATORY — não comprovada',
        evaluation_set='all', comparable=False, model_label=f'RF — AAC+AAL [model_{i:02}]')
        for i, value in enumerate(values)])


class ModelRankingTests(unittest.TestCase):
    def test_finite_eligible_all_only_maximum_ten_and_ascending(self):
        frame = metrics([12., 11., np.nan, np.inf, -np.inf, 10., 9., 8., 7., 6., 5., 4., 3., 2., 1., 0.])
        frame.loc[15, 'n_exploratory'] = 0
        subset_b = frame.iloc[:1].assign(evaluation_set='top10', exploratory_rmse=-100.)
        before = frame.copy(deep=True)
        with patch('sagapep.external_validation.predictive_metrics', side_effect=AssertionError('recalculation')):
            ranked = top10_exploratory_models(pd.concat([frame, subset_b], ignore_index=True))
        self.assertEqual(len(ranked), 10)
        self.assertEqual(ranked.exploratory_rmse.tolist(), list(map(float, range(1, 11))))
        self.assertEqual(ranked['rank'].tolist(), list(range(1, 11)))
        self.assertEqual(list(ranked), list(TOP_MODEL_COLUMNS))
        pd.testing.assert_frame_equal(frame, before, check_exact=True)

    def test_ties_use_config_then_model_id_and_ignore_input_order(self):
        frame = metrics([2., 1., 1., 1.])
        frame.loc[:, 'config'] = ['z', 'b', 'a', 'a']
        expected = ['model_02', 'model_03', 'model_01', 'model_00']
        for data in (frame, frame.iloc[::-1]):
            self.assertEqual(top10_exploratory_models(data).model_id.tolist(), expected)

    def test_fewer_than_ten_zero_is_valid_and_strict_is_excluded(self):
        frame = metrics([0., 3., 2.])
        frame.loc[2, 'analysis_mode'] = 'strict'
        ranked = top10_exploratory_models(frame)
        self.assertEqual(ranked.exploratory_rmse.tolist(), [0., 3.])
        self.assertEqual(ranked.n_exploratory.tolist(), [12, 12])

    def test_no_eligible_keeps_csv_schema_but_does_not_draw_fake_chart(self):
        frame = metrics([np.nan, np.inf])
        ranked = top10_exploratory_models(frame)
        self.assertTrue(ranked.empty)
        self.assertEqual(list(ranked), list(TOP_MODEL_COLUMNS))
        with TemporaryDirectory() as tmp, patch('sagapep.reporting.plt.subplots') as draw:
            path = top10_models_figure(Path(tmp), frame, ranked)
            self.assertIsNone(path)
            draw.assert_not_called()
            self.assertFalse(list(Path(tmp).iterdir()))

    def test_plot_matches_csv_order_labels_values_and_pair_counts(self):
        from sagapep.reporting import plt
        frame = metrics([4.125, 1.23456, 2.])
        ranked = top10_exploratory_models(frame)
        captured = []
        original = plt.close
        def close(figure):
            if hasattr(figure, 'axes'):
                ax = figure.axes[0]
                captured.append(dict(labels=[t.get_text() for t in ax.get_yticklabels()],
                    values=[bar.get_width() for bar in ax.patches], annotations=[t.get_text() for t in ax.texts],
                    inverted=ax.yaxis_inverted(), title=ax.get_title()))
            original(figure)
        with TemporaryDirectory() as tmp, patch('sagapep.reporting.plt.close', side_effect=close):
            root = Path(tmp)
            ((root / 'figures')).mkdir()
            result = top10_models_figure(root, frame, ranked)
            self.assertEqual((artifact_path(root, result)).read_bytes()[:8], b'\x89PNG\r\n\x1a\n')
        actual = captured[-1]
        self.assertEqual(actual['values'], ranked.exploratory_rmse.tolist())
        expected_labels = frame.set_index('model_id').loc[ranked.model_id, 'model_label'].tolist()
        self.assertEqual([s.replace('\n', ' ') for s in actual['labels']], expected_labels)
        self.assertTrue(all('n=12' in s for s in actual['annotations']))
        self.assertTrue(actual['inverted'])
        self.assertIn('Top 10 Exploratory Models — RMSE', actual['title'])
        self.assertIn('não comprovada', actual['title'])


class ModelDescriptionTests(unittest.TestCase):
    def descriptions(self):
        selected = pd.DataFrame([dict(model_id='alpha_same_end', config='RF_custom_a', training_config='RF_base'),
                                 dict(model_id='beta_same_end', config='RF_custom_b')])
        bundles = {mid: SimpleNamespace(config=None, metadata=dict(algorithm='RF', representation='AAC+AAL',
            config='RF_catalog_config', hyperparameters={'n_estimators': 7})) for mid in selected.model_id}
        return model_descriptions(selected, bundles)

    def test_reads_persisted_names_and_disambiguates_duplicate_configurations(self):
        rows = self.descriptions()
        self.assertEqual(rows['alpha_same_end']['config'], 'RF_custom_a')
        self.assertEqual(rows['alpha_same_end']['training_config'], 'RF_base')
        self.assertEqual(rows['beta_same_end']['training_config'], 'RF_catalog_config')
        self.assertEqual(rows['alpha_same_end']['hyperparameters'], {'n_estimators': 7})
        self.assertNotEqual(rows['alpha_same_end']['model_label'], rows['beta_same_end']['model_label'])
        # The short suffix collides: the complete stored IDs distinguish both.
        self.assertIn('alpha_same_end', rows['alpha_same_end']['model_label'])
        self.assertTrue(all(r['model_label'].startswith('RF — AAC+AAL') for r in rows.values()))

    def test_unknown_config_is_not_invented_from_id(self):
        rows = model_descriptions(pd.DataFrame({'model_id': ['BR_AAC_looks_like_config']}),
            {'BR_AAC_looks_like_config': SimpleNamespace(config=None, metadata={})})
        row = next(iter(rows.values()))
        self.assertEqual(row['config'], '')
        self.assertEqual(row['algorithm'], '')
        self.assertIn('não informado', row['model_label'])

    def test_existing_config_and_scientific_values_remain_exact(self):
        rows = self.descriptions()
        frame = pd.DataFrame(dict(model_id=list(rows), config=['recorded_a', 'recorded_b'], rmse=[1.23456789, np.nan]))
        before = frame.copy(deep=True)
        annotate_models(frame, rows)
        pd.testing.assert_frame_equal(before, frame[before.columns], check_exact=True)
        self.assertEqual(len(set(frame.model_label)), 2)
        self.assertEqual(frame.model_id.tolist(), before.model_id.tolist())

    def test_markdown_identity_before_id_and_persisted_hyperparameters(self):
        rows = self.descriptions()
        frame = pd.DataFrame(list(rows.values()))
        markdown = model_table(frame, ['model_id', 'config'])
        self.assertLess(markdown.index('model_label'), markdown.index('model_id'))
        reference = model_reference(rows)
        self.assertIn('RF_custom_a', reference)
        self.assertIn('"n_estimators": 7', reference)
        self.assertIn('alpha_same_end', reference)
        self.assertEqual(format_model_label({'algorithm': 'SVR', 'representation': 'AAC+CKSNAP_k5'}), 'SVR — AAC+CKSNAP_k5')

    def test_strict_figures_use_same_readable_label_without_changing_data(self):
        from sagapep.external_validation import _figures
        from sagapep.reporting import plt
        frame = pd.DataFrame(dict(model_id='opaque_id', model_label='SVR — AAC+CKSNAP_k5',
            comparison_eligible=True, predicted_score=[1., 2., 3.], observed_docking_score=[2., 4., 3.],
            signed_error=[-1., -2., 0.], absolute_error=[1., 2., 0.], objective='minimize',
            peptide=['AA', 'GG', 'WW'], nearest_feature_distance=[.1, .2, .3], domain_threshold=.5))
        before = frame.copy(deep=True)
        titles = []
        original = plt.close
        def close(figure):
            if hasattr(figure, 'axes'):
                titles.append(figure.axes[0].get_title())
            original(figure)
        with TemporaryDirectory() as tmp, patch('sagapep.reporting.plt.close', side_effect=close):
            root = Path(tmp)
            ((root / 'figures')).mkdir()
            paths = _figures(root, frame)
        self.assertEqual(len(paths), 4)
        self.assertTrue(all('SVR — AAC+CKSNAP_k5' in title and 'STRICT' in title for title in titles))
        pd.testing.assert_frame_equal(frame, before, check_exact=True)


if __name__ == '__main__':
    unittest.main()
