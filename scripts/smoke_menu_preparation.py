"""Small real-CPU smoke: menu 2 -> raw matrix -> training -> reload -> GA.

Targets are synthetic software fixtures, never docking results or article metrics.
"""
import argparse
import json
from pathlib import Path
import sys
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

import numpy as np
import pandas as pd

from sagapep.artifact_names import INDEX, artifact_path, publish_artifacts, begin_artifacts
from sagapep.artifacts import new_experiment, file_digest, write_json, versions
from sagapep.config import TrainingConfig
from sagapep.data import PreparedDataset
from sagapep.embedding_preparation import EmbeddingPreparation, prepare_embeddings
from sagapep.ga import GAConfig
from sagapep.interactive import main as menu
from sagapep.optimization import optimize
from sagapep.registry import ModelCatalog
from sagapep.training import train_models


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('results/interface_artifacts_smoke'))
    parser.add_argument('--download-weights', action='store_true')
    args = parser.parse_args()
    root = new_experiment(args.output, 'synthetic_cpu_menu_smoke').resolve()
    begin_artifacts(root, dataset=['synthetic_targets','LHS_unlabeled_fixture'], stage='smoke',
                    algorithm=['BR','RF','KNN','SVR','MLP'], representation='esm2_vinicius',run_id=root.name)
    sequences = ['AA','AC','AD','AE','AF','AG','AH','AI','AK','AL','AM','AN','AA']
    source = artifact_path(root, 'synthetic_targets.csv', write=True, context={'dataset':'synthetic_targets','algorithm':'SEM_MODELO','representation':'SEM_REPRESENTACAO'})
    pd.DataFrame({'peptide_id': [f'fixture_{i}' for i in range(13)],
        'peptide_fasta_sequence': sequences, 'best_docking_score': [*np.arange(12.)-20, -20.]}).to_csv(source,index=False)
    answers = ['2', str(source), '', '', 'synthetic_targets', '', '3', 's', 'cpu', '4', str((root / 'cache')),
        'storage/esm2_weights', 'n' if args.download_weights else 's',
        's', str(root), '', '', '', '', 's', '0']
    print('SOFTWARE SMOKE: 13 rows, synthetic labels, real frozen ESM-2 CPU. No docking.')
    with patch('builtins.input', side_effect=answers):
        menu()
    preparation = EmbeddingPreparation.load(next(((root / 'preparations')).iterdir()))
    dataset = PreparedDataset.load(preparation.directory)
    options = {'device':'cpu','batch_size':4,'cache_dir':str((root / 'cache')),
               'local_files_only':not args.download_weights}
    # Repeat in another dataset name: shared vectors, no per-base encoder cache.
    from sagapep.config import DataConfig
    unlabeled = artifact_path(root, 'unlabeled_sequences.csv', write=True, context={'dataset':'LHS_unlabeled_fixture','algorithm':'SEM_MODELO','representation':'SEM_REPRESENTACAO'})
    pd.DataFrame({'id':['p2','p1','p2'],'peptide_fasta_sequence':['AC','AA','AC']}).to_csv(unlabeled,index=False)
    reused = prepare_embeddings(DataConfig(path=str(unlabeled),dataset_id='LHS_unlabeled_fixture'),root,
                               esm2_options=options)
    assert reused.metadata['labeled_rows']==0 and reused.metadata['cache']['new_unique']==0
    config = TrainingConfig(models=('BR','RF','KNN','SVR','MLP'),descriptor_sets=(('esm2_vinicius',),),
        n_splits=2,n_repeats=1,test_fraction=.25,esm2_options=options,
        hyperparameters={'RF':{'n_estimators':3},'KNN':{'n_neighbors':2},
                         'MLP':{'hidden_layer_sizes':[4],'max_iter':2}})
    catalog = ModelCatalog((root / 'models'))
    trained = train_models(dataset,config,catalog,root)
    for model_id in trained['model_ids']:
        bundle = catalog.load(model_id)
        X = dataset.features(('esm2_vinicius',))
        np.testing.assert_allclose(bundle.predict(dataset.frame.sequence[:3]), bundle.estimator.predict(X[:3]),atol=2e-5,rtol=2e-5)
    optimized = optimize(dataset,catalog,root,model_ids=trained['model_ids'],runs=1,
        ga_config=GAConfig(population_size=4,tournament_size=2,generations=1))
    indexes = [artifact_path(preparation.directory, INDEX), artifact_path(reused.directory, INDEX), artifact_path(trained['output_dir'], INDEX),
               artifact_path(optimized['output_dir'], INDEX), *catalog.root.glob('*/*__manifesto__*.json')]
    artifacts = 0
    for index in indexes:
        metadata = json.loads(index.read_text(encoding='utf-8'))
        for entry in metadata['artifacts']:
            assert file_digest(artifact_path(index.parent, entry['path'])) == entry['sha256']
            artifacts += 1
    evidence = {'kind':'software_smoke_real_cpu_synthetic_labels', 'versions':versions(),
        'scientific_reproduction':False, 'new_docking_submissions':0,
        'preparation':str(preparation.directory), 'training':str(trained['output_dir']),
        'optimization':str(optimized['output_dir']), 'indexes':[str(p) for p in indexes],
        'checked_artifacts':artifacts, 'matrix_shape':preparation.metadata['shape'],
        'cache_reuse':reused.metadata['cache'], 'contract':preparation.metadata['representation_contract'],
        'models':trained['model_ids']}
    write_json(artifact_path(root, 'smoke_evidence.json', write=True),evidence)
    publish_artifacts(root,dataset=['synthetic_targets','LHS_unlabeled_fixture'],stage='smoke',
                      algorithm=config.models,representation='esm2_vinicius',run_id=root.name,configuration=evidence,
                      files=['synthetic_targets.csv','unlabeled_sequences.csv','smoke_evidence.json'])
    print(f'Evidence: {artifact_path(root, "smoke_evidence.json")}')


if __name__ == '__main__':
    main()
