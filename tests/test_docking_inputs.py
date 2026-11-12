"""Directory discovery and batch import reuse existing per-file persistence contracts."""
from sagapep.artifact_names import artifact_path
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from unittest.mock import patch

from sagapep.artifacts import file_digest, write_json
from sagapep.cli import main
from sagapep.docking_inputs import expand_docking_inputs, supported_docking_file
from sagapep.docking_repository import DockingRepository
from sagapep.interactive import _external_files
from sagapep.interactive_docking import import_results
from test_docking_repository import protocol
from test_hpepdock_import import package


class DockingDirectoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.inputs = (self.root / 'retornos com espaços')
        self.inputs.mkdir()
        self.database = artifact_path(self.root, 'registry.sqlite')
        self.protocol = artifact_path(self.root, 'protocol.json')
        write_json(self.protocol, protocol())

    def tearDown(self):
        self.temp.cleanup()

    def test_recognized_formats_match_the_existing_parser(self):
        for name in ('one.tar.gz', 'two.tar(1).gz', 'UPPER.TAR.GZ', 'results.out', 'poses.csv', 'score.pdb'):
            self.assertTrue(supported_docking_file(name), name)
        for name in ('protocol.json', 'readme.txt', 'input.fasta', 'unsupported.tgz', 'file.gz', 'archive.tar.gz.log'):
            self.assertFalse(supported_docking_file(name), name)

    def test_recursive_selection_is_sorted_and_ignores_unrelated_files(self):
        nested = self.inputs / 'subpasta'
        nested.mkdir()
        for directory, name in [(nested,'b.out'), (self.inputs,'a.tar.gz'), (nested,'a.csv'),
                                (self.inputs,'protocol.json'), (nested,'readme.txt')]:
            (artifact_path(directory, name)).write_text('discovery fixture',encoding='utf-8')
        actual = expand_docking_inputs([self.inputs])
        expected = [self.inputs/'a.tar.gz', artifact_path(nested, 'a.csv'), nested/'b.out']
        self.assertEqual(actual,[p.resolve() for p in expected])

    def test_overlapping_inputs_do_not_repeat_the_same_path(self):
        nested = self.inputs/'nested'
        nested.mkdir()
        first, second = self.inputs/'one.out', artifact_path(nested, 'two.csv')
        first.write_text('fixture',encoding='utf-8')
        second.write_text('fixture',encoding='utf-8')
        actual=expand_docking_inputs([first,self.inputs,nested,second])
        self.assertEqual(actual,[first.resolve(),second.resolve()])

    def test_empty_or_missing_input_is_rejected_before_database_creation(self):
        for path in (self.inputs,(self.root / 'missing')):
            with self.subTest(path=path), redirect_stderr(StringIO()), self.assertRaises(SystemExit) as error:
                main(['docking-import','--database',str(self.database),'--protocol',str(self.protocol),'--files',str(path)])
            self.assertEqual(error.exception.code,2)
            self.assertFalse(self.database.exists())

    def test_directory_links_do_not_import_outside_files(self):
        outside=(self.root / 'outside')
        outside.mkdir()
        (outside/'outside.out').write_text('outside',encoding='utf-8')
        own=self.inputs/'own.out'
        own.write_text('inside',encoding='utf-8')
        try:
            os.symlink(outside,self.inputs/'linked',target_is_directory=True)
            os.symlink(outside/'outside.out',self.inputs/'linked.out')
        except OSError as error:
            self.skipTest(f'Filesystem does not permit symbolic links: {error}')
        self.assertEqual(expand_docking_inputs([self.inputs]),[own.resolve()])

    def test_cli_imports_all_packages_and_reimport_is_idempotent(self):
        nested=self.inputs/'nested'
        nested.mkdir()
        first=package(self.inputs/'one.tar.gz',job='one')
        second=package(nested/'two.tar.gz',job='two')
        before={p:file_digest(p) for p in (first,second)}
        command=['docking-import','--database',str(self.database),'--protocol',str(self.protocol),'--files',str(self.inputs)]
        with redirect_stdout(StringIO()) as output:
            main(command)
        self.assertEqual(len(output.getvalue().splitlines()),2)
        with DockingRepository(self.database,readonly=True) as repo:
            counts=repo.counts()
            self.assertEqual((counts['peptides'],counts['docking_evaluations'],counts['docking_poses']),(2,4,12))
        with redirect_stdout(StringIO()) as output:
            main(command)
        self.assertTrue(all(json.loads(line)['status']=='DUPLICATE' for line in output.getvalue().splitlines()))
        with DockingRepository(self.database,readonly=True) as repo:
            for name in ('peptides','docking_evaluations','docking_poses'):
                self.assertEqual(repo.counts()[name],counts[name])
        self.assertEqual(before,{p:file_digest(p) for p in before})

    def test_menu_accepts_a_quoted_directory_and_shows_the_expanded_files(self):
        one=package(self.inputs/'one.tar.gz',job='one')
        two=package(self.inputs/'two.tar.gz',job='two')
        values=[f'"{self.inputs}"','n',str(self.protocol),'n','s']
        with patch('builtins.input',side_effect=values),redirect_stdout(StringIO()) as output:
            import_results(self.database)
        self.assertIn('Quantidade de arquivos: 2',output.getvalue())
        for path in (one,two):
            self.assertIn(str(path.resolve()),output.getvalue())
        with DockingRepository(self.database,readonly=True) as repo:
            self.assertEqual(repo.counts()['docking_poses'],12)

    def test_cancelled_directory_import_does_not_create_database_or_change_files(self):
        path=package(self.inputs/'one.tar.gz')
        before=file_digest(path)
        with patch('builtins.input',side_effect=[str(self.inputs),'n',str(self.protocol),'n','n']),redirect_stdout(StringIO()):
            import_results(self.database)
        self.assertFalse(self.database.exists())
        self.assertEqual(file_digest(path),before)

    def test_empty_directory_can_be_corrected_without_losing_selected_files(self):
        first=package(self.inputs/'one.tar.gz',job='one')
        second=package(self.inputs/'two.tar.gz',job='two')
        empty=(self.root / 'empty')
        empty.mkdir()
        with patch('builtins.input',side_effect=[str(first),'s',str(empty),str(second),'n']),redirect_stdout(StringIO()) as output:
            selected=_external_files(allow_directories=True)
        self.assertEqual(selected,[first.resolve(),second.resolve()])
        self.assertIn('Nenhum arquivo de docking compatível',output.getvalue())


if __name__=='__main__':
    unittest.main()
