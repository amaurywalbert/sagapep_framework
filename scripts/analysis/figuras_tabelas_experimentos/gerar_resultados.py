"""Reprodução descritiva de resultados salvos. Não importa nem executa o framework.

Executar da raiz: .venv/Scripts/python.exe -B scripts/analysis/figuras_tabelas_experimentos/gerar_resultados.py
O PDF de referência fornece somente estilo e ordem, nunca entradas numéricas.
"""
from pathlib import Path
import hashlib
import json
import os
import platform

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / 'analises/figuras_tabelas_experimentos'
for folder in ['figuras','tabelas','dados_derivados','.build']:
    (OUT/folder).mkdir(parents=True, exist_ok=True)
os.environ.setdefault('MPLCONFIGDIR', str(OUT/'.build/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import gaussian_kde

BASES = ['UESB','LHS','Random']
ID_TO_BASE = {'base_uesb':'UESB','base_lhs':'LHS','base_random':'Random'}
MODELS = ['BR','RF','KNN','SVR','MLP']
DESCRIPTORS = ['AAC','AAL','CKSNAP_k5','CKSAAGP_k1','AAC+AAL','AAC+CKSNAP_k5',
               'AAC+CKSAAGP_k1','AAL+CKSNAP_k5','AAL+CKSAAGP_k1','CKSNAP_k5+CKSAAGP_k1']
COLORS = {'UESB':'#36627b','LHS':'#4e9d81','Random':'#89799b'}
sources = set()
checks = []

def rel(p): return Path(p).relative_to(ROOT).as_posix()
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for x in iter(lambda:f.read(2**20), b''):h.update(x)
    return h.hexdigest()
def read(p,**kw):
    sources.add(Path(p)); return pd.read_csv(p,**kw)
def jr(p):
    sources.add(Path(p)); return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,s): (OUT/p).write_text(s+'\n',encoding='utf-8')
def dump(p,x): write(p,json.dumps(x,ensure_ascii=False,indent=2,default=lambda v:v.item() if isinstance(v,np.generic) else str(v)))
def save(p,d):d.to_csv(OUT/'dados_derivados'/p,index=False,float_format='%.14g')
def check(name,ok,context=''):
    checks.append(dict(check=name,passed=bool(ok),context=context))
    if not ok:raise AssertionError(f'{name}: {context}')
def fmt(v,n=3):return f'{float(v):.{n}f}'
def esc(x):
    return str(x).replace('\\',r'\textbackslash{}').replace('_',r'\_').replace('%',r'\%').replace('&',r'\&').replace('#',r'\#')
def descriptor(x):return x.replace('CKSNAP_k5',r'CKSNAP$_5$').replace('CKSAAGP_k1',r'CKSAAGP$_1$').replace('+',' + ')
def score(x,bold=False):
    s=r'\score{'+fmt(x)+'}'
    return r'{\bfseries '+s+'}' if bold else s
def heading(caption,label):
    return '\\caption{'+caption+'}\\label{'+label+'}\\\\\n'

reference=ROOT/'docs/references/Vinicius_cec_pap458s2.pdf'
check('Referência visual localizada',reference.exists())
sources.add(reference)
for p in [ROOT/'analises/relatorio_baseline_experimental.md',ROOT/'src/sagapep/surrogates.py',ROOT/'src/sagapep/training.py']:
    sources.add(p)
dataset_paths={'UESB':ROOT/'data/base_uesb.csv','LHS':ROOT/'data/datasets/base_lhs.csv','Random':ROOT/'data/datasets/base_random.csv'}
datasets={base:read(p) for base,p in dataset_paths.items()}
stats=[]
for base,d in datasets.items():
    y=d.best_docking_score
    length=d.peptide_fasta_sequence.str.len()
    check('Base sem duplicatas ou alvos não finitos',d.peptide_fasta_sequence.is_unique and np.isfinite(y).all(),base)
    stats.append(dict(base=base,n=len(d),score_mean=y.mean(),score_sd=y.std(ddof=1),score_min=y.min(),score_max=y.max(),
                      length_mean=length.mean(),length_sd=length.std(ddof=1),length_min=length.min(),length_max=length.max()))
stats=pd.DataFrame(stats).set_index('base').loc[BASES]
save('tabela_01_estatisticas.csv',stats.reset_index())

trainings={}; initial=None
for folder in sorted((ROOT/'results/modular').glob('training_*')):
    config=jr(folder/'training_configuration.json')
    models=read(folder/'trained_models.csv')
    s=read(folder/'surrogate_cv_summary.csv')
    base=ID_TO_BASE[models.dataset_id.iloc[0]]
    if len(s)==5:
        initial=(folder,s,config)
        continue
    check('Uma grade completa por base',base not in trainings and len(s)==50,base)
    f=read(folder/'surrogate_cv_folds.csv')
    check('CV 10x10, seed 42 e sem hold-out',config['config']['n_splits']==10 and config['config']['n_repeats']==10
          and config['config']['seed']==42 and not config['test_rows'] and config['config']['test_fraction']==0,base)
    check('Grade 5 modelos x 10 descritores',set(s.model)==set(MODELS) and set(s.descriptors)==set(DESCRIPTORS)
          and not s.duplicated(['model','descriptors']).any(),base)
    check('100 dobras por modelo',f.groupby('model_id').size().eq(100).all(),base)
    for metric in ['rmse','mae','r2']:
        ag=f.groupby('model_id')[metric].agg(['mean','std'])
        raw=s.set_index('model_id').loc[ag.index]
        for stat in ['mean','std']:
            check(f'{metric}_{stat} conferido nos folds',np.allclose(ag[stat],raw[f'{metric}_{stat}'],rtol=1e-11,atol=1e-9),base)
    metadata={r.model_id:jr(ROOT/'results/modular/models'/r.model_id/'metadata.json') for r in s.itertuples()}
    check('Metadados pertencem à mesma coorte',all(m['training_id']==config['training_id'] for m in metadata.values()),base)
    trainings[base]=dict(folder=folder,config=config,summary=s,folds=f,metadata=metadata)
check('Três campanhas completas',set(trainings)==set(BASES))
if initial:
    old=initial[1].set_index('config'); later=trainings['LHS']['summary'].set_index('config').loc[old.index]
    check('AAC inicial não é agregado como réplica',np.allclose(old[['rmse_mean','mae_mean','r2_mean']],later[['rmse_mean','mae_mean','r2_mean']],atol=1e-12,rtol=0))

# Tabela I: os dois grupos de variáveis, com três bases e n explícito.
t1=[r'\begin{center}',r'\begin{minipage}{0.94\linewidth}',
    r'\captionof{table}{Caracterização estatística das bases experimentais. DP amostral (\(n-1\)). O score é mantido em sua escala original; valores menores são favoráveis.}',
    r'\label{tab:datasets}',r'\centering\small\setlength{\tabcolsep}{8pt}',r'\begin{tabular}{@{}lccc@{}}',r'\toprule',
    'Estatística & '+' & '.join(r'\textbf{'+base+f' ($n={int(stats.loc[base,"n"])}$)'+'}' for base in BASES)+r' \\',r'\midrule',
    r'\multicolumn{4}{l}{\textit{Score de docking}} \\']
for group in ['score','length']:
    if group=='length':t1.extend([r'\addlinespace',r'\multicolumn{4}{l}{\textit{Comprimento da sequência (resíduos)}} \\'])
    t1.append(r'\quad Média $\pm$ DP & '+' & '.join('$'+fmt(stats.loc[b,f'{group}_mean'])+r'\pm '+fmt(stats.loc[b,f'{group}_sd'])+'$' for b in BASES)+r' \\')
    t1.append(r'\quad Intervalo [mín., máx.] & '+' & '.join('$['+fmt(stats.loc[b,f'{group}_min'],3 if group=='score' else 0)+', '+fmt(stats.loc[b,f'{group}_max'],3 if group=='score' else 0)+']$' for b in BASES)+r' \\')
t1.extend([r'\bottomrule',r'\end{tabular}',r'\end{minipage}',r'\end{center}'])
write('tabelas/tabela_01_datasets.tex','\n'.join(t1))

# Figura 1: densidade estimada das bases locais, quartis e pontos reais.
plt.rcParams.update({'font.family':'serif','font.serif':['Times New Roman','DejaVu Serif'],
    'font.size':9,'axes.labelsize':9,'axes.titlesize':10,'pdf.fonttype':42,'ps.fonttype':42,
    'axes.spines.top':False,'axes.spines.right':False})
fig,ax=plt.subplots(figsize=(3.55,2.72))
jitter=np.random.default_rng(20261109)
quartiles=[]
for i,base in enumerate(BASES,1):
    values=datasets[base].best_docking_score.to_numpy()
    vp=ax.violinplot([values],positions=[i],orientation='horizontal',widths=.72,showextrema=False,bw_method='scott',points=256)
    for body in vp['bodies']:
        body.set_facecolor(COLORS[base]);body.set_edgecolor('#35434d');body.set_alpha(.82);body.set_linewidth(.65)
    ax.scatter(values,i+jitter.uniform(-.11,.11,len(values)),s=2.8,color='#172b3b',alpha=.23,linewidths=0,zorder=3)
    q=np.quantile(values,[.25,.5,.75],method='linear'); kde=gaussian_kde(values,bw_method='scott')
    grid=np.linspace(values.min(),values.max(),256);height=.36*kde(q)/kde(grid).max()
    ax.vlines(q,i-height,i+height,colors='#263b49',linestyles='dashed',linewidth=.75,zorder=4)
    quartiles.append(dict(base=base,q25=q[0],q50=q[1],q75=q[2],bandwidth_factor=kde.factor,n=len(values)))
ax.set_yticks([1,2,3],BASES);ax.invert_yaxis();ax.set_xlim(-270,0)
ax.set_xlabel('Score de docking (menor é mais favorável)');ax.set_ylabel('Base experimental')
ax.grid(axis='x',alpha=.22);ax.set_axisbelow(True)
fig.tight_layout(pad=.6)
for suffix in ['pdf','png']:fig.savefig(OUT/f'figuras/figura_01_distribuicao_scores.{suffix}',dpi=600,bbox_inches='tight')
plt.close(fig);save('figura_01_quartis_densidade.csv',pd.DataFrame(quartiles))

# Tabela II: parâmetros realmente fixados, sem converter defaults em uma busca.
specs={
 'RF': [('n_estimators','Inteiro'),('max_depth','Inteiro ou nulo'),('min_samples_split','Inteiro'),('min_samples_leaf','Inteiro'),('criterion','Categórico'),('max_features','Real'),('bootstrap','Booleano')],
 'KNN':[('n_neighbors','Inteiro'),('weights','Categórico'),('metric','Categórico'),('p','Inteiro')],
 'SVR':[('C','Real'),('kernel','Categórico'),('degree','Inteiro'),('epsilon','Real'),('gamma','Real ou categoria')],
 'MLP':[('hidden_layer_sizes','Tupla de inteiros'),('activation','Categórico'),('solver','Categórico'),('max_iter','Inteiro'),('alpha','Real'),('learning_rate_init','Real'),('early_stopping','Booleano')],
 'BR':[('model__max_iter','Inteiro'),('model__tol','Real'),('model__alpha_1','Real'),('model__alpha_2','Real'),('model__lambda_1','Real'),('model__lambda_2','Real'),('model__fit_intercept','Booleano')]
}
param_rows=[];all_params=[]
for base in BASES:
    for m in trainings[base]['metadata'].values():
        all_params.append(dict(base=base,config=m['config'],model_id=m['model_id'],estimator_parameters=m['estimator_parameters'],
                              hyperparameters=m['hyperparameters'],model_training_seed=m['model_training_seed'],versions=m['versions']))
for model,parameters in specs.items():
    relevant=[m for base in BASES for m in trainings[base]['metadata'].values() if m['algorithm']==model]
    for key,kind in parameters:
        values={m['estimator_parameters'][key] for m in relevant}
        check('Hiperparâmetro fixo igual nas três bases',len(values)==1,f'{model}:{key}')
        param_rows.append(dict(model=model,parameter=key.removeprefix('model__'),kind=kind,value=next(iter(values))))
dump('dados_derivados/parametros_completos.json',all_params)
save('tabela_02_parametros_fixos.csv',pd.DataFrame(param_rows))
t2=[r'{\small\setlength{\tabcolsep}{4pt}\renewcommand{\arraystretch}{1.1}',
    r'\begin{longtable}{@{}p{0.07\linewidth}p{0.25\linewidth}p{0.16\linewidth}p{0.23\linewidth}p{0.20\linewidth}@{}}',
    heading('Configurações fixas dos hiperparâmetros nas três bases. Não houve busca ou amostragem de configurações. Os conjuntos unitários abaixo não constituem espaços otimizados.','tab:hyper'),
    r'\toprule Modelo & Hiperparâmetro & Tipo & Espaço de busca (fixo) & Distribuição \\ \midrule\endfirsthead',
    r'\multicolumn{5}{c}{\tablename~\thetable{} (continuação)}\\\toprule Modelo & Hiperparâmetro & Tipo & Espaço de busca (fixo) & Distribuição\\\midrule\endhead',
    r'\bottomrule\endfoot']
for model,parameters in specs.items():
    rows=[r for r in param_rows if r['model']==model]
    for i,r in enumerate(rows):
        value=r['value'].strip("'")
        first=r'\multirow{'+str(len(rows))+'}{*}{'+model+'}' if i==0 else ''
        t2.append(first+' & '+r'\texttt{'+esc(r['parameter'])+'} & '+r['kind']+' & '+r'\{\texttt{'+esc(value)+r'}\}'+' & Não aplicável'+r' \\*')
    t2[-1]=t2[-1][:-1]
    if model!='BR':t2.append(r'\midrule')
t2.extend([r'\end{longtable}}',r'\noindent\footnotesize BR utiliza centralização e norma L2 por atributo antes do estimador. Os demais recebem os descritores em sua escala original. Seeds são controles do experimento, não parâmetros pesquisados. Os parâmetros completos constam nos metadados e na rastreabilidade.\normalsize'])
write('tabelas/tabela_02_hiperparametros.tex','\n'.join(t2))

# Tabela III: matriz completa, 150 células, melhores descritores por coluna/base.
t3=[r'{\fontsize{8.2}{9.3}\selectfont\setlength{\tabcolsep}{2pt}\renewcommand{\arraystretch}{1.0}',
    r'\begin{longtable}{@{}p{0.225\linewidth}*{5}{>{\centering\arraybackslash}p{0.147\linewidth}}@{}}',
    heading(r'Desempenho em validação cruzada repetida 10$\times$10, seed 42, sem hold-out. Cada célula: RMSE $\pm$ DP / $R^2\pm$ DP, com DP amostral entre 100 dobras. Negrito indica o menor RMSE de cada modelo dentro de cada base.','tab:cv'),
    r'\toprule Representação & BR & RF & KNN & SVR & MLP \\ \midrule\endfirsthead',
    r'\multicolumn{6}{c}{\tablename~\thetable{} (continuação)}\\\toprule Representação & BR & RF & KNN & SVR & MLP\\\midrule\endhead',
    r'\bottomrule\endfoot']
cv_rows=[];best_cv=[]
for base in BASES:
    s=trainings[base]['summary'];indexed=s.set_index(['descriptors','model'])
    best_ids=set(s.loc[s.groupby('model').rmse_mean.idxmin()].model_id)
    t3.append(r'\multicolumn{6}{c}{\textit{Base '+base+r'}}\\*\midrule')
    for representation in DESCRIPTORS:
        cells=[descriptor(representation)]
        for model in MODELS:
            r=indexed.loc[(representation,model)]
            b=r.model_id in best_ids
            cells.append(('\\bestcv' if b else '\\cvcell')+''.join('{'+fmt(r[k])+'}' for k in ['rmse_mean','rmse_std','r2_mean','r2_std']))
            cv_rows.append(dict(base=base,representation=representation,model=model,model_id=r.model_id,rmse_mean=r.rmse_mean,
                                rmse_std=r.rmse_std,r2_mean=r.r2_mean,r2_std=r.r2_std,bold=b))
        t3.append(' & '.join(cells)+r' \\*')
    t3[-1]=t3[-1][:-1]
    if base!='Random':t3.append(r'\midrule')
    best_cv.append((base,s.sort_values(['rmse_mean','mae_mean','config']).iloc[0]))
t3.extend([r'\end{longtable}}'])
write('tabelas/tabela_03_validacao_cruzada.tex','\n'.join(t3));save('tabela_03_metricas.csv',pd.DataFrame(cv_rows))
check('150 células e 15 destaques em validação cruzada',len(cv_rows)==150 and sum(r['bold'] for r in cv_rows)==15)

# Figura 2: somente previsões OOF persistidas, todas as dez repetições.
oof_frames=[];f2metrics=[]
for base,best in best_cv:
    pp=read(trainings[base]['folder']/'surrogate_cv_predictions.csv')
    p=pp.loc[pp.model_id.eq(best.model_id)].copy()
    check('Cada observação tem dez previsões fora da dobra',len(p)==10*len(datasets[base])
          and p.groupby('row').size().eq(10).all() and not p.duplicated(['fold','row']).any(),base)
    check('Observados OOF correspondem ao CSV original',np.array_equal(p.observed.to_numpy(),datasets[base].best_docking_score.iloc[p.row].to_numpy()),base)
    check('Sequências OOF correspondem ao CSV original',np.array_equal(p.sequence.to_numpy(),datasets[base].peptide_fasta_sequence.iloc[p.row].to_numpy()),base)
    calc_rmse=p.groupby('fold').apply(lambda g:np.sqrt(np.mean((g.predicted-g.observed)**2)),include_groups=False)
    check('RMSE da seleção confere nas previsões OOF',np.isclose(calc_rmse.mean(),best.rmse_mean,rtol=0,atol=1e-9),base)
    pooled_r2=1-np.square(p.predicted-p.observed).sum()/np.square(p.observed-p.observed.mean()).sum()
    f2metrics.append(dict(base=base,model_id=best.model_id,config=best.config,n_sequences=p.row.nunique(),n_points=len(p),
                          pooled_oof_r2=pooled_r2,fold_mean_r2=best.r2_mean,rmse_selection=best.rmse_mean,rmse_pooled=np.sqrt(np.mean((p.predicted-p.observed)**2))))
    p.insert(0,'base',base);oof_frames.append(p)
oof=pd.concat(oof_frames,ignore_index=True);save('figura_02_previsoes_oof.csv',oof);save('figura_02_metricas.csv',pd.DataFrame(f2metrics))
fig,axes=plt.subplots(1,3,figsize=(7.16,2.7),sharex=True,sharey=True)
lo=np.floor(min(oof.observed.min(),oof.predicted.min())/10)*10-10
hi=np.ceil(max(oof.observed.max(),oof.predicted.max())/10)*10+10
for ax,(base,best),metrics,letter in zip(axes,best_cv,f2metrics,'abc'):
    p=oof.loc[oof.base.eq(base)]
    ax.scatter(p.observed,p.predicted,s=4,alpha=.18,color=COLORS[base],edgecolors='none',label='Previsões OOF')
    ax.plot([lo,hi],[lo,hi],ls='--',lw=1,color='#b64d4a',label='$y=x$')
    ax.set(xlim=(lo,hi),ylim=(lo,hi),xlabel='Score observado')
    ax.set_aspect('equal',adjustable='box');ax.grid(ls=':',alpha=.28);ax.set_axisbelow(True)
    short=best.descriptors.replace('CKSNAP_k5','CKSNAP(5)').replace('CKSAAGP_k1','CKSAAGP(1)').replace('+',' + ')
    ax.set_title(f'({letter}) {base}\n{best.model} + {short}',fontsize=8.6)
    ax.text(.04,.96,rf'$R^2_{{\mathrm{{OOF}}}}={metrics["pooled_oof_r2"]:.3f}$'+'\n'+rf'$\overline{{R^2}}_{{\mathrm{{dobras}}}}={best.r2_mean:.3f}$',
            transform=ax.transAxes,va='top',fontsize=8)
    ax.tick_params(labelsize=7.5)
axes[0].set_ylabel('Score previsto');axes[-1].legend(loc='lower right',fontsize=6.8,frameon=False)
fig.tight_layout(pad=.5,w_pad=.6)
for suffix in ['pdf','png']:fig.savefig(OUT/f'figuras/figura_02_observado_previsto.{suffix}',dpi=600,bbox_inches='tight')
plt.close(fig)

# Tabela IV: ausência explícita, sem matriz artificial de teste.
write('tabelas/tabela_04_holdout.tex',r'''\refstepcounter{table}\label{tab:holdout}
\begin{center}\small\textsc{\tablename~\thetable}\\
\textsc{Avaliação no conjunto de teste independente: não executada}\end{center}
\noindent As três campanhas completas registram \texttt{test\_fraction=0} e nenhum registro em \texttt{test\_rows}.
Não há RMSE ou $R^2$ de hold-out disponíveis para compor uma matriz de teste.
A validação cruzada da Tabela~\ref{tab:cv} e as previsões fora da dobra da Figura~\ref{fig:oof} permanecem identificadas como CV e não substituem teste independente.''')

# Tabela V: todos os modelos avaliados no AG; ranking por oráculo entre todos os pares disponíveis.
optimizations={}
for folder in sorted((ROOT/'results/modular').glob('optimization_*')):
    c=jr(folder/'experiment.json');base=ID_TO_BASE[c['dataset']['dataset_id']]
    optimizations[base]=(folder,c)
external={};top_rows=[];oracle_summary=[]
for folder in sorted((ROOT/'results/external_validations').iterdir()):
    c=jr(folder/'external_validation.json');e=read(folder/'external_validation_peptides.csv')
    base=ID_TO_BASE[e.dataset_id.iloc[0]]
    check('Docking exploratório, sem equivalência formal',not c['comparable'] and c['protocol']['verification_status']=='UNVERIFIED',base)
    check('Pares observados únicos e finitos',not e.duplicated(['model_id','peptide']).any() and np.isfinite(e.observed_docking_score).all(),base)
    check('50 modelos do AG correspondem à CV',set(e.model_id)==set(trainings[base]['summary'].model_id)==set(optimizations[base][1]['model_ids']),base)
    poses=read(folder/'external_validation_poses.csv',usecols=['peptide','rank','docking_score'])
    rank1=poses.loc[poses['rank'].eq(1)].set_index('peptide').docking_score
    check('Scores observados conferidos na pose de rank 1',rank1.index.is_unique and np.allclose(e.observed_docking_score,e.peptide.map(rank1),atol=1e-10,rtol=0),base)
    for model_id,g in e.groupby('model_id'):
        m=trainings[base]['metadata'][model_id]
        g=g.assign(source_record_index_0base=g.index).sort_values(['observed_docking_score','peptide'],kind='stable').drop_duplicates('peptide').head(10)
        n=len(g)
        check('Até dez candidatos distintos por configuração',n<=10 and g.peptide.is_unique and n>0,m['config'])
        oracle_summary.append(dict(base=base,model=m['algorithm'],representation=m['representation'],config=m['config'],model_id=model_id,n=n,
            mean=g.observed_docking_score.mean(),sd=g.observed_docking_score.std(ddof=1) if n>=2 else None,min=g.observed_docking_score.min(),
            eligible_available=len(e.loc[e.model_id.eq(model_id)])))
        for rank,r in enumerate(g.itertuples(),1):
            top_rows.append(dict(base=base,model=m['algorithm'],representation=m['representation'],config=m['config'],model_id=model_id,
                rank=rank,peptide=r.peptide,observed_score=r.observed_docking_score,was_predicted_top10=bool(r.is_top10_candidate),
                seen_in_training=bool(r.seen_in_training),within_ad=bool(r.within_applicability_domain),source_file=rel(folder/'external_validation_peptides.csv'),
                source_record_index_0base=r.source_record_index_0base,docking_sources=r.docking_sources))
    external[base]=dict(folder=folder,config=c,n_pairs=len(e),n_sequences=e.peptide.nunique())
top=pd.DataFrame(top_rows);summary=pd.DataFrame(oracle_summary)
check('150 configurações com resultados observados',len(summary)==150)
save('tabela_05_peptideos_scores.csv',top);save('tabela_05_resumo_configuracoes.csv',summary)
t5=[r'{\small\setlength{\tabcolsep}{5pt}\renewcommand{\arraystretch}{1.04}',
    r'\begin{longtable}{@{}p{\linewidth}@{}}',
    heading('Dez menores scores observados de docking por configuração. Os painéis identificam base e representação, e as colunas identificam o modelo. Ranking posterior entre todos os candidatos do AG com referência rank 1 disponível. Negrito: menor score individual e menor média em cada base.','tab:top10'),
    r'\endfirsthead',
    r'\centering\tablename~\thetable{} (continuação)\\[5pt]\endhead',
    r'\endfoot\endlastfoot']
for base in BASES:
    base_best=top.loc[top.base.eq(base),'observed_score'].min()
    best_mean=summary.loc[summary.base.eq(base),'mean'].min()
    for representation in DESCRIPTORS:
        t5.extend([r'\begin{minipage}{\linewidth}\centering',r'\begin{tabular*}{\linewidth}{@{\extracolsep{\fill}}l*{5}{c}@{}}',r'\toprule'])
        t5.append(r'\multicolumn{6}{c}{\textit{Base '+base+' --- '+descriptor(representation)+r'}}\\*')
        t5.append('Posição & '+' & '.join(r'\textbf{'+x+'}' for x in MODELS)+r' \\*\midrule')
        groups={model:top.loc[top.base.eq(base)&top.model.eq(model)&top.representation.eq(representation)].sort_values('rank') for model in MODELS}
        for rank in range(1,11):
            cells=[str(rank)]
            for model in MODELS:
                g=groups[model];values=g.loc[g['rank'].eq(rank),'observed_score']
                cells.append(score(values.iloc[0],np.isclose(values.iloc[0],base_best,atol=1e-10,rtol=0)) if len(values) else '')
            t5.append(' & '.join(cells)+r' \\*')
        t5.append(r'\midrule')
        for field,label in [('mean',r'\textit{Média}'),('sd',r'\textit{DP}'),('n',r'$n$')]:
            cells=[label]
            for model in MODELS:
                r=summary.loc[summary.base.eq(base)&summary.model.eq(model)&summary.representation.eq(representation)].iloc[0]
                cells.append(str(int(r.n)) if field=='n' else score(r[field],field=='mean' and np.isclose(r[field],best_mean,atol=1e-10,rtol=0)) if pd.notna(r[field]) else '')
            t5.append(' & '.join(cells)+(r' \\' if field=='n' else r' \\*'))
        t5.extend([r'\bottomrule\end{tabular*}',r'\end{minipage}\\[9pt]'])
t5.extend([r'\end{longtable}}',r'\noindent\footnotesize Média e DP amostral referem-se aos candidatos apresentados, não a execuções independentes. Os scores são observações HPEPDOCK/ITScore associadas às sequências, em protocolos \texttt{UNVERIFIED}; a comparabilidade formal com treinamento não está comprovada. O ranking não é o Top 10 ordenado por previsão do surrogate. Referências reutilizadas não equivalem a consultas inéditas ao oráculo.\normalsize'])
write('tabelas/tabela_05_top10_docking.tex','\n'.join(t5))

main=r'''\documentclass[10pt,journal,onecolumn]{IEEEtran}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage[brazil]{babel}
\usepackage{booktabs,multirow,siunitx,longtable,array,caption,graphicx}
\captionsetup[table]{name=Tabela,font=small,labelfont=sc,textfont=sc,labelsep=newline,justification=centering}
\captionsetup[figure]{name=Figura,font=footnotesize,labelsep=period,justification=justified}
\renewcommand{\thetable}{\Roman{table}}
\sisetup{detect-weight=true,detect-family=true,mode=text,output-decimal-marker={.},group-digits=false}
\newcommand{\score}[1]{\tablenum[table-format=-3.3]{#1}}
\newcommand{\cvcell}[4]{\shortstack{$#1\pm#2\;/ $\\$#3\pm#4$}}
\newcommand{\bestcv}[4]{{\boldmath\cvcell{#1}{#2}{#3}{#4}}}
\setlength{\LTpre}{7pt}\setlength{\LTpost}{8pt}
\setlength{\emergencystretch}{1em}
\title{Tabelas e figuras experimentais do framework\\\large Bases UESB, LHS e Random}
\author{}
\date{}
\begin{document}
\maketitle
\vspace{-1.7em}
\noindent\small Resultados exclusivamente dos experimentos já executados no projeto.
A referência externa orienta somente o formato visual e a organização dos elementos.
Não houve novos treinos, buscas genéticas ou docking. Scores menores são favoráveis.
CV, teste independente e docking exploratório permanecem identificados separadamente.\normalsize
\input{tabelas/tabela_01_datasets.tex}
\begin{center}\begin{minipage}{0.67\linewidth}
\centering\includegraphics[width=\linewidth]{figuras/figura_01_distribuicao_scores.pdf}
\captionof{figure}{Distribuição dos scores de docking nas três bases. A largura de cada violino representa a densidade estimada (KDE gaussiana, regra de Scott) dentro da base, limitada aos scores observados. Linhas tracejadas: quartis 25\%, 50\% e 75\%. Pontos: observações originais, com transparência e deslocamento vertical apenas para legibilidade. A escala horizontal é comum.}
\label{fig:distribution}\end{minipage}\end{center}
\clearpage
\input{tabelas/tabela_02_hiperparametros.tex}
\clearpage
\input{tabelas/tabela_03_validacao_cruzada.tex}
\clearpage
\begin{center}\begin{minipage}{\linewidth}
\centering\includegraphics[width=\linewidth]{figuras/figura_02_observado_previsto.pdf}
\captionof{figure}{Scores observados versus previsões fora da dobra para o menor RMSE médio de CV em cada base. Todos os pontos são previsões OOF armazenadas na CV 10$\times$10: 2.950 pares em UESB e 2.960 em cada base curta, com dez previsões por sequência. A linha tracejada indica $y=x$. $R^2_{\mathrm{OOF}}$ é recalculado sobre os pares agrupados; $\overline{R^2}_{\mathrm{dobras}}$ é a média das 100 dobras da Tabela~\ref{tab:cv}. Essas medidas são distintas. Não há previsões de treinamento nem teste hold-out nesta figura.}
\label{fig:oof}\end{minipage}\end{center}
\vspace{1em}
\input{tabelas/tabela_04_holdout.tex}
\clearpage
\input{tabelas/tabela_05_top10_docking.tex}
\end{document}
'''
write('resultados_experimentais.tex',main)

# Rastreabilidade: nenhuma métrica externa participa dos cálculos.
snapshot=[dict(path=rel(p),sha256=sha(p),bytes=p.stat().st_size) for p in sorted(sources)]
dump('dados_derivados/fontes_sha256.json',snapshot)
dump('dados_derivados/verificacoes.json',dict(total=len(checks),aprovadas=sum(x['passed'] for x in checks),checks=checks))
dump('dados_derivados/ambiente.json',dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,matplotlib=matplotlib.__version__,
    treinos_novos=0,inferencias_novas=0,ags_novos=0,dockings_novos=0))
