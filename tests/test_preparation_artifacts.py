"""Menu preparation, label-free identity, named manifests and historical readers."""
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from sagapep.artifact_names import artifact_path, component, filename, publish_artifacts
from sagapep.artifacts import file_digest
from sagapep.cli import main as cli_main
from sagapep.config import DataConfig, TrainingConfig
from sagapep.data import PreparedDataset, prepare_data
from sagapep.embedding_preparation import EmbeddingPreparation, prepare_embeddings
from sagapep.ga import GAConfig
from sagapep.interactive import main as interactive_main
from sagapep.optimization import optimize, PersistedPredictor
from sagapep.registry import ModelCatalog
from sagapep.training import train_models
from test_esm2 import fake_backend, fixture_csv

ROOT = Path(__file__).resolve().parents[1]
QUIET = lambda _: None


class PreparationTests(unittest.TestCase):
    def test_unlabeled_order_duplicates_ids_and_shared_cache(self):
        with TemporaryDirectory() as tmp, fake_backend() as backend:
            root = Path(tmp)
            source = artifact_path(root, 'unlabeled.csv')
            source.write_text('id,peptide_fasta_sequence\np3,NA\np1,G\np3,NA\np2,AC\n', encoding='utf-8')
            config = DataConfig(path=str(source), dataset_id='UESB')
            before = source.read_bytes()
            options = {'cache_dir': str((root / 'cache')), 'batch_size': 2}
            first = prepare_embeddings(config, (root / 'outputs'), esm2_options=options, status=QUIET)
            self.assertEqual(first.rows.sequence.tolist(), ['NA', 'G', 'NA', 'AC'])
            self.assertEqual(first.rows.sequence_id.tolist(), ['p3', 'p1', 'p3', 'p2'])
            self.assertEqual(first.rows.matrix_position.tolist(), [0, 1, 2, 3])
            self.assertEqual(first.metadata['labeled_rows'], 0)
            self.assertEqual(first.metadata['shape'], [4, 320])
            self.assertEqual(first.rows.target.tolist(), ['', '', '', ''])
            np.testing.assert_array_equal(first.values[0], first.values[2])
            calls = len(backend.encoder.calls)
            second = prepare_embeddings(replace(config, dataset_id='LHS'), (root / 'outputs'), esm2_options=options, status=QUIET)
            self.assertNotEqual(first.directory, second.directory)
            self.assertEqual(len(backend.encoder.calls), calls)
            self.assertEqual(second.metadata['cache']['cached_unique'], 3)
            self.assertEqual(second.metadata['cache']['new_unique'], 0)
            self.assertEqual(source.read_bytes(), before)
            with self.assertRaisesRegex(ValueError, 'scores observados'):
                PreparedDataset.load(first.directory)
            # One original vector per unique sequence, not one cache per base.
            vectors = list(((root / 'cache')).glob('*/*.npz'))
            self.assertEqual(len(vectors), 3)
            shared_index = json.loads(next(((root / 'cache')).glob('*/*__manifesto__*.json')).read_text(encoding='utf-8'))
            self.assertEqual(shared_index['dataset'], ['COMPARTILHADA'])
            if hasattr(os, 'link'):
                for entry in shared_index['artifacts']:
                    directory = next(((root / 'cache')).glob('*/*__manifesto__*.json')).parent
                    self.assertEqual(file_digest(artifact_path(directory, entry['path'])), entry['sha256'])

    def test_training_consumes_persisted_matrix_without_encoder_and_ga_reuses_contract(self):
        with TemporaryDirectory() as tmp, fake_backend() as backend:
            root = Path(tmp)
            config = fixture_csv(root)
            options = {'cache_dir': str((root / 'cache')), 'batch_size': 3}
            preparation = prepare_embeddings(config, (root / 'outputs'), esm2_options=options, status=QUIET)
            dataset = PreparedDataset.load(preparation.directory)
            repeated = prepare_embeddings(config, (root / 'outputs'), esm2_options=options, status=QUIET)
            expected = preparation.for_sequences(dataset.frame.sequence)
            with patch('sagapep.esm2.ESM2Extractor.transform', side_effect=AssertionError('encoder during training')):
                np.testing.assert_array_equal(dataset.features(('esm2_vinicius',)), expected)
                trained = train_models(dataset, TrainingConfig(models=('BR',), descriptor_sets=(('esm2_vinicius',),),
                    esm2_options=options, n_splits=2, n_repeats=1), ModelCatalog((root / 'models')), root, status=QUIET)
            catalog = ModelCatalog((root / 'models'))
            report=trained['report'].read_text(encoding='utf-8')
            self.assertIn(preparation.directory.name,report)
            self.assertNotIn(repeated.directory.name,report)
            bundle = catalog.load(trained['model_ids'][0])
            self.assertEqual(bundle.metadata['representation_contract'], preparation.metadata['representation_contract'])
            np.testing.assert_allclose(bundle.estimator.named_steps['scale'].mean_, expected.mean(axis=0), rtol=1e-6)
            predictor = PersistedPredictor(bundle)
            predictor(['AA', 'AC', 'AA'])
            for i, sequence in enumerate(['AA', 'AC']):
                np.testing.assert_allclose(predictor.records[sequence]['predicted_score'], bundle.predict([sequence])[0], atol=3e-6, rtol=1e-6)
            result = optimize(dataset, catalog, root, model_ids=trained['model_ids'], runs=1,
                ga_config=GAConfig(population_size=4, tournament_size=2, generations=1), status=QUIET)
            index = json.loads((artifact_path(result['output_dir'], 'artifact_manifest.json')).read_text(encoding='utf-8'))
            self.assertEqual(index['algorithm'], ['AG-BR'])
            self.assertEqual(index['representation'], ['esm2_vinicius'])
            self.assertTrue(any('seed42' in r['path'] for r in index['artifacts']))

    def test_partial_real_labels_do_not_become_fabricated_targets(self):
        with TemporaryDirectory() as tmp, fake_backend():
            root = Path(tmp)
            source = artifact_path(root, 'partial.csv')
            source.write_text('seq,y,id\nAA,-5,a\nAC,,b\nAD,-3,c\nAA,-5,d\n', encoding='utf-8')
            config = DataConfig(path=str(source), sequence_column='seq', target_column='y')
            preparation = prepare_embeddings(config, (root / 'outputs'), esm2_options={'cache_dir': str((root / 'cache'))}, status=QUIET)
            dataset = PreparedDataset.load(preparation.directory)
            self.assertEqual(dataset.frame.sequence.tolist(), ['AA', 'AD'])
            np.testing.assert_array_equal(dataset.frame.target, [-5., -3.])
            self.assertEqual(preparation.rows.target.tolist(), ['-5', '', '-3', '-5'])

    def test_conflicting_labels_never_block_unsupervised_embeddings(self):
        with TemporaryDirectory() as tmp, fake_backend():
            root=Path(tmp);source=artifact_path(root, 'conflicting.csv')
            source.write_text('seq,y\nAA,1\nAC,2\nAA,3\n',encoding='utf-8')
            preparation=prepare_embeddings(DataConfig(path=str(source),sequence_column='seq',target_column='y'),
                (root / 'out'),esm2_options={'cache_dir':str((root / 'cache'))},status=QUIET)
            self.assertEqual(preparation.values.shape,(3,320))
            self.assertTrue(preparation.metadata['supervised_preparation_error'])
            self.assertIsNone(preparation.metadata['prepared_dataset'])
            with self.assertRaisesRegex(ValueError,'scores observados'):
                PreparedDataset.load(preparation.directory)

    def test_corrupt_matrix_and_invalid_sequences_are_rejected(self):
        with TemporaryDirectory() as tmp, fake_backend():
            root = Path(tmp)
            config = fixture_csv(root)
            preparation = prepare_embeddings(config, (root / 'output'), esm2_options={'cache_dir': str((root / 'cache'))}, status=QUIET)
            (artifact_path(preparation.directory, 'embeddings.npz')).write_bytes(b'partial')
            with self.assertRaisesRegex(ValueError, 'alterada'):
                EmbeddingPreparation.load(preparation.directory)
            source = artifact_path(root, 'invalid.csv')
            source.write_text('seq\nAX\n', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'Linha CSV 2'):
                prepare_embeddings(DataConfig(path=str(source), sequence_column='seq'), (root / 'bad'), status=QUIET)


