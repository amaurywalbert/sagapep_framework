"""Nove figuras científicas derivadas de resultados salvos, sem inferência."""
from pathlib import Path
import os
ROOT=Path(__file__).resolve().parents[3]
OUT=ROOT/'analises/comparativo_com_esm2'
os.environ.setdefault('MPLCONFIGDIR',str(OUT/'.build/matplotlib'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import gaussian_kde

BASES=['UESB','LHS','Random'];BLUE='#2366b3';GREEN='#24864a';BOTH='#7c4ba1';GRAY='#87949f';TEAL='#087e83'
COLORS={'UESB':'#36627b','LHS':'#4e9d81','Random':'#89799b'}
def load(n):return pd.read_csv(OUT/'dados'/n)
ranking=load('ranking_preditivo.csv');leaders=load('lideres_ampliados.csv');pairs=load('lideres_peptideos.csv');ag=load('ranking_ag_top10_original.csv')
comparison=load('correspondencia_lideres.csv');changes=load('mudanca_lideres.csv');oof=load('oof_lideres.csv');oof_metrics=load('oof_metricas.csv')
def label(r):
    desc=r.descriptors.replace('esm2_vinicius','ESM-2').replace('CKSNAP_k5','CKSNAP(5)').replace('CKSAAGP_k1','CKSAAGP(1)').replace('+',' + ')
    return r.model+' + '+desc
plt.rcParams.update({'font.family':'serif','font.serif':['Times New Roman','DejaVu Serif'],'font.size':9,
    'axes.labelsize':9,'axes.titlesize':9.4,'pdf.fonttype':42,'ps.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})
def save(stem,fig):
    for ext in ['pdf','png']:fig.savefig(OUT/f'figuras/{stem}.{ext}',dpi=600,bbox_inches='tight')
    plt.close(fig)

# 1. Mesmas bases e distribuição; quartis e densidades recalculados.
datasets={b:pd.read_csv(ROOT/p) for b,p in [('UESB','data/base_uesb.csv'),('LHS','data/datasets/base_lhs.csv'),('Random','data/datasets/base_random.csv')]}
fig,ax=plt.subplots(figsize=(3.55,2.72));rng=np.random.default_rng(20261110)
for i,b in enumerate(BASES,1):
    v=datasets[b].best_docking_score.to_numpy();parts=ax.violinplot([v],positions=[i],orientation='horizontal',widths=.72,
        showextrema=False,bw_method='scott',points=256)
    for body in parts['bodies']:body.set_facecolor(COLORS[b]);body.set_edgecolor('#35434d');body.set_alpha(.82);body.set_linewidth(.65)
    ax.scatter(v,i+rng.uniform(-.11,.11,len(v)),s=2.8,color='#172b3b',alpha=.23,linewidths=0,zorder=3)
    q=np.quantile(v,[.25,.5,.75]);kde=gaussian_kde(v);grid=np.linspace(v.min(),v.max(),256);h=.36*kde(q)/kde(grid).max()
    ax.vlines(q,i-h,i+h,colors='#263b49',linestyles='dashed',linewidth=.75,zorder=4)
ax.set_yticks([1,2,3],BASES);ax.invert_yaxis();ax.set_xlim(-270,0);ax.set_xlabel('Score de docking (menor é favorável)');ax.set_ylabel('Base experimental')
ax.grid(axis='x',alpha=.22);ax.set_axisbelow(True);fig.tight_layout(pad=.6);save('01_distribuicao_scores',fig)

# 2. OOF dos novos líderes, nunca ajuste final ou hold-out.
fig,axes=plt.subplots(1,3,figsize=(10.4,3.65),sharex=True,sharey=True)
lo=np.floor(min(oof.observed.min(),oof.predicted.min())/10)*10-10;hi=np.ceil(max(oof.observed.max(),oof.predicted.max())/10)*10+10
for ax,b,c in zip(axes,BASES,'abc'):
    g=oof.loc[oof.base.eq(b)];m=oof_metrics.loc[oof_metrics.base.eq(b)].iloc[0]
    ax.scatter(g.observed,g.predicted,s=4,alpha=.18,color=COLORS[b],edgecolors='none')
    ax.plot([lo,hi],[lo,hi],'--',color='#b64d4a',lw=1)
    ax.set(xlim=(lo,hi),ylim=(lo,hi),xlabel='Score observado',title=f'({c}) {b}: BR + ESM-2');ax.set_aspect('equal',adjustable='box')
    ax.text(.04,.96,rf'$R^2_{{\mathrm{{OOF}}}}={m.pooled_r2:.3f}$'+'\n'+rf'$\overline{{R^2}}_{{\mathrm{{dobras}}}}={m.fold_r2:.3f}$',transform=ax.transAxes,va='top',fontsize=8)
    ax.grid(alpha=.22,ls=':');ax.tick_params(labelsize=8)
axes[0].set_ylabel('Score previsto OOF');fig.tight_layout(pad=.8,w_pad=.9);save('02_observado_previsto_oof',fig)

# 3. Previsão armazenada do AG versus referência externa exata.
fig,axes=plt.subplots(1,3,figsize=(10.4,3.65),sharex=True,sharey=True)
lo=np.floor(min(pairs.predicted_score.min(),pairs.observed_docking_score.min())/10)*10-10
hi=np.ceil(max(pairs.predicted_score.max(),pairs.observed_docking_score.max())/10)*10+10
for ax,b,c in zip(axes,BASES,'abc'):
    l=leaders.loc[leaders.base.eq(b)].iloc[0];g=pairs.loc[pairs.base.eq(b)]
    ax.scatter(g.observed_docking_score,g.predicted_score,s=27,color=TEAL,edgecolors='white',linewidths=.5,zorder=3)
    ax.plot([lo,hi],[lo,hi],'--',color='#b64d4a',lw=1)
    ax.text(.04,.96,f'MAE = {l.mae:.3f}\nRMSE = {l.rmse:.3f}\nn = 10 candidatos',transform=ax.transAxes,va='top',fontsize=8)
    ax.set(xlim=(lo,hi),ylim=(lo,hi),xlabel='Score externo (rank 1)',title=f'({c}) {b}: BR + ESM-2');ax.set_aspect('equal',adjustable='box');ax.grid(alpha=.2)
    ax.set_xticks(np.arange(np.ceil(lo/20)*20,hi,20));ax.tick_params(labelsize=7.5)
axes[0].set_ylabel('Previsão registrada durante o AG');fig.tight_layout(pad=.8,w_pad=1.1);save('03_predicao_validacao_lideres',fig)

# 4. Todos os dez candidatos originais de cada novo líder.
fig,axes=plt.subplots(1,3,figsize=(10.4,3.7),sharex=True)
for ax,b,c in zip(axes,BASES,'abc'):
    l=leaders.loc[leaders.base.eq(b)].iloc[0];g=pairs.loc[pairs.base.eq(b)].sort_values('observed_docking_score')
    ax.scatter(g.observed_docking_score,range(1,11),s=28,color=TEAL,zorder=3)
    ax.scatter([l.observed_min],[1],s=80,marker='*',color='#d08a20',zorder=4,label='Melhor')
    ax.axvline(l.observed_mean,color=GRAY,ls='--',lw=1.1,label='Média')
    ax.set(title=f'({c}) {b} (n = 10)\nMelhor {l.observed_min:.3f}; média {l.observed_mean:.3f}\nDP {l.observed_sd:.3f}',
           xlabel='Score externo (menor é favorável)',ylim=(10.7,.4),yticks=[1,3,5,7,10]);ax.title.set_fontsize(8.6);ax.grid(axis='x',alpha=.2)
axes[0].set_ylabel('Posição entre os candidatos');axes[0].legend(loc='upper right',frameon=False,fontsize=7)
fig.tight_layout(pad=.8,w_pad=1);save('04_qualidade_final_lideres',fig)

# 5. Todas as configurações com o mesmo Top 10 original observado.
correlations=load('correlacoes_exploratorias.csv')
fig,axes=plt.subplots(1,3,figsize=(10.4,3.7),sharey=True)
for ax,b,c in zip(axes,BASES,'abc'):
    g=ag.loc[ag.base.eq(b)&ag.complete_top10];co=comparison.loc[comparison.base.eq(b)].iloc[0]
    for fam,color,marker in [('Tradicional',GRAY,'o'),('ESM-2',TEAL,'s')]:
        z=g.loc[g.family.eq(fam)];ax.scatter(z.cv_rmse,z.observed_mean,s=21,color=color,alpha=.65,marker=marker,label=fam)
    l=g.loc[g.model_id.eq(co.predictive_model_id)].iloc[0];e=g.loc[g.model_id.eq(co.evolutionary_model_id)].iloc[0]
    if co.coincided:ax.scatter(l.cv_rmse,l.observed_mean,marker='*',s=135,color=BOTH,label='Ambos os líderes',zorder=4)
    else:
        ax.scatter(l.cv_rmse,l.observed_mean,s=65,color=BLUE,edgecolors='white',label='Líder CV',zorder=4)
        ax.scatter(e.cv_rmse,e.observed_mean,s=65,color=GREEN,edgecolors='white',marker='D',label='Líder AG',zorder=4)
    rho=correlations.loc[correlations.base.eq(b)&correlations.family.eq('Todas')].spearman.iloc[0]
    ax.set(title=f'({c}) {b}\nSpearman exploratório: ρ = {rho:.3f}; n = {len(g)}',xlabel='RMSE médio na CV');ax.grid(alpha=.2)
axes[0].set_ylabel('Média externa do Top 10 original')
handles,labels=axes[-1].get_legend_handles_labels();ha,la=axes[0].get_legend_handles_labels()
for h,l in zip(ha,la):
    if l not in labels:handles.append(h);labels.append(l)
fig.legend(handles,labels,loc='lower center',ncol=5,frameon=False,fontsize=8,bbox_to_anchor=(.5,-.035))
fig.tight_layout(pad=.8,w_pad=1,rect=(0,.055,1,1));save('05_rmse_qualidade_evolutiva',fig)

# 6. Ranking de CV entre 55 e de AG entre 55/50/53, sem posição para ausentes.
fig,axes=plt.subplots(1,3,figsize=(10.4,4.3),sharey=True)
for ax,b,c in zip(axes,BASES,'abc'):
    g=ag.loc[ag.base.eq(b)&ag.complete_top10];co=comparison.loc[comparison.base.eq(b)].iloc[0]
    for r in g.itertuples():ax.plot([0,1],[r.rank_cv,r.rank_ag],color='#b9c0c6',alpha=.35,lw=.6)
    entries=[(co.predictive_model_id,BOTH if co.coincided else BLUE)]
    if not co.coincided:entries.append((co.evolutionary_model_id,GREEN))
    for mid,color in entries:
        r=g.loc[g.model_id.eq(mid)].iloc[0];ax.plot([0,1],[r.rank_cv,r.rank_ag],'-o',color=color,lw=2,ms=4,zorder=4)
        ax.text(-.06,r.rank_cv,str(int(r.rank_cv)),ha='right',va='center',color=color,fontsize=8)
        ax.text(1.06,r.rank_ag,str(int(r.rank_ag)),ha='left',va='center',color=color,fontsize=8)
    ax.set(xlim=(-.22,1.22),ylim=(56,-1),xticks=[0,1],xticklabels=['Preditivo','AG descritivo'],title=f'({c}) {b}');ax.grid(axis='y',alpha=.2)
axes[0].set_ylabel('Posição no ranking (menor é melhor)')
fig.text(.5,.01,'Roxo: ambos os critérios. Azul: líder preditivo. Verde: líder AG descritivo. Cinza: demais configurações.',ha='center',fontsize=8)
fig.tight_layout(pad=.8,w_pad=1,rect=(0,.045,1,1));save('06_mudanca_ranking',fig)

# 7. Sem duplicar o resultado quando os líderes coincidem.
fig,axes=plt.subplots(1,3,figsize=(10.4,3.9),sharex=True)
for ax,b,c in zip(axes,BASES,'abc'):
    co=comparison.loc[comparison.base.eq(b)].iloc[0]
    entries=[('Ambos os critérios',co.predictive_model_id,BOTH)] if co.coincided else [('Preditivo',co.predictive_model_id,BLUE),('AG descritivo',co.evolutionary_model_id,GREEN)]
    for i,(kind,mid,color) in enumerate(entries):
        r=ag.loc[ag.model_id.eq(mid)].iloc[0];y=.5 if len(entries)==1 else i
        ax.errorbar(r.observed_mean,y,xerr=r.observed_sd,fmt='o',color=color,capsize=4,ms=6)
        ax.text(.02,.9-i*.48,kind+'\n'+label(r)+f'\n{r.observed_mean:.3f} ± {r.observed_sd:.3f}',transform=ax.transAxes,va='top',fontsize=8,color=color)
    ax.set(ylim=(1.5,-.8),yticks=[],title=f'({c}) {b}',xlabel='Média externa ± DP dos candidatos');ax.grid(axis='x',alpha=.2)
fig.tight_layout(pad=.8,w_pad=1);save('07_comparacao_lideres',fig)

# 8. Mesmos cinco regressores, ESM-2 versus melhor representação tradicional de cada um.
paired=load('comparacao_por_regressor.csv')
fig,axes=plt.subplots(1,3,figsize=(10.4,3.65))
for ax,b,c in zip(axes,BASES,'abc'):
    g=paired.loc[paired.base.eq(b)].set_index('model').loc[['BR','RF','KNN','SVR','MLP']];x=np.arange(5)
    ax.bar(x-.18,g.classical_rmse,width=.36,color=GRAY,label='Melhor tradicional')
    ax.bar(x+.18,g.esm_rmse,width=.36,color=TEAL,label='ESM-2')
    ax.set(xticks=x,xticklabels=g.index,title=f'({c}) {b}',ylim=(0,max(g.classical_rmse.max(),g.esm_rmse.max())*1.15));ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True)
axes[0].set_ylabel('RMSE médio de CV')
fig.legend(*axes[0].get_legend_handles_labels(),loc='lower center',ncol=2,frameon=False,bbox_to_anchor=(.5,-.02))
fig.tight_layout(pad=.8,w_pad=1,rect=(0,.05,1,1));save('08_comparacao_cv_por_regressor',fig)

# 9. Convergência prevista, jamais interpretada como score do oráculo.
history=load('historico_ag.csv')
fig,axes=plt.subplots(1,3,figsize=(10.4,3.7))
for ax,b,c in zip(axes,BASES,'abc'):
    change=changes.loc[changes.base.eq(b)].iloc[0]
    for mid,color,name in [(change.previous_model_id,GRAY,'Líder tradicional'),(change.new_model_id,TEAL,'BR + ESM-2')]:
        g=history.loc[history.model_id.eq(mid)].groupby('generation').best_fitness.agg(['mean','std'])
        x=g.index.to_numpy();ax.plot(x,g['mean'],color=color,label=name,lw=1.6);ax.fill_between(x,g['mean']-g['std'],g['mean']+g['std'],color=color,alpha=.14)
    ax.set(title=f'({c}) {b}',xlabel='Geração');ax.grid(alpha=.2)
axes[0].set_ylabel('Melhor fitness previsto: média ± DP de 10 buscas')
fig.legend(*axes[0].get_legend_handles_labels(),loc='lower center',ncol=2,frameon=False,bbox_to_anchor=(.5,-.02))
fig.tight_layout(pad=.8,w_pad=1,rect=(0,.05,1,1));save('09_convergencia_prevista_ag',fig)
print('Nove figuras PDF vetorial e PNG 600 dpi geradas.')
