"""Usable protocol defaults without inferred scientific equivalence or SQLite writes."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from sagapep.artifacts import file_digest, write_json
from sagapep.docking_repository import DockingRepository, protocol_document
from sagapep.interactive_context import Back, ExitMenu, choose_protocol, run_cli
from sagapep.interactive_docking import import_results
from sagapep.interactive_protocols import builtin_protocol, preference_path, save_default
from test_docking_repository import protocol
from test_hpepdock_import import package


class ProtocolSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.database = self.root / 'banco com espaços.sqlite'

    def choose(self, answers, **kwargs):
        with patch('builtins.input', side_effect=answers), redirect_stdout(StringIO()) as output:
            selected = choose_protocol(self.database, **kwargs)
        return selected, output.getvalue()

    def register(self, document=None):
        with DockingRepository(self.database) as repo:
            return repo.protocol(document or protocol(), create=True)

    def test_empty_database_offers_builtin_on_enter_without_any_write(self):
        chosen, output = self.choose(['', ''])
        self.assertEqual(chosen.document, {'method': 'HPEPDOCK', 'scoring_function': 'ITScore',
            'target_name': '6LZG:B', 'receptor_pdb_id': '6LZG', 'receptor_chain': 'B',
            'binding_site': '455:B, 486:B, 493:B, 501:B, 505:B', 'verification_status': 'UNVERIFIED'})
        self.assertEqual(protocol_document(chosen.document)[2:], ('campaign:', 'UNVERIFIED'))
        self.assertIn('Nenhum protocolo cadastrado', output)
        self.assertIn('Padrão inicial: P', output)
        for text in ('6LZG:B', '455:B, 486:B, 493:B, 501:B, 505:B'):
            self.assertIn(text, output)
            self.assertIn(text, str(chosen))
        self.assertFalse(self.database.exists())
        self.assertFalse(preference_path(self.database).exists())

    def test_declared_default_has_new_identity_and_preserves_saved_legacy_definition(self):
        legacy = {'method': 'HPEPDOCK', 'scoring_function': 'ITScore',
                  'verification_status': 'UNVERIFIED', 'campaign_id': 'legacy campaign'}
        old = self.register(legacy)
        save_default(self.database, old)
        declared = builtin_protocol('legacy campaign')
        new = self.register(declared)
        self.assertNotEqual(old['protocol_id'], new['protocol_id'])
        self.assertNotEqual(old['protocol_fingerprint'], new['protocol_fingerprint'])
        for field, changed in [('receptor_chain', 'A'), ('binding_site', '455:B, 486:B, 493:B, 501:B')]:
            self.assertNotEqual(protocol_document(declared)[1], protocol_document({**declared, field: changed})[1])
        before = file_digest(self.database)
        preference_before = file_digest(preference_path(self.database))
        chosen, _ = self.choose([''])
        self.assertEqual(chosen.document, legacy)
        explicit, _ = self.choose(['P', 'legacy campaign'])
        self.assertEqual(explicit.document, declared)
        with DockingRepository(self.database, readonly=True) as repo:
            self.assertEqual(json.loads(repo.protocol(legacy)['parameters_json']), legacy)
        self.assertEqual(file_digest(self.database), before)
        self.assertEqual(file_digest(preference_path(self.database)), preference_before)

    def test_list_preserves_exact_stored_definition_and_does_not_pick_it_by_count(self):
        document = protocol()
        self.register(document)
        before = file_digest(self.database)
        chosen, output = self.choose(['1'])
        self.assertEqual(chosen.document, document)
        self.assertIn('Protocolos cadastrados no banco', output)
        for text in ('ID | Alvo | Método | Pontuação | Verificação | Escopo/campanha | Padrão',
                     'synthetic target', 'VERIFIED', 'global'):
            self.assertIn(text, output)
        builtin, _ = self.choose(['', 'campanha própria'])
        self.assertEqual(builtin.document, builtin_protocol('campanha própria'))
        self.assertEqual(file_digest(self.database), before)
        self.assertFalse(preference_path(self.database).exists())

    def test_save_confirmed_default_and_reopen_reuses_complete_document(self):
        self.register()
        document = protocol(target_note='second protocol with all original fields')
        row = self.register(document)
        before = file_digest(self.database)
        chosen, output = self.choose(['D 2', 's', ''])
        self.assertEqual(chosen.document, document)
        self.assertIn('Padrão salvo em', output)
        self.assertEqual(json.loads(preference_path(self.database).read_text(encoding='utf-8')),
                         {'version': 1, 'protocol_id': row['protocol_id'],
                          'protocol_fingerprint': row['protocol_fingerprint'], 'scope': row['scope']})
        reopened, output = self.choose([''])
        self.assertEqual(reopened.document, document)
        self.assertIn('Padrão escolhido pelo usuário: ID 2', output)
        self.assertEqual(file_digest(self.database), before)
        self.assertEqual(list(self.root.glob('*.tmp')), [])

    def test_cancel_default_change_leaves_previous_preference_and_database_intact(self):
        first = self.register()
        self.register(protocol(target_note='other'))
        save_default(self.database, first)
        before = file_digest(self.database)
        preference_before = file_digest(preference_path(self.database))
        chosen, output = self.choose(['d 2', '', ''])
        self.assertEqual(chosen.document, protocol())
        self.assertIn('Alteração do padrão cancelada', output)
        self.assertEqual(file_digest(preference_path(self.database)), preference_before)
        self.assertEqual(file_digest(self.database), before)

    def test_invalid_id_and_json_retry_only_this_field_and_list_help_work(self):
        self.register()
        bad = self.root / 'protocolo inválido.json'
        write_json(bad, ['not an object'])
        chosen, output = self.choose(['999', 'D 999', str(bad), '?', 'l', '1'])
        self.assertEqual(chosen.document, protocol())
        self.assertIn('ID não cadastrado', output)
        self.assertIn('JSON de protocolo inválido', output)
        self.assertIn('D ID salva somente a preferência', output)
        self.assertNotIn('Arquivo não encontrado', output)
        self.assertFalse(preference_path(self.database).exists())

    def test_manual_quoted_json_with_spaces_keeps_all_fields(self):
        path = self.root / 'protocolo existente.json'
        document = protocol()
        write_json(path, document)
        chosen, _ = self.choose([f'"{path}"'])
        self.assertEqual(chosen.document, document)
        self.assertEqual(chosen.path, path)
        self.assertFalse(self.database.exists())

    def test_stale_or_corrupt_preference_never_silently_changes_the_protocol(self):
        row = self.register()
        for field, changed in [('protocol_id', 999), ('protocol_fingerprint', 'mismatch'), ('scope', 'campaign:other')]:
            with self.subTest(field=field):
                save_default(self.database, row)
                path = preference_path(self.database)
                saved = json.loads(path.read_text(encoding='utf-8'))
                saved[field] = changed
                write_json(path, saved)
                before = file_digest(path)
                chosen, output = self.choose(['', '1'])
                self.assertEqual(chosen.document, protocol())
                self.assertIn('Nenhum padrão ativo', output)
                self.assertIn('Escolha explicitamente', output)
                self.assertEqual(file_digest(path), before)
        preference_path(self.database).write_text('{invalid', encoding='utf-8')
        chosen, output = self.choose(['', 'P', ''])
        self.assertEqual(chosen.document, builtin_protocol())
        self.assertIn('Padrão salvo indisponível', output)

    def test_optional_empty_never_applies_a_default_or_invents_comparability(self):
        row = self.register()
        save_default(self.database, row)
        for answer in ('', 'n'):
            chosen, _ = self.choose([answer], optional=True)
            self.assertIsNone(chosen)
        chosen, _ = self.choose(['P', 'declared campaign'], optional=True)
        self.assertEqual(chosen.document, builtin_protocol('declared campaign'))
        self.database.write_bytes(b'invalid sqlite database')
        chosen, output = self.choose([''], optional=True)
        self.assertIsNone(chosen)
        self.assertIn('Não foi possível listar protocolos', output)

    def test_navigation_commands_do_not_create_database_or_preference(self):
        for answers, expected in [(['0'], Back), (['voltar'], Back), (['sair'], ExitMenu), (['P', 'cancelar'], Back)]:
            with self.subTest(answers=answers), self.assertRaises(expected):
                self.choose(answers)
        self.assertFalse(self.database.exists())
        self.assertFalse(preference_path(self.database).exists())

    def test_default_preferences_are_independent_for_each_database(self):
        row = self.register()
        save_default(self.database, row)
        other = self.root / 'outro.sqlite'
        with patch('builtins.input', side_effect=['', '']), redirect_stdout(StringIO()):
            chosen = choose_protocol(other)
        self.assertEqual(chosen.document, builtin_protocol())
        self.assertFalse(other.exists())
        self.assertFalse(preference_path(other).exists())

    def test_confirmed_builtin_import_preserves_campaign_scopes_and_review_rules(self):
        source = package(self.root / 'retorno.tar.gz')
        chosen, _ = self.choose(['', ''])
        with redirect_stdout(StringIO()):
            self.assertTrue(run_cli(['docking-import', '--database', self.database,
                                     '--files', source, '--protocol', chosen]))
        with DockingRepository(self.database, readonly=True) as repo:
            saved = repo.protocol(chosen.document)
            self.assertEqual(saved['verification_status'], 'UNVERIFIED')
            self.assertEqual(json.loads(saved['parameters_json']), chosen.document)
            self.assertEqual(repo.reference('PYRYFRYFPF', saved), (None, 'REVIEW_REQUIRED'))
        scoped = self.root / 'scoped.sqlite'
        with DockingRepository(scoped) as repo:
            declared = builtin_protocol('campaign one')
            repo.import_file(source, declared)
            same = repo.protocol(declared)
            self.assertEqual(repo.reference('PYRYFRYFPF', same)[1], 'AVAILABLE')
            other = repo.protocol(builtin_protocol('campaign two'), create=True)
            self.assertNotEqual(same['scope'], other['scope'])
            self.assertIsNone(repo.reference('PYRYFRYFPF', other)[0])
            self.assertNotIn('comparable_to_training', json.loads(same['parameters_json']))

    def test_cancelled_import_using_builtin_does_not_register_anything(self):
        source = package(self.root / 'retorno.tar.gz')
        with patch('builtins.input', side_effect=[str(source), '', '', '', 'n', 'n']), redirect_stdout(StringIO()), patch('sagapep.cli.main') as execute:
            import_results(self.database)
        execute.assert_not_called()
        self.assertFalse(self.database.exists())
        self.assertFalse(preference_path(self.database).exists())

    def test_failed_preference_save_keeps_selection_available(self):
        self.register()
        with patch('sagapep.interactive_protocols.save_default', side_effect=PermissionError('read only folder')):
            chosen, output = self.choose(['d 1', 's', '1'])
        self.assertEqual(chosen.document, protocol())
        self.assertIn('Não foi possível salvar o padrão', output)
        self.assertFalse(preference_path(self.database).exists())


if __name__ == '__main__':
    unittest.main()
