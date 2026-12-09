"""Reconstrói comparações exclusivamente a partir dos experimentos salvos.

Não importa SAGAPEP, sklearn, torch, transformers ou bundles. Não treina ou prevê.
Executar na raiz: .venv/Scripts/python.exe -B scripts/analysis/comparativo_com_esm2/analise.py
"""
from pathlib import Path
import hashlib
import json
import os
import platform

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT/'analises/comparativo_com_esm2'
for name in ['dados','evidencias','figuras','tabelas_figuras_experimentos/tabelas','predicao_vs_otimizacao/tabelas','apresentacao','.build']:
    (OUT/name).mkdir(parents=True,exist_ok=True)
os.environ.setdefault('MPLCONFIGDIR',str(OUT/'.build/matplotlib'))
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

BASES=['UESB','LHS','Random']
BASE_IDS={'base_uesb':'UESB','base_lhs':'LHS','base_random':'Random'}
MODELS=['BR','RF','KNN','SVR','MLP']
REPS=['AAC','AAL','CKSNAP_k5','CKSAAGP_k1','AAC+AAL','AAC+CKSNAP_k5','AAC+CKSAAGP_k1',
      'AAL+CKSNAP_k5','AAL+CKSAAGP_k1','CKSNAP_k5+CKSAAGP_k1','esm2_vinicius']
sources=set(); checks=[]


def rel(p):return Path(p).relative_to(ROOT).as_posix()
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()
def read(p,**kw):sources.add(p);return pd.read_csv(p,**kw)
def jr(p):sources.add(p);return json.loads(p.read_text(encoding='utf-8'))
def dump(name,d):
    (OUT/name).write_text(json.dumps(d,ensure_ascii=False,indent=2,default=lambda x:x.item() if isinstance(x,np.generic) else str(x))+'\n',encoding='utf-8')
def save(name,df):df.to_csv(OUT/'dados'/name,index=False,float_format='%.17g')
def check(name,ok,context=''):
    checks.append(dict(check=name,passed=bool(ok),context=context))
    if not ok:raise AssertionError(f'{name}: {context}')
def stats(g):
    p=pd.to_numeric(g.predicted_score,errors='coerce').to_numpy();y=pd.to_numeric(g.observed_docking_score,errors='coerce').to_numpy()
    finite=np.isfinite(p)&np.isfinite(y);p=p[finite];y=y[finite]
    if not len(y):return dict(n=0,predicted_min=np.nan,predicted_mean=np.nan,observed_min=np.nan,observed_mean=np.nan,
                              observed_median=np.nan,observed_sd=np.nan,mae=np.nan,rmse=np.nan,bias=np.nan)
    return dict(n=len(y),predicted_min=p.min(),predicted_mean=p.mean(),observed_min=y.min(),observed_mean=y.mean(),
                observed_median=np.median(y),observed_sd=y.std(ddof=1) if len(y)>1 else np.nan,
                mae=np.abs(p-y).mean(),rmse=np.sqrt(np.square(p-y).mean()),bias=(p-y).mean())


datasets={b:read(ROOT/p) for b,p in [('UESB','data/base_uesb.csv'),('LHS','data/datasets/base_lhs.csv'),('Random','data/datasets/base_random.csv')]}
dataset_stats=[]
for b,g in datasets.items():
    s=g.best_docking_score;l=g.peptide_fasta_sequence.str.len()
    check('Dados únicos e finitos',g.peptide_fasta_sequence.is_unique and np.isfinite(s).all(),b)
    dataset_stats.append(dict(base=b,n=len(g),score_mean=s.mean(),score_sd=s.std(ddof=1),score_min=s.min(),score_max=s.max(),
                              length_mean=l.mean(),length_sd=l.std(ddof=1),length_min=l.min(),length_max=l.max()))
save('estatisticas_bases.csv',pd.DataFrame(dataset_stats))

