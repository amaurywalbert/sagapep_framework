"""Análise retrospectiva: só lê resultados; não importa o pacote nem modelos.

Executar da raiz: .venv/Scripts/python.exe scripts/analysis/scripts_baseline/analisar_resultados.py
Escreve somente em analises/{figuras_baseline,tabelas_baseline,evidencias_baseline}
e no relatório Markdown solicitado. Nenhum fit, predict, AG ou docking é chamado.
"""
from pathlib import Path
from itertools import combinations
import hashlib
import json
import platform
import re
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "analises"
FIG = OUT / "figuras_baseline"
TAB = OUT / "tabelas_baseline"
EVI = OUT / "evidencias_baseline"
for directory in (FIG, TAB, EVI):
    directory.mkdir(parents=True, exist_ok=True)


def rel(path):
    return Path(path).relative_to(ROOT).as_posix()


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(2**20), b""):
            h.update(chunk)
    return h.hexdigest()


sources = set()


def read(path):
    sources.add(Path(path))
    return pd.read_csv(path)


def jread(path):
    sources.add(Path(path))
    return json.loads(Path(path).read_text(encoding="utf-8"))


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")


def save(name, df):
    df.to_csv(TAB / f"{name}.csv", index=False, float_format="%.14g")


def md(df):
    return df.to_markdown(index=False, floatfmt=".4f")


def pm(mean, sd):
    return f"{mean:.4f} ± {sd:.4f}"


checks = []


def check(name, condition, context=""):
    passed = bool(condition)
    checks.append(dict(check=name, passed=passed, context=context))
    if not passed:
        raise AssertionError(f"{name}: {context}")


# Protege acervo operacional e código, inclusive bundles que não serão carregados.
protected = set()
for name in ("src", "tests", "data", "storage", "results/modular", "results/external_validations"):
    directory = ROOT / name
    for p in directory.rglob("*"):
        if p.is_file() and "__pycache__" not in p.parts:
            # Arquivos brutos de docking em data/pending não são lidos nesta análise.
            if name == "data" and any(x in p.parts for x in ("pending", "processed")):
                continue
            protected.add(p)
protected.update(ROOT / name for name in ("pyproject.toml", "AGENTS.md", "CONTRIBUTING.md"))
before = {rel(p): sha(p) for p in sorted(protected)}
manifest = EVI / "preservacao_antes.json"
if manifest.exists():
    check("Fontes preservadas desde a primeira análise", json.loads(manifest.read_text(encoding="utf-8")) == before)
else:
    dump(manifest, before)

datasets = {}
data_rows = []
paths = {"UESB": ROOT / "data/base_uesb.csv", "LHS": ROOT / "data/datasets/base_lhs.csv",
         "Random": ROOT / "data/datasets/base_random.csv"}
ids = {"base_uesb": "UESB", "base_lhs": "LHS", "base_random": "Random"}
for label, path in paths.items():
    d = read(path)
    datasets[label] = d
    seq = d.peptide_fasta_sequence
    y = d.best_docking_score
    check("Base sem ausências, duplicatas ou alvos não finitos", not d.isna().any().any()
          and seq.is_unique and np.isfinite(y).all(), label)
    data_rows.append(dict(base=label, n=len(d), comprimento=f"{seq.str.len().min()}–{seq.str.len().max()}",
                          alvo_media=y.mean(), alvo_dp=y.std(ddof=1), alvo_min=y.min(), alvo_max=y.max(), fonte=rel(path)))
data_summary = pd.DataFrame(data_rows)
save("bases", data_summary)
overlap = pd.DataFrame([dict(base_a=a, base_b=b, sequencias_compartilhadas=len(
    set(datasets[a].peptide_fasta_sequence) & set(datasets[b].peptide_fasta_sequence))) for a, b in combinations(datasets, 2)])
save("sobreposicao_bases", overlap)
sampling_rows = []
for base, name in (("LHS","base_lhs"),("Random","base_random")):
    path = ROOT / "data/manifests" / f"{name}.json"
    m = jread(path)
    check("Dataset READY e hash final conferido", m["state"]=="READY" and m["final_sha256"]==sha(paths[base]),base)
    quotas = {str(k):int(v) for k,v in datasets[base].peptide_fasta_sequence.str.len().value_counts().items()}
    check("Cotas por comprimento conferidas no manifesto", quotas==m["distribution"],base)
    sampling_rows.append(dict(base=base,metodo=m["method"],seed=m["seed"],estado=m["state"],
        parametros=json.dumps(m["parameters"],ensure_ascii=False),cotas=json.dumps(m["distribution"]),fonte=rel(path)))
save("amostragem_bases",pd.DataFrame(sampling_rows))

