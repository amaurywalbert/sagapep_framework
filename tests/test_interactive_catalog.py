"""Catalog preview delegates compatibility/selection to existing services without persistent writes."""
from sagapep.artifact_names import artifact_path
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from sagapep.artifacts import versions
from sagapep.cli import main as cli_main
from sagapep.config import DataConfig, FrameworkConfig
from sagapep.data import extractor_signature
from sagapep.interactive import main, _catalog_ga_arguments
from sagapep.registry import ModelCatalog
from interactive_test_support import terminal_answers

CATALOG = 'catalog with spaces'
COMMON = ['--data', 'data.csv', '--sequence-column', 'peptide_fasta_sequence', '--target-column', 'best_docking_score', '--dataset-id', 'data', '--objective', 'minimize']


def inputs(mode='1', *rest, confirm='s'):
    return terminal_answers(['4', 'data.csv', '', '', '', '', CATALOG, mode, *rest, 'n', confirm])


def dataset():
    return SimpleNamespace(fingerprint='compatible_data', directory=Path('cached dataset'), config=DataConfig(path='data.csv', dataset_id='data'))


def entry(model_id, training_id='latest_training', created_at='2026-10-20T10:00:00+00:00', **overrides):
    return {'model_id': model_id, 'training_id': training_id, 'created_at': created_at,
        'dataset_fingerprint': 'compatible_data', 'extractor_signature': extractor_signature(), 'versions': versions(),
        'dataset_id': 'data', 'target_column': 'best_docking_score', 'sequence_column': 'peptide_fasta_sequence', 'objective': 'minimize', 'algorithm': 'BR',
        'representation': 'AAC', 'category': 'custom', 'config': model_id,
        'rmse_mean': None, 'rmse_std': None, 'mae_mean': None, 'r2_mean': None, **overrides}