training={};metadata={};inventory=[];initial=None;fold_frames=[];prediction_frames=[]
for folder in sorted((ROOT/'results/modular').glob('training_*')):
    c=jr(folder/'training_configuration.json');s=read(folder/'surrogate_cv_summary.csv');m=read(folder/'trained_models.csv')
    b=BASE_IDS[m.dataset_id.iloc[0]];family='ESM-2' if set(s.descriptors)=={'esm2_vinicius'} else 'Tradicional'
    if len(s)==5 and family=='Tradicional':
        initial=(folder,s);inventory.append(dict(base=b,family=family,training=rel(folder),status='AAC inicial duplicado; excluído da grade',n_models=5));continue
    check('Grade de treino completa',len(s)==(5 if family=='ESM-2' else 50) and (b,family) not in training,f'{b}/{family}')
    check('CV 10x10 seed 42 sem hold-out',c['config']['n_splits']==c['config']['n_repeats']==10
          and c['config']['seed']==42 and c['config']['test_fraction']==0 and not c['test_rows'],f'{b}/{family}')
    dev=c['development_rows'];check('Mesmas linhas originais no desenvolvimento',dev==list(range(len(datasets[b]))),f'{b}/{family}')
    folds=read(folder/'surrogate_cv_folds.csv');pred=read(folder/'surrogate_cv_predictions.csv')
    for metric in ['rmse','mae','r2']:
        ag=folds.groupby('model_id')[metric].agg(['mean','std','count']);raw=s.set_index('model_id').loc[ag.index]
        check('100 dobras por modelo',ag['count'].eq(100).all(),f'{b}/{family}/{metric}')
        for st in ['mean','std']:
            check('Métrica CV conferida nas dobras',np.allclose(ag[st],raw[f'{metric}_{st}'],rtol=0,atol=1e-9),f'{b}/{family}/{metric}/{st}')
    for row in s.itertuples():
        meta=jr(ROOT/'results/modular/models'/row.model_id/'metadata.json');metadata[row.model_id]=meta
        check('Metadata do mesmo treino',meta['training_id']==c['training_id'] and meta['dataset_fingerprint']==c['dataset_fingerprint'],row.model_id)
        if family=='ESM-2':
            contract=meta['representation_contract']
            check('Contrato ESM-2 congelado e dimensionado',contract['output_dimension']==320 and contract['layer']==6
                  and contract['frozen'] and not contract['fine_tuning'] and contract['preprocessing']=='StandardScaler'
                  and contract['max_length']==50 and not contract['truncation'],row.model_id)
            check('Revisão fixa nos 15 modelos ESM-2',contract['revision']=='c731040fcd8d73dceaa04b0a8e6329b345b0f5df',row.model_id)
    s.insert(0,'base',b);s.insert(1,'family',family);s['training_folder']=rel(folder);s['holdout_rmse']=np.nan;s['holdout_r2']=np.nan
    s['cv_seconds']=s.model_id.map(folds.groupby('model_id').seconds.sum())
    folds.insert(0,'base',b);folds.insert(1,'family',family);pred.insert(0,'base',b);pred.insert(1,'family',family)
    fold_frames.append(folds);prediction_frames.append(pred)
    training[(b,family)]=dict(folder=folder,config=c,summary=s,predictions=pred,folds=folds)
    inventory.append(dict(base=b,family=family,training=rel(folder),status='incluído',n_models=len(s),fingerprint=c['dataset_fingerprint'],n_rows=len(dev),holdout=0))
