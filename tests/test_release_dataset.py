"""Owner-supplied CSV stays intact and is selectable with explicit duplicate audit."""
import csv
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from sagapep.artifact_names import artifact_path
from sagapep.artifacts import file_digest
from sagapep.config import DataConfig
from sagapep.data import prepare_data
from sagapep.dataset_builder import audit_dataset, discover_datasets
from sagapep.embedding_preparation import prepare_embeddings
from sagapep.interactive import main as interactive_main
from test_esm2 import fake_backend


ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'data/base_uesb_296.csv'


class ReleasedDatasetTests(unittest.TestCase):
    def test_source_matches_versioned_metadata_without_invented_provenance(self):
        metadata=json.loads(SOURCE.with_suffix('.metadata.json').read_text(encoding='utf-8'))
        self.assertEqual(file_digest(SOURCE),metadata['sha256'])
        self.assertEqual(SOURCE.stat().st_size,metadata['bytes'])
        with SOURCE.open(encoding='utf-8',newline='') as stream:
            reader=csv.DictReader(stream);rows=list(reader)
        self.assertEqual(reader.fieldnames,metadata['columns'])
        self.assertEqual(len(rows),296)
        self.assertEqual(len({r['peptide_fasta_sequence'] for r in rows}),295)
        self.assertTrue(all(np.isfinite(float(r['best_docking_score'])) for r in rows))
        for key in ('generation_method','biological_target','docking_protocol'):
            self.assertIsNone(metadata['provenance'][key])

    def test_strict_audit_stays_strict_and_explicit_catalog_mode_reports_duplicates(self):
        before=SOURCE.read_bytes()
        with self.assertRaisesRegex(ValueError,'duplicatas'):
            audit_dataset(SOURCE)
        record=audit_dataset(SOURCE,include_duplicates=True)
        self.assertEqual(record['state'],'EXTERNAL_WITH_DUPLICATES')
        self.assertEqual((record['rows'],record['rows_prepared'],record['duplicate_rows']),(296,295,1))
        self.assertEqual(record['duplicate_audit'],[{'source_row':141,'sequence':'QGVNDNEEGFFSAR',
            'target':-164.226,'reason':'duplicate_sequence_and_target'}])
        self.assertTrue(record['warnings'])
        self.assertEqual(SOURCE.read_bytes(),before)
        records=discover_datasets(ROOT/'data',include_duplicates=True)
        self.assertTrue(any(r['dataset_id']=='base_uesb_296' for r in records))

    def test_preparation_uses_existing_audit_and_preserves_all_original_source_bytes(self):
        before=SOURCE.read_bytes()
        with TemporaryDirectory() as tmp:
            prepared=prepare_data(DataConfig(path=str(SOURCE),dataset_id='base_uesb_296'),Path(tmp),(('AAC',),))
            audit=pd.read_csv(artifact_path(prepared.directory,'data_audit.csv')).iloc[0]
            self.assertEqual((audit.rows_input,audit.rows_clean,audit.rows_excluded),(296,295,1))
            log=pd.read_csv(artifact_path(prepared.directory,'validation_log.csv'))
            self.assertEqual(log.reason.tolist(),['duplicate_sequence_and_target'])
            self.assertEqual(log.source_row.tolist(),[141])
            self.assertEqual(prepared.features(('AAC',)).shape,(295,20))
        self.assertEqual(SOURCE.read_bytes(),before)
        self.assertEqual(DataConfig().path,'data/base_uesb.csv')

    def test_raw_esm_preparation_keeps_all_296_rows_and_association(self):
        before=SOURCE.read_bytes()
        with TemporaryDirectory() as tmp, fake_backend():
            root=Path(tmp)
            result=prepare_embeddings(DataConfig(path=str(SOURCE),dataset_id='base_uesb_296'),root/'outputs',
                esm2_options={'cache_dir':str(root/'cache'),'batch_size':32},status=lambda text:None)
            self.assertEqual(result.values.shape,(296,320))
            self.assertEqual(result.rows.source_row.tolist(),list(range(2,298)))
            self.assertEqual(result.rows.loc[[138,139],'sequence'].tolist(),['QGVNDNEEGFFSAR']*2)
            np.testing.assert_array_equal(result.values[138],result.values[139])
        self.assertEqual(SOURCE.read_bytes(),before)

    def test_duplicate_catalog_mode_never_accepts_conflicting_scores(self):
        with TemporaryDirectory() as tmp:
            source=Path(tmp)/'conflicts.csv'
            source.write_text('peptide_fasta_sequence,best_docking_score\nAAG,-1\nAAG,-2\nGAA,-3\n',encoding='utf-8')
            with self.assertRaisesRegex(ValueError,'Inconsistências'):
                audit_dataset(source,include_duplicates=True)
            self.assertEqual(discover_datasets(source.parent,include_duplicates=True),[])

    def test_preparation_and_training_menus_warn_and_preserve_dataset_selection(self):
        record=audit_dataset(SOURCE,include_duplicates=True)
        cases=[['2','1','','','','','3','n','n','s','0'],
               ['3','1','','','','','1','1','1','1','n','s','0']]
        for answers in cases:
            with self.subTest(module=answers[0]),patch('sagapep.dataset_builder.discover_datasets',return_value=[record]),\
                 patch('builtins.input',side_effect=answers),patch('sagapep.cli.main') as cli,redirect_stdout(StringIO()) as terminal:
                interactive_main()
            argv=cli.call_args.args[0]
            self.assertEqual(argv[argv.index('--data')+1],str(SOURCE))
            self.assertEqual(argv[argv.index('--dataset-id')+1],'base_uesb_296')
            self.assertIn('duplicata',terminal.getvalue())
            self.assertIn('295',terminal.getvalue())


if __name__=='__main__':
    unittest.main()
