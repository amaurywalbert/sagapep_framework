"""Large-cache indexing and visible GA progress preserve scientific work."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, enumerate as threads
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from sagapep import artifact_names as names
from sagapep.artifacts import digest, file_digest
from sagapep.ga import GAConfig, GeneticAlgorithm
from sagapep.optimization_progress import OptimizationProgress


class NoLinearMembership(list):
    def __contains__(self, value):
        raise AssertionError('Historical paths must use a set, not a linear list search')


class CachePublicationTests(unittest.TestCase):
    def test_historical_membership_uses_set_in_resolution_and_full_seal(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);old=root/'historical.txt';old.write_bytes(b'original')
            names.begin_artifacts(root,dataset='COMPARTILHADA',stage='cache',run_id='r')
            data=names._scope(root)[2]
            data['legacy_paths']=NoLinearMembership(['historical.txt', *[f'old_{i}.npz' for i in range(10000)]])
            names._save_index(names.manifest_path(root),data)
            path=names.artifact_path(root,'new.csv',write=True);path.write_bytes(b'new')
            names.publish_artifacts(root,dataset='COMPARTILHADA',stage='cache')
            self.assertEqual(old.read_bytes(),b'original')
            self.assertEqual(names.artifact_path(root,'historical.txt'),old)

    def test_vector_batch_commits_once_and_cache_hits_do_not_rewrite_index(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);identity={'checkpoint':'fixture','seed':42}
            names.begin_artifacts(root,dataset='COMPARTILHADA',stage='cache',run_id=digest(identity),configuration=identity)
            keys=[digest({'sequence':i}) for i in range(20)]
            with patch.object(names,'_save_index',wraps=names._save_index) as save,patch.object(Path,'rglob',side_effect=AssertionError('batch must not scan cache')):
                for key in keys:
                    names.cache_vector_path(root,key,identity).write_bytes(key.encode())
                self.assertEqual(save.call_count,0)
                names.publish_artifacts(root,dataset='COMPARTILHADA',stage='cache',files=[k+'.npz' for k in keys])
                self.assertEqual(save.call_count,1)
                before=names.manifest_path(root).read_bytes()
                names.publish_artifacts(root,dataset='COMPARTILHADA',stage='cache',files=[k+'.npz' for k in keys])
                self.assertEqual(save.call_count,1)
                self.assertEqual(names.manifest_path(root).read_bytes(),before)
            records=json.loads(before)['artifacts']
            self.assertEqual(len(records),20)
            self.assertTrue(all(r['sha256']==file_digest(root/r['path']) for r in records))

    def test_selected_publication_does_not_rehash_or_bless_unrelated_corruption(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);names.begin_artifacts(root,dataset='UESB',stage='preparacao',run_id='r')
            first=names.artifact_path(root,'first.csv',write=True);first.write_bytes(b'first')
            second=names.artifact_path(root,'second.csv',write=True);second.write_bytes(b'second')
            names.publish_artifacts(root,dataset='UESB',stage='preparacao')
            second.write_bytes(b'changed')
            source={'role':'fixture','path':str(first)}
            with patch.object(Path,'rglob',side_effect=AssertionError('targeted publish must not scan')):
                names.publish_artifacts(root,dataset='UESB',stage='preparacao',files=[first],inputs=iter([source]))
            self.assertEqual(json.loads(names.manifest_path(root).read_text())['inputs'],[source])
            with self.assertRaisesRegex(ValueError,'Integridade'):
                names.artifact_path(root,'second.csv')

    def test_written_vector_is_recovered_after_process_stops_before_batch_commit(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);key=digest('fixture');identity={'checkpoint':'fixture'}
            path=names.cache_vector_path(root,key,identity);path.write_bytes(b'completed-vector')
            self.assertEqual(json.loads(names.manifest_path(root).read_text())['artifacts'],[])
            names._context_cache.clear();names._negative_scopes.clear();names._no_local_index.clear()
            names._resolution_indexes.clear();names._dirty_indexes.clear()
            self.assertEqual(names.cache_vector_path(root,key,identity),path)
            names.publish_artifacts(root,dataset='COMPARTILHADA',stage='cache',files=[key+'.npz'])
            self.assertEqual(names.artifact_path(root,key+'.npz'),path)
            self.assertTrue(names.audit_artifacts(root)['ok'])

    def test_canonical_only_leaves_old_cache_bytes_and_layout_unchanged(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);path=root/'old.npz';path.write_bytes(b'old')
            result=names.publish_artifacts(root,dataset='COMPARTILHADA',stage='cache',files=['old.npz'],canonical_only=True)
            self.assertIsNone(result)
            self.assertEqual(list(root.iterdir()),[path])
            self.assertEqual(path.read_bytes(),b'old')

    def test_targeted_reference_refreshes_parent_without_mutating_child_index(self):
        with TemporaryDirectory() as tmp:
            parent=Path(tmp);child=parent/'training'
            names.begin_artifacts(parent,dataset='UESB',stage='pipeline',run_id='r')
            names.begin_artifacts(child,dataset='UESB',stage='treinamento',run_id='r')
            path=names.artifact_path(child,'metrics.csv',write=True);path.write_bytes(b'first')
            names.publish_artifacts(child,dataset='UESB',stage='treinamento')
            names.link_artifact(parent,'metrics.csv',path)
            path.write_bytes(b'second')
            names.publish_artifacts(child,dataset='UESB',stage='treinamento',files=['metrics.csv'])
            before=names.manifest_path(child).read_bytes()
            names.publish_artifacts(parent,dataset='UESB',stage='pipeline',files=['metrics.csv'])
            self.assertEqual(names.artifact_path(parent,'metrics.csv'),path)
            self.assertEqual(names.manifest_path(child).read_bytes(),before)
            self.assertEqual(len(list(parent.rglob('*.csv'))),1)


class OptimizationProgressTests(unittest.TestCase):
    def test_heartbeat_is_visible_during_initial_evaluation_and_stops_on_interrupt(self):
        messages=[];heard=Event()
        def status(text):
            messages.append(text)
            if 'população inicial ainda em avaliação' in text and 'cache' in text:
                heard.set()
        before={t.ident for t in threads()}
        progress=OptimizationProgress(status,interval=.01)
        with self.assertRaises(KeyboardInterrupt):
            with progress.running('BR; modelo 1/2; execução 1/10'):
                progress.phase('embeddings e cache')
                self.assertTrue(heard.wait(2),'No heartbeat while synchronous work is blocked')
                raise KeyboardInterrupt
        self.assertFalse(any(t.name=='sagapep-ga-progress' and t.ident not in before for t in threads()))
        self.assertFalse(any('Concluído' in message for message in messages))

    def test_fast_job_throttles_messages_and_reports_initial_and_final_generations(self):
        messages=[]
        with patch('sagapep.optimization_progress.monotonic',return_value=0):
            progress=OptimizationProgress(messages.append)
            with progress.running('BR'):
                for completed in range(51):
                    progress.generation(completed,50)
        self.assertEqual(len(messages),3)
        self.assertIn('geração concluída 0/50',messages[1])
        self.assertIn('geração concluída 50/50',messages[2])

    def test_default_terminal_messages_are_flushed(self):
        progress=OptimizationProgress()
        with patch('builtins.print') as printer:
            # Default callback was captured before patching builtins.print.
            progress.status=printer
            progress.message('fixture')
            printer.assert_called_once_with('fixture',flush=True)

    def test_progress_preserves_trajectory_fitness_rng_and_stop_reason(self):
        for objective in ('minimize','maximize'):
            with self.subTest(objective=objective):
                config=GAConfig(population_size=12,generations=4,objective=objective)
                predict=lambda sequences:np.array([sum(map(ord,s)) for s in sequences],dtype=float)
                original=GeneticAlgorithm(config,predict,seed=19)
                observed=GeneticAlgorithm(config,predict,seed=19)
                first,history=original.run()
                progress=OptimizationProgress(lambda message:None)
                with progress.running('fixture'):
                    second,other=observed.run(progress=progress.generation)
                pd.testing.assert_frame_equal(first,second,check_exact=True)
                pd.testing.assert_frame_equal(history,other,check_exact=True)
                self.assertEqual(original.rng.bit_generator.state,observed.rng.bit_generator.state)
                self.assertEqual(original.cache,observed.cache)
                self.assertEqual(original.stop_reason,observed.stop_reason)


class TwoDatasetIntegrationTests(unittest.TestCase):
    def test_two_consecutive_datasets_finish_with_shared_esm_cache_and_progress(self):
        from dataclasses import replace
        from sagapep.config import TrainingConfig
        from sagapep.data import prepare_data
        from sagapep.registry import ModelCatalog
        from sagapep.training import train_models
        from sagapep.optimization import optimize
        from test_esm2 import fake_backend,fixture_csv
        with TemporaryDirectory() as tmp, fake_backend():
            root=Path(tmp);config=fixture_csv(root);catalog=ModelCatalog(root/'models')
            options={'cache_dir':str(root/'shared_cache'),'batch_size':4}
            results=[]
            for label in ('first_base','second_base'):
                selected=config
                if label=='second_base':
                    frame=pd.read_csv(config.path);frame['target']+=3
                    frame.loc[frame.index[-2:],'sequence']=['YA','YC']
                    source=root/'second_source.csv';frame.to_csv(source,index=False)
                    selected=replace(config,path=str(source))
                dataset=prepare_data(replace(selected,dataset_id=label),root/'datasets',())
                trained=train_models(dataset,TrainingConfig(models=('BR',),descriptor_sets=(('esm2_vinicius',),),
                    n_splits=2,n_repeats=1,esm2_options=options),catalog,root,status=lambda message:None)
                messages=[]
                result=optimize(dataset,catalog,root,model_ids=trained['model_ids'],runs=2,
                    ga_config=GAConfig(population_size=4,tournament_size=2,generations=2),
                    esm2_options=options,status=messages.append)
                self.assertTrue(result['report'].is_file())
                self.assertTrue(any('geração concluída 2/2' in message for message in messages))
                self.assertEqual(len(pd.read_csv(names.artifact_path(result['output_dir'],'ga_runs.csv'))),2)
                results.append(result['output_dir'])
            self.assertNotEqual(*results)
            self.assertEqual(len(list((root/'shared_cache').iterdir())),1)
            self.assertTrue(names.audit_artifacts(root/'shared_cache')['ok'])


if __name__=='__main__':
    unittest.main()