check('Seis grades completas',len(training)==6)
old=initial[1].set_index('config');later=training[('LHS','Tradicional')]['summary'].set_index('config').loc[old.index]
check('AAC inicial não representa réplica independente',np.allclose(old[['rmse_mean','r2_mean']],later[['rmse_mean','r2_mean']],atol=1e-12,rtol=0))
ranking=pd.concat([training[(b,f)]['summary'] for b in BASES for f in ['Tradicional','ESM-2']],ignore_index=True)
ranking=ranking.sort_values(['base','rmse_mean','config'],kind='stable').reset_index(drop=True)
ranking['rank_cv']=ranking.groupby('base').cumcount()+1
ranking['rank_family']=ranking.groupby(['base','family']).cumcount()+1
all_folds=pd.concat(fold_frames,ignore_index=True);all_predictions=pd.concat(prediction_frames,ignore_index=True)
oof_leaders=[];oof_metrics=[];paired=[]
for b in BASES:
    trad=training[(b,'Tradicional')];esm=training[(b,'ESM-2')]
    check('Fingerprint idêntico entre famílias',trad['config']['dataset_fingerprint']==esm['config']['dataset_fingerprint'],b)
    ref=trad['predictions'].loc[trad['predictions'].model_id.eq(trad['summary'].iloc[0].model_id)].sort_values(['fold','row'])
    cols=['fold','row','observed','sequence']
    for mid,g in esm['predictions'].groupby('model_id'):
        g=g.sort_values(['fold','row'])
        check('Partições OOF idênticas entre ESM-2 e histórico',len(g)==len(ref) and
              np.array_equal(g[cols].to_numpy(),ref[cols].to_numpy()),mid)
    leader=ranking.loc[ranking.base.eq(b)].iloc[0]
    p=all_predictions.loc[all_predictions.model_id.eq(leader.model_id)].copy()
    check('OOF do novo líder corresponde aos dados originais',np.array_equal(p.observed.to_numpy(),datasets[b].best_docking_score.iloc[p.row].to_numpy())
          and np.array_equal(p.sequence.to_numpy(),datasets[b].peptide_fasta_sequence.iloc[p.row].to_numpy()) and p.groupby('row').size().eq(10).all(),b)
    pooled=1-np.square(p.predicted-p.observed).sum()/np.square(p.observed-p.observed.mean()).sum()
    oof_leaders.append(p);oof_metrics.append(dict(base=b,model_id=leader.model_id,config=leader.config,n=len(p),pooled_r2=pooled,fold_r2=leader.r2_mean))
    for model in MODELS:
        classical=ranking.loc[ranking.base.eq(b)&ranking.family.eq('Tradicional')&ranking.model.eq(model)].sort_values('rmse_mean').iloc[0]
        new=ranking.loc[ranking.base.eq(b)&ranking.family.eq('ESM-2')&ranking.model.eq(model)].iloc[0]
        paired.append(dict(base=b,model=model,classical_config=classical.config,classical_model_id=classical.model_id,
            classical_rmse=classical.rmse_mean,esm_model_id=new.model_id,esm_rmse=new.rmse_mean,
            delta_rmse=new.rmse_mean-classical.rmse_mean,percent_reduction=100*(classical.rmse_mean-new.rmse_mean)/classical.rmse_mean,
            esm_better=new.rmse_mean<classical.rmse_mean))
save('ranking_preditivo.csv',ranking);save('comparacao_por_regressor.csv',pd.DataFrame(paired))
save('inventario_treinamentos.csv',pd.DataFrame(inventory));save('oof_lideres.csv',pd.concat(oof_leaders,ignore_index=True));save('oof_metricas.csv',pd.DataFrame(oof_metrics))
save('folds_todos.csv',all_folds)
dump('dados/metadados_modelos.json',metadata)