metadata = {p.parent.name: jread(p) for p in (ROOT / "results/modular/models").glob("*/metadata.json")}
trainings, frames, folds_by_label = [], {}, {}
all_cv = []
params = []
for folder in sorted((ROOT / "results/modular").glob("training_*")):
    c = jread(folder / "training_configuration.json")
    s = read(folder / "surrogate_cv_summary.csv")
    f = read(folder / "surrogate_cv_folds.csv")
    p = read(folder / "surrogate_cv_predictions.csv")
    tm = read(folder / "trained_models.csv")
    base = ids[tm.dataset_id.iloc[0]]
    label = "LHS/AAC inicial" if len(s) == 5 else base
    n = len(datasets[base])
    cfg = c["config"]
    check("CV completa, combinações únicas", len(f) == len(s)*100 and s.config.is_unique, label)
    check("Sem teste reservado", len(c["test_rows"]) == 0 and cfg["test_fraction"] == 0, label)
    check("Predições OOF completas", len(p) == len(s)*n*10 and not p.duplicated(["model_id", "fold", "row"]).any(), label)
    check("Identidade de treinamento", all(metadata[mid]["training_id"] == c["training_id"] for mid in s.model_id), label)
    check("Alvos e sequências OOF iguais à base", np.allclose(p.observed, datasets[base].best_docking_score.iloc[p.row].to_numpy(), atol=0, rtol=0)
          and (p.sequence.to_numpy() == datasets[base].peptide_fasta_sequence.iloc[p.row].to_numpy()).all(), label)
    p["sq"] = (p.predicted-p.observed)**2
    p["abs"] = (p.predicted-p.observed).abs()
    raw = p.groupby(["model_id", "fold"]).agg(mse=("sq", "mean"), mae=("abs", "mean"),
        sse=("sq", "sum"), ystd=("observed", "std"), n=("observed", "size")).reset_index()
    raw["rmse"] = np.sqrt(raw.mse)
    raw["r2"] = 1-raw.sse/((raw.n-1)*raw.ystd**2)
    matched = f.merge(raw, on=["model_id", "fold"], suffixes=("", "_calc"), validate="one_to_one")
    for metric in ("rmse", "mae", "r2"):
        check(f"{metric} recalculado das previsões salvas", np.allclose(matched[metric], matched[f"{metric}_calc"], rtol=1e-10, atol=1e-9), label)
        agg = f.groupby("model_id")[metric].agg(["mean", "std"])
        saved = s.set_index("model_id").loc[agg.index]
        for stat in ("mean", "std"):
            check(f"{metric}_{stat} conferido nas 100 dobras", np.allclose(agg[stat], saved[f"{metric}_{stat}"], atol=1e-9, rtol=1e-10), label)
    s["cv_seconds"] = s.model_id.map(f.groupby("model_id").seconds.sum())
    s["base"] = base
    s["campanha"] = label
    s["training_folder"] = rel(folder)
    s["training_id"] = c["training_id"]
    s = s.sort_values(["rmse_mean", "mae_mean", "config"]).reset_index(drop=True)
    s["rank"] = np.arange(1, len(s)+1)
    frames[label] = s
    folds_by_label[label] = f
    all_cv.append(s)
    for row in s.itertuples():
        m = metadata[row.model_id]
        params.append(dict(campanha=label, config=row.config, model_id=row.model_id,
            model_training_seed=m["model_training_seed"], parametros=json.dumps(m["estimator_parameters"], ensure_ascii=False),
            protocolo=json.dumps(m["validation_protocol"], ensure_ascii=False), versoes=json.dumps(m["versions"], ensure_ascii=False)))
    reportpath = folder / "training_report.md"
    sources.add(reportpath)
    text = reportpath.read_text(encoding="utf-8")
    seconds = re.search(r"duração:\s*([\d.]+)\s*s", text)
    trainings.append(dict(campanha=label, base=base, modelos=len(s), n=n, cv="10×10", treino_independente=1,
        teste=0, versao=c["versions"]["sagapep"], segundos_total=float(seconds.group(1)) if seconds else np.nan,
        segundos_cv=f.seconds.sum(), avisos_mlp=int(s.mlp_max_iter_reached_folds.sum()), pasta=rel(folder), training_id=c["training_id"]))
cv = pd.concat(all_cv, ignore_index=True)
check("155 modelos operacionais em quatro treinamentos", len(cv)==155)
save("ranking_preditivo_completo", cv)
save("inventario_treinamentos", pd.DataFrame(trainings))
save("parametros_modelos", pd.DataFrame(params))
first = frames["LHS/AAC inicial"].set_index("config")
later = frames["LHS"].set_index("config").loc[first.index]
check("Cinco AAC LHS repetem métricas do treino inicial", np.allclose(first[["rmse_mean","mae_mean","r2_mean"]], later[["rmse_mean","mae_mean","r2_mean"]], atol=1e-12, rtol=0))

# Inventaria ensaios técnicos à parte: nunca os agrega às campanhas operacionais.
audits = []
for p in sorted((ROOT / "results").rglob("surrogate_cv_summary.csv")):
    if p.parent.parent == ROOT / "results/modular":
        continue
    d = read(p)
    config_path = p.parent / "training_configuration.json"
    c = jread(config_path) if config_path.exists() else {}
    audits.append(dict(fonte=rel(p), combinacoes=len(d), configs="; ".join(d.config),
                       protocolo=json.dumps(c.get("config", {}), ensure_ascii=False),
                       escopo="ensaio técnico reduzido/cópia; excluído do ranking operacional"))
save("inventario_ensaios_tecnicos", pd.DataFrame(audits))

ga_frames, histories, ga_inventory, external = {}, {}, [], {}
ga_rows = []
for folder in sorted((ROOT / "results/modular").glob("optimization_*")):
    c = jread(folder / "experiment.json")
    base = ids[c["dataset"]["dataset_id"]]
    runs = read(folder / "ga_runs.csv")
    hist = read(folder / "ga_history.csv")
    ad = read(folder / "applicability_domain.csv")
    top = read(folder / "top10_by_model.csv")
    eval_path = folder / "ga_evaluations.csv"
    sources.add(eval_path)
    ev = pd.read_csv(eval_path, usecols=["model_id", "run", "predicted_score", "fitness_used", "within_applicability_domain"])
    accepted = ev.within_applicability_domain
    penalty = ev.model_id.map(ad.set_index("model_id").rejection_fitness)
    check("Previsões brutas e penalização de AD preservadas", np.allclose(ev.fitness_used,
          np.where(accepted, ev.predicted_score, penalty), atol=1e-9, rtol=0), base)
    check("Contagem de avaliações igual à soma de caches", len(ev)==runs.cached_evaluations.sum(), base)
    minima = ev.loc[accepted].groupby(["model_id", "run"]).predicted_score.min()
    saved_minima = runs.set_index(["model_id","run"]).predicted_score.loc[minima.index]
    check("Melhores por execução conferidos nas avaliações elegíveis", np.allclose(minima,saved_minima,atol=1e-9,rtol=0),base)
    del ev
    check("50 modelos × 10 seeds de AG", len(runs)==500 and runs.seed.nunique()==500 and runs.groupby("model_id").size().eq(10).all(), base)
    check("51 pontos por trajetória", len(hist)==500*51 and hist.generation.min()==0 and hist.generation.max()==50, base)
    check("Fitness monotônico na reinserção registrada", not hist.sort_values(["model_id","run","generation"]).groupby(["model_id","run"]).best_fitness.diff().dropna().gt(1e-10).any(), base)
    check("Coorte do AG coincide com treinamento", set(runs.model_id)==set(frames[base].model_id), base)
    final = hist.loc[hist.generation.eq(50)]
    initial = hist.loc[hist.generation.eq(0)]
    match = runs.merge(final, on=["model_id","run"], suffixes=("", "_history"), validate="one_to_one")
    check("Melhor previsão elegível igual ao fitness final", np.allclose(match.predicted_score, match.best_fitness, atol=1e-9, rtol=0), base)
    for mid, g in runs.groupby("model_id"):
        h = final.loc[final.model_id.eq(mid)]
        ini = initial.loc[initial.model_id.eq(mid)]
        domain = ad.loc[ad.model_id.eq(mid)].iloc[0]
        b = g.loc[g.predicted_score.idxmin()]
        row = dict(base=base, config=g.config.iloc[0], model_id=mid, n_runs=len(g),
            melhor_previsto=g.predicted_score.min(), media_melhor_final=g.predicted_score.mean(),
            dp_melhor_final=g.predicted_score.std(ddof=1), media_populacao_final=h.mean_fitness.mean(),
            dp_media_populacao_final=h.mean_fitness.std(ddof=1), media_melhor_inicial=ini.best_fitness.mean(),
            melhoria_media=ini.best_fitness.mean()-h.best_fitness.mean(), melhor_peptideo=b.best_peptide,
            consultas_surrogate_com_cache_repetido=int(g.cached_evaluations.sum()),
            pares_unicos_avaliados=int(domain.evaluated_by_ga), fracao_ad=domain.acceptance_rate,
            experiment_id=c["experiment_id"], pasta=rel(folder))
        ga_rows.append(row)
    histories[base] = hist
    ga_frames[base] = pd.DataFrame([x for x in ga_rows if x["base"]==base]).sort_values(["media_melhor_final","config"])
    ga_inventory.append(dict(base=base, execucoes=len(runs), segundos=c["elapsed_seconds"],
        avaliacoes_registradas=int(runs.cached_evaluations.sum()), pares_unicos=int(ad.evaluated_by_ga.sum()),
        pares_top10=len(top), peptideos_top10=top.peptide.nunique(), pasta=rel(folder)))