class MenuPreparationTests(unittest.TestCase):
    def test_uesb_lhs_random_can_be_selected_from_available_sources(self):
        with TemporaryDirectory() as tmp:
            records=[]
            for base in ('UESB','LHS','Random'):
                source=artifact_path(Path(tmp), base+'.csv')
                source.write_text('peptide_fasta_sequence\nAA\nAC\n',encoding='utf-8')
                records.append({'dataset_id':base,'path':str(source),'state':'READY','rows':2})
            for i,record in enumerate(records,1):
                with patch('sagapep.dataset_builder.discover_datasets',return_value=records), patch('builtins.input',
                    side_effect=['2',str(i),'','','','','3','n','n','s','0']), patch('sagapep.cli.main') as cli, redirect_stdout(StringIO()):
                    interactive_main()
                argv=cli.call_args.args[0]
                self.assertEqual(argv[argv.index('--data')+1],record['path'])

    def test_preparation_error_allows_correcting_source_without_losing_esm_selection(self):
        with TemporaryDirectory() as tmp:
            source=artifact_path(Path(tmp), 'valid.csv')
            source.write_text('peptide_fasta_sequence\nAA\nAC\n',encoding='utf-8')
            answers=['2','missing.csv','','','','','3','n','n','s','1',str(source),'','','','','s','0']
            with patch('builtins.input',side_effect=answers), patch('sagapep.cli.main',side_effect=[SystemExit(2),None]) as cli, redirect_stdout(StringIO()):
                interactive_main()
            self.assertEqual(len(cli.call_args_list),2)
            for call in cli.call_args_list:
                argv=call.args[0]
                self.assertEqual(argv[argv.index('--representations')+1],'esm2_vinicius')
            self.assertIn(str(source),cli.call_args.args[0])
    def test_menu_two_selects_esm_and_operational_defaults_without_scores(self):
        with TemporaryDirectory() as tmp:
            source = artifact_path(Path(tmp), 'unlabeled.csv')
            source.write_text('peptide_fasta_sequence\nAA\nAC\n', encoding='utf-8')
            answers = ['2', str(source), '', '', '', '', '3', 'n', 'n', 's', '0']
            with patch('builtins.input', side_effect=answers), patch('sagapep.cli.main') as cli, redirect_stdout(StringIO()) as terminal:
                interactive_main()
            command = cli.call_args.args[0]
            self.assertEqual(command[0], 'prepare')
            self.assertEqual(command[command.index('--representations') + 1], 'esm2_vinicius')
            self.assertIn('2 sequências', terminal.getvalue())
            self.assertIn('facebook/esm2_t6_8M_UR50D', terminal.getvalue())
            self.assertIn('320', terminal.getvalue())
            options=artifact_path(Path(tmp), 'base.json')
            options.write_text(json.dumps({'training':{'esm2_options':{'local_files_only':True}}}),encoding='utf-8')
            answers=['2',str(source),'','','','','3','s','cpu','2',str((Path(tmp) / 'cache')),str((Path(tmp) / 'weights')),
                'n','s',str((Path(tmp) / 'output')),str(options),'','','','s','0']
            with patch('builtins.input',side_effect=answers),patch('sagapep.cli.main') as cli,redirect_stdout(StringIO()) as terminal:
                interactive_main()
            self.assertIn('--no-esm-local-files-only',cli.call_args.args[0])
            self.assertIn('local_files_only=False',terminal.getvalue())

    def test_menu_back_and_invalid_representation_never_execute(self):
        for selection in (['0'], ['invalid', '0']):
            answers = ['2', 'data/base_uesb.csv', '', '', '', '', *selection, '0']
            with self.subTest(selection=selection), patch('builtins.input', side_effect=answers), patch('sagapep.cli.main') as cli, redirect_stdout(StringIO()):
                interactive_main()
            cli.assert_not_called()

    def test_cli_preparation_outputs_can_be_loaded_by_train(self):
        with TemporaryDirectory() as tmp, fake_backend():
            root = Path(tmp)
            config = fixture_csv(root)
            with redirect_stdout(StringIO()):
                cli_main(['prepare', '--data', config.path, '--sequence-column', 'sequence', '--target-column', 'target',
                    '--representations', 'esm2_vinicius', '--output', str((root / 'output')), '--esm-cache-dir', str((root / 'cache')),
                    '--no-esm-local-files-only'])
                prepared = next(((root / 'output/preparations')).glob('preparation_*'))
                cli_main(['train', '--prepared', str(prepared), '--output', str((root / 'output')), '--algorithms', 'BR',
                    '--cv-splits', '2', '--cv-repeats', '1'])
            self.assertEqual(len(ModelCatalog((root / 'output/models')).entries()), 1)
            self.assertEqual(ModelCatalog((root / 'output/models')).entries()[0]['descriptors'],['esm2_vinicius'])


