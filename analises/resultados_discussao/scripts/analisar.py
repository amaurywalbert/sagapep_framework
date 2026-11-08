"""Auditoria somente leitura; não treina, não infere com bundles e não faz docking.

Executar da raiz: .venv/Scripts/python.exe analises/resultados_discussao/scripts/analisar.py
As tabelas publicadas são transcrições conferidas visualmente nas pp. 6–7 do PDF.
"""
from __future__ import annotations

import hashlib
import json
import platform
import re
import sqlite3
import subprocess
import warnings
from functools import lru_cache
from itertools import combinations
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import scipy
from scipy.stats import kendalltau, spearmanr, t

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "analises/resultados_discussao"
TAB = OUT / "tabelas"
FIG = OUT / "figuras"
EVI = OUT / "evidencias"
TRAIN = ROOT / "results/modular/training_20261021T041337_e668d150b849"
GA = ROOT / "results/modular/optimization_20261021T111142_c2f50525ac13"
EXT = ROOT / "results/external_validations/external_validation_20261023T230510_ca9bbb5d25e2"
for directory in (TAB, FIG, EVI):
    directory.mkdir(parents=True, exist_ok=True)


def relative(path):
    return Path(path).relative_to(ROOT).as_posix()


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(2**20), b""):
            h.update(block)
    return h.hexdigest()


def dump(name, value):
    (EVI / name).write_text(json.dumps(value, indent=2, ensure_ascii=False,
        default=lambda x: x.item() if isinstance(x, np.generic) else str(x)), encoding="utf-8")


def table(name, frame, caption):
    frame.to_csv(TAB / f"{name}.csv", index=False, float_format="%.12g")
    (TAB / f"{name}.md").write_text(caption + "\n\n" + frame.to_markdown(index=False,
        floatfmt=".4f") + "\n", encoding="utf-8")


def metrics(observed, predicted):
    y, p = np.asarray(observed, float), np.asarray(predicted, float)
    error = p-y
    constant = np.ptp(p) < 1e-9 or np.ptp(y) < 1e-9
    sst = np.square(y-y.mean()).sum()
    return dict(n=len(y), mae=float(np.abs(error).mean()), mse=float(np.square(error).mean()),
        rmse=float(np.sqrt(np.square(error).mean())), bias=float(error.mean()),
        r2=float(1-np.square(error).sum()/sst) if sst else np.nan,
        spearman=float(spearmanr(y, p).statistic) if not constant else np.nan,
        kendall=float(kendalltau(y, p).statistic) if not constant else np.nan,
        distinct_predictions=int(len(np.unique(np.round(p, 9)))))