ext_rows, ext_model_rows, historical_missing, rank_differences = [], [], [], []
for folder in sorted((ROOT / "results/external_validations").iterdir()):
    c = jread(folder / "external_validation.json")
    e = read(folder / "external_validation_peptides.csv")
    m = read(folder / "external_validation_metrics.csv")
    base = ids[e.dataset_id.iloc[0]]
    external[base] = e
    check("Docking exploratório sem pares formais", not c["comparable"] and m.n_comparable.sum()==0 and e.comparison_eligible.eq(False).all(), base)
    check("Associações modelo × sequência únicas", not e.duplicated(["model_id","peptide"]).any(), base)
    check("Score observado único por sequência na campanha", e.groupby("peptide").observed_docking_score.nunique().eq(1).all(), base)
    poses = read(folder / "external_validation_poses.csv")
    rank1 = poses.loc[poses["rank"].eq(1)].set_index("peptide").docking_score
    check("Score observado igual à pose de rank 1", rank1.index.is_unique and np.allclose(
          e.observed_docking_score, e.peptide.map(rank1), atol=1e-10, rtol=0), base)
    check("Melhor pose igual ao mínimo numérico das poses", np.allclose(e.best_pose_score,
          e.peptide.map(poses.groupby("peptide").docking_score.min()), atol=1e-10, rtol=0),base)
    for r in e.loc[(e.observed_docking_score-e.best_pose_score).abs().gt(1e-10)].itertuples():
        rank_differences.append(dict(base=base,peptideo=r.peptide,rank1=r.observed_docking_score,
                                    minimo_poses=r.best_pose_score,config=r.config))
    del poses
    for mid, g in e.groupby("model_id"):
        observed, predicted = g.observed_docking_score.to_numpy(), g.predicted_score.to_numpy()
        calc = np.sqrt(np.mean((predicted-observed)**2))
        saved = m.loc[m.model_id.eq(mid)].iloc[0]
        check("RMSE exploratório conferido dos pares", np.isclose(calc, saved.exploratory_rmse, atol=1e-9, rtol=0), mid)
        ext_model_rows.append(dict(base=base, model_id=mid, config=g.config.iloc[0], pares=len(g),
            peptideos=g.peptide.nunique(), melhor_observado=g.observed_docking_score.min(),
            media_observado=g.observed_docking_score.mean(), rmse_exploratorio=calc,
            cobertura_top10=float(saved.top10_coverage), pares_top10=int(saved.n_docked_top10),
            pares_formalmente_comparaveis=int(saved.n_comparable)))
    unique = e.drop_duplicates("peptide")
    b = e.loc[e.observed_docking_score.idxmin()]
    owners = e.loc[e.peptide.eq(b.peptide),"config"].unique()
    ext_rows.append(dict(base=base, sequencias=len(unique), pares=len(e), poses=int(unique.n_poses.sum()),
        melhor_score=b.observed_docking_score, melhor_peptideo=b.peptide, configuracoes="; ".join(owners),
        media_observada=unique.observed_docking_score.mean(), pares_top10=int(e.is_top10_candidate.sum()),
        sequencias_top10=e.loc[e.is_top10_candidate].peptide.nunique(), protocolo=c["protocol"]["campaign_id"],
        verificacao=c["protocol"]["verification_status"], pasta=rel(folder)))
    for s in c["sources"]:
        if Path(s["path"]).name == "protocol.json" and not Path(s["path"]).exists():
            historical_missing.append(dict(base=base, path=s["path"], sha256=s["sha256"], status="temporário histórico ausente; protocolo incorporado no JSON preservado"))
ext_models = pd.DataFrame(ext_model_rows)
ext_summary = pd.DataFrame(ext_rows)
save("docking_por_modelo", ext_models)
save("docking_por_campanha", ext_summary)
save("inventario_ag", pd.DataFrame(ga_inventory))
ga_all = pd.DataFrame(ga_rows).merge(ext_models, on=["base","model_id","config"], validate="one_to_one")
save("comparacao_ag_completa", ga_all)
dump(EVI / "fontes_historicas_ausentes.json", historical_missing)
save("rank1_versus_minimo_poses", pd.DataFrame(rank_differences))