class InteractiveCatalogTests(unittest.TestCase):
    def test_three_choices_and_automatic_selection_are_unchanged(self):
        for mode in ('', '1'):
            with self.subTest(mode=mode), patch('builtins.input', side_effect=inputs(mode)), patch('sagapep.cli.main') as execute, patch(
                    'sagapep.data.prepare_data', return_value=dataset()), patch.object(ModelCatalog, 'select', return_value=[SimpleNamespace(metadata=entry('m1'))]) as select, patch('sys.stdout', new_callable=StringIO) as output:
                main()
            self.assertEqual(execute.call_args_list[0].args[0], ['ga', *COMMON, '--catalog', CATALOG])
            select.assert_called_once_with('compatible_data', model_ids=(), default=True, dataset=dataset())
            for label in ('1 - Seleção automática', '2 - Selecionar modelos por ID', '3 - Todos os modelos'):
                self.assertIn(label, output.getvalue())

    def test_manual_ids_are_required_trimmed_and_deduplicated_in_order(self):
        with patch('builtins.input', side_effect=inputs('2', '', ' , , ', ' model_B, model_A, model_B ')), patch('sagapep.cli.main') as execute, patch(
                'sagapep.data.prepare_data', return_value=dataset()), patch.object(ModelCatalog, 'select', return_value=[SimpleNamespace(metadata=entry('model_B'))]) as select, patch('sys.stdout', new_callable=StringIO) as output:
            main()
        self.assertEqual(execute.call_args.args[0], ['ga', *COMMON, '--catalog', CATALOG, '--model-ids', 'model_B,model_A'])
        self.assertEqual(output.getvalue().count('Informe pelo menos um ID'), 2)
        select.assert_called_once_with('compatible_data', model_ids=('model_B', 'model_A'), default=False, dataset=dataset())

    def test_invalid_selection_reprompts(self):
        with patch('builtins.input', side_effect=['9', 'invalid', '2', 'model_A']), patch('sagapep.data.prepare_data', return_value=dataset()), patch.object(
                ModelCatalog, 'select', return_value=[SimpleNamespace(metadata=entry('model_A'))]), patch('sys.stdout', new_callable=StringIO) as output:
            arguments = _catalog_ga_arguments(Path(CATALOG), {'path': 'data.csv', 'dataset_id': 'data'})
        self.assertEqual(arguments, ['--model-ids', 'model_A'])
        self.assertEqual(output.getvalue().count('Escolha 1, 2 ou 3.'), 2)

    def test_all_trained_previews_fifty_and_forwards_existing_flags(self):
        selected = [SimpleNamespace(metadata=entry(f'model_{i}')) for i in range(50)]
        with patch('builtins.input', side_effect=inputs('3')), patch('sagapep.cli.main') as execute, patch(
                'sagapep.data.prepare_data', return_value=dataset()) as prepare, patch.object(ModelCatalog, 'select', return_value=selected) as select, patch('sys.stdout', new_callable=StringIO) as output:
            main()
        select.assert_called_once_with('compatible_data', model_ids=(), default=False, dataset=dataset())
        # Preview writes only into a TemporaryDirectory and never passes that removed path to the CLI.
        self.assertNotEqual(prepare.call_args.args[1], (Path(FrameworkConfig().output) / 'datasets'))
        self.assertFalse(prepare.call_args.args[1].exists())
        self.assertEqual(execute.call_args.args[0], ['ga', *COMMON, '--catalog', CATALOG, '--all-trained'])
        self.assertIn('Quantidade efetiva de modelos selecionados: 50', output.getvalue())
        self.assertIn('latest_training', output.getvalue())

    def test_cancel_all_does_not_start_ga(self):
        with patch('builtins.input', side_effect=inputs('3', confirm='n')), patch('sagapep.cli.main') as execute, patch(
                'sagapep.data.prepare_data', return_value=dataset()), patch.object(ModelCatalog, 'select', return_value=[SimpleNamespace(metadata=entry('m'))]), patch('sys.stdout', new_callable=StringIO) as output:
            main()
        execute.assert_not_called()
        self.assertIn('Operação cancelada', output.getvalue())

    def test_catalog_failure_is_visible_and_allows_a_new_selection(self):
        with patch('builtins.input', side_effect=['3', '2', 'explicit_id']), patch('sagapep.data.prepare_data', return_value=dataset()), patch.object(
                ModelCatalog, 'select', side_effect=[ValueError('Artefato incompatível'), [SimpleNamespace(metadata=entry('explicit_id'))]]), patch('sys.stdout', new_callable=StringIO) as output:
            args = _catalog_ga_arguments(Path(CATALOG), {'path': 'data.csv', 'dataset_id': 'data'})
        self.assertEqual(args, ['--model-ids', 'explicit_id'])
        self.assertIn('Artefato incompatível', output.getvalue())

    def test_empty_selection_does_not_start_all_trained(self):
        with patch('builtins.input', side_effect=['3', '0']), patch('sagapep.data.prepare_data', return_value=dataset()), patch.object(
                ModelCatalog, 'select', return_value=[]), patch('sys.stdout', new_callable=StringIO) as output:
            self.assertIsNone(_catalog_ga_arguments(Path(CATALOG), {'path': 'data.csv'}))
        self.assertIn('Não há modelos compatíveis selecionados', output.getvalue())

    def test_existing_catalog_selects_latest_fifty_without_mixing_or_rmse_filter(self):
        latest = [entry(f'latest_{i}') for i in range(50)]
        old = [entry('old', training_id='old_training', created_at='2026-10-01T00:00:00+00:00')]
        incompatible = [entry('other_dataset', dataset_fingerprint='other_data'), entry('other_extractor', extractor_signature='other'), entry('other_version', versions={'scikit-learn': 'other'})]
        entries = old + incompatible + latest
        by_id = {row['model_id']: SimpleNamespace(metadata=row) for row in entries}
        selections, options = [], []
        def optimize(prepared, catalog, root, **kwargs):
            models = catalog.select(prepared.fingerprint, model_ids=kwargs['model_ids'], default=kwargs['default_selection'],
                                    training_id=kwargs.get('training_id'), dataset=prepared)
            selections.append([b.metadata['model_id'] for b in models])
            options.append(kwargs)
            return {'report': Path('mock_report.md')}
        with patch.object(ModelCatalog, 'entries', return_value=entries), patch.object(ModelCatalog, 'load', side_effect=by_id.__getitem__), patch(
                'sagapep.data.prepare_data', return_value=dataset()), patch('sagapep.cli.prepare_data', return_value=dataset()), patch(
                'sagapep.cli.optimize', side_effect=optimize), patch('sagapep.ga.GeneticAlgorithm.run', side_effect=AssertionError('real GA')), patch(
                'sagapep.training.fit_surrogate', side_effect=AssertionError('training')), patch('sys.stdout', new_callable=StringIO):
            with patch('builtins.input', side_effect=inputs('3', '1')):
                main()
            cli_main(['ga', *COMMON, '--catalog', CATALOG, '--all-trained', '--training-id', 'latest_training'])
        self.assertEqual(selections, [[row['model_id'] for row in latest]] * 2)
        self.assertEqual(options[0], options[1])


if __name__ == '__main__':
    unittest.main()