ga={};ga_inventory=[];all_runs=[];all_history=[];all_top=[];all_domain=[]
for folder in sorted((ROOT/'results/modular').glob('optimization_*')):
    c=jr(folder/'experiment.json');b=BASE_IDS[c['dataset']['dataset_id']]
    fam='ESM-2' if all(metadata[mid]['representation']=='esm2_vinicius' for mid in c['model_ids']) else 'Tradicional'
    if not (folder/'ga_runs.csv').exists():
        ga_inventory.append(dict(base=b,family=fam,folder=rel(folder),experiment_id=c['experiment_id'],status='incompleto; sem ga_runs.csv; não contado como réplica',n_runs=0));continue
    r=read(folder/'ga_runs.csv');h=read(folder/'ga_history.csv');t=read(folder/'top10_by_model.csv');domain=read(folder/'applicability_domain.csv')
    check('Uma campanha concluída por família/base',(b,fam) not in ga,f'{b}/{fam}')
    expected=5 if fam=='ESM-2' else 50
    check('Dez buscas completas por configuração',len(r)==expected*10 and r.groupby('model_id').run.nunique().eq(10).all()
          and r.groupby('model_id').seed.nunique().eq(10).all(),f'{b}/{fam}')
    check('Mesmo protocolo e orçamento nominal AG',c['ga']==next(iter(ga.values()))['config']['ga'] if ga else True,f'{b}/{fam}')
    check('Mesma coorte no treino e AG',set(r.model_id)==set(training[(b,fam)]['summary'].model_id),f'{b}/{fam}')
    check('Top 10 original distinto',len(t)==expected*10 and not t.duplicated(['model_id','peptide']).any(),f'{b}/{fam}')
    for frame in [r,h,t,domain]:frame.insert(0,'base',b);frame.insert(1,'family',fam)
    t=t.rename(columns={'rank':'rank_predicted_top10'})
    ga[(b,fam)]=dict(folder=folder,config=c,runs=r,history=h,top=t)
    ga_inventory.append(dict(base=b,family=fam,folder=rel(folder),experiment_id=c['experiment_id'],status='incluído',n_runs=len(r),elapsed_seconds=c['elapsed_seconds']))
    all_runs.append(r);all_history.append(h);all_top.append(t);all_domain.append(domain)
check('Seis campanhas AG concluídas',len(ga)==6)
runs=pd.concat(all_runs,ignore_index=True);history=pd.concat(all_history,ignore_index=True);original_top=pd.concat(all_top,ignore_index=True)
external={};ext_frames=[];ext_inventory=[];reference_consistency=[]
for folder in sorted((ROOT/'results/external_validations').iterdir()):
    c=jr(folder/'external_validation.json');e=read(folder/'external_validation_peptides.csv');b=BASE_IDS[e.dataset_id.iloc[0]]
    fam='ESM-2' if all(metadata[mid]['representation']=='esm2_vinicius' for mid in e.model_id.unique()) else 'Tradicional'
    check('Docking corresponde à campanha AG concluída',c['experiment_id']==ga[(b,fam)]['config']['experiment_id'],f'{b}/{fam}')
    poses=read(folder/'external_validation_poses.csv',usecols=['peptide','rank','docking_score'])
    rank1=poses.loc[poses['rank'].eq(1)].set_index('peptide').docking_score
    check('Scores rank1 conferidos nas poses',rank1.index.is_unique and np.allclose(e.observed_docking_score,e.peptide.map(rank1),rtol=0,atol=1e-9),f'{b}/{fam}')
    check('Protocolos externos exploratórios',not c['comparable'] and c['protocol']['verification_status']=='UNVERIFIED'
          and not e.comparison_eligible.any(),f'{b}/{fam}')
    check('Pares exatos e scores finitos',not e.duplicated(['model_id','peptide']).any() and np.isfinite(e[['predicted_score','observed_docking_score']]).all().all(),f'{b}/{fam}')
    e.insert(0,'base',b);e.insert(1,'family',fam);e['source_file']=rel(folder/'external_validation_peptides.csv');e['source_row_0base']=e.index
    external[(b,fam)]=dict(folder=folder,config=c,pairs=e,rank1=rank1);ext_frames.append(e)
    ext_inventory.append(dict(base=b,family=fam,folder=rel(folder),experiment_id=c['experiment_id'],n_pairs=len(e),n_sequences=e.peptide.nunique(),
                              poses=len(poses),campaign_id=c['protocol'].get('campaign_id'),verification='UNVERIFIED',comparable=False))