best_desc_rows, best_model_rows = [], []
for base in ("UESB", "LHS", "Random"):
    s = frames[base]
    best_desc_rows.extend(dict(base=base, descritor=r.descriptors, modelo=r.model, RMSE=r.rmse_mean)
        for r in s.loc[s.groupby("descriptors").rmse_mean.idxmin()].itertuples())
    best_model_rows.extend(dict(base=base, modelo=r.model, descritor=r.descriptors, RMSE=r.rmse_mean)
        for r in s.loc[s.groupby("model").rmse_mean.idxmin()].itertuples())
best_desc = pd.DataFrame(best_desc_rows)
best_model = pd.DataFrame(best_model_rows)
save("melhor_modelo_por_descritor", best_desc)
save("melhor_descritor_por_modelo", best_model)

# Figura 1: todas as combinações, por base. Erros = DP entre dobras, não IC.
plt.rcParams.update({"font.family":"DejaVu Sans", "font.size":10, "axes.spines.top":False,
                     "axes.spines.right":False, "axes.titleweight":"bold"})
for base in ("UESB", "LHS", "Random"):
    s = frames[base]
    fig, ax = plt.subplots(figsize=(10, 15))
    pos = np.arange(len(s))
    ax.barh(pos, s.rmse_mean, xerr=s.rmse_std, color=["#126b78"]*3+["#9bb9c3"]*(len(s)-3),
            error_kw={"elinewidth":0.8,"capsize":2,"ecolor":"#35424a"})
    ax.set_yticks(pos, s.config, fontsize=9)
    ax.invert_yaxis()
    ax.set(xlabel="RMSE médio ± DP entre 100 dobras (menor é melhor)",
           title=f"{base} | Ranking preditivo das 50 combinações\nCV 10×10; uma campanha de treinamento; sem teste reservado")
    ax.grid(axis="x", alpha=.2)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(FIG / f"01_ranking_rmse_{base.lower()}.png", dpi=170)
    plt.close(fig)

# Figura 3: repetições do AG são execuções com seeds distintas, modelo congelado.
fig, axes = plt.subplots(1, 3, figsize=(16, 5.2))
for ax, base in zip(axes, ("UESB","LHS","Random")):
    best_cv = frames[base].iloc[0]
    best_ga = ga_frames[base].iloc[0]
    for mid, color, suffix in ((best_cv.model_id,"#126b78","líder CV"),
                                (best_ga.model_id,"#b76725","menor média final prevista")):
        h = histories[base].loc[histories[base].model_id.eq(mid)]
        g = h.groupby("generation").best_fitness.agg(["mean","std"])
        label = f"{metadata[mid]['config']} ({suffix})"
        ax.plot(g.index, g["mean"], label=label, color=color, linewidth=1.8)
        ax.fill_between(g.index, g["mean"]-g["std"], g["mean"]+g["std"], color=color, alpha=.15)
    ax.set(title=base, xlabel="Geração", ylabel="Melhor fitness previsto | média ± DP (10 AGs)")
    ax.grid(alpha=.2)
    ax.legend(loc="lower left", fontsize=7.5, frameon=False)
fig.suptitle("Convergência registrada | valores menores são favoráveis; escalas preditas por modelos diferentes", fontsize=12)
fig.tight_layout(rect=(0,0,1,.94))
fig.savefig(FIG / "03_convergencia_ag.png", dpi=180)
plt.close(fig)


def predictive_table(s):
    return md(pd.DataFrame([{"#":r.rank,"Combinação":r.config,"RMSE ± DP":pm(r.rmse_mean,r.rmse_std),
        "MAE":r.mae_mean,"R²":r.r2_mean,"CV (s)":r.cv_seconds} for r in s.itertuples()]))


def ag_table(g):
    return md(pd.DataFrame([{"Base":r.base,"Configuração":r.config,"Melhor previsto":r.melhor_previsto,
        "Média melhor final ± DP":pm(r.media_melhor_final,r.dp_melhor_final),
        "Média população final":r.media_populacao_final,"Melhor docking observado*":r.melhor_observado,
        "Pares dockados":r.pares,"Avaliações surrogate†":r.consultas_surrogate_com_cache_repetido}
        for r in g.itertuples()]))


ag_doc = ["# Comparação completa do AG (150 configurações)",
    "Média/DP amostral entre dez seeds por configuração. Ordem por menor média do melhor fitness final previsto, dentro de cada base. "
    "Previsões de modelos distintos não são um oráculo comum; esta ordem não demonstra qualidade validada. "
    "* Docking rank 1 exploratório em amostras selecionadas, com cobertura desigual. "
    "† Soma dos caches por execução, incluindo repetições entre execuções; não são consultas ao oráculo."]
for base in ("UESB","LHS","Random"):
    ag_doc.extend([f"## {base}",ag_table(ga_all.loc[ga_all.base.eq(base)].sort_values(["media_melhor_final","config"]))])
(TAB / "comparacao_ag_completa.md").write_text("\n\n".join(ag_doc)+"\n",encoding="utf-8")

