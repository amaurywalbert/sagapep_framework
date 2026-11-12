"""Additional model lists reuse global pending eligibility and leave original artifacts intact."""
from sagapep.artifact_names import artifact_path
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

from sagapep.artifacts import file_digest, write_json
from sagapep.cli import main
from sagapep.docking_repository import DockingRepository, protocol_document
from sagapep.docking_services import plan_docking
from sagapep.external_import import read_csv
from test_docking_repository import protocol
from test_hpepdock_import import FIXTURE, package


class PendingByModelTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.database = artifact_path(self.root, 'registry.sqlite')
        self.experiment = (self.root / 'experiment')
        self.experiment.mkdir()
        self.document = protocol()
        self.protocol_path = artifact_path(self.root, 'protocol.json')
        write_json(self.protocol_path, self.document)
        self.models = ['m_alpha', 'm_beta', 'm_empty', 'm_without_top']
        entries = [('m_alpha', 2, 'GAA'), ('m_beta', 3, 'AAG'), ('m_alpha', 1, 'AAG'),
                   ('m_alpha', 6, 'CAA'), ('m_beta', 1, 'GAA'), ('m_alpha', 4, 'AAC'),
                   ('m_alpha', 3, 'PYRYFRYFPF'), ('m_beta', 2, 'AAC'), ('m_alpha', 5, 'ACA'),
                   ('m_empty', 3, 'CAA'), ('m_empty', 1, 'PYRYFRYFPF'), ('m_empty', 2, 'ACA')]
        self.write_experiment(self.models, entries)
        with DockingRepository(self.database) as repo:
            repo.import_file(package(artifact_path(self.root, 'available.tar.gz')), self.document)
            other = {**self.document, 'target_name': 'different synthetic target'}
            source = package(artifact_path(self.root, 'other.tar.gz'), FIXTURE.replace('PYRYFRYFPF', 'AAC').replace('PYRYFRYFGF', 'ACG'), job='other')
            repo.import_file(source, other)
            repo.register_submissions(['ACA'], self.document, status='SUBMITTED', reason='Synthetic submitted fixture.')
            repo.register_submissions(['CAA'], self.document, status='REVIEW_REQUIRED', reason='Synthetic review fixture.')

    def write_experiment(self, models, entries):
        write_json(artifact_path(self.experiment, 'experiment.json'), {'experiment_id': 'export_fixture',
            'model_ids': models, 'created_at': '2026-10-21T00:00:00+00:00'})
        pd.DataFrame([{'model_id': model, 'peptide': peptide, 'rank': rank,
                       'predicted_score': -100. + rank} for model, rank, peptide in entries],
                     columns=['model_id', 'peptide', 'rank', 'predicted_score']).to_csv(
                         artifact_path(self.experiment, 'top10_by_model.csv'), index=False)

    def plan(self, database=None):
        return plan_docking(self.experiment, database or self.database, self.document, (self.root / 'plans'))

    def read_exports(self, result):
        output = result['output_dir']
        manifest = json.loads((artifact_path(output, 'docking_plan_manifest.json')).read_text(encoding='utf-8'))
        return {item['model_id']: (artifact_path(output, item['path'])).read_text(encoding='utf-8').splitlines()
                for item in manifest['pending_by_model']}

    def test_only_pending_models_have_nonempty_plain_utf8_txt_in_rank_order(self):
        result = self.plan()
        exports = self.read_exports(result)
        self.assertEqual(exports, {'m_alpha': ['AAG', 'GAA', 'AAC'], 'm_beta': ['GAA', 'AAC', 'AAG']})
        paths = list(((result['output_dir'] / 'docking_pending_by_model')).glob('*.txt'))
        self.assertEqual(len(paths), 2)
        for path in paths:
            data = path.read_bytes()
            self.assertTrue(data)
            text = data.decode('utf-8')
            self.assertNotIn(b'\xef\xbb\xbf', data)
            self.assertTrue(all(re.fullmatch('[ACDEFGHIKLMNPQRSTVWY]+', line) for line in text.splitlines()))
            self.assertEqual(len(text.splitlines()), len(set(text.splitlines())))
            self.assertNotIn('\r', text)
            self.assertEqual(data, b''.join(line.encode('ascii') + b'\n' for line in exports[next(item['model_id'] for item in result['pending_by_model'] if (result['output_dir']/item['path']) == path)]))

    def test_only_existing_global_pending_set_is_exported_and_fasta_stays_unique(self):
        result = self.plan()
        output = result['output_dir']
        plan = read_csv(artifact_path(output, 'docking_plan.csv')).set_index('peptide')
        self.assertEqual(plan.status.to_dict(), {'GAA': 'NEW', 'AAG': 'NEW', 'CAA': 'REVIEW_REQUIRED',
                         'AAC': 'OTHER_PROTOCOL', 'PYRYFRYFPF': 'AVAILABLE', 'ACA': 'SUBMITTED'})
        self.assertEqual(read_csv(artifact_path(output, 'docking_pending.csv')).peptide.tolist(), ['GAA', 'AAG', 'AAC'])
        self.assertEqual(read_csv(artifact_path(output, 'docking_available.csv')).peptide.tolist(), ['PYRYFRYFPF'])
        exports = self.read_exports(result)
        self.assertIn('AAG', exports['m_alpha'])
        self.assertIn('AAG', exports['m_beta'])
        for values in exports.values():
            self.assertFalse(set(values) & {'PYRYFRYFPF', 'ACA', 'CAA'})
        fingerprint = protocol_document(self.document)[1]
        expected = ''.join(f'>candidate_{index} experiment=export_fixture models={models} protocol={fingerprint}\n{peptide}\n'
            for index, (peptide, models) in enumerate([('GAA', 'm_alpha;m_beta'), ('AAG', 'm_beta;m_alpha'), ('AAC', 'm_alpha;m_beta')], 1))
        self.assertEqual((artifact_path(output, 'docking_pending.fasta')).read_text(encoding='utf-8'), expected)

    def test_manifest_hashes_model_counts_and_report_table_are_correct(self):
        result = self.plan()
        output = result['output_dir']
        manifest = json.loads((artifact_path(output, 'docking_plan_manifest.json')).read_text(encoding='utf-8'))
        self.assertTrue({'created_at', 'origins', 'protocol', 'database', 'files'} <= set(manifest))
        self.assertEqual(len(manifest['origins']), 12)
        self.assertEqual(manifest['protocol'], self.document)
        self.assertEqual(manifest['pending_by_model'], result['pending_by_model'])
        self.assertEqual(result['pending_count'], 3)
        expected = {'m_alpha': 3, 'm_beta': 3}
        self.assertEqual({item['model_id'] for item in manifest['pending_by_model']}, set(expected))
        report = (artifact_path(output, 'docking_plan_report.md')).read_text(encoding='utf-8')
        for item in manifest['pending_by_model']:
            self.assertEqual(item['n_sequences'], expected[item['model_id']])
            self.assertEqual(item['sha256'], file_digest(artifact_path(output, item['path'])))
            self.assertEqual(manifest['files'][item['path']], item['sha256'])
            self.assertIn(f"| {item['model_id']} | {item['n_sequences']} | `{item['path']}` |", report)
        for name, digest in manifest['files'].items():
            self.assertEqual(file_digest(artifact_path(output, name)), digest)
        self.assertNotIn('m_empty.txt', report)
        self.assertNotIn('m_without_top.txt', report)
        self.assertIn('use docking_pending.fasta', report)

    def test_planning_preserves_database_and_original_experiment_bytes(self):
        before = {path: file_digest(path) for path in [self.database, *self.experiment.iterdir()]}
        self.plan()
        self.assertEqual(before, {path: file_digest(path) for path in before})

    def test_safe_case_insensitive_collision_free_names_are_deterministic(self):
        models = ['BR_AAL', 'RF_AAC', 'a/b', 'a\\b', 'A_B', 'CON', '_CON', '..',
                  'model', 'NUL.txt', 'á', 'x' * 300, 'bad`name|model\nx']
        self.write_experiment(models, [(model, 2, 'GAA') for model in models] + [(model, 1, 'AAG') for model in models])
        first, second = self.plan(), self.plan()
        self.assertEqual([{k:v for k,v in r.items() if k!='path'} for r in first['pending_by_model']],
                         [{k:v for k,v in r.items() if k!='path'} for r in second['pending_by_model']])
        self.assertNotEqual([r['path'] for r in first['pending_by_model']],[r['path'] for r in second['pending_by_model']])
        paths = [item['path'] for item in first['pending_by_model']]
        self.assertEqual(len(paths), len(set(path.casefold() for path in paths)))
        for item in first['pending_by_model']:
            path = artifact_path(first['output_dir'], item['path'])
            self.assertEqual(path.parent, (first['output_dir'] / 'docking_pending_by_model'))
            self.assertRegex(path.name, r'^[A-Za-z0-9_-]+\.txt$')
            self.assertNotIn(path.stem.upper(), {'CON', 'PRN', 'AUX', 'NUL'})
            self.assertLess(len(path.name), 160)
            self.assertEqual(path.read_text(encoding='utf-8'), 'AAG\nGAA\n')
        self.assertTrue(any('__pendentes_modelo__BR_AAL-' in p for p in paths))

    def test_no_pending_candidates_produces_no_txt_or_directory(self):
        self.write_experiment(self.models, [(model, 1, 'PYRYFRYFPF') for model in self.models])
        result = self.plan()
        self.assertEqual(result['pending_count'], 0)
        self.assertEqual(result['pending_by_model'], [])
        self.assertEqual(self.read_exports(result), {})
        self.assertFalse(((result['output_dir'] / 'docking_pending_by_model')).exists())
        manifest = json.loads((artifact_path(result['output_dir'], 'docking_plan_manifest.json')).read_text(encoding='utf-8'))
        self.assertFalse(any(name.endswith('.txt') for name in manifest['files']))
        self.assertIn('Nenhum modelo possui peptídeos pendentes de docking.', result['report'].read_text(encoding='utf-8'))
        self.assertEqual((artifact_path(result['output_dir'], 'docking_pending.fasta')).read_bytes(), b'')

    def test_exactly_one_pending_model_creates_only_its_txt(self):
        self.write_experiment(self.models, [('m_alpha', 2, 'GAA'), ('m_alpha', 1, 'AAG'),
                                          ('m_beta', 1, 'PYRYFRYFPF'), ('m_empty', 1, 'ACA')])
        result = self.plan()
        self.assertEqual(self.read_exports(result), {'m_alpha': ['AAG', 'GAA']})
        self.assertEqual(list((result['output_dir'] / 'docking_pending_by_model').iterdir()), [result['output_dir']/result['pending_by_model'][0]['path']])

    def test_rerun_in_same_output_root_leaves_history_and_no_obsolete_txt(self):
        first = self.plan()
        historical = {p: file_digest(p) for p in first['output_dir'].rglob('*') if p.is_file()}
        self.write_experiment(self.models, [('m_beta', 1, 'AAG')])
        second = self.plan()
        self.assertNotEqual(first['output_dir'], second['output_dir'])
        self.assertEqual(self.read_exports(second), {'m_beta': ['AAG']})
        self.assertEqual(list((second['output_dir'] / 'docking_pending_by_model').iterdir()), [second['output_dir']/second['pending_by_model'][0]['path']])
        self.assertEqual(historical, {p: file_digest(p) for p in historical})

    def test_cli_without_pending_candidates_reports_zero_exports_and_no_directory(self):
        self.write_experiment(self.models, [(model, 1, 'PYRYFRYFPF') for model in self.models])
        with redirect_stdout(StringIO()) as output:
            main(['docking-plan', '--experiment', str(self.experiment), '--database', str(self.database),
                  '--protocol', str(self.protocol_path), '--output', str((self.root / 'cli_empty'))])
        directory = next(((self.root / 'cli_empty')).iterdir())
        self.assertFalse(((directory / 'docking_pending_by_model')).exists())
        self.assertIn('Arquivos TXT gerados: 0', output.getvalue())
        self.assertIn('Nenhum modelo possui peptídeos pendentes de docking.', output.getvalue())
        self.assertIn('Não foi necessário gerar arquivos TXT.', output.getvalue())
        self.assertNotIn('TXT por modelo:', output.getvalue())

    def test_missing_database_is_not_created_and_cli_outputs_the_additional_lists(self):
        missing = artifact_path(self.root, 'missing.sqlite')
        with redirect_stdout(StringIO()) as output:
            main(['docking-plan', '--experiment', str(self.experiment), '--database', str(missing),
                  '--protocol', str(self.protocol_path), '--output', str((self.root / 'cli_plans'))])
        self.assertFalse(missing.exists())
        directory = next(((self.root / 'cli_plans')).iterdir())
        self.assertEqual(len(list(((directory / 'docking_pending_by_model')).glob('*.txt'))), 3)
        self.assertIn('Arquivos TXT gerados: 3 modelos com candidatos pendentes.', output.getvalue())
        self.assertIn('Peptídeos pendentes distintos: 6', output.getvalue())
        self.assertIn('FASTA de novas submissões:', output.getvalue())
        self.assertIn('TXT por modelo:', output.getvalue())
        self.assertNotIn('m_without_top:', output.getvalue())


if __name__ == '__main__':
    unittest.main()
