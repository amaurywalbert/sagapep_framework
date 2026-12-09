"""Reduced software smoke: two different datasets, one shared ESM cache, repeated GA.

Targets and historical-path metadata are synthetic. No docking is performed.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

import numpy as np
import pandas as pd

from sagapep.artifact_names import (artifact_path, audit_artifacts, begin_artifacts,
                                    manifest_path, publish_artifacts)
from sagapep.artifacts import digest, new_experiment, versions, write_json
from sagapep.config import DataConfig, TrainingConfig
from sagapep.data import prepare_data
from sagapep.ga import GAConfig
from sagapep.optimization import optimize
from sagapep.registry import ModelCatalog
from sagapep.representations import esm2_extractor
from sagapep.training import train_models


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('results/ga_cache_smoke'))
    parser.add_argument('--legacy-entries',type=int,default=2000)
    parser.add_argument('--download-weights',action='store_true')
    args=parser.parse_args()
    if args.legacy_entries<0:
        parser.error('--legacy-entries must be nonnegative')
    root=new_experiment(args.output,'synthetic_two_base_ga').resolve()
    bases=['first_fixture','second_fixture']
    begin_artifacts(root,dataset=bases,algorithm='BR',representation='esm2_vinicius',
                    stage='smoke',run_id=root.name)
    options={'device':'cpu','batch_size':4,'cache_dir':str(root/'shared_cache'),
             'local_files_only':not args.download_weights}
    extractor=esm2_extractor(options)
    identity={**extractor.contract,'device_used':extractor.runtime['device_used']}
    cache=root/'shared_cache'/digest(identity)
    index=begin_artifacts(cache,dataset='COMPARTILHADA',representation='esm2_vinicius',
                          stage='cache',run_id=digest(identity),configuration=identity)
    # Stress the metadata shape without creating/deleting historical vector files.
    from sagapep.artifact_names import _scope,_save_index
    document=_scope(cache)[2]
    document['legacy_paths']=[digest({'synthetic_historical_slot':i})+'.npz' for i in range(args.legacy_entries)]
    _save_index(index,document)
    catalog=ModelCatalog(root/'models');evidence=[]
    sequences=['AA','AC','AD','AE','AF','AG','AH','AI','AK','AL','AM','AN']
    for number,label in enumerate(bases):
        source=artifact_path(root,label+'.csv',write=True,
            context={'dataset':label,'algorithm':'SEM_MODELO','representation':'SEM_REPRESENTACAO'})
        rows=sequences if number==0 else [*sequences[:-2],'YA','YC']
        pd.DataFrame({'sequence':rows,'target':np.arange(12,dtype=float)-20+number*3}).to_csv(source,index=False)
        dataset=prepare_data(DataConfig(path=str(source),sequence_column='sequence',target_column='target',
            dataset_id=label),root/'datasets',())
        config=TrainingConfig(models=('BR',),descriptor_sets=(('esm2_vinicius',),),
            n_splits=2,n_repeats=1,esm2_options=options)
        trained=train_models(dataset,config,catalog,root)
        messages=[]
        def status(text):
            messages.append(text)
            print(text,flush=True)
        result=optimize(dataset,catalog,root,model_ids=trained['model_ids'],runs=2,
            ga_config=GAConfig(population_size=4,tournament_size=2,generations=2),
            esm2_options=options,status=status)
        assert any('geração concluída 2/2' in message for message in messages)
        assert result['report'].is_file()
        table=pd.read_csv(artifact_path(result['output_dir'],'ga_runs.csv'))
        assert len(table)==2
        evidence.append({'dataset':label,'training':str(trained['output_dir']),
            'optimization':str(result['output_dir']),'runs':len(table),'model_ids':trained['model_ids']})
    assert len(list((root/'shared_cache').iterdir()))==1
    write_json(artifact_path(root,'smoke_evidence.json',write=True),{
        'kind':'software_smoke_real_cpu_two_datasets','versions':versions(),
        'scientific_reproduction':False,'new_docking_submissions':0,
        'synthetic_historical_metadata_slots':args.legacy_entries,'datasets':evidence})
    publish_artifacts(root,dataset=bases,stage='smoke')
    print('Auditando os artefatos do smoke; verificação integral fora do AG...',flush=True)
    audit=audit_artifacts(root)
    assert audit['ok'],audit['issues']
    print('Evidence:',artifact_path(root,'smoke_evidence.json'),flush=True)
    print('Audit:',json.dumps(audit,ensure_ascii=False),flush=True)


if __name__=='__main__':
    main()