main = ["# Relatório comparativo do baseline experimental",
    "**Data:** 09/11/2026. **Escopo:** somente resultados locais já executados; sem novos treinamentos, inferências, AGs, docking ou fontes externas.",
    "**Decisão para a reunião:** menor RMSE registrado na UESB: **BR + AAL+CKSNAP(k=5), 12,5414**. "
    "Para o domínio de peptídeos curtos, **RF + AAC+CKSAAGP(k=1)** é a principal candidata: lidera separadamente em LHS e Random. "
    "Não existe vencedor universal entre bases distintas. **Situação: Apto com ressalvas**, como referência computacional estática; "
    "a validação científica conclusiva permanece pendente.",
    "## 1. Resumo dos experimentos",
    "Quatro treinamentos operacionais: **155 artefatos**, sendo 50 combinações em cada uma das três grades completas e cinco AAC "
    "em um treino LHS inicial. São **150 pares base × configuração distintos**: os cinco AAC voltam na grade LHS. "
    "Há uma campanha completa por base, além da execução AAC inicial com as mesmas seeds; "
    "CV 10×10 não equivale a 100 execuções experimentais independentes.",
    md(pd.DataFrame([{"Campanha":r["campanha"],"Base (n)":f'{r["base"]} ({r["n"]})',"Modelos × descritores":
         "5 × 1 (AAC)" if r["modelos"]==5 else "5 × 10", "Treinos / CV": "1 / 10×10", "Teste reservado":0,
         "AGs":0 if r["modelos"]==5 else 500,"Métricas":"RMSE/MAE/R²/DP/tempo", "Versão registrada":r["versao"]} for r in trainings])),
    "**Modelos:** regressão Bayesian Ridge (BR), Random Forest (RF), Support Vector Regression (SVR), MLP e KNN. "
    "**Representações:** AAC (20 atributos), AAL (400), CKSNAP(k=5; 400), CKSAAGP(k=1; 25) e os seis pares entre elas "
    "(420, 420, 45, 800, 425 e 425 atributos, respectivamente: AAC+AAL, AAC+CKSNAP, AAC+CKSAAGP, AAL+CKSNAP, AAL+CKSAAGP, CKSNAP+CKSAAGP). "
    "Os nomes de arquivos `*_k_sweep` não evidenciam outros k: a grade efetivamente salva usa apenas k=5 e k=1.",
    md(data_summary.drop(columns="fonte").rename(columns={"base":"Base","n":"n","comprimento":"Comprimentos", "alvo_media":"Média alvo",
        "alvo_dp":"DP alvo","alvo_min":"Mínimo alvo","alvo_max":"Máximo alvo"})),
    "**Bases e partições:** alvo `best_docking_score`, minimização. Todos os registros entram no desenvolvimento; "
    "`test_fraction=0`, sem teste reservado. CV aleatória repetida, dez partições × dez repetições, seed 42; cada observação "
    "tem dez previsões fora da dobra. Não há separação por homologia/família nos artefatos. "
    "LHS e Random contêm 20 monômeros cada, com contrato `singleton-pairs-v1/zero_vector`; UESB não tem monômeros. "
    "A UESB tem comprimentos 7–46, enquanto a busca usa 2–10: parte do domínio de busca não está coberta por comprimentos de treino.",
    "**Amostragem das bases curtas:** os manifestos registram LHS e Random com seed 42, preset `article-296`, "
    "20 sequências de comprimento 1, 36 de comprimento 2 e 30 por comprimento de 3 a 10; ambos READY, "
    "com hash do CSV final conferido. Há **28 sequências compartilhadas entre LHS e Random**; UESB não compartilha "
    "sequências exatas com essas bases. Portanto LHS/Random não são réplicas completamente independentes. "
    "[Configurações de amostragem](tabelas_baseline/amostragem_bases.csv); fontes `data/manifests/base_lhs.json` e `base_random.json`.",
    "**Hiperparâmetros registrados (sem tuning):** BR com centralização e norma L2 por atributo, max_iter=300, tol=0,001 e priors 10⁻⁶; "
    "RF com 200 árvores, max_depth=None, max_features=1, bootstrap=True, n_jobs=1; SVR polinomial grau 3, C=1, epsilon=0,1, gamma=scale; "
    "MLP (100,300,500), tanh, Adam, max_iter=300, alpha=0,0001, learning_rate_init=0,001; KNN com k=10, pesos uniformes e distância Minkowski p=2. "
    "Somente BR registra a normalização legada; os demais usam atributos na escala dos descritores. Seeds finais derivadas da configuração; "
    "na CV, seed=42+índice da dobra. Todos os parâmetros e versões por modelo estão em [parametros_modelos.csv](tabelas_baseline/parametros_modelos.csv). "
    "Ambiente histórico comum: Python 3.11.9, NumPy 2.4.1, pandas 3.0.0, scikit-learn 1.8.0.",
    "**Métricas disponíveis:** RMSE, MAE, R², DP entre dobras, segundos por dobra (ajuste + previsão; não separa inferência), "
    "avisos de convergência e tempo total do treinamento. AG: melhor/média/DP de fitness por geração, diversidade, comprimento, seeds, caches e tempo total. "
    "Docking: score rank 1, poses, cobertura e erros/correlações exploratórios. "
    "Os ensaios reduzidos de auditoria e cópias históricas estão [inventariados separadamente](tabelas_baseline/inventario_ensaios_tecnicos.csv); "
    "não sustentam rankings científicos. As análises anteriores em `analises/resultados_discussao/` e `results/scientific_baseline_review/` "
    "foram preservadas; seus números não são usados como fonte primária desta entrega.",
    "## 2. Resultados dos modelos surrogate",
    "**Leitura das tabelas:** ordem por menor RMSE médio dentro de cada campanha. RMSE/MAE/R² são médias das 100 dobras; "
    "DP é amostral (ddof=1) **entre dobras**, não entre campanhas independentes, nem intervalo de confiança. "
    "Os CSVs completos também preservam DP de MAE e R². As médias não provam superioridade estatística; "
    "as dobras compartilham dados de treino e observações entre repetições."]

for base in ("UESB","LHS","Random"):
    s = frames[base]
    best, second, third = [s.iloc[i] for i in range(3)]
    gap = second.rmse_mean-best.rmse_mean
    main.extend([f"### {base} — ranking completo",
        f"**Top 3:** 1º {best.config} ({best.rmse_mean:.4f}); 2º {second.config} ({second.rmse_mean:.4f}); "
        f"3º {third.config} ({third.rmse_mean:.4f}). O líder reduz o RMSE em **{gap:.4f} ({100*gap/second.rmse_mean:.2f}%)** "
        f"em relação ao segundo; terceiro está {third.rmse_mean-best.rmse_mean:.4f} acima do líder.",
        predictive_table(s)])