for b in BASES:
    a=external[(b,'Tradicional')]['rank1'];e=external[(b,'ESM-2')]['rank1'];common=a.index.intersection(e.index)
    reference_consistency.append(dict(base=b,n_shared=len(common),max_abs_score_difference=float((a.loc[common]-e.loc[common]).abs().max()) if len(common) else None))
all_external=pd.concat(ext_frames,ignore_index=True)
e_columns=['model_id','peptide','predicted_score','observed_docking_score','source_file','source_row_0base','runs_evaluated','is_top10_candidate']
top=original_top.rename(columns={'predicted_score':'predicted_ga'}).merge(all_external[e_columns],on=['model_id','peptide'],how='left',validate='one_to_one')
observed=top.observed_docking_score.notna()
check('Previsões do Top 10 original pareadas corretamente',np.allclose(top.loc[observed,'predicted_ga'],top.loc[observed,'predicted_score'],rtol=0,atol=1e-9))
check('Todos os Top 10 observados identificados',int(all_external.is_top10_candidate.sum())==int(observed.sum())==1640)
run_pairs=runs.rename(columns={'predicted_score':'predicted_ga'}).merge(all_external[e_columns],left_on=['model_id','best_peptide'],right_on=['model_id','peptide'],how='left',validate='many_to_one')
summary=[];cohorts=[];posthoc=[];per_run_available=[];per_run_stats=[]
for row in ranking.itertuples():
    g=top.loc[top.model_id.eq(row.model_id)];matched=g.loc[g.observed_docking_score.notna()]
    full=all_external.loc[all_external.model_id.eq(row.model_id)];rr=run_pairs.loc[run_pairs.model_id.eq(row.model_id)]
    metrics=stats(matched)
    summary.append(dict(base=row.base,family=row.family,model_id=row.model_id,config=row.config,model=row.model,descriptors=row.descriptors,
                        rank_cv=row.rank_cv,rank_family=row.rank_family,cv_rmse=row.rmse_mean,cv_sd=row.rmse_std,complete_top10=len(matched)==10,
                        selected_n=len(g),n_seen_training=int(g.seen_in_training.sum()),full_n=len(full),
                        n_runs=len(rr),run_winners_observed=int(rr.observed_docking_score.notna().sum()),**metrics))
    for scope,frame in [('top10_original',matched),('todos_pares',full),('todos_fora_treino',full.loc[~full.seen_in_training]),
                         ('vencedores_previstos_por_execucao',rr.loc[rr.observed_docking_score.notna()])]:
        cohorts.append(dict(base=row.base,family=row.family,model_id=row.model_id,config=row.config,scope=scope,**stats(frame)))
    chosen=full.sort_values(['observed_docking_score','peptide']).drop_duplicates('peptide').head(10).copy();chosen['rank_observed_posthoc']=range(1,len(chosen)+1);posthoc.append(chosen)
    # Melhores observados disponíveis por busca: seleção posterior, cobertura explícita.
    for scope in ['todos_AD','novos_AD']:
        available_records=[]
        for run in range(1,11):
            a=full.loc[full.runs_evaluated.fillna('').astype(str).apply(lambda text:run in {int(x.strip()) for x in text.split(';') if x.strip()})&full.within_applicability_domain]
            if scope=='novos_AD':a=a.loc[~a.seen_in_training]
            a=a.sort_values(['observed_docking_score','peptide']);source_run=rr.loc[rr.run.eq(run)].iloc[0]
            rec=dict(base=row.base,family=row.family,model_id=row.model_id,config=row.config,scope=scope,run=run,seed=source_run.seed,n_available=len(a),
                     peptide=a.peptide.iloc[0] if len(a) else None,predicted_score=a.predicted_score.iloc[0] if len(a) else np.nan,
                     observed_docking_score=a.observed_docking_score.iloc[0] if len(a) else np.nan)
            available_records.append(rec);per_run_available.append(rec)
        a=pd.DataFrame(available_records);valid=a.loc[a.observed_docking_score.notna()]
        per_run_stats.append(dict(base=row.base,family=row.family,model_id=row.model_id,config=row.config,scope=scope,
                                  n_available_min=a.n_available.min(),n_available_max=a.n_available.max(),rank_ag=np.nan,**stats(valid)))
