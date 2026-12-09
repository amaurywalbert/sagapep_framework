"""Canonical artifacts: one physical file, role lookup, provenance and old readers."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch
import numpy as np

from sagapep.artifact_names import (begin_artifacts, artifact_path, manifest_path, publish_artifacts,
    filename, link_artifact, artifact_directories, esm2_source_signature, _context_cache, _negative_scopes, _no_local_index)
from sagapep.artifacts import file_digest
from sagapep.config import TrainingConfig
from sagapep.data import prepare_data, PreparedDataset
from sagapep.registry import ModelCatalog
from sagapep.training import train_models
from test_esm2 import fake_backend, fixture_csv


class CanonicalArtifactsTests(unittest.TestCase):
    def test_single_canonical_file_has_seven_fields_full_origin_and_stable_checkpoint(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            begin_artifacts(root,dataset='Base com acentuação',algorithm='RF',
                representation='CKSNAP:5+CKSAAGP:1',stage='tuning',run_id='run_42',configuration={'seed':42})
            path=artifact_path(root,'trial_000003.json',write=True)
            path.write_text('{"trial":3}',encoding='utf-8')
            publish_artifacts(root,dataset='ignored',stage='tuning')
            self.assertFalse(root.joinpath('trial_000003.json').exists())
            self.assertEqual(len(path.name.split('__')),7)
            self.assertIn('CKSNAP-k5-CKSAAGP-k1',path.name)
            self.assertIn('trial_000003',path.name)
            self.assertLessEqual(len(path.name),180)
            self.assertEqual(artifact_path(root,'trial_000003.json'),path)
            self.assertEqual(artifact_path(root,'trial_000003.json',write=True),path)
            path.write_text('{"trial":3,"state":"completed"}',encoding='utf-8')
            publish_artifacts(root,dataset='ignored',stage='tuning')
            doc=json.loads(manifest_path(root).read_text(encoding='utf-8'))
            entry=doc['artifacts'][0]
            self.assertEqual(entry['dataset'],['Base com acentuação'])
            self.assertEqual(entry['original_name'],'trial_000003.json')
            self.assertEqual(file_digest(path),entry['sha256'])
            self.assertFalse((root/'_artifacts').exists())

    def test_aggregates_no_model_case_and_configuration_collisions(self):
        base=dict(dataset=['UESB','LHS'],algorithm=['BR','RF'],representation=['AAC','esm2_vinicius'],
                  stage='avaliacao',content='metricas',run_id='same',extension='csv')
        first=filename(**base,configuration={'seed':1})
        second=filename(**base,configuration={'seed':2})
        self.assertIn('MULTIBASE__MULTIALGORITMO__MULTIREPRESENTACAO',first)
        self.assertNotEqual(first.casefold(),second.casefold())
        common=dict(algorithm='SEM_MODELO',representation='esm2_vinicius',stage='cache',
                    content='embeddings',run_id='contract',extension='npz')
        self.assertIn('COMPARTILHADA__SEM_MODELO__ESM2-8M',filename(dataset='COMPARTILHADA',**common))
        self.assertNotEqual(filename(dataset='CON',**common),filename(dataset='con',**common))

    def test_registered_nested_files_keep_directories_and_markdown_links(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);begin_artifacts(root,dataset='UESB',stage='avaliacao',run_id='r')
            (root/'figures').mkdir()
            figure=artifact_path(root,'figures/curve.png',write=True)
            figure.write_bytes(b'fixture')
            report=artifact_path(root,'report.md',write=True)
            report.write_text('![curve](figures/curve.png)',encoding='utf-8')
            publish_artifacts(root,dataset='UESB',stage='avaliacao')
            self.assertEqual(figure.parent,(root/'figures').resolve())
            self.assertIn(figure.name,report.read_text())
            self.assertNotIn('](figures/curve.png)',report.read_text())

    def test_related_steps_reference_one_csv_instead_of_copying(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            parent=root/'pipeline';child=parent/'training'
            begin_artifacts(parent,dataset='UESB',stage='pipeline',run_id='same')
            begin_artifacts(child,dataset='UESB',stage='treinamento',run_id='same')
            csv=artifact_path(child,'surrogate_cv_summary.csv',write=True);csv.write_text('value\n1\n')
            publish_artifacts(child,dataset='UESB',stage='treinamento')
            link_artifact(parent,'surrogate_cv_summary.csv',csv)
            publish_artifacts(parent,dataset='UESB',stage='pipeline')
            self.assertEqual(artifact_path(parent,'surrogate_cv_summary.csv'),csv)
            self.assertEqual(len(list(root.rglob('*.csv'))),1)
            snapshot=json.loads(manifest_path(parent).read_text())['children'][0]
            original=(parent/snapshot['path']).read_bytes()
            changed=artifact_path(child,'checkpoint.json',write=True);changed.write_text('{}')
            publish_artifacts(child,dataset='UESB',stage='treinamento')
            self.assertEqual((parent/snapshot['path']).read_bytes(),original)

    def test_legacy_directory_is_read_without_renaming_and_new_roles_are_canonical(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);old=root/'old.csv';old.write_text('value\n1\n')
            before=old.read_bytes()
            begin_artifacts(root,dataset='UESB',stage='preparacao',run_id='r')
            new=artifact_path(root,'new.csv',write=True);new.write_text('value\n2\n')
            publish_artifacts(root,dataset='UESB',stage='preparacao')
            self.assertEqual(old.read_bytes(),before)
            self.assertEqual(artifact_path(root,'old.csv'),old)
            self.assertNotEqual(new.name,'new.csv')
            self.assertFalse(root.joinpath('new.csv').exists())

    def test_fresh_process_discovery_and_reload_uses_child_scope(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);data=prepare_data(fixture_csv(root),root/'datasets',(('AAC',),))
            catalog=ModelCatalog(root/'models')
            trained=train_models(data,TrainingConfig(models=('BR',),descriptor_sets=(('AAC',),),
                                 n_splits=2,n_repeats=1),catalog,root,status=lambda s:None)
            expected=catalog.load(trained['model_ids'][0]).predict(['AA','AC'])
            _context_cache.clear();_negative_scopes.clear();_no_local_index.clear()
            self.assertEqual(len(artifact_directories(catalog.root,'metadata.json')),1)
            np.testing.assert_array_equal(catalog.load(trained['model_ids'][0]).predict(['AA','AC']),expected)
            self.assertEqual(len(PreparedDataset.load(data.directory).frame),12)

    def test_integrity_and_path_escape_are_rejected_after_index_edit(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp);begin_artifacts(root,dataset='UESB',stage='preparacao',run_id='r')
            path=artifact_path(root,'data.csv',write=True);path.write_text('value\n1\n')
            publish_artifacts(root,dataset='UESB',stage='preparacao')
            path.write_text('changed')
            with self.assertRaisesRegex(ValueError,'Integridade'):
                artifact_path(root,'data.csv')
            index=manifest_path(root);doc=json.loads(index.read_text());doc['artifacts'][0]['path']='../../escape.csv'
            index.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError,'fora'):
                artifact_path(root,'data.csv')

    def test_shared_embedding_cache_has_one_named_vector_and_preserves_contract(self):
        from sagapep.esm2 import ESM2Extractor
        from sagapep.embedding_preparation import publish_cache
        with TemporaryDirectory() as tmp, fake_backend() as backend:
            extractor=ESM2Extractor({'cache_dir':tmp})
            expected=extractor.transform(['AA','AC','AA']);publish_cache(extractor,['AA','AC'])
            vectors=list(Path(tmp).glob('*/*.npz'))
            self.assertEqual(len(vectors),2)
            self.assertTrue(all(p.name.startswith('COMPARTILHADA__SEM_MODELO__ESM2-8M') for p in vectors))
            before={p:p.read_bytes() for p in vectors}
            again=ESM2Extractor({'cache_dir':tmp},extractor.contract)
            np.testing.assert_array_equal(again.transform(['AA','AC','AA']),expected)
            self.assertIsNone(again._model)
            self.assertEqual({p:p.read_bytes() for p in vectors},before)
            self.assertEqual(extractor.contract['source_sha256'],'d535437f4d2a2e8db29382566faf7f54793772df6bac0d74c04c8dac9d6b2869')

    def test_scientific_signature_only_normalizes_the_audited_io_seam(self):
        from sagapep import esm2
        source=Path(esm2.__file__)
        with TemporaryDirectory() as tmp:
            copy=Path(tmp)/'esm2.py'
            copy.write_bytes(source.read_bytes().replace(b"'output_dimension': 320",b"'output_dimension': 321"))
            self.assertNotEqual(esm2_source_signature(copy),esm2_source_signature(source))

    def test_parent_relative_lookup_uses_child_manifest_after_cold_discovery(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp); child=root/'training'
            begin_artifacts(root,dataset='UESB',stage='pipeline',run_id='same')
            begin_artifacts(child,dataset='UESB',stage='treinamento',run_id='same')
            path=artifact_path(child,'trained_models.csv',write=True);path.write_text('value\n1\n')
            publish_artifacts(child,dataset='UESB',stage='treinamento')
            _context_cache.clear();_negative_scopes.clear();_no_local_index.clear()
            self.assertEqual(artifact_path(root,'training/trained_models.csv'),path)
            self.assertEqual(len(list(root.rglob('*.csv'))),1)

    def test_read_only_audit_detects_orphans_and_hash_mismatch(self):
        from sagapep.artifact_names import audit_artifacts
        with TemporaryDirectory() as tmp:
            root=Path(tmp);begin_artifacts(root,dataset='UESB',stage='avaliacao',run_id='r')
            path=artifact_path(root,'metrics.csv',write=True);path.write_text('value\n1\n')
            publish_artifacts(root,dataset='UESB',stage='avaliacao')
            before={p:p.read_bytes() for p in root.iterdir()}
            self.assertTrue(audit_artifacts(root)['ok'])
            self.assertEqual(before,{p:p.read_bytes() for p in root.iterdir()})
            path.write_text('value\n2\n');(root/'orphan.txt').write_text('fixture')
            report=audit_artifacts(root)
            self.assertFalse(report['ok'])
            self.assertEqual({r['kind'] for r in report['issues']},{'unregistered','hash_mismatch'})


    def test_first_write_and_reads_share_normalized_absolute_directory(self):
        import os
        # Windows runners keep the checkout and default TEMP on different volumes.
        with TemporaryDirectory(dir=Path.cwd()) as tmp:
            root=Path(tmp)
            relative=Path(os.path.relpath(root,Path.cwd()))
            begin_artifacts(relative,dataset='UESB',stage='treinamento',run_id='r')
            path=artifact_path(relative,'model.joblib',write=True)
            path.write_bytes(b'fixture')
            publish_artifacts(relative,dataset='UESB',stage='treinamento')
            self.assertTrue(path.is_absolute())
            self.assertEqual(path,artifact_path(relative,'model.joblib'))
            self.assertEqual(path,artifact_path(root.resolve(),'model.joblib'))

    def test_atomic_manifest_retries_transient_windows_lock(self):
        from unittest.mock import patch
        from sagapep import artifact_names as naming
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'index.json';replace=naming.os.replace
            attempts=[]
            def locked(source,target):
                attempts.append(1)
                if len(attempts)<3:
                    raise PermissionError('simulated sharing lock')
                replace(source,target)
            with patch.object(naming.os,'replace',side_effect=locked),patch.object(naming.time,'sleep'):
                naming.atomic_json(path,{'value':1})
            self.assertEqual(json.loads(path.read_text()),{'value':1})
            self.assertEqual(len(attempts),3)
            self.assertEqual(list(Path(tmp).glob('*.tmp')),[])

    def test_atomic_manifest_permanent_failure_preserves_previous_index(self):
        from unittest.mock import patch
        from sagapep import artifact_names as naming
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'index.json';path.write_text('{"value":1}')
            with patch.object(naming.os,'replace',side_effect=PermissionError('locked')) as replace,patch.object(naming.time,'sleep'):
                with self.assertRaises(PermissionError):
                    naming.atomic_json(path,{'value':2})
            self.assertEqual(replace.call_count,6)
            self.assertEqual(json.loads(path.read_text()),{'value':1})
            self.assertEqual(list(Path(tmp).glob('*.tmp')),[])

    def test_operational_preference_is_stable_scoped_and_accepts_historical_sidecar(self):
        from sagapep.interactive_protocols import preference_path
        with TemporaryDirectory() as tmp:
            database=Path(tmp)/'custom.sqlite'
            first=preference_path(database)
            self.assertEqual(first,preference_path(database))
            self.assertIn('__preferencias__protocolo_padrao__',first.name)
            self.assertNotEqual(first,preference_path(database.with_name('other.sqlite')))
            old=database.with_name(database.name+'.protocol-default.json');old.write_text('{}')
            self.assertEqual(preference_path(database),old)
            self.assertEqual(old.read_text(),'{}')


if __name__=='__main__':
    unittest.main()