main.extend(["### LHS — treinamento AAC inicial (protocolo/artefatos próprios)",
    "Os cinco resultados abaixo reaparecem numericamente na grade LHS completa (RMSE/MAE/R² iguais até 10⁻¹²). "
    "Não são uma réplica independente nem devem receber peso duplo. O fingerprint de preparo difere pelo contrato posterior de monômeros; "
    "o CSV de origem é idêntico e AAC mantém suas métricas.", predictive_table(frames["LHS/AAC inicial"]),
    "### Melhores por descritor e por modelo",
    md(best_desc.pivot(index="descritor", columns="base", values="modelo").reset_index().rename(columns={"descritor":"Descritor"})),
    "Cada célula indica o menor RMSE no respectivo descritor/base; valores e IDs estão nas tabelas completas acima e no "
    "[CSV por descritor](tabelas_baseline/melhor_modelo_por_descritor.csv).",
    md(pd.DataFrame([{"Base":r.base,"Modelo":r.modelo,"Melhor descritor":r.descritor,"RMSE":r.RMSE} for r in best_model.itertuples()])),
    "### Estabilidade e custo",
    "Não há réplicas independentes de treinamento que permitam eleger a combinação mais estável entre campanhas. "
    "A menor dispersão entre dobras é apenas descritiva:",
    md(pd.DataFrame([{"Base":base,"Menor DP entre dobras":(r:=frames[base].sort_values("rmse_std").iloc[0]).config,
         "RMSE":r.rmse_mean,"DP dobras":r.rmse_std,"Mais rápido na CV":(fast:=frames[base].sort_values("cv_seconds").iloc[0]).config,
         "CV total (s)":fast.cv_seconds} for base in ("UESB","LHS","Random")])),
    md(pd.DataFrame([{"Campanha":r["campanha"],"Treino total (s)":r["segundos_total"],"Soma CV (s)":r["segundos_cv"],
                       "Dobras MLP no limite de iterações":f'{r["avisos_mlp"]}/{100 if r["modelos"]==5 else 1000}'} for r in trainings])),
    "Tempos incluem custos diferentes: o total do treino inclui ajuste final/artefatos e a coluna CV soma ajuste + previsão por dobra. "
    "Não há tempo isolado de inferência ou de ajuste final por modelo. MLP frequentemente esgota 300 iterações; sua dispersão baixa "
    "não compensa erro alto ou R² negativo. Não se atribui rapidez a qualidade preditiva.",
    "### Visualizações preditivas",
    "Gráfico 1 em três painéis separados por base; barras de erro representam DP entre dobras. "
    "**Gráfico 2 (boxplot entre execuções independentes) não produzido:** não há réplicas independentes de desempenho preditivo. "
    "Usar dobras como execuções independentes produziria uma interpretação incorreta.",
    "![Ranking UESB](figuras_baseline/01_ranking_rmse_uesb.png)",
    "![Ranking LHS](figuras_baseline/01_ranking_rmse_lhs.png)",
    "![Ranking Random](figuras_baseline/01_ranking_rmse_random.png)",
    "## 3. Resultados da otimização evolutiva",
    "Três campanhas com **50 modelos × dez seeds distintas = 500 AGs por base (1.500 no total)**. "
    "Único protocolo operacional de AG: população 50, torneio 3, 50 gerações, cruzamento 1,0, mutação 0,30, "
    "comprimentos 2–10 e seed base 42; reinserção ordenada de pais+filhos (`elitism=None`), sem parada antecipada. "
    "Os modelos e AD permanecem congelados; limiar de AD no percentil 95 e penalização fora dele. "
    "Não há ablação de operadores ou comparação de hiperparâmetros do AG. As dez execuções variam a seed da busca, não o modelo treinado.",
    "A tabela destaca, em cada base, as três menores **médias do melhor fitness final previsto**, incluindo a média da população final. "
    "* Scores de docking são observados, exploratórios, obtidos em amostras diferentes por modelo; "
    "† avaliações surrogate somam caches por execução e incluem repetições entre execuções. "
    "A ordem predita não é um ranking de qualidade validada: cada surrogate fornece uma aproximação diferente do oráculo.",
    ag_table(pd.concat([ga_all.loc[ga_all.base.eq(base)].sort_values(["media_melhor_final","config"]).head(3) for base in ("UESB","LHS","Random")])),
    "Tabela das **150 configurações**, incluindo todas as métricas: [Markdown](tabelas_baseline/comparacao_ag_completa.md) / "
    "[CSV](tabelas_baseline/comparacao_ag_completa.csv)."])

ext_display = []
for base in ("UESB","LHS","Random"):
    g = ga_all.loc[ga_all.base.eq(base)]
    best = g.loc[g.melhor_previsto.idxmin()]
    e = ext_summary.loc[ext_summary.base.eq(base)].iloc[0]
    ext_display.append({"Base":base,"Menor previsão pontual":best.config,"Score previsto":best.melhor_previsto,
        "Melhor observado (oráculo)*":e.configuracoes,"Peptídeo":e.melhor_peptideo,"Docking rank 1":e.melhor_score})
main.extend(["### Melhores candidatos previstos e avaliados pelo oráculo",md(pd.DataFrame(ext_display)),
    "* Melhores scores observados apenas na amostra dockada da própria campanha; não são evidência de superioridade entre campanhas "
    "nem afinidade biológica validada. Todos os melhores observados acima estão no Top 10 de seu modelo, dentro do AD e ausentes da base de treino respectiva. "
    "O melhor surrogate na CV não coincide necessariamente com o gerador do melhor candidato dockado.",
    md(pd.DataFrame([{"Base":r.base,"Sequências com docking":r.sequencias,"Pares modelo × sequência":r.pares,
        "Poses":r.poses,"Cobertura Top 10 (pares)":f"{r.pares_top10}/500","Média docking (seq. únicas)":r.media_observada,
        "Protocolo":r.verificacao} for r in ext_summary.itertuples()])),
    "As sequências observadas incluem referências já disponíveis e resultados importados; essas contagens **não equivalem a novas consultas ao oráculo**. "
    "O custo/tempo de docking e o número de chamadas inéditas por execução não estão documentados. O AG usa somente o surrogate; "
    "não há consulta online ao oráculo registrada no ciclo. Poses não são execuções independentes. "
    "A cobertura incompleta em LHS (492/500 pares) e Random (498/500) impede tratar os 50 Top 10 como igualmente observados.",
    "**Referência de score:** `observed_docking_score` foi conferido contra a pose de rank 1, enquanto `best_pose_score` "
    "é o mínimo numérico entre todas as poses. Eles diferem em quatro sequências (duas UESB, duas LHS; diferenças de 0,013 a 0,032). "
    "Mantém-se rank 1, conforme o protocolo registrado; não se substitui pela menor pose. Isso não altera os melhores candidatos acima. "
    "[Registros das diferenças](tabelas_baseline/rank1_versus_minimo_poses.csv).",
    md(pd.DataFrame([{"Base":r["base"],"Tempo total AG (s)":r["segundos"],"Avaliações surrogate†":r["avaliacoes_registradas"],
         "Pares únicos modelo × sequência":r["pares_unicos"],"Sequências distintas no Top 10":r["peptideos_top10"]} for r in ga_inventory])),
    "Não há tempo de AG separado por configuração; portanto não se identifica a combinação mais eficiente em tempo/oráculo. "
    "Modelos diferentes, bases distintas e coberturas diferentes impedem atribuir ganhos de eficiência a uma estratégia.",
    "### Convergência e variabilidade entre buscas",
    "O gráfico mostra o líder preditivo de cada base e o modelo de menor média final prevista; faixa = DP amostral entre dez AGs. "
    "A comparação usa o fitness registrado (inclui a política de AD), com valores menores favoráveis. "
    "As 1.500 trajetórias são não crescentes, compatíveis com a reinserção elitista registrada; isso não comprova convergência ao ótimo do oráculo.",
    "![Convergência](figuras_baseline/03_convergencia_ag.png)"])