summary=pd.DataFrame(summary)
summary['rank_ag']=np.nan;summary['rank_external_error']=np.nan;summary['rank_ag_family']=np.nan
for b in BASES:
    g=summary.loc[summary.base.eq(b)&summary.complete_top10]
    summary.loc[g.index,'rank_ag']=g.observed_mean.rank(method='min')
    summary.loc[g.index,'rank_external_error']=g.rmse.rank(method='min')
    for fam in ['Tradicional','ESM-2']:
        z=g.loc[g.family.eq(fam)];summary.loc[z.index,'rank_ag_family']=z.observed_mean.rank(method='min')
summary['rank_cohort_n']=summary.base.map(summary.loc[summary.complete_top10].groupby('base').size())
summary['predictive_leader']=summary.rank_cv.eq(1)
leaders=summary.loc[summary.predictive_leader].copy();leader_pairs=[];comparison=[];leader_changes=[]
for b in BASES:
    l=leaders.loc[leaders.base.eq(b)].iloc[0];c=summary.loc[summary.base.eq(b)&summary.family.eq('Tradicional')].sort_values('cv_rmse').iloc[0]
    g=summary.loc[summary.base.eq(b)&summary.complete_top10];e=g.sort_values(['observed_mean','config']).iloc[0];error=g.sort_values(['rmse','config']).iloc[0]
    p=top.loc[top.model_id.eq(l.model_id)].sort_values(['observed_docking_score','peptide']).copy();p['rank_external']=range(1,len(p)+1)
    p['signed_error']=p.predicted_score-p.observed_docking_score;p['absolute_error']=p.signed_error.abs();leader_pairs.append(p)
    check('Novo líder com dez observados fora do treino',p.observed_docking_score.notna().sum()==10 and not p.seen_in_training.any(),b)
    comparison.append(dict(base=b,predictive_config=l.config,predictive_model_id=l.model_id,cv_rmse=l.cv_rmse,
                           evolutionary_config=e.config,evolutionary_model_id=e.model_id,rank_ag_predictive=l.rank_ag,
                           rank_cohort_n=l.rank_cohort_n,predictive_mean=l.observed_mean,predictive_sd=l.observed_sd,
                           evolutionary_mean=e.observed_mean,evolutionary_sd=e.observed_sd,difference=l.observed_mean-e.observed_mean,
                           coincided=l.model_id==e.model_id,min_external_error_config=error.config,
                           predictive_has_lowest_external_error=l.model_id==error.model_id))
    leader_changes.append(dict(base=b,previous_config=c.config,previous_model_id=c.model_id,previous_rmse=c.cv_rmse,
                               previous_external_mean=c.observed_mean,previous_ag_rank=c.rank_ag,
                               previous_ag_rank_family=c.rank_ag_family,
                               previous_cohort_n=int(summary.loc[summary.base.eq(b)&summary.family.eq('Tradicional')&summary.complete_top10].shape[0]),
                               previous_cv_rank_extended=c.rank_cv,new_config=l.config,new_model_id=l.model_id,
                               new_rmse=l.cv_rmse,rmse_reduction_pct=100*(c.cv_rmse-l.cv_rmse)/c.cv_rmse,
                               new_external_mean=l.observed_mean,new_ag_rank=l.rank_ag))
comparison=pd.DataFrame(comparison);leader_changes=pd.DataFrame(leader_changes)
posthoc=pd.concat(posthoc,ignore_index=True)
posthoc_stats=[]
for mid,g in posthoc.groupby('model_id'):
    row=ranking.loc[ranking.model_id.eq(mid)].iloc[0]
    posthoc_stats.append(dict(base=row.base,family=row.family,model_id=mid,config=row.config,model=row.model,descriptors=row.descriptors,**stats(g)))