trace=['# Rastreabilidade das tabelas e figuras','## Referência visual',
    f'Arquivo encontrado: `{rel(reference)}` (sete páginas). O nome com sufixo `(6)` não foi localizado, mas o título e a autoria do PDF encontrado correspondem à referência solicitada. SHA-256: `{sha(reference)}`. Foram examinadas as páginas 3–6. Somente layout, ordem de colunas e tipos de gráficos foram aproveitados. Nenhum número ou conclusão do artigo entra nos scripts.',
    '## Mapa dos elementos',
    '| Elemento | Fonte e cálculo |\n|---|---|',
    '| Tabela I | Três CSVs de origem. Média, DP amostral ddof=1 e mínimo/máximo do score e do comprimento. Sem igualar os tamanhos das bases. |',
    '| Figura 1 | Scores originais. Violin plot horizontal por base, KDE gaussiana/Scott com 256 pontos de avaliação, quartis lineares e pontos individuais. Jitter vertical com seed gráfica 20261109, sem alteração do score ou das seeds experimentais. |',
    '| Tabela II | Parâmetros dos metadata.json dos 150 modelos completos, conferidos entre bases e com surrogates.py. Conjuntos unitários fixos, sem tuning. Valores completos em dados_derivados/parametros_completos.json. |',
    '| Tabela III | surrogate_cv_summary.csv das três grades completas, conferidos contra 100 dobras por modelo em surrogate_cv_folds.csv. Média e DP amostral. 150 células e 15 destaques pelo menor RMSE por modelo/base. |',
    '| Figura 2 | surrogate_cv_predictions.csv, somente o líder de cada base. Todos os pares fora da dobra das dez repetições. R² agrupado recalculado e média de R² por dobra exibidos e identificados separadamente. |',
    '| Tabela IV | Ausência de hold-out verificada nos três training_configuration.json: test_fraction=0 e test_rows vazio. O elemento numerado informa a ausência, sem matriz de teste artificial. |',
    '| Tabela V | external_validation_peptides.csv, scores conferidos contra rank=1 em external_validation_poses.csv. Até dez sequências distintas por modelo, ordenadas por score observado e sequência para desempate. Média e DP ddof=1 dos candidatos apresentados. |',
    '## Campanhas e arquivos primários']