stable_rows = []
for base in ("UESB","LHS","Random"):
    g = ga_all.loc[ga_all.base.eq(base)]
    min_sd = g.dp_melhor_final.min()
    tied = g.loc[np.isclose(g.dp_melhor_final,min_sd,atol=1e-12,rtol=0)].sort_values("config")
    stable_rows.append({"Base":base,"Menor DP dos melhores finais":min_sd,"Configurações empatadas":"; ".join(tied.config)})
main.extend([md(pd.DataFrame(stable_rows)),
    "Estabilidade do score previsto não demonstra diversidade de soluções nem precisão: predições constantes podem gerar DP zero. "
    "O CSV completo permite cruzar estabilidade com RMSE, aceitação no AD e docking observado.",
    "As três validações externas registram **HPEPDOCK/ITScore, UNVERIFIED, comparable=False e zero pares formalmente comparáveis**. "
    "Os erros `exploratory_*` foram conferidos, mas não entram no ranking CV. Não sustentam medir degradação fora da amostra "
    "ou melhoria sobre o score de treinamento sem confirmar receptor/preparo/sítio/referência. "
    "Três caminhos de `protocol.json` são temporários históricos já ausentes: os protocolos incorporados nos JSONs de validação permanecem disponíveis; "
    "a ausência não é prova de alteração dos dados.",
    "## 5. Síntese dos melhores resultados",
    "Não há variantes adaptativas comparáveis executadas: os três AGs usam **surrogate fixo e AD congelado**. "
    "Por isso a seção 4 (variantes do framework) foi omitida. LHS/Random são bases diferentes, e as versões de software "
    "não constituem uma ablação de aprendizagem ativa, atualização dinâmica ou meta-aprendizado."])

synthesis = []
for base in ("UESB","LHS","Random"):
    s = frames[base]
    for title, col, ascending in (("Menor RMSE","rmse_mean",True),("Menor MAE","mae_mean",True),("Maior R²","r2_mean",False)):
        b = s.sort_values(col,ascending=ascending).iloc[0]
        synthesis.append({"Critério":f"{title} — {base}","Melhor combinação":b.config,"Resultado":f"{b[col]:.4f}","Observação":"Média CV; comparação só dentro da base"})
    e = ext_summary.loc[ext_summary.base.eq(base)].iloc[0]
    synthesis.append({"Critério":f"Melhor fitness observado — {base}","Melhor combinação":e.configuracoes,"Resultado":f"{e.melhor_score:.4f}",
        "Observação":"Docking rank 1 exploratório; amostra selecionada"})
    fast = s.sort_values("cv_seconds").iloc[0]
    synthesis.append({"Critério":f"Menor tempo CV — {base}","Melhor combinação":fast.config,"Resultado":f"{fast.cv_seconds:.4f} s",
        "Observação":"Ajuste + previsão; não mede custo do oráculo"})
