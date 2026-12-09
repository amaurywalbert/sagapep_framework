"""Reduced SOFTWARE smoke: synthetic targets, timed searches, existing GA compatibility.

This never runs the full article grid/campaign. --esm2 uses cached real CPU weights.
"""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
import argparse
import itertools
import json
import numpy as np
import pandas as pd
from sagapep.artifact_names import artifact_path, begin_artifacts, publish_artifacts

from sagapep.artifacts import new_experiment, versions, write_json, file_digest
from sagapep.config import DataConfig, TrainingConfig
from sagapep.data import prepare_data
from sagapep.registry import ModelCatalog
from sagapep.training import train_models
from sagapep.optimization import optimize
from sagapep.ga import GAConfig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path('results/random_search_smoke'))
    parser.add_argument('--seconds', type=float, default=4.)
    parser.add_argument('--esm2', action='store_true')
    args = parser.parse_args()
    root = new_experiment(args.output, 'synthetic_tuning_smoke').resolve()
    begin_artifacts(root, dataset='synthetic_tuning_fixture', stage='smoke',
                    algorithm=['BR','RF','KNN','SVR','MLP'], representation=['AAC','esm2_vinicius'] if args.esm2 else 'AAC', run_id=root.name)
    sequences = [''.join(s) for s in itertools.islice(itertools.product('ACDE', repeat=4), 48)]
    source = artifact_path(root, 'synthetic.csv', write=True, context={'algorithm':'SEM_MODELO','representation':'SEM_REPRESENTACAO'})
    pd.DataFrame({'seq': sequences, 'score': np.sin(np.arange(48)) + np.arange(48) * .2}).to_csv(source,index=False)
    dataset = prepare_data(DataConfig(path=str(source), dataset_id='synthetic_tuning_fixture',
                           sequence_column='seq', target_column='score'),(root / 'datasets'),())
    sets = (('AAC',), ('esm2_vinicius',)) if args.esm2 else (('AAC',),)
    cfg = TrainingConfig(profile='vinicius_random_search', models=('BR','RF','KNN','SVR','MLP'),
                         descriptor_sets=sets, n_splits=2,n_repeats=1,test_fraction=.25,
                         search_seconds=args.seconds, esm2_options={'device':'cpu','local_files_only':True} if args.esm2 else {})
    catalog = ModelCatalog((root / 'models'))
    result = train_models(dataset,cfg,catalog,root)
    entries = [catalog.load(mid) for mid in result['model_ids']]
    assert len(entries) == 5 * len(sets), 'Insufficient budget for a full candidate in one or more combinations; inspect checkpoints.'
    for bundle in entries:
        meta = bundle.metadata
        assert meta['fit_scope']=='development_only' and len(bundle.training_sequences)==36
        assert meta['tuning']['completed_trials'] >= 1
        assert len(catalog.select(dataset.fingerprint,model_ids=[meta['model_id']],dataset=dataset))==1
        assert np.isfinite(bundle.predict(sequences[:2])).all()
    summary = pd.read_csv(result['summary'])
    # Deliberate, separate compatibility check: choose BR/AAC by explicit ID,
    # then call the original optimization service, unchanged. Training never calls it.
    chosen = next(b for b in entries if b.config.model=='BR' and b.config.descriptors==('AAC',))
    optimized = optimize(dataset,catalog,root,model_ids=[chosen.metadata['model_id']],runs=1,
                         ga_config=GAConfig(population_size=4,tournament_size=2,generations=1))
    evidence = {'kind':'reduced_software_smoke_synthetic_targets','scientific_reproduction':False,
                'versions':versions(),'configuration':str(artifact_path(result['output_dir'], 'training_configuration.json')),
                'training':str(result['output_dir']), 'models':result['model_ids'],
                'real_esm2_cpu':args.esm2,'model_count':len(entries),
                'explicit_ga_compatibility_check':str(optimized['output_dir']),
                'new_docking_submissions':0,
                'raw_source_sha256':file_digest(source),
                'searches':summary[['config','completed_trials','search_seconds']].to_dict('records')}
    write_json(artifact_path(root, 'smoke_evidence.json', write=True),evidence)
    publish_artifacts(root,dataset='synthetic_tuning_fixture',stage='smoke')
    print('SOFTWARE SMOKE EVIDENCE: '+str(artifact_path(root, 'smoke_evidence.json')))


if __name__=='__main__':
    main()
