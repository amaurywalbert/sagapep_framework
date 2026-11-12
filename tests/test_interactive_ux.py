"""Usability routes, explicit decisions and CLI equivalence against temporary registries."""
from sagapep.artifact_names import artifact_path
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd

from sagapep.artifacts import file_digest, write_json
from sagapep.cli import main as cli_main
from sagapep.docking_repository import DockingRepository
from sagapep.interactive import main
from sagapep.interactive_context import (Back, ProtocolInput, choose_experiment, choose_protocol,
    choose_record, discover_experiments, help_context, ask, run_cli)
from sagapep.interactive_docking import (bank_menu, initialize, overview, query_bank, import_results,
    plan_submissions, register_submissions, update_submissions, select_reference, backup_export)
from sagapep.interactive_workflows import external_menu, database_validation
from sagapep.registry import ModelBundle
from test_docking_repository import protocol, experiment, bundle
from test_hpepdock_import import FIXTURE, package
from interactive_test_support import terminal_answers


class NavigationTests(unittest.TestCase):
    def test_real_terminal_entrypoint_handles_help_submenus_and_exit(self):
        result = subprocess.run([sys.executable,'-m','sagapep','interactive'], input='?\n7\n?\n0\n6\n0\n0\n',
            text=True,encoding='utf-8',capture_output=True,timeout=30, env={**os.environ,'PYTHONIOENCODING':'utf-8'})
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('Framework de Descoberta de Peptídeos',result.stdout)
        self.assertIn('8 — Inicializar ou verificar banco',result.stdout)
        self.assertIn('3 — Validar usando o banco SQLite',result.stdout)

    def test_all_seven_main_operations_and_numbers_are_preserved(self):
        with patch('builtins.input', side_effect=['1','2','3','4','5','6','7','0']), patch(
                'sagapep.interactive_workflows.data_operation') as data, patch('sagapep.interactive._interactive_external_validation') as validation, patch(
                'sagapep.interactive._interactive_docking_bank') as bank, redirect_stdout(StringIO()) as output:
            main()
        self.assertEqual([c.args[0] for c in data.call_args_list], ['1','2','3','4','5'])
        validation.assert_called_once()
        bank.assert_called_once()
        self.assertIn('0 — Sair', output.getvalue())
        self.assertIn('6 — Validar surrogates (HPEPDOCK, CSV ou SQLite)', output.getvalue())

    def test_blank_return_exits_without_repeating_the_last_operation(self):
        with patch('builtins.input', side_effect=['2','']), patch('sagapep.interactive_workflows.data_operation') as operation, redirect_stdout(StringIO()):
            main()
        operation.assert_called_once_with('2')

    def test_eof_keyboard_interrupt_and_exit_command_are_handled(self):
        for event in (EOFError, KeyboardInterrupt):
            with self.subTest(event=event), patch('builtins.input', side_effect=event), redirect_stdout(StringIO()) as output:
                main()
            self.assertIn('Sessão encerrada', output.getvalue())
        with patch('builtins.input', side_effect=['7','2','sair']), patch('sagapep.cli.main') as execute, redirect_stdout(StringIO()):
            main()
        execute.assert_not_called()

    def test_help_is_contextual_and_does_not_trigger_execution(self):
        with help_context('Referência exige revisão científica.'), patch('builtins.input', side_effect=['?', 'value']), redirect_stdout(StringIO()) as output:
            self.assertEqual(ask('Escolha'), 'value')
        self.assertIn('Referência exige revisão científica', output.getvalue())
        with patch('builtins.input', side_effect=['?', '7', '?', '0', '0']), patch('sagapep.cli.main') as execute, redirect_stdout(StringIO()) as output:
            main()
        execute.assert_not_called()
        self.assertIn('Validação científica está exclusivamente no menu 6', output.getvalue())

    def test_validation_has_three_modes_and_bank_has_no_validation_route(self):
        with patch('builtins.input', side_effect=['1','2','3','0']), patch('sagapep.interactive_workflows.quick_validation') as quick, patch(
                'sagapep.interactive_workflows.advanced_validation') as advanced, patch('sagapep.interactive_workflows.database_validation') as database, redirect_stdout(StringIO()):
            external_menu()
        for operation in (quick, advanced, database):
            operation.assert_called_once()
        with patch('builtins.input', side_effect=['0']), redirect_stdout(StringIO()) as output:
            bank_menu()
        self.assertNotIn('Validar surrogates usando o banco', output.getvalue())
        self.assertIn('8 — Inicializar ou verificar banco', output.getvalue())
        self.assertIn('4 — Registrar peptídeos planejados ou enviados', output.getvalue())
        self.assertIn('5 — Consultar e atualizar submissões', output.getvalue())

    def test_cancel_in_a_field_returns_to_the_owning_menu_without_execution(self):
        with patch('builtins.input', side_effect=['6','2','voltar','0','0']), patch('sagapep.cli.main') as execute, redirect_stdout(StringIO()) as output:
            main()
        execute.assert_not_called()
        self.assertIn('Validação cancelada', output.getvalue())

    def test_blank_on_validation_return_does_not_start_quick_mode_again(self):
        with patch('builtins.input', side_effect=['1','']), patch('sagapep.interactive_workflows.quick_validation') as operation, redirect_stdout(StringIO()):
            external_menu()
        operation.assert_called_once()

    def test_numeric_ids_are_not_guessed_when_ambiguous(self):
        rows = [{'protocol_id': 1, 'sequence': 'AA'}, {'protocol_id': 1, 'sequence': 'GG'}]
        with patch('builtins.input', side_effect=['id:1','2']), redirect_stdout(StringIO()) as output:
            selected = choose_record(rows, 'protocol_id', [('sequence','Sequência')], 'Par')
        self.assertEqual(selected['sequence'], 'GG')
        self.assertIn('ID ambíguo', output.getvalue())

    def test_corrupt_database_is_a_recoverable_menu_error(self):
        with TemporaryDirectory() as tmp:
            path = artifact_path(Path(tmp), 'corrupt.sqlite')
            path.write_bytes(b'not a SQLite database')
            before = file_digest(path)
            with patch('builtins.input',side_effect=['6','3',str(path),'0','0']), redirect_stdout(StringIO()) as output:
                main()
            self.assertIn('não concluída',output.getvalue())
            self.assertEqual(file_digest(path),before)

    def test_corrected_ga_data_triggers_a_new_explicit_catalog_preview(self):
        from sagapep.interactive_workflows import data_operation
        values=['first.csv','','','','','catalog','n','s','1','corrected.csv','','','','','s']
        with patch('builtins.input',side_effect=values), patch('sagapep.interactive_workflows.catalog_arguments',side_effect=[[],['--all-trained']]) as select, patch(
                'sagapep.cli.main',side_effect=[SystemExit(2),None]) as execute, redirect_stdout(StringIO()):
            data_operation('4')
        self.assertEqual(select.call_count,2)
        self.assertEqual(select.call_args.args[1]['path'],'corrected.csv')
        self.assertEqual(execute.call_args.args[0][-1],'--all-trained')
        self.assertIn('corrected.csv',execute.call_args.args[0])

    def test_training_advanced_parameters_and_zero_seed_reach_cli_unchanged(self):
        from sagapep.interactive_workflows import data_operation
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            config=artifact_path(root, 'config base.json')
            config.write_text('{}',encoding='utf-8')
            hyperparameters='{"BR":{"alpha_1":1e-6}}'
            values=['data.csv','','','','','1','1','1','1','s',str((root / 'outputs')),str(config),'','2','1','0.2',hyperparameters,'0','s']
            with patch('builtins.input',side_effect=values), patch('sagapep.cli.main') as execute, redirect_stdout(StringIO()):
                data_operation('3')
            args=execute.call_args.args[0]
            self.assertEqual(args[0],'train')
            for flag,value in [('--config',str(config)),('--cv-splits','2'),('--cv-repeats','1'),('--test-fraction','0.2'),('--hyperparameters',hyperparameters),('--seed','0')]:
                self.assertEqual(args[args.index(flag)+1],value)


class RegistryUXTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.database = artifact_path(self.root, 'banco com espaços.sqlite')
        self.document = protocol()
        self.protocol_path = artifact_path(self.root, 'protocolo com espaços.json')
        write_json(self.protocol_path, self.document)
        self.source = package(artifact_path(self.root, 'retorno com espaços.tar.gz'))
        self.exp = experiment(self.root)
        with DockingRepository(self.database) as repo:
            repo.import_file(self.source, self.document)

    def tearDown(self):
        self.temp.cleanup()

    def test_experiments_can_be_discovered_and_selected_by_number(self):
        records = discover_experiments([self.root])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]['models'], 2)
        with patch('sagapep.interactive_context.discover_experiments', return_value=records), patch('builtins.input', side_effect=['1']), redirect_stdout(StringIO()) as output:
            self.assertEqual(choose_experiment(), self.exp.resolve())
        self.assertIn('fixture_exp', output.getvalue())

    def test_manual_quoted_experiment_path_and_custom_search_root(self):
        with patch('sagapep.interactive_context.discover_experiments', return_value=[]), patch('builtins.input', side_effect=[f'"{self.exp}"']), redirect_stdout(StringIO()):
            self.assertEqual(choose_experiment(), self.exp)
        with patch('sagapep.interactive_context.discover_experiments', side_effect=[[],discover_experiments([self.root])]) as discover, patch(
                'builtins.input', side_effect=['r',str(self.root),'1']), redirect_stdout(StringIO()):
            self.assertEqual(choose_experiment(), self.exp.resolve())
        self.assertEqual(discover.call_args.args[0], (self.root,))

    def test_protocol_list_reuses_the_exact_stored_definition_without_writing(self):
        before = file_digest(self.database)
        with patch('builtins.input', side_effect=['1']), redirect_stdout(StringIO()) as output:
            chosen = choose_protocol(self.database)
        self.assertEqual(chosen.document, self.document)
        self.assertIsNone(chosen.path)
        self.assertIn('VERIFIED', output.getvalue())
        self.assertEqual(file_digest(self.database), before)

    def test_readonly_overview_has_real_counts_and_no_json_dump(self):
        before = file_digest(self.database)
        with patch('builtins.input', side_effect=['1']), redirect_stdout(StringIO()) as output:
            query_bank(self.database)
        self.assertIn('Peptídeos distintos: 2; avaliações: 2; poses: 6; protocolos: 1', output.getvalue())
        self.assertNotIn('"evaluations"', output.getvalue())
        self.assertEqual(file_digest(self.database), before)

    def test_missing_query_and_cancelled_initialization_do_not_create_a_database(self):
        path = artifact_path(self.root, 'missing.sqlite')
        with redirect_stdout(StringIO()):
            self.assertIsNone(overview(path))
            with patch('builtins.input', side_effect=['n']):
                initialize(path)
        self.assertFalse(path.exists())

    def test_initialize_valid_bank_is_readonly_and_new_bank_requires_confirmation(self):
        before = file_digest(self.database)
        with patch('sagapep.cli.main') as execute, redirect_stdout(StringIO()):
            initialize(self.database)
        execute.assert_not_called()
        self.assertEqual(file_digest(self.database), before)
        new = artifact_path(self.root, 'new.sqlite')
        with patch('builtins.input', side_effect=['s']), redirect_stdout(StringIO()):
            initialize(new)
        with DockingRepository(new, readonly=True) as repo:
            self.assertEqual(repo.integrity()['integrity_check'], ['ok'])

    def test_submission_registration_and_status_update_have_separate_routes(self):
        answers = ['2','AAG','1','PLANNED','','Escolha consciente.','s']
        with patch('builtins.input', side_effect=answers), redirect_stdout(StringIO()):
            register_submissions(self.database)
        with DockingRepository(self.database, readonly=True) as repo:
            self.assertEqual(repo.rows('SELECT status FROM submissions')[0]['status'], 'PLANNED')
        with patch('builtins.input', side_effect=['1','SUBMITTED','job-manual','Envio confirmado.','s']), redirect_stdout(StringIO()) as output:
            update_submissions(self.database)
        self.assertLess(output.getvalue().index('AAG'), output.getvalue().index('Novo estado'))
        self.assertIn('PLANNED', output.getvalue())
        with DockingRepository(self.database, readonly=True) as repo:
            self.assertEqual(repo.rows('SELECT status FROM submissions')[0]['status'], 'SUBMITTED')
            self.assertEqual(repo.counts()['submission_history'], 2)

    def test_cancel_submission_and_update_preserves_the_database(self):
        before = file_digest(self.database)
        with patch('builtins.input', side_effect=['2','AAG','1','SUBMITTED','','Não confirmar.','n']), redirect_stdout(StringIO()):
            register_submissions(self.database)
        self.assertEqual(file_digest(self.database), before)
        with DockingRepository(self.database) as repo:
            repo.register_submissions(['AAG'], self.document, reason='Initial reservation.', status='PLANNED')
        before = file_digest(self.database)
        with patch('builtins.input', side_effect=['id:1','FAILED','','Cancelada.','n']), redirect_stdout(StringIO()):
            update_submissions(self.database)
        self.assertEqual(file_digest(self.database), before)

    def test_reference_selection_displays_all_replicas_and_never_selects_best_automatically(self):
        other = package(artifact_path(self.root, 'replica.tar.gz'), FIXTURE.replace('-251.078','-200.0'), job='job2')
        with DockingRepository(self.database) as repo:
            repo.import_file(other, self.document)
        with patch('builtins.input', side_effect=['1','2','Réplica escolhida explicitamente.','s']), redirect_stdout(StringIO()) as output:
            select_reference(self.database)
        self.assertIn('Score rank 1', output.getvalue())
        self.assertIn('Poses', output.getvalue())
        self.assertIn('job2', output.getvalue())
        with DockingRepository(self.database, readonly=True) as repo:
            selection = repo.rows('SELECT * FROM reference_selections')[0]
            selected = repo.rows('SELECT reference_score FROM docking_evaluations WHERE evaluation_id=?', (selection['evaluation_id'],))[0]
            self.assertEqual(selected['reference_score'], -200.)
            self.assertEqual(repo.counts()['reference_history'], 1)

    def test_reference_cancel_does_not_write_any_selection(self):
        before = file_digest(self.database)
        with patch('builtins.input', side_effect=['1','1','Revisão cancelada.','n']), redirect_stdout(StringIO()):
            select_reference(self.database)
        self.assertEqual(file_digest(self.database), before)

    def test_import_advanced_parameters_are_forwarded_and_output_is_readable(self):
        mapping = artifact_path(self.root, 'mapping.csv')
        mapping.write_text('source,peptide\n', encoding='utf-8')
        answers = [str(self.source),'n','1','s',str(mapping),'3','s']
        with patch('builtins.input', side_effect=answers), patch('sagapep.cli.main') as execute, redirect_stdout(StringIO()) as output:
            import_results(self.database)
        args = execute.call_args.args[0]
        self.assertEqual(args[0], 'docking-import')
        self.assertEqual(args[args.index('--mapping')+1], str(mapping))
        self.assertEqual(args[args.index('--expected-poses')+1], '3')
        self.assertIn('Quantidade de arquivos: 1', output.getvalue())
        self.assertIn('Arquivos duplicados:', output.getvalue())

    def test_plan_cli_and_menu_outputs_are_equivalent_and_no_submission_is_created(self):
        output = (self.root / 'plans')
        before = file_digest(self.database)
        with patch('builtins.input', side_effect=[str(self.exp),'1',str(output),'s']), redirect_stdout(StringIO()) as printed:
            plan_submissions(self.database)
        menu = next(output.iterdir())
        with redirect_stdout(StringIO()):
            cli_main(['docking-plan','--database',str(self.database),'--protocol',str(self.protocol_path),'--experiment',str(self.exp),'--output',str(output)])
        direct = next(p for p in output.iterdir() if p != menu)
        for name in ('docking_plan.csv','docking_available.csv','docking_pending.csv'):
            pd.testing.assert_frame_equal(pd.read_csv(artifact_path(menu, name)), pd.read_csv(artifact_path(direct, name)), check_exact=True)
        for name in ('m1.txt', 'm2.txt'):
            self.assertEqual((artifact_path(menu/'docking_pending_by_model', name)).read_bytes(), (artifact_path(direct/'docking_pending_by_model', name)).read_bytes())
            self.assertEqual((artifact_path(menu/'docking_pending_by_model', name)).read_text(encoding='utf-8'), 'AAG\nGAA\n')
        self.assertIn('TXT por modelo:', printed.getvalue())
        self.assertIn('Arquivos TXT gerados: 2 modelos com candidatos pendentes.', printed.getvalue())
        self.assertIn('Peptídeos pendentes distintos: 2', printed.getvalue())
        self.assertIn('Indicações dos modelos: 8; sequências distintas: 4', printed.getvalue())
        self.assertIn('FASTA de novas submissões:', printed.getvalue())
        self.assertEqual(file_digest(self.database), before)

    def test_backup_export_destinations_and_cancel_do_not_overwrite_results(self):
        destination = (self.root / 'backups')
        with patch('builtins.input', side_effect=['1',str(destination),'n']), redirect_stdout(StringIO()):
            backup_export(self.database)
        self.assertFalse(destination.exists())
        with patch('builtins.input', side_effect=['1',str(destination),'s']), redirect_stdout(StringIO()):
            backup_export(self.database)
        with patch('builtins.input', side_effect=['2',str(destination),'s']), redirect_stdout(StringIO()):
            backup_export(self.database)
        self.assertEqual(len(list(destination.iterdir())), 2)

    def test_sqlite_coverage_preview_and_advanced_parameters_use_existing_cli(self):
        output = (self.root / 'validation')
        values = [str(self.database),str(self.exp),'1','2','s','','3','2','-240',str(output),'s']
        with patch('builtins.input', side_effect=values), patch('sagapep.cli.main') as execute, redirect_stdout(StringIO()) as printed:
            database_validation()
        args = execute.call_args.args[0]
        self.assertEqual(args[0], 'validate-external')
        self.assertEqual(args[args.index('--expected-poses')+1], '3')
        self.assertEqual(args[args.index('--k')+1], '2')
        self.assertEqual(args[args.index('--relevance-threshold')+1], '-240.0')
        self.assertIn('Cobertura prévia: 2/4', printed.getvalue())
        self.assertFalse(output.exists())

    def test_sqlite_validation_cli_and_menu_keep_metrics_scores_figures_and_models(self):
        doc = {**self.document, 'comparable_to_training': True, 'reference_definition':'rank1',
            'target_column':'best_docking_score', 'objective':'minimize', 'comparability_evidence':'Synthetic fixture only.'}
        write_json(self.protocol_path, doc)
        menu_root, cli_root = (self.root / 'menu_validation'), (self.root / 'cli_validation')
        models_before = {p:file_digest(p) for p in ((self.root / 'models')).rglob('*') if p.is_file()}
        values = [str(self.database),str(self.exp),str(self.protocol_path),'2','s','','3','2','-240',str(menu_root),'s']
        with patch('sagapep.registry.ModelCatalog.load', side_effect=lambda m: bundle(self.root,m)), patch.object(
                ModelBundle,'predict',side_effect=AssertionError('prediction')), patch('sagapep.training.fit_surrogate',side_effect=AssertionError('training')), redirect_stdout(StringIO()):
            with patch('builtins.input', side_effect=values):
                database_validation()
            cli_main(['validate-external','--database',str(self.database),'--experiment',str(self.exp),'--protocol',str(self.protocol_path),
                '--expected-poses','3','--k','2','--relevance-threshold','-240','--output',str(cli_root)])
        menu, direct = next(menu_root.iterdir()), next(cli_root.iterdir())
        for name in ('external_validation_metrics.csv','external_validation_peptides.csv','external_validation_poses.csv'):
            pd.testing.assert_frame_equal(pd.read_csv(artifact_path(menu, name)),pd.read_csv(artifact_path(direct, name)),check_exact=True)
        for figure in (menu/'figures').glob('*.png'):
            from sagapep.artifact_names import artifact_record
            self.assertEqual(file_digest(figure),file_digest(artifact_path(direct,artifact_record(figure)['role'])))
        self.assertEqual(models_before,{p:file_digest(p) for p in models_before})

    def test_broken_cli_form_can_correct_one_field_without_resetting_the_rest(self):
        from sagapep.interactive_context import Field, form
        with patch('builtins.input',side_effect=['s','2','s']), patch('sagapep.cli.main',side_effect=[SystemExit(2),None]) as execute, redirect_stdout(StringIO()):
            form('Retry', [Field('a','Protocolo',lambda:'unchanged'),Field('b','Arquivo',iter(['first','second']).__next__)],
                lambda v:['docking-import','--protocol',v['a'],'--files',v['b']])
        self.assertEqual(execute.call_args_list[0].args[0],['docking-import','--protocol','unchanged','--files','first'])
        self.assertEqual(execute.call_args_list[1].args[0],['docking-import','--protocol','unchanged','--files','second'])


if __name__ == '__main__':
    unittest.main()