def savefig(name):
    plt.savefig(FIG / f"{name}.png", dpi=180, bbox_inches="tight")
    vector=FIG / f"{name}.svg"
    plt.savefig(vector, bbox_inches="tight")
    vector.write_text('\n'.join(line.rstrip() for line in vector.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8')
    plt.close()


@lru_cache(maxsize=None)
def edit(a, b):
    previous = list(range(len(b)+1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(current[-1]+1, previous[j]+1, previous[j-1]+(x != y)))
        previous = current
    return previous[-1]


# Manifesto completo antecede a análise e fica imutável nas reexecuções.
protected = sorted({p for directory in ("data", "results", "storage", "src", "docs/references")
                    for p in (ROOT / directory).rglob("*") if p.is_file()
                    and "__pycache__" not in p.parts})
manifest_path = EVI / "fontes_sha256.csv"
if not manifest_path.exists():
    pd.DataFrame([dict(path=relative(p), bytes=p.stat().st_size, sha256=sha(p))
                  for p in protected]).to_csv(manifest_path, index=False)
manifest = pd.read_csv(manifest_path)
print(f"Fontes protegidas: {len(manifest)}", flush=True)

# A entrega exige somente a troca de literais de versão nestes dois módulos.
# A AST normalizada permite verificar essa exceção sem mascarar outras alterações.
import ast
def scientific_ast(path):
    tree=ast.parse(path.read_text(encoding='utf-8'))
    for node in ast.walk(tree):
        if isinstance(node,ast.Constant) and isinstance(node.value,str):
            node.value=re.sub(r'(?<!\d)0\.(?:7\.0|7\.1)(?!\d)','<VERSION>',node.value)
    return hashlib.sha256(ast.dump(tree,include_attributes=False).encode()).hexdigest()
version_paths=['src/sagapep/cli.py','src/sagapep/artifacts.py']
ast_path=EVI/'ast_modulos_versionamento.json'
if not ast_path.exists():
    dump(ast_path.name,{p:scientific_ast(ROOT/p) for p in version_paths})

data = pd.read_csv(ROOT / "data/base_uesb.csv", keep_default_na=False)
sequences = data.peptide_fasta_sequence.tolist()
y = data.best_docking_score.to_numpy(float)
lengths = data.peptide_fasta_sequence.str.len()
dump("base.json", dict(n=len(data), unique=len(set(sequences)), duplicates=int(data.duplicated().sum()),
    min_length=int(lengths.min()), max_length=int(lengths.max()), mean_length=float(lengths.mean()),
    target_min=float(y.min()), target_max=float(y.max()), target_mean=float(y.mean()),
    target_std=float(y.std(ddof=1)), length_below7=int((lengths<7).sum())))

# Transcrição literal numérica da Tabela I (p. 6), sem arredondar valores locais.
published = {
    "BR": [(15.3,2.1),(14.1,2.6),(14.5,1.9),(16.0,1.9)],
    "RF": [(14.6,2.0),(16.7,2.4),(15.0,1.9),(14.3,1.9)],
    "KNN": [(17.2,1.9),(19.1,2.4),(20.7,2.2),(17.7,2.5)],
    "SVM": [(14.5,2.0),(15.6,2.0),(14.9,2.2),(15.3,2.0)],
    "MLP": [(19.2,2.2),(15.9,2.1),(19.2,2.2),(19.2,2.2)]}
pub = pd.DataFrame([dict(model=algorithm, descriptors=descriptor, published_rmse=mean,
    published_sd=sd, source="Silva et al. (2024), Tabela I, p. 6")
    for algorithm, values in published.items()
    for descriptor, (mean, sd) in zip(["AAC","AAL","CKSNAP_k5","CKSAAGP_k1"], values)])
table("sagapep_tabela_I", pub, "Transcrição da Tabela I publicada; 10-fold; média ± DP de RMSE.")
pub["model"] = pub.model.replace({"SVM":"SVR"})
summary = pd.read_csv(TRAIN / "surrogate_cv_summary.csv")
folds = pd.read_csv(TRAIN / "surrogate_cv_folds.csv")
pred = pd.read_csv(TRAIN / "surrogate_cv_predictions.csv", keep_default_na=False)
assert len(summary)==50 and len(folds)==5000 and len(pred)==147500
assert pred.groupby(["model_id","row"]).size().eq(10).all()
assert pred.groupby(["model_id","fold","row"]).size().eq(1).all()
assert np.allclose(pred.observed.astype(float), y[pred.row.to_numpy(int)])
assert (pred.sequence.to_numpy()==data.peptide_fasta_sequence.iloc[pred.row].to_numpy()).all()
recomputed = folds.groupby("model_id").rmse.agg(["mean","std"])
assert np.allclose(summary.set_index("model_id").rmse_mean.sort_index(), recomputed['mean'].sort_index())
assert np.allclose(summary.set_index("model_id").rmse_std.sort_index(), recomputed['std'].sort_index())
cv = summary.merge(pub, on=["model","descriptors"], how="left")
table("tabela_1_cv", cv, "Tabela 1. Cinquenta configurações locais (10×10 CV, DP entre folds correlacionados); publicados somente os 20 pares simples. Comparação indireta.")
pooled = []
length_rows = []
for mid, group in pred.groupby("model_id", sort=False):
    cfg = group.config.iloc[0]
    pooled.append(dict(model_id=mid, config=cfg, **metrics(group.observed, group.predicted)))
    for label, mask in [("7–10",group.sequence.str.len()<=10),
                        ("11–20",group.sequence.str.len().between(11,20)),
                        ("21–46",group.sequence.str.len()>20)]:
        sample=group.loc[mask]
        length_rows.append(dict(model_id=mid, config=cfg, length_group=label,
            unique_sequences=sample.row.nunique(), **metrics(sample.observed,sample.predicted)))
table("cv_pooled", pd.DataFrame(pooled), "Diagnóstico OOF agrupado: 2.950 previsões por modelo, mas 295 sequências. RMSE agrupado difere da média de RMSE dos folds.")
table("cv_comprimento", pd.DataFrame(length_rows), "Diagnóstico OOF por comprimento; amostras repetidas não são observações independentes.")
folds["repeat"]=(folds.fold-1)//10+1
repeat = folds.groupby(["config","repeat"],as_index=False).rmse.mean()
table("cv_repeticoes",repeat,"Média de RMSE dos dez folds em cada repetição. Repetições compartilham a mesma base.")
warnings_table = summary[["config","mlp_max_iter_reached_folds"]]
table("convergencia_treinamento",warnings_table,"Avisos de limite de iterações; não representam inferência de causas.")

# Auditoria do splitter e da estimativa ingênua de referência, sem novos ajustes.
from sklearn.model_selection import RepeatedKFold
baseline=[]
for fold, (train_idx,test_idx) in enumerate(RepeatedKFold(n_splits=10,n_repeats=10,random_state=42).split(data),1):
    expected=set(test_idx)
    actual=set(pred.loc[(pred.model_id==summary.model_id.iloc[0]) & (pred.fold==fold),"row"].astype(int))
    assert actual==expected
    baseline.append(dict(fold=fold,**metrics(y[test_idx],np.repeat(y[train_idx].mean(),len(test_idx)))))
table("baseline_media_treino",pd.DataFrame(baseline),"Referência analítica adicional: prevê a média SOMENTE do treinamento de cada fold. Não é novo treinamento de surrogate.")

# Tabela II publicada, preservando os pares e o erro previsto menos observado.
pairs = pd.DataFrame(dict(candidate=[f"Pep{i}" for i in range(1,11)],
    predicted=[-267.138,-252.585,-252.200,-279.509,-264.281,-276.858,-260.981,-266.385,-266.138,-267.173],
    observed=[-272.136,-255.732,-253.951,-247.887,-246.508,-238.074,-236.144,-230.651,-229.127,-210.753]))
pairs["signed_error"]=pairs.predicted-pairs.observed
pairs["absolute_error"]=pairs.signed_error.abs()
pairs["predicted_rank"]=pairs.predicted.rank(method="average",ascending=True)
pairs["observed_rank"]=pairs.observed.rank(method="average",ascending=True)
table("tabela_2_sagapep",pairs,"Tabela 2. Pares publicados na Tabela II de Silva et al. (2024), p. 7; ranks internos aos dez candidatos; erro = previsto − observado.")
pub_metrics=metrics(pairs.observed,pairs.predicted)
pub_metrics.update(predicted_mean=float(pairs.predicted.mean()),observed_mean=float(pairs.observed.mean()),
    better_than_original_best=int((pairs.observed < -230.308).sum()),
    selected_by_prediction=pairs.loc[pairs.predicted.idxmin(),"candidate"],
    selection_regret=float(pairs.loc[pairs.predicted.idxmin(),"observed"]-pairs.observed.min()),
    top3_overlap=len(set(pairs.nsmallest(3,"predicted").candidate)&set(pairs.nsmallest(3,"observed").candidate)),
    best_difference_to_dataset=float(pairs.observed.min()+230.308))
dump("sagapep_recalculado.json",pub_metrics)

runs=pd.read_csv(GA/"ga_runs.csv")
history=pd.read_csv(GA/"ga_history.csv")
top=pd.read_csv(GA/"top10_by_model.csv",keep_default_na=False)
domain=pd.read_csv(GA/"applicability_domain.csv")
assert len(runs)==500 and len(history)==25500 and len(top)==500
assert runs.groupby("model_id").size().eq(10).all() and runs.seed.nunique()==500
assert history.groupby(["model_id","run"]).size().eq(51).all()
ga_stats=[]
for mid,g in runs.groupby("model_id",sort=False):
    h=history[history.model_id==mid]
    ends=h[h.generation==50]
    last_changes=[]
    for _, trajectory in h.groupby("run"):
        trajectory=trajectory.sort_values('generation')
        changed=trajectory.best_fitness.diff().abs()>1e-9
        last_changes.append(int(trajectory.loc[changed,'generation'].max()) if changed.any() else 0)
    vals=g.predicted_score.to_numpy()
    half=t.ppf(.975,len(vals)-1)*vals.std(ddof=1)/np.sqrt(len(vals))
    ga_stats.append(dict(model_id=mid,config=g.config.iloc[0],n_runs=len(vals),best=float(vals.min()),
        mean=float(vals.mean()),sd=float(vals.std(ddof=1)),ci95_low=float(vals.mean()-half),
        ci95_high=float(vals.mean()+half),initial_mean=float(h[h.generation==0].best_fitness.mean()),
        final_unique_mean=float(ends.unique_sequences.mean()),last_improvement_mean=float(np.mean(last_changes)),
        no_improvement_after20=int(sum(x<=20 for x in last_changes)),
        cached_evaluations=int(g.cached_evaluations.sum())))
ga_stats=pd.DataFrame(ga_stats)
table("tabela_3_ag",ga_stats,"Tabela 3. Dez execuções por surrogate congelado; IC t 95% condicional ao modelo/base, sem correção por seleção de configurações. Scores previstos/fitness, não docking.")
table("dominio",domain,"Auditoria do filtro geométrico de domínio. Chamadas ao surrogate não são consultas de docking.")
table("sementes_ag",runs[["model_id","config","run","seed","cached_evaluations"]],"Sementes efetivas e avaliações em cache de cada execução.")

external=pd.read_csv(EXT/"external_validation_peptides.csv",keep_default_na=False)
for col in ["predicted_score","observed_docking_score"]:
    external[col]=pd.to_numeric(external[col],errors="coerce")
assert len(external)==570
assert external[["model_id","peptide"]].duplicated().sum()==0
assert external.groupby("peptide").observed_docking_score.nunique().max()==1
assert not external.comparison_eligible.astype(str).str.lower().eq('true').any()
merged=top.merge(external[["model_id","peptide","observed_docking_score","n_poses"]],on=["model_id","peptide"],validate="one_to_one")
assert len(merged)==500 and merged.observed_docking_score.notna().all()
ext_rows=[]
for mid,g in external.groupby("model_id",sort=False):
    for scope,sample in [("all_associated",g),("top10",merged[merged.model_id==mid])]:
        cfg=sample.config.iloc[0]
        ext_rows.append(dict(model_id=mid,config=cfg,evaluation_set=scope,
            observed_min=float(sample.observed_docking_score.min()),
            observed_mean=float(sample.observed_docking_score.mean()),
            **metrics(sample.observed_docking_score,sample.predicted_score)))
ext_stats=pd.DataFrame(ext_rows)
for scope,fn in [('all_associated','external_validation_metrics.csv'),('top10','external_validation_top10_metrics.csv')]:
    recorded=pd.read_csv(EXT/fn).set_index('model_id')
    computed=ext_stats[ext_stats.evaluation_set==scope].set_index('model_id')
    for metric in ['rmse','mae','bias','r2']:
        assert np.allclose(computed[metric].sort_index(),recorded['exploratory_'+metric].sort_index(),equal_nan=True)
table("tabela_4_externa",ext_stats,"Tabela 4. Erros EXPLORATÓRIOS, protocolo UNVERIFIED, alvo unknown; cada modelo avaliou seu conjunto selecionado. Os conjuntos não são um teste comum.")
unique=external.drop_duplicates("peptide").sort_values(["observed_docking_score","peptide"])
assert len(unique)==483
table('sensibilidade_dominio',pd.DataFrame([
    dict(scope=scope,**metrics(g.observed_docking_score,g.predicted_score))
    for scope,g in [('all_pairs',external),
                    ('in_domain',external[external.within_applicability_domain]),
                    ('out_domain',external[~external.within_applicability_domain])]]),
    'Sensibilidade descritiva agregada; pares compartilham sequências e modelos, sem inferência estatística.')
overlap=unique.merge(data,left_on='peptide',right_on='peptide_fasta_sequence',how='inner')
overlap['external_minus_training']=overlap.observed_docking_score-overlap.best_docking_score
table('controle_sequencia_compartilhada',overlap[['peptide','best_docking_score','observed_docking_score','external_minus_training']],
    'Sequência observada nos dois acervos; diferença numérica sem equivalência protocolar demonstrada.')
origins=external.groupby('peptide').config.agg(lambda x:';'.join(sorted(set(x))))
best=unique.head(10)[["peptide","length","observed_docking_score","n_poses","predicted_score","config"]].copy()
best['associated_configs']=best.peptide.map(origins)
best['seen_in_training']=best.peptide.isin(sequences)
table("tabela_5_candidatos",best,"Tabela 5. Dez menores scores externos entre 483 sequências únicas. Previsão/config é a primeira associação salva, não consenso; consultar associações completas na tabela externa. Sem equivalência física ou protocolar comprovada.")

# Diversidade por sequência, evitando confundir unicidade com cobertura estrutural.
diversity=[]
nearest=[]
for seq in unique.peptide:
    dists=[edit(seq,other) for other in sequences]
    closest=int(np.argmin(dists))
    nearest.append(dict(peptide=seq,length=len(seq),nearest_training=sequences[closest],
        edit_distance=dists[closest],normalized_edit=dists[closest]/max(len(seq),len(sequences[closest])),
        seen_in_training=seq in sequences))
nearest=pd.DataFrame(nearest)
table("distancia_treinamento",nearest,"Distância de Levenshtein mínima absoluta e normalização pelo maior comprimento do par selecionado; não mede similaridade estrutural ou atividade.")
for mid,g in top.groupby('model_id',sort=False):
    seqs=g.peptide.tolist()
    distances=[edit(a,b)/max(len(a),len(b)) for a,b in combinations(seqs,2)]
    diversity.append(dict(model_id=mid,config=g.config.iloc[0],unique_sequences=len(set(seqs)),
        mean_pairwise_normalized_edit=float(np.mean(distances)),min_pairwise_normalized_edit=float(min(distances)),
        n_distinct_predictions=int(len(np.unique(np.round(g.predicted_score.astype(float),9)))),
        min_length=int(g.length.min()),max_length=int(g.length.max()),
        n_shorter_than_training=int((g.length<7).sum())))
table("diversidade_top10",pd.DataFrame(diversity),"Diversidade de sequência dos dez selecionados por modelo; 45 pares dependentes por conjunto, sem IC inferencial.")
merged.to_csv(TAB/'top10_pares_auditados.csv',index=False)

# Custo medido e resumo de integridade operacional.
table("tempos_cv",folds.groupby('model',as_index=False).agg(n_folds=('seconds','size'),
    seconds_sum=('seconds','sum'),seconds_median=('seconds','median')),
    "Tempo medido por fold inclui fit + predict + métricas, não isola treinamento/inferência; 1.000 folds por algoritmo.")
pose=pd.read_csv(EXT/'external_validation_poses.csv')
pose_groups=pose.groupby(['evaluation_id','peptide']).agg(n_poses=('rank','size'),
    min_rank=('rank','min'),max_rank=('rank','max')).reset_index()
table('poses_por_avaliacao',pose_groups,'Poses são alternativas conformacionais, não réplicas independentes nem consultas adicionais.')
rank1=pose[pose['rank']==1].set_index('peptide').docking_score
assert rank1.index.is_unique and len(rank1)==483
assert np.allclose(unique.set_index('peptide').observed_docking_score.sort_index(),rank1.sort_index())
snapshot=json.loads((EXT/'database_snapshot/manifest.json').read_text(encoding='utf-8'))
assert all(sha(EXT/'database_snapshot'/name)==digest for name,digest in snapshot['files'].items())

# Proximidade textual não é homologia; apenas identifica uma ameaça à CV aleatória.
close_pairs=[]
for i,j in combinations(range(len(sequences)),2):
    a,b=sequences[i],sequences[j]
    if abs(len(a)-len(b))>1:
        continue
    d=edit(a,b)
    if d<=1:
        close_pairs.append(dict(row_a=i,row_b=j,sequence_a=a,sequence_b=b,edit_distance=d))
table('pares_base_distancia_1',pd.DataFrame(close_pairs,columns=['row_a','row_b','sequence_a','sequence_b','edit_distance']),
    'Pares de sequências da base separados por uma edição; ameaça à independência entre folds, não prova de vazamento por identidade.')
database=ROOT/'storage/docking_registry.sqlite'
with sqlite3.connect(database.as_uri()+'?mode=ro',uri=True) as connection:
    names=[r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    db_counts={name:connection.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0] for name in names}
    integrity=connection.execute('PRAGMA integrity_check').fetchall()
dump('sqlite_somente_leitura.json',dict(counts=db_counts,integrity=integrity))

# Inventário amplo: cópias históricas, smoke tests e auditorias não viram novas réplicas.
inventory=[]
for pattern in ['training_configuration.json','experiment.json','external_validation.json']:
    for path in sorted((ROOT/'results').rglob(pattern)):
        j=json.loads(path.read_text(encoding='utf-8'))
        main=path.parent in [TRAIN,GA,EXT]
        inventory.append(dict(path=relative(path),kind=pattern,
            classification='campanha principal' if main else 'cópia/snapshot/auditoria; não réplica independente',
            id=j.get('training_id',j.get('experiment_id','')),versions=str(j.get('versions',{}))))
table('inventario_registros',pd.DataFrame(inventory),'Todos os manifestos encontrados, incluindo controles técnicos e snapshots; a classificação não cria independência.')
csv_inventory=[]
for p in (ROOT/'results').rglob('*.csv'):
    csv_inventory.append(dict(path=relative(p),bytes=p.stat().st_size,
        role='fonte principal' if p.parent in [TRAIN,GA,EXT] else 'auxiliar/histórico/controle'))
table('inventario_csv',pd.DataFrame(csv_inventory),'Inventário completo dos CSVs de results; hashes no manifesto de fontes.')

# Figuras com unidades de score; CV não é rotulada como réplicas independentes.
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
matrix=summary.pivot(index='model',columns='descriptors',values='rmse_mean')
matrix=matrix.reindex(['BR','RF','KNN','SVR','MLP'])
fig,ax=plt.subplots(figsize=(13,3.6))
im=ax.imshow(matrix.to_numpy(),cmap='viridis_r',aspect='auto')
for i in range(matrix.shape[0]):
    for j in range(matrix.shape[1]):
        rgba=im.cmap(im.norm(matrix.iloc[i,j]))
        luminance=.2126*rgba[0]+.7152*rgba[1]+.0722*rgba[2]
        ax.text(j,i,f'{matrix.iloc[i,j]:.2f}',ha='center',va='center',fontsize=8,color='black' if luminance>.5 else 'white')
ax.set_xticks(range(matrix.shape[1]),matrix.columns,rotation=35,ha='right',fontsize=8)
ax.set_yticks(range(5),matrix.index)
ax.set_title('Média de RMSE em 100 folds correlacionados por configuração')
fig.colorbar(im,ax=ax,label='RMSE (score de treinamento)')
savefig('figura_1_cv')

selected=['BR_AAL_CKSNAP_k5','BR_CKSNAP_k5','BR_AAL','RF_AAC','MLP_AAL']
fig,axes=plt.subplots(2,2,figsize=(10,8))
for cfg,ax in zip(selected[:3]+['MLP_AAL'],axes.flat):
    g=pred[pred.config==cfg].groupby('row',as_index=False).agg(observed=('observed','first'),predicted=('predicted','mean'))
    ax.scatter(g.observed,g.predicted,s=11,alpha=.55)
    ax.plot([y.min(),y.max()],[y.min(),y.max()],color='black',lw=1,ls='--')
    ax.set(xlabel='Score observado de treinamento',ylabel='Média das 10 previsões OOF',title=cfg)
fig.tight_layout();savefig('figura_2_oof')

fig,axes=plt.subplots(1,2,figsize=(12,4))
for cfg in selected:
    h=history[history.config==cfg]
    grouped=h.groupby('generation').best_fitness.agg(['mean','std'])
    axes[0].plot(grouped.index,grouped['mean'],label=cfg)
    axes[0].fill_between(grouped.index,grouped['mean']-grouped['std'],grouped['mean']+grouped['std'],alpha=.1)
    un=h.groupby('generation').unique_sequences.mean()
    axes[1].plot(un.index,un,label=cfg)
axes[0].set(xlabel='Geração',ylabel='Melhor fitness previsto (média ± DP)',title='10 sementes por modelo congelado')
axes[1].set(xlabel='Geração',ylabel='Sequências únicas médias na população',title='Diversidade por identidade exata')
axes[1].legend(fontsize=7,loc='upper right');fig.tight_layout();savefig('figura_5_convergencia')

fig,ax=plt.subplots(figsize=(10,4))
ax.boxplot([runs.loc[runs.config==cfg,'predicted_score'] for cfg in selected],tick_labels=selected,showmeans=True)
ax.set(ylabel='Melhor score previsto final',title='Dez execuções com sementes distintas; mesmos modelos congelados')
ax.tick_params(axis='x',labelsize=8);fig.tight_layout();savefig('figura_6_execucoes')

fig,axes=plt.subplots(1,2,figsize=(11,4))
axes[0].scatter(pairs.observed,pairs.predicted,color='#205b80')
lo,hi=-285,-200;axes[0].plot([lo,hi],[lo,hi],'k--',lw=1)
offsets=[(6,6),(-24,18),(10,-5),(5,5),(5,5),(5,-14),(5,5),(-25,-18),(8,12),(5,5)]
for row,offset in zip(pairs.itertuples(),offsets):
    axes[0].annotate(row.candidate,(row.observed,row.predicted),fontsize=7,xytext=offset,
        textcoords='offset points',arrowprops=dict(arrowstyle='-',lw=.5))
axes[0].set(xlabel='HPEPDOCK publicado',ylabel='Previsão publicada',title='Tabela II de Silva et al. (2024)')
axes[1].bar(pairs.candidate,pairs.signed_error,color='#b35b35');axes[1].axhline(0,color='black',lw=1)
axes[1].set(ylabel='Previsto − observado',title='Erros nos candidatos selecionados')
axes[1].tick_params(axis='x',rotation=45);fig.tight_layout();savefig('figura_4_sagapep')

configs=['BR_AAL_CKSNAP_k5','RF_CKSAAGP_k1','MLP_CKSAAGP_k1','BR_AAL']
fig,axes=plt.subplots(2,2,figsize=(10,8))
for cfg,ax in zip(configs,axes.flat):
    g=merged[merged.config==cfg]
    lo=min(g.predicted_score.astype(float).min(),g.observed_docking_score.min())-4
    hi=max(g.predicted_score.astype(float).max(),g.observed_docking_score.max())+4
    ax.scatter(g.observed_docking_score,g.predicted_score.astype(float),color='#205b80')
    ax.plot([lo,hi],[lo,hi],'k--',lw=1)
    ax.set(xlabel='Score externo HPEPDOCK',ylabel='Previsão congelada',title=cfg+' (Top 10)')
fig.suptitle('Diagnóstico exploratório: protocolo UNVERIFIED; conjuntos selecionados distintos',fontsize=11)
fig.tight_layout(rect=(0,0,1,.96));savefig('figura_7_externa')

g=pred[pred.config=='BR_AAL_CKSNAP_k5'].groupby('row',as_index=False).agg(
    observed=('observed','first'),predicted=('predicted','mean'),sequence=('sequence','first'))
g['residual']=g.predicted.astype(float)-g.observed.astype(float)
fig,axes=plt.subplots(1,2,figsize=(10,4))
axes[0].scatter(g.sequence.str.len(),g.residual,s=12,alpha=.6)
axes[0].axhline(0,color='black',ls='--',lw=1)
axes[0].set(xlabel='Comprimento da sequência (resíduos)',ylabel='Média dos resíduos OOF',title='BR + AAL + CKSNAP (k=5)')
axes[1].hist(g.residual,bins=20,color='#205b80',edgecolor='white')
axes[1].axvline(0,color='black',ls='--',lw=1)
axes[1].set(xlabel='Média dos resíduos OOF por sequência',ylabel='Número de sequências',title='295 sequências; previsto − observado')
fig.tight_layout();savefig('figura_3_residuos')

bestcfg=summary.iloc[0]
best_simple=summary[summary.category=='simple'].iloc[0]
dump('resumo.json',dict(
    cv_best=bestcfg.to_dict(),cv_best_simple=best_simple.to_dict(),
    cv_relative_reduction=float(1-bestcfg.rmse_mean/best_simple.rmse_mean),
    cv_baseline_rmse_mean=float(pd.DataFrame(baseline).rmse.mean()),
    cv_mlp_warnings=int(summary.mlp_max_iter_reached_folds.sum()),
    cv_fold_seconds=float(folds.seconds.sum()),
    ga_runs=len(runs),ga_seeds=runs.seed.nunique(),ga_cached_total=int(runs.cached_evaluations.sum()),
    domain=domain.to_dict(orient='records'),
    top10_pairs=len(top),top10_unique=top.peptide.nunique(),top10_short=int((top.length<7).sum()),
    external_unique=len(unique),external_score_min=float(unique.observed_docking_score.min()),
    external_score_mean=float(unique.observed_docking_score.mean()),
    external_best_peptide=unique.peptide.iloc[0],external_poses=len(pose),
    external_evaluations=pose.evaluation_id.nunique(),external_jobs=pose.job_id.nunique(),
    external_pose_counts=pose_groups.n_poses.value_counts().to_dict(),
    external_seen_training=int(unique.peptide.isin(sequences).sum()),
    top10_constant_models=int((pd.DataFrame(diversity).n_distinct_predictions==1).sum()),
    external_top10_rmse_range=[float(ext_stats[ext_stats.evaluation_set=='top10'].rmse.min()),float(ext_stats[ext_stats.evaluation_set=='top10'].rmse.max())],
    nearest_edit_median=float(nearest.edit_distance.median())))
dump('ambiente_analise.json',dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,
    scipy=scipy.__version__,matplotlib=matplotlib.__version__,
    git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
    script_sha256=sha(Path(__file__)),no_training=True,no_new_docking=True))
changed=[row.path for row in manifest.itertuples() if not (ROOT/row.path).exists() or sha(ROOT/row.path)!=row.sha256]
expected_ast=json.loads(ast_path.read_text(encoding='utf-8'))
version_only=[p for p in changed if p in version_paths and scientific_ast(ROOT/p)==expected_ast[p]]
unexpected=[p for p in changed if p not in version_only]
dump('preservacao.json',dict(protected_files=len(manifest),changed=changed,
    version_only_ast_verified=version_only,unexpected_changes=unexpected))
assert not unexpected, unexpected
print('Análise concluída; métricas, splitter e preservação conferidos.',flush=True)