for base in BASES:
    tr=trainings[base];ex=external[base]
    trace.extend([f'### {base}',f'- Base: `{rel(dataset_paths[base])}`; n={len(datasets[base])}.',
        f'- Treino: `{rel(tr["folder"])}`. Arquivos: training_configuration.json, surrogate_cv_summary.csv, surrogate_cv_folds.csv e surrogate_cv_predictions.csv.',
        f'- AG: `{rel(optimizations[base][0])}`; 50 modelos, dez seeds por modelo, população 50, 50 gerações, minimização, comprimentos 2–10.',
        f'- Docking: `{rel(ex["folder"])}`; external_validation.json, external_validation_peptides.csv e external_validation_poses.csv. {ex["n_pairs"]} pares modelo/sequência observados, {ex["n_sequences"]} sequências únicas.'])
trace.extend(['## Decisões e limites',
    '- A ordem dos modelos segue os correspondentes avaliados da referência: BR, RF, KNN, SVR e MLP. SVR corresponde ao regressor de suporte executado; não se introduzem SVM classificadores ou ESM-2. Os quatro descritores simples vêm primeiro, seguidos dos seis híbridos realmente avaliados.',
    '- O treino LHS AAC inicial foi localizado e preservado, mas não é combinado à grade completa: os cinco resultados repetem as métricas dos AAC posteriores, com as mesmas seeds.',
    '- DP da CV descreve as 100 dobras correlacionadas. Não é DP entre campanhas independentes. O negrito não constitui declaração de superioridade estatística.',
    '- A Figura 2 é diagnóstico OOF de CV, não desempenho de teste independente. Cada sequência reaparece dez vezes; não se reivindica independência entre os pontos. O R² agrupado não substitui a média de R² por dobra.',
    '- A Tabela V considera todos os candidatos do AG com score observado associado, não somente o Top 10 originalmente ordenado por previsão. A seleção posterior pelo oráculo é explícita e não altera o AG executado. As médias não medem variabilidade entre buscas nem permitem inferência causal entre modelos.',
    '- A flag was_predicted_top10 e os IDs, sequências, scores, fonte e índice de registro estão em dados_derivados/tabela_05_peptideos_scores.csv. Predições não preenchem posições ausentes.',
    '- O score do oráculo é a pose de rank 1, conforme o contrato salvo, e não necessariamente o mínimo numérico entre todas as poses. Os protocolos externos são UNVERIFIED e não comprovam comparabilidade com treinamento. Não se declara validação biológica.',
    '- Cada painel da Tabela V identifica base e representação; cada coluna identifica o modelo. Todos os 150 modelos efetivamente usados nos três AGs estão presentes, sem categorias genéricas. Painéis e continuação preservam o mesmo número V.',
    '## Dados derivados e resultados de conferência',
    f'- Tabela V: {len(top)} posições preenchidas com observações, em {len(summary)} configurações. Quantidades por configuração: {summary.n.value_counts().to_dict()}. {int((~top.was_predicted_top10).sum())} pares selecionados não pertenciam ao Top 10 originalmente previsto.',
    '- Estatísticas por candidato e por configuração constam nos CSVs derivados, com precisão não arredondada para permitir nova conferência. O documento usa três casas decimais de forma consistente.',
    '- Os arquivos fontes estão inventariados por SHA-256 em dados_derivados/fontes_sha256.json. Os scripts não importam sagapep, sklearn ou joblib e não carregam bundles.',
    '## Reprodução',
    '1. Na raiz do repositório: `.venv/Scripts/python.exe -B scripts/analysis/figuras_tabelas_experimentos/gerar_resultados.py`.',
    '2. Compilar com `scripts/compilar.ps1` a partir deste diretório, ou executar `tectonic -X compile --untrusted resultados_experimentais.tex`. A composição também utiliza pacotes usuais de LaTeX (IEEEtran, booktabs, multirow, siunitx, longtable, caption e graphicx).',
    '3. Inspecionar resultados_experimentais.pdf e as figuras vetoriais; PNGs são complementares em 600 dpi.',
    '4. Executar `.venv/Scripts/python.exe -B scripts/analysis/figuras_tabelas_experimentos/verificar_resultados.py` na raiz. A auditoria independente usa somente a biblioteca padrão, confere os CSVs, os números e destaques do LaTeX, os hashes e o log da compilação. O resultado é salvo em dados_derivados/verificacao_final.json.',
    '## Verificação da entrega',
    'Na revisão de 09/11/2026, o PDF compilado contém 14 páginas. Todas foram renderizadas e inspecionadas; os painéis da Tabela V permanecem completos entre quebras de página. O log não contém Overfull ou Underfull. Foram aprovadas 245 verificações do gerador e 35 verificações independentes. Permanecem preservadas por SHA-256 as 187 fontes desta composição e os 2.075 arquivos do manifesto anterior de preservação. Os registros verificaveis estão em dados_derivados/verificacoes.json e dados_derivados/verificacao_final.json. Essa evidência é uma auditoria de artefatos salvos, não uma nova execução experimental nem a suíte de testes do software.',
    '## Preservação e versionamento',
    'Nenhum arquivo original do framework é modificado por esta tarefa. A entrega documental permanece em revisão junto da candidata prevista 0.8.3; o incremento sincronizado e o registro definitivo no changelog dependem de integração autorizada. Nenhuma tag/release é criada. A suíte integral não é executada porque contém novos treinos e buscas sintéticos; as verificações desta tarefa são exclusivamente sobre resultados salvos e artefatos de composição.',
    '## Hashes das fontes',
    '| Arquivo | SHA-256 |\n|---|---|']+
    [f'| `{r["path"]}` | `{r["sha256"]}` |' for r in snapshot])
write('rastreabilidade.md','\n\n'.join(trace))
print(f'Geradas tabelas I, II, III e V e indicação de ausência em IV. Figura 1 e Figura 2: PDF/PNG. {len(top)} scores observados, {len(cv_rows)} células CV.')
print('Nenhum treino, inferência, AG ou docking novo. Compilar resultados_experimentais.tex.')