class ArtifactPolicyTests(unittest.TestCase):
    def test_identified_markdown_links_and_hashes_refer_to_existing_figures(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);((root / 'figures')).mkdir()
            (artifact_path(root, 'figures/plot.png')).write_bytes(b'fixture')
            original='![plot](figures/plot.png)\n[source](https://example.com/source)\n[anchor](#details)\n'
            (artifact_path(root, 'report.md')).write_text(original,encoding='utf-8')
            publish_artifacts(root,dataset='UESB',stage='analise',run_id='links')
            index=json.loads((artifact_path(root, 'artifact_manifest.json')).read_text(encoding='utf-8'))
            entry=next(e for e in index['artifacts'] if e['role']=='report.md')
            exported=artifact_path(root, entry['path']);text=exported.read_text(encoding='utf-8')
            self.assertIn('(../figures/plot.png)',text)
            self.assertIn('(https://example.com/source)',text)
            self.assertIn('(#details)',text)
            self.assertEqual((artifact_path(root, 'report.md')).read_text(encoding='utf-8'),original)
            self.assertEqual(file_digest(exported),entry['sha256'])
            self.assertEqual(file_digest(artifact_path(root, 'report.md')),entry['source_sha256'])
    def test_portable_names_disambiguate_and_record_exact_aggregate_composition(self):
        parameters = dict(dataset='LHS', algorithm='BR', representation='esm2_vinicius', stage='treinamento',
                          details='seed42-fold1', run_id='20261111T130000_abc', extension='joblib')
        name = filename(**parameters, configuration={'seed': 42})
        self.assertIn('LHS__BR__ESM2-8M__treinamento__seed42-fold1', name)
        self.assertNotEqual(name, filename(**parameters, configuration={'seed': 43}))
        self.assertNotEqual(name.casefold(), filename(**{**parameters,'dataset':'lhs'}, configuration={'seed':42}).casefold())
        self.assertLess(len(name), 180)
        for invalid in ('CON', 'A/B:C*D?', 'análise', 'x'*300):
            safe = component(invalid)
            self.assertNotIn(safe.upper(), {'CON', 'PRN', 'AUX'})
            self.assertFalse(any(c in safe for c in '/\\:*?"<>|'))
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (artifact_path(root, 'metrics.csv')).write_text('value\n1\n')
            publish_artifacts(root, dataset=['UESB','LHS'], algorithm=['BR','RF'], representation=['AAC','esm2_vinicius'],
                              stage='avaliacao', run_id='same', configuration={'seed':42})
            index = json.loads((artifact_path(root, 'artifact_manifest.json')).read_text(encoding='utf-8'))
            record = index['artifacts'][0]
            self.assertIn('MULTIBASE__MULTIALGORITMO__MULTIREPRESENTACAO', record['path'])
            self.assertEqual(index['dataset'], ['UESB','LHS'])
            self.assertEqual(file_digest(artifact_path(root, record['path'])), record['sha256'])
            before = (artifact_path(root, record['path'])).read_bytes()
            (artifact_path(root, 'metrics.csv')).write_text('value\n2\n')
            publish_artifacts(root, dataset='UESB', stage='avaliacao', run_id='new', configuration={})
            self.assertEqual((artifact_path(root, record['path'])).read_bytes(), before)

    def test_explicit_simulation_never_changes_original_files(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);(artifact_path(root, 'report.csv')).write_text('score\n1\n')
            before={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
            planned=publish_artifacts(root,dataset='UESB',stage='analise',run_id='review',dry_run=True)
            self.assertEqual(len(planned['artifacts']),1)
            self.assertEqual(before,{str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()})

    def test_child_manifest_snapshot_survives_later_shared_cache_updates(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);child=(root / 'cache');child.mkdir()
            (artifact_path(child, 'record.json')).write_text('{"version":1}',encoding='utf-8')
            publish_artifacts(child,dataset='compartilhado',stage='cache',run_id='contract')
            publish_artifacts(root,dataset='UESB',stage='pipeline',run_id='parent')
            index=json.loads((artifact_path(root, 'artifact_manifest.json')).read_text(encoding='utf-8'))
            record=index['children'][0]
            before=(artifact_path(root, record['path'])).read_bytes()
            (artifact_path(child, 'record.json')).write_text('{"version":2}',encoding='utf-8')
            publish_artifacts(child,dataset='compartilhado',stage='cache',run_id='contract')
            self.assertEqual((artifact_path(root, record['path'])).read_bytes(),before)
            self.assertEqual(file_digest(artifact_path(root, record['path'])),record['sha256'])

    def test_resolver_reads_new_only_and_historical_model_and_dataset_artifacts(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            config = fixture_csv(root)
            dataset = prepare_data(config, (root / 'datasets'), (('AAC',),))
            catalog = ModelCatalog((root / 'models'))
            trained = train_models(dataset, TrainingConfig(models=('BR',), descriptor_sets=(('AAC',),),
                n_splits=2,n_repeats=1), catalog, root, status=QUIET)
            model_id = trained['model_ids'][0]
            expected = catalog.load(model_id).predict(['AA','AC'])
            for role in ('metadata.json','model.joblib'):
                self.assertFalse((catalog.root / model_id).joinpath(role).exists())
                self.assertTrue(artifact_path(catalog.root / model_id, role).exists())
            self.assertFalse(dataset.directory.joinpath('dataset.json').exists())
            self.assertFalse(dataset.directory.joinpath('cleaned_data.csv').exists())
            self.assertEqual(len(catalog.entries()),1)
            np.testing.assert_array_equal(catalog.load(model_id).predict(['AA','AC']), expected)
            self.assertEqual(len(PreparedDataset.load(dataset.directory).frame),12)
            result=optimize(dataset,catalog,root,model_ids=[model_id],runs=1,
                ga_config=GAConfig(population_size=4,tournament_size=2,generations=1),status=QUIET)
            from sagapep.external_discovery import REQUIRED_ARTIFACTS,find_experiments
            from sagapep.interactive_context import discover_experiments
            directory=result['output_dir']
            evaluations=pd.read_csv(artifact_path(directory, 'ga_evaluations.csv'),keep_default_na=False)
            for role in REQUIRED_ARTIFACTS:
                self.assertFalse(directory.joinpath(role).exists())
                self.assertTrue(artifact_path(directory, role).exists())
            requested=pd.DataFrame({'peptide':[evaluations.peptide.iloc[0]]})
            self.assertEqual(find_experiments(requested,root),[directory.resolve()])
            self.assertEqual([r['path'] for r in discover_experiments([root])],[str(directory.resolve())])
            # Old directories without any new index still load by their original paths.
            legacy=(root / 'legacy');legacy.mkdir()
            (artifact_path(legacy, 'original.txt')).write_text('historical')
            self.assertEqual(artifact_path(legacy,'original.txt').read_text(),'historical')

    def test_gitignore_preserves_sources_fixtures_and_reference_data(self):
        ignored=['analises/new/metrics.csv','analise/new/output.npz','análise/report.pdf',
                 'storage/esm2_weights/model.safetensors','storage/esm2_embeddings/cache.npz','results/trial/model.joblib','.env.local']
        kept=['src/sagapep/esm2.py','tests/test_preparation_artifacts.py','examples/esm2_quick.json',
              'data/base_uesb.csv','examples/hpepdock/README.md','scripts/analysis/scripts_baseline/analisar_resultados.py','.env.example']
        result=subprocess.run(['git','check-ignore','--no-index','-z','--stdin'],input=('\0'.join(ignored+kept)+'\0').encode('utf-8'),
                              capture_output=True,cwd=ROOT)
        self.assertEqual(set(result.stdout.decode('utf-8').strip('\0').split('\0')),set(ignored))


if __name__ == '__main__':
    unittest.main()
