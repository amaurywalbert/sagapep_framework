"""Small CPU/software smoke with real weights and explicitly synthetic targets."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from sagapep.artifact_names import artifact_path, begin_artifacts, publish_artifacts

import numpy as np
import pandas as pd

from sagapep.artifacts import new_experiment, versions, write_json
from sagapep.config import DataConfig, FrameworkConfig, TrainingConfig
from sagapep.ga import GAConfig
from sagapep.registry import ModelCatalog
from sagapep.workflow import run_pipeline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('results/esm2_smoke'))
    parser.add_argument('--local-files-only', action='store_true')
    args = parser.parse_args()
    root = new_experiment(args.output, 'synthetic_cpu_smoke')
    begin_artifacts(root, dataset='synthetic_esm2_smoke', stage='smoke', representation='esm2_vinicius',
                    algorithm=['BR','RF','KNN','SVR','MLP'],run_id=root.name)
    source = artifact_path(root, 'synthetic_targets.csv', write=True, context={'algorithm':'SEM_MODELO','representation':'SEM_REPRESENTACAO'})
    sequences = ['AA', 'AC', 'AD', 'AE', 'AF', 'AG', 'AH', 'AI', 'AK', 'AL', 'AM', 'AN']
    pd.DataFrame({'sequence': sequences, 'target': np.arange(12.) - 20}).to_csv(source, index=False)
    config = FrameworkConfig(
        data=DataConfig(path=str(source), dataset_id='synthetic_esm2_smoke',
                        sequence_column='sequence', target_column='target'),
        training=TrainingConfig(models=('BR', 'RF', 'KNN', 'SVR', 'MLP'),
            descriptor_sets=(('esm2_vinicius',),), n_splits=2, n_repeats=1, test_fraction=.25,
            esm2_options={'device': 'cpu', 'batch_size': 4, 'local_files_only': args.local_files_only},
            hyperparameters={'RF': {'n_estimators': 3}, 'KNN': {'n_neighbors': 2},
                             'MLP': {'hidden_layer_sizes': [4], 'max_iter': 2}}),
        ga=GAConfig(population_size=4, tournament_size=2, generations=1),
        runs=1, default_selection=False, output=str(root))
    result = run_pipeline(config)
    catalog = ModelCatalog(result['catalog'])
    checks = []
    for metadata in catalog.entries():
        bundle = catalog.load(metadata['model_id'])
        X = bundle.transform(sequences[:3])
        np.testing.assert_allclose(bundle.predict(sequences[:3]), bundle.estimator.predict(X))
        checks.append({'algorithm': metadata['algorithm'], 'model_id': metadata['model_id'],
            'finite_reload_predictions': bool(np.isfinite(bundle.predict(sequences[:3])).all()),
            'representation_contract': metadata['representation_contract']})
    write_json(artifact_path(root, 'smoke_evidence.json', write=True), {'kind': 'software_smoke_synthetic_targets_real_weights_cpu',
        'config': config.as_dict(), 'versions': versions(), 'checks': checks,
        'output_dir': str(result['output_dir'].resolve()), 'docking_submissions': 0,
        'scientific_reproduction': False})
    publish_artifacts(root, dataset='synthetic_esm2_smoke', stage='smoke')
    print(json.dumps({'evidence': str(artifact_path(root, 'smoke_evidence.json'))}, indent=2))


if __name__ == '__main__':
    main()