main.extend([md(pd.DataFrame(synthesis)),
    "Maior estabilidade **preditiva entre execuções independentes** e melhor eficiência em consultas ao oráculo não têm evidência suficiente "
    "para um vencedor. A estabilidade entre seeds de AG está descrita separadamente acima.",
    "## 6. Avaliação para utilização como baseline",
    "- **Candidata principal:** RF + AAC+CKSAAGP(k=1), se o grupo adotar o domínio curto (1–10 no treino, 2–10 no AG). "
    "Lidera as duas bases curtas: RMSE 16,9890 (LHS) e 17,4457 (Random), com 45 atributos. "
    "Essa concordância é evidência descritiva entre bases, sem estimar DP de réplicas ou provar ganho causal de amostragem. "
    "Se a base de referência for UESB, adotar BR + AAL+CKSNAP(k=5), RMSE 12,5414, 800 atributos. "
    "O menor número bruto na UESB não resolve a escolha do domínio da tese.\n"
    "- **Consistência:** os erros e os resumos são reproduzíveis a partir das previsões já salvas; "
    "RF+A​AC+CKSAAGP lidera em duas bases. Há dez buscas por modelo, mas somente um treinamento por combinação/base. "
    "Não é possível afirmar estabilidade preditiva entre campanhas independentes.\n"
    "- **Destaque:** há líderes numéricos em cada base, sem superioridade estatística estabelecida. "
    "A escolha por menor erro de CV e a escolha por melhor candidato dockado dão vencedores distintos.\n"
    "- **Limitações decisivas:** ausência de teste reservado/validação independente por famílias; seleção de modelos e avaliação "
    "na mesma CV; uma realização LHS e uma Random, com sequências compartilhadas; "
    "diferença de comprimentos da UESB frente ao AG; MLP frequentemente sem convergência; docking exploratório com protocolos "
    "UNVERIFIED e amostras selecionadas/cobertura desigual; ausência de custo e chamadas inéditas do oráculo por execução.\n"
    "- **Confirmar em reunião antes de fixar:** domínio e base de referência; papel de CV versus teste externo independente; "
    "contrato de monômeros e de AD; documentação do receptor/preparo/sítio/score rank 1; esquema de réplicas "
    "e unidade de análise; conjunto comum de candidatos/orçamento para comparar buscas; versão e fingerprints congelados. "
    "Essas confirmações são pendências, não experimentos executados nesta entrega.",
    "**Conclusão — Apto com ressalvas.** Há resultados rastreáveis para uma referência computacional estática e "
    "uma configuração consistente nas duas bases curtas. Falta confirmar generalização independente e comparabilidade do oráculo "
    "para validar conclusivamente o baseline científico da tese. Nenhuma nota de release substitui essas evidências.",
    "### Fontes e verificação",
    "Fontes primárias por campanha (os IDs internos diferem dos sufixos das pastas; a associação foi conferida por model_id/training_id):",
    md(pd.DataFrame([{"Campanha":r["campanha"],"Pasta de resultados":f'`{r["pasta"]}`'} for r in trainings])),
    "Em cada treino: `training_configuration.json`, `surrogate_cv_summary.csv`, `surrogate_cv_folds.csv`, "
    "`surrogate_cv_predictions.csv`, `trained_models.csv`, `training_report.md`; parâmetros em `results/modular/models/<model_id>/metadata.json`. "
    "Bases: `data/base_uesb.csv`, `data/datasets/base_lhs.csv`, `data/datasets/base_random.csv`.",
    md(pd.DataFrame([{"Base":r["base"],"AG":f'`{r["pasta"]}`',"Validação externa":f'`{ext_summary.loc[ext_summary.base.eq(r["base"]),"pasta"].iloc[0]}`'} for r in ga_inventory])),
    "No AG: `experiment.json`, `ga_runs.csv`, `ga_history.csv`, `applicability_domain.csv`, `top10_by_model.csv`. "
    "Na validação: `external_validation.json`, `external_validation_peptides.csv`, `external_validation_metrics.csv`. "
    "As figuras derivam exclusivamente desses arquivos; não foram carregados bundles nem executadas novas previsões.",
    "[Sobreposição das bases](tabelas_baseline/sobreposicao_bases.csv), [inventário de treino](tabelas_baseline/inventario_treinamentos.csv), "
    "[ranking numérico completo](tabelas_baseline/ranking_preditivo_completo.csv), "
    "[checagens](evidencias_baseline/verificacoes.json) e [hashes das fontes](evidencias_baseline/fontes_sha256.csv) "
    "permitem rastrear a análise. Reprodução somente descritiva: "
    "` .venv/Scripts/python.exe scripts/analysis/scripts_baseline/analisar_resultados.py `.",
    "**Entrega documental em revisão:** candidata prevista 0.8.3, não publicada. Versões de pacote/CLI/metadados preservadas em 0.8.2 "
    "por exigência desta tarefa de não alterar código-fonte; o incremento sincronizado exigido pelo CONTRIBUTING permanece pendente "
    "antes de integrar/publicar. Não foram criadas tags nem releases. A suíte integral não foi reexecutada porque inclui treinamentos "
    "e AGs sintéticos; a validação desta entrega usa invariantes dos artefatos, recálculo de métricas salvas "
    "e testes de métricas que não executam treino ou busca."])

report = OUT / "relatorio_baseline_experimental.md"
report.write_text("\n\n".join(main).replace("A\u200bAC", "AAC")+"\n", encoding="utf-8")

changed = [name for name, digest in before.items() if sha(ROOT/name) != digest]
check("Acervo protegido inalterado por SHA-256", not changed, f"{len(before)} arquivos")
dump(EVI / "preservacao.json", dict(arquivos_verificados=len(before), alterados=changed, todos_preservados=not changed))
dump(EVI / "verificacoes.json", dict(total=len(checks), aprovadas=sum(x["passed"] for x in checks), verificacoes=checks))
pd.DataFrame([dict(path=rel(p),bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(sources)]).to_csv(EVI / "fontes_sha256.csv",index=False)
dump(EVI / "ambiente.json",dict(python=platform.python_version(),numpy=np.__version__,pandas=pd.__version__,matplotlib=matplotlib.__version__,
    git_commit=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
    treinos_novos=0,inferencias_novas=0,ags_novos=0,dockings_novos=0))
test_log = EVI / "testes_metricas.log"
tests_ok = test_log.exists() and "Ran 3 tests" in test_log.read_text(encoding="utf-8-sig") and "OK" in test_log.read_text(encoding="utf-8-sig")
with report.open("a",encoding="utf-8") as stream:
    stream.write(f"\n**Verificação desta análise:** {len(checks)} checagens aprovadas; {len(before)} arquivos protegidos "
                 "inalterados por SHA-256. ")
    if tests_ok:
        stream.write("Três testes existentes de `test_static_baseline.ExternalMetricsTests` aprovados, sem treinamento, "
                     "inferência ou AG; [log](evidencias_baseline/testes_metricas.log). ")
    stream.write("Os hashes abrangem os artefatos operacionais analisados, bundles, fontes, testes e banco; "
                 "os arquivos brutos em `data/pending` e `data/processed` não foram acessados nem incluídos nessa verificação.\n")

print("MENOR RMSE REGISTRADO (escopo UESB): BR_AAL_CKSNAP_k5 = 12.5413542282; não há ranking global entre bases.")
for base in ("UESB","LHS","Random"):
    print(f"TOP 3 {base}: "+"; ".join(f"{r.config}={r.rmse_mean:.6f}" for r in frames[base].head(3).itertuples()))
    e = ext_summary.loc[ext_summary.base.eq(base)].iloc[0]
    print(f"MELHOR ORÁCULO {base} (exploratório): {e.configuracoes}, {e.melhor_peptideo}, {e.melhor_score:.3f}")
print("MATURIDADE: Apto com ressalvas; candidata principal RF_AAC_CKSAAGP_k1 no domínio curto; BR_AAL_CKSNAP_k5 se UESB.")
print(f"VALIDAÇÃO: {len(checks)} verificações; {len(before)} arquivos originais preservados; nenhuma nova execução experimental.")
print(f"RELATÓRIO: {report}")
print(f"FIGURAS: {FIG}")
print(f"TABELAS: {TAB}")
print(f"EVIDÊNCIAS: {EVI}")
