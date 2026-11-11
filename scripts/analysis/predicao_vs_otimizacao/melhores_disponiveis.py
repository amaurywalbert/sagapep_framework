"""Melhor docking disponível por execução, com cobertura e orçamento explícitos.

Complemento descritivo: não substitui o vencedor previsto nem o ranking Top 10.
Confere a associação execução/sequência nos ga_evaluations.csv originais.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'analises/predicao_vs_otimizacao'
BASES = {'base_uesb':'UESB', 'base_lhs':'LHS', 'base_random':'Random'}
sources, checks, records, summaries = [], [], [], []


def check(name, ok, context):
    checks.append(dict(check=name, passed=bool(ok), context=context))
    if not ok: raise AssertionError((name, context))
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(2**20), b''):h.update(block)
    return h.hexdigest()


for folder in sorted((ROOT/'results/modular').glob('optimization_*')):
    doc=json.loads((folder/'experiment.json').read_text(encoding='utf-8'))
    base=BASES[doc['dataset']['dataset_id']]
    for ext in (ROOT/'results/external_validations').iterdir():
        d=json.loads((ext/'external_validation.json').read_text(encoding='utf-8'))
        if d['experiment_id']==doc['experiment_id']:break
    e=pd.read_csv(ext/'external_validation_peptides.csv')
    runs=pd.read_csv(folder/'ga_runs.csv')
    lookup=e.set_index(['model_id','peptide'])
    seen={key:set() for key in lookup.index}
    path=folder/'ga_evaluations.csv'
    for chunk in pd.read_csv(path, usecols=['model_id','peptide','run','predicted_score','within_applicability_domain'],chunksize=150000):
        matched=chunk.merge(e[['model_id','peptide','predicted_score','within_applicability_domain']],
                            on=['model_id','peptide'],suffixes=('_ga','_external'),validate='many_to_one')
        assert np.allclose(matched.predicted_score_ga,matched.predicted_score_external,atol=1e-10,rtol=0)
        assert matched.within_applicability_domain_ga.eq(matched.within_applicability_domain_external).all()
        for (mid,pep),g in matched.groupby(['model_id','peptide']):seen[(mid,pep)].update(g.run.astype(int))
    expected={key:{int(x.strip()) for x in str(r.runs_evaluated).split(';') if x.strip()}
              for key,r in lookup.iterrows()}
    check('Membership e previsão confirmados nas avaliações originais do AG', seen==expected, base)
    sources.append(dict(path=path.relative_to(ROOT).as_posix(),sha256=sha(path),bytes=path.stat().st_size))
    for mid,g in e.groupby('model_id'):
        rr=runs.loc[runs.model_id.eq(mid)]
        for scope in ['referencias_AD_inclui_treino','novos_AD']:
            chosen=[]; counts=[]
            for run in range(1,11):
                available=g.loc[g.apply(lambda r:run in seen[(mid,r.peptide)],axis=1)
                                & g.within_applicability_domain]
                if scope=='novos_AD':available=available.loc[~available.seen_in_training]
                counts.append(len(available))
                source_run=rr.loc[rr.run.eq(run)].iloc[0]
                record=dict(base=base,model_id=mid,config=g.config.iloc[0],scope=scope,run=run,
                            seed=int(source_run.seed),n_observed_available=len(available),
                            peptide=None,predicted_score=None,observed_docking_score=None,
                            seen_in_training=None,source_record_index_0base=None)
                if len(available):
                    best=available.sort_values(['observed_docking_score','peptide']).iloc[0]
                    record.update(peptide=best.peptide,predicted_score=best.predicted_score,
                                  observed_docking_score=best.observed_docking_score,
                                  seen_in_training=bool(best.seen_in_training),source_record_index_0base=int(best.name))
                    chosen.append(record)
                records.append(record)
            values=np.array([x['observed_docking_score'] for x in chosen],dtype=float)
            summaries.append(dict(base=base,model_id=mid,config=g.config.iloc[0],scope=scope,
                n_runs=10,n_runs_with_any_observation=len(chosen),complete_coverage=len(chosen)==10,
                n_distinct_selected=len({x['peptide'] for x in chosen}),available_min=min(counts),available_max=max(counts),
                observed_mean=values.mean() if len(values) else np.nan,
                observed_sd=values.std(ddof=1) if len(values)>1 else np.nan,
                observed_min=values.min() if len(values) else np.nan,
                ag_rank=np.nan,rank_reason='cobertura e número de candidatos observados por execução não uniformes; sem ranking comparativo'))
result=pd.DataFrame(records);summary=pd.DataFrame(summaries)
result.to_csv(OUT/'tabelas/melhor_observado_disponivel_por_execucao.csv',index=False,float_format='%.17g')
summary.to_csv(OUT/'tabelas/estatisticas_melhores_disponiveis_por_execucao.csv',index=False,float_format='%.17g')
(OUT/'evidencias/fontes_melhores_execucoes_sha256.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
(OUT/'evidencias/verificacao_membership.json').write_text(json.dumps(checks,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
leaders=pd.read_csv(OUT/'tabelas/tabela_02_lideres_preditivos.csv')
print(summary.loc[summary.model_id.isin(leaders.model_id),['base','scope','n_runs_with_any_observation','available_min','available_max','observed_mean','observed_sd']].to_string(index=False))
