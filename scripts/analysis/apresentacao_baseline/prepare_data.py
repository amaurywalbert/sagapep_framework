"""Extrai apenas resultados históricos para a apresentação, sem importar o framework."""
from pathlib import Path
import hashlib
import json
import shutil
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'analises/apresentacao_baseline'
BUILD=OUT/'.build'
sources=set()

def read(path):
    sources.add(path)
    return pd.read_csv(path)

def jr(path):
    sources.add(path)
    return json.loads(path.read_text(encoding='utf-8'))

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for part in iter(lambda:f.read(2**20),b''):h.update(part)
    return h.hexdigest()

rank=read(ROOT/'analises/tabelas_baseline/ranking_preditivo_completo.csv')
train=read(ROOT/'analises/tabelas_baseline/inventario_treinamentos.csv')
bases=read(ROOT/'analises/tabelas_baseline/bases.csv')
ga=read(ROOT/'analises/tabelas_baseline/comparacao_ag_completa.csv')
gi=read(ROOT/'analises/tabelas_baseline/inventario_ag.csv')
ext=read(ROOT/'analises/tabelas_baseline/docking_por_campanha.csv')
data=dict(bases=bases.to_dict('records'),training=train.to_dict('records'),
          ga=ga.to_dict('records'),gaInventory=gi.to_dict('records'),external=ext.to_dict('records'),
          cohorts={},convergence={},histogram={},metric_sources={})
for row in train.itertuples():
    folder=ROOT/row.pasta
    original=read(folder/'surrogate_cv_summary.csv')
    config=jr(folder/'training_configuration.json')
    records=rank.loc[rank.campanha.eq(row.campanha)].sort_values('rank')
    orig=original.set_index('model_id').loc[records.model_id]
    for field in ('rmse_mean','rmse_std','mae_mean','r2_mean'):
        assert np.allclose(orig[field],records[field],rtol=1e-12,atol=1e-10)
    assert config['config']['test_fraction']==0 and len(config['test_rows'])==0
    data['cohorts'][row.campanha]=records.to_dict('records')
    data['metric_sources'][row.campanha]=str((folder/'surrogate_cv_summary.csv').relative_to(ROOT)).replace('\\','/')
for row in gi.itertuples():
    folder=ROOT/row.pasta
    cfg=jr(folder/'experiment.json')
    runs=read(folder/'ga_runs.csv')
    hist=read(folder/'ga_history.csv')
    assert len(runs)==500 and runs.seed.nunique()==500
    for model,g in runs.groupby('model_id'):
        r=ga.loc[ga.model_id.eq(model)].iloc[0]
        assert np.isclose(g.predicted_score.mean(),r.media_melhor_final)
        assert np.isclose(g.predicted_score.std(ddof=1),r.dp_melhor_final)
    data['convergence'][row.base]={}
    for cfg,g in hist.groupby('config'):
        agg=g.groupby('generation').best_fitness.agg(['mean','std']).reset_index()
        data['convergence'][row.base][cfg]=agg.to_dict('records')
for row in ext.itertuples():
    folder=ROOT/row.pasta
    m=jr(folder/'external_validation.json')
    e=read(folder/'external_validation_peptides.csv')
    assert not m['comparable'] and m['protocol']['verification_status']=='UNVERIFIED'
    b=e.loc[e.observed_docking_score.idxmin()]
    assert np.isclose(b.observed_docking_score,row.melhor_score)
    assert b.peptide==row.melhor_peptideo
    assert bool(b.is_top10_candidate) and bool(b.within_applicability_domain) and not bool(b.seen_in_training)
bins=np.arange(-260,21,40)
data['histogram']['categories']=[f'{bins[i]} a {bins[i+1]}' for i in range(len(bins)-1)]
data['histogram']['edges']=bins.tolist()
data['histogram']['series']=[]
for base,path in [('UESB','data/base_uesb.csv'),('LHS','data/datasets/base_lhs.csv'),('Random','data/datasets/base_random.csv')]:
    d=read(ROOT/path)
    counts,_=np.histogram(d.best_docking_score,bins=bins)
    assert counts.sum()==len(d)
    data['histogram']['series'].append(dict(name=base,values=counts.tolist()))
for p in (ROOT/'analises/figuras_baseline').glob('*.png'):
    sources.add(p)
    shutil.copyfile(p,OUT/'figuras'/p.name)
for p in [ROOT/'analises/relatorio_baseline_experimental.md',ROOT/'README.md',ROOT/'docs/architecture.md',
          ROOT/'src/sagapep/workflow.py',ROOT/'src/sagapep/data.py',ROOT/'src/sagapep/training.py',
          ROOT/'src/sagapep/surrogates.py',ROOT/'src/sagapep/optimization.py',ROOT/'src/sagapep/ga.py',
          ROOT/'src/sagapep/domain.py',ROOT/'src/sagapep/external_validation.py',ROOT/'src/sagapep/dataset_finalize.py',
          ROOT/'src/sagapep/registry.py',ROOT/'src/sagapep/docking_schema.py']:
    sources.add(p)
snapshot=[dict(path=p.relative_to(ROOT).as_posix(),sha256=digest(p),bytes=p.stat().st_size) for p in sorted(sources)]
(BUILD/'source_snapshot.json').write_text(json.dumps(snapshot,ensure_ascii=False,indent=2),encoding='utf-8')
(BUILD/'data.json').write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf-8')
(OUT/'figuras/dados_graficos.json').write_text(json.dumps(dict(histogram=data['histogram'],convergence=data['convergence']),ensure_ascii=False,indent=2),encoding='utf-8')
print('155 métricas conferidas nas fontes originais, 1.500 AGs históricos, três validações externas. Nenhum experimento novo.')