correlations=[]
for b in BASES:
    for fam in ['Todas','Tradicional','ESM-2']:
        g=summary.loc[summary.base.eq(b)&summary.complete_top10]
        if fam!='Todas':g=g.loc[g.family.eq(fam)]
        correlations.append(dict(base=b,family=fam,n=len(g),spearman=float(spearmanr(g.cv_rmse,g.observed_mean).statistic)))
save('inventario_ag.csv',pd.DataFrame(ga_inventory));save('inventario_docking.csv',pd.DataFrame(ext_inventory));save('referencias_compartilhadas.csv',pd.DataFrame(reference_consistency))
save('ranking_ag_top10_original.csv',summary);save('top10_original_pareado.csv',top);save('pares_externos_completos.csv',all_external)
save('execucoes_vencedores.csv',run_pairs);save('estatisticas_coortes.csv',pd.DataFrame(cohorts));save('melhores_disponiveis_execucao.csv',pd.DataFrame(per_run_available));save('melhores_disponiveis_resumos.csv',pd.DataFrame(per_run_stats))
save('top10_observado_posthoc.csv',posthoc);save('top10_posthoc_resumos.csv',pd.DataFrame(posthoc_stats));save('lideres_ampliados.csv',leaders)
save('lideres_peptideos.csv',pd.concat(leader_pairs,ignore_index=True));save('correspondencia_lideres.csv',comparison);save('mudanca_lideres.csv',leader_changes)
save('correlacoes_exploratorias.csv',pd.DataFrame(correlations));save('historico_ag.csv',history);save('execucoes_ag.csv',runs)
save('dominio_aplicabilidade.csv',pd.concat(all_domain,ignore_index=True))
params=[]
specs={'BR':['max_iter','tol','alpha_1','alpha_2','lambda_1','lambda_2','fit_intercept'],
       'RF':['n_estimators','max_depth','min_samples_split','min_samples_leaf','criterion','max_features','bootstrap'],
       'KNN':['n_neighbors','weights','metric','p'],'SVR':['C','kernel','degree','epsilon','gamma'],
       'MLP':['hidden_layer_sizes','activation','solver','max_iter','alpha','learning_rate_init','early_stopping']}
for family in ['Tradicional','ESM-2']:
    for model,keys in specs.items():
        metas=[metadata[r.model_id] for r in ranking.loc[ranking.family.eq(family)&ranking.model.eq(model)].itertuples()]
        for key in keys:
            def get(m):return m['estimator_parameters'].get('model__'+key,m['estimator_parameters'].get(key))
            vals={str(get(m)) for m in metas};check('Parâmetro fixo compartilhado nas bases',len(vals)==1,f'{family}/{model}/{key}')
            params.append(dict(family=family,model=model,parameter=key,value=next(iter(vals)),distribution='Não aplicável; fixo'))
save('hiperparametros_fixos.csv',pd.DataFrame(params))
sources.update(ROOT/p for p in ['src/sagapep/training.py','src/sagapep/surrogates.py','src/sagapep/optimization.py','src/sagapep/esm2.py','docs/esm2.md','docs/references/Vinicius_cec_pap458s2.pdf'])
dump('evidencias/fontes_sha256.json',[dict(path=rel(p),sha256=sha(p),bytes=p.stat().st_size) for p in sorted(sources)])
dump('evidencias/verificacoes_dados.json',dict(total=len(checks),aprovadas=sum(x['passed'] for x in checks),checks=checks))
dump('evidencias/ambiente.json',dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,novos_treinos=0,novas_inferencias=0,novos_ags=0,novos_dockings=0))
print(leader_changes.to_string(index=False));print(comparison.to_string(index=False))
print('Modelos',len(ranking),'execuções AG',len(runs),'Top10 observados',int(observed.sum()),'verificações',len(checks))
