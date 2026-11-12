"""Additive numerical exploration of frozen predictions; never certifies protocols."""
from __future__ import annotations
import re
from .artifact_names import write_markdown
from .artifact_names import artifact_path

import json

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from .external_labels import display_model_labels, model_table, wrapped_model_labels


ERROR_ATTRIBUTES = ("length", "nearest_feature_distance", "distance_percentile_vs_training",
                    "predicted_score", "domain_margin", "first_recorded_generation")
BASE_METRICS = ("rmse", "mae", "bias", "r2", "pearson", "spearman", "kendall",
                "selection_regret", "precision_at_k")
DISTRIBUTIONS = ("min", "max", "mean", "median", "std", "q25", "q75")


def interpretation(mode, comparable):
    if mode == "strict":
        return "STRICT — validação formal" if comparable else "STRICT — comparabilidade não comprovada"
    return ("EXPLORATORY — análise numérica; comparabilidade documentada" if comparable else
            "EXPLORATORY — comparabilidade com treinamento não comprovada")


def numerical_metrics(frame, *, objective, k, relevance_threshold):
    """Sequence-sorted ties; Top-K requires n>=K, overlap fraction uses exactly K."""
    from .external_validation import predictive_metrics
    frame = frame.sort_values("peptide", kind="stable")
    p = frame.predicted_score.to_numpy(float)
    o = frame.observed_docking_score.to_numpy(float)
    result = predictive_metrics(p, o, objective=objective, k=k, relevance_threshold=relevance_threshold)
    result.pop("undefined_metrics")
    reasons = {}
    n = len(frame)
    if not n:
        reasons.update({name: "nenhum par finito com sequência exata e referência elegível" for name in BASE_METRICS})
    else:
        if n < 2 or np.ptp(o) == 0:
            reasons["r2"] = "n<2 ou score observado constante"
        for name in ("pearson", "spearman", "kendall"):
            if n < 2 or np.ptp(p) == 0 or np.ptp(o) == 0:
                reasons[name] = "n<2 ou previsão/score observado constante"
        if relevance_threshold is None:
            reasons["precision_at_k"] = "limiar explícito de relevância ausente"
        elif n < k:
            reasons["precision_at_k"] = "n<K"
    result["mse"] = float(np.mean((p - o) ** 2)) if n else np.nan
    if not n:
        reasons["mse"] = "nenhum par elegível"
    sign = 1 if objective == "minimize" else -1
    for name in ("top_k_overlap_count", "top_k_overlap_fraction", "top_k_jaccard"):
        result[name] = np.nan
        if n < k:
            reasons[name] = "n<K; K não é reduzido silenciosamente"
    if n >= k:
        predicted_top = set(np.argsort(sign * p, kind="stable")[:k])
        observed_top = set(np.argsort(sign * o, kind="stable")[:k])
        overlap = len(predicted_top & observed_top)
        result.update(top_k_overlap_count=overlap, top_k_overlap_fraction=overlap / k,
                      top_k_jaccard=overlap / (2 * k - overlap))
    for label, values in (("predicted", p), ("observed", o), ("difference", p - o)):
        for stat in DISTRIBUTIONS:
            key = f"{label}_{stat}"
            result[key] = np.nan
            if not n or (stat == "std" and n < 2):
                reasons[key] = "n<2 para desvio amostral" if n else "nenhum par elegível"
            elif stat == "std":
                result[key] = float(np.std(values, ddof=1))
            elif stat in ("q25", "q75"):
                result[key] = float(np.quantile(values, .25 if stat == "q25" else .75))
            else:
                result[key] = float(getattr(np, stat)(values))
    for variable in ERROR_ATTRIBUTES:
        name = f"error_spearman_{variable}"
        subset = frame[[variable, "exploratory_absolute_error"]].replace([np.inf, -np.inf], np.nan).dropna()
        result[name] = np.nan
        if len(subset) >= 3 and subset[variable].nunique() > 1 and subset.exploratory_absolute_error.nunique() > 1:
            result[name] = float(spearmanr(subset[variable], subset.exploratory_absolute_error).statistic)
        else:
            reasons[name] = "menos de 3 pares finitos ou atributo/erro constante"
    for key, value in list(result.items()):
        if isinstance(value, (float, np.floating)) and not np.isfinite(value):
            result[key] = np.nan
            reasons.setdefault(key, "resultado numérico não finito")
    result["undefined_reasons"] = json.dumps(reasons, ensure_ascii=False, sort_keys=True)
    result["sample_warning"] = "n<3; resultados apenas descritivos" if n < 3 else "amostra selecionada pelo AG, sem independência populacional assegurada"
    return result


def add_analysis(peptides, metrics, top, *, mode, comparable, objective, k, relevance_threshold):
    """Keep every legacy field intact; new metrics live in exploratory_* columns."""
    from .external_validation import predictive_metrics
    enabled = mode == "exploratory"
    peptides["analysis_mode"] = mode
    peptides["interpretation_level"] = interpretation(mode, comparable)
    finite = np.isfinite(peptides.predicted_score) & np.isfinite(peptides.observed_docking_score)
    peptides["exploratory_eligible"] = finite & enabled
    peptides["exploratory_eligibility_reason"] = np.where(
        peptides.exploratory_eligible,
        "finite_recorded_prediction;exact_sequence;eligible_rank1_reference;raw_prediction_domain_flag_preserved",
        "analysis_mode_strict" if not enabled else "nonfinite_pair")
    peptides["exploratory_signed_error"] = (peptides.predicted_score - peptides.observed_docking_score).where(peptides.exploratory_eligible)
    peptides["exploratory_absolute_error"] = peptides.exploratory_signed_error.abs()
    peptides["exploratory_squared_error"] = peptides.exploratory_signed_error ** 2
    peptides["exploratory_predicted_rank"] = np.nan
    peptides["exploratory_observed_rank"] = np.nan
    for _, frame in peptides.loc[peptides.exploratory_eligible].groupby("model_id", sort=True):
        ordered = frame.sort_values(["predicted_score", "peptide"], ascending=[objective == "minimize", True], kind="stable")
        peptides.loc[ordered.index, "exploratory_predicted_rank"] = np.arange(1, len(ordered) + 1)
        ordered = frame.sort_values(["observed_docking_score", "peptide"], ascending=[objective == "minimize", True], kind="stable")
        peptides.loc[ordered.index, "exploratory_observed_rank"] = np.arange(1, len(ordered) + 1)
    all_rows, top_rows = [], []
    for old in metrics.to_dict("records"):
        frame = peptides.loc[peptides.model_id.eq(old["model_id"])]
        for subset_name in ("all", "top10"):
            subset = frame if subset_name == "all" else frame.loc[frame.is_top10_candidate.fillna(False).astype(bool)]
            eligible = subset.loc[subset.exploratory_eligible]
            calc = numerical_metrics(eligible, objective=objective, k=k, relevance_threshold=relevance_threshold)
            reasons = json.loads(calc.pop("undefined_reasons"))
            if not enabled:
                reasons = {key: "modo strict; análise exploratória não solicitada" for key in calc if key not in ("n", "k", "sample_warning")}
            if subset_name == "top10" and top is None:
                reasons = {key: "top10_by_model.csv ausente; conjunto não inferido" for key in calc if key not in ("n", "k", "sample_warning")}
            n_top = int(top.loc[top.model_id.eq(old["model_id"]), "peptide"].nunique()) if top is not None else None
            row = {**old, "evaluation_set": subset_name, "analysis_mode": mode,
                   "interpretation_level": interpretation(mode, comparable),
                   "n_docked_all": len(frame), "top10_available": top is not None,
                   "n_docked_top10": int(frame.is_top10_candidate.fillna(False).sum()) if top is not None else np.nan,
                   "n_top10_selected": n_top, "top10_coverage": (int(frame.is_top10_candidate.fillna(False).sum()) / n_top if n_top else np.nan),
                   "n_exploratory": len(eligible), "n_comparable": int(subset.comparison_eligible.sum()),
                   "undefined_reasons": json.dumps(reasons, ensure_ascii=False, sort_keys=True),
                   "sample_warning": calc.pop("sample_warning")}
            if subset_name == "top10":
                formal = subset.loc[subset.comparison_eligible].sort_values("peptide", kind="stable")
                row.update(predictive_metrics(formal.predicted_score, formal.observed_docking_score,
                           objective=objective, k=k, relevance_threshold=relevance_threshold))
                row.update(n_docked=len(subset), n_in_domain=int(subset.within_applicability_domain.sum()),
                           validation_status=("top10_unavailable" if top is None else "no_matching_docking" if subset.empty else
                                              "protocol_required" if not comparable else "outside_domain" if formal.empty else "comparable"),
                           n_rejected=int((~subset.within_applicability_domain).sum()),
                           n_evaluated_unique=n_top, coverage=row["top10_coverage"],
                           external_minus_cv_rmse=(row["rmse"] - row["cv_rmse"] if row["cv_rmse"] is not None else np.nan),
                           external_to_cv_rmse=(row["rmse"] / row["cv_rmse"] if row["cv_rmse"] is not None and row["cv_rmse"] > 0 else np.nan),
                           proportion_better_than_training=float(formal.docking_better_than_training.mean()) if len(formal) else np.nan)
                for variable in ERROR_ATTRIBUTES:
                    part = formal[[variable, "absolute_error"]].dropna()
                    row[f"error_spearman_{variable}"] = (float(spearmanr(part[variable], part.absolute_error).statistic)
                        if len(part) >= 3 and part[variable].nunique() > 1 and part.absolute_error.nunique() > 1 else np.nan)
            row.update({"exploratory_" + key: value for key, value in calc.items() if key not in ("n", "k")})
            (all_rows if subset_name == "all" else top_rows).append(row)
    return pd.DataFrame(all_rows), pd.DataFrame(top_rows)


def grouped_metrics(metrics):
    """Model-level summaries, never a pooled validation sample or a model selector."""
    records = []
    for kind in ("algorithm", "representation"):
        for label, frame in metrics.loc[metrics.n_exploratory.gt(0)].groupby(kind, sort=True):
            row = {"group_by": kind, "group": label, "analysis_mode": "exploratory",
                   "n_models": len(frame), "matched_model_peptide_pairs": int(frame.n_exploratory.sum())}
            for name in ("rmse", "mae", "spearman", "kendall", "top_k_overlap_fraction"):
                values = frame["exploratory_" + name].dropna()
                row["mean_model_" + name] = float(values.mean()) if len(values) else np.nan
                row["n_defined_" + name] = len(values)
            records.append(row)
    return pd.DataFrame(records)


TOP_MODEL_COLUMNS = ("rank", "model_id", "algorithm", "representation", "config", "n_exploratory",
                     "exploratory_rmse", "analysis_mode", "interpretation_level")


def top10_exploratory_models(metrics):
    """Select existing set-A metrics only, without recomputation or imputation."""
    eligible = (metrics.evaluation_set.eq("all") & metrics.analysis_mode.eq("exploratory") &
                np.isfinite(pd.to_numeric(metrics.exploratory_rmse, errors="coerce")) &
                pd.to_numeric(metrics.n_exploratory, errors="coerce").gt(0))
    ranked = metrics.loc[eligible].sort_values(["exploratory_rmse", "config", "model_id"], kind="stable").head(10).copy()
    ranked["rank"] = np.arange(1, len(ranked) + 1)
    return ranked.loc[:, TOP_MODEL_COLUMNS]


def top10_models_figure(output, metrics, ranking):
    from .reporting import plt
    if ranking.empty:
        return None
    # Labels are taken from the complete model map, so duplicates stay distinct
    # even if only one of the repeated configurations enters this ranking.
    labels = ranking.model_id.map(dict(zip(metrics.model_id, display_model_labels(metrics))))
    displayed = ranking.assign(model_label=labels)
    wrapped = wrapped_model_labels(displayed, width=42)
    heights = [max(1, label.count("\n") + 1) for label in wrapped]
    figure, axis = plt.subplots(figsize=(11, max(4.5, 1.8 + sum(heights) * .43)))
    positions = np.cumsum(heights) - np.asarray(heights) / 2
    axis.barh(positions, ranking.exploratory_rmse, height=.65, color="#20639B")
    axis.set_yticks(positions, wrapped)
    axis.invert_yaxis()
    for position, row in zip(positions, ranking.itertuples()):
        axis.annotate(f"{row.exploratory_rmse:.4g}  (n={row.n_exploratory:g})",
                      (row.exploratory_rmse, position), xytext=(6, 0), textcoords="offset points", va="center", fontsize=9)
    maximum = float(ranking.exploratory_rmse.max())
    axis.set_xlim(0, maximum * 1.45 if maximum > 0 else 1)
    warning = ("EXPLORATORY — comparabilidade com treinamento não comprovada" if not metrics.comparable.all() else
               "EXPLORATORY — análise numérica; comparabilidade documentada")
    axis.set(title="Top 10 Exploratory Models — RMSE\n" + warning,
             xlabel="RMSE exploratório — conjunto A (todos os pares com docking)", ylabel="Algoritmo — atributos")
    axis.title.set_fontsize(11)
    figure.text(.5, .015, "Amostras de candidatos podem diferir entre modelos; não comprova superioridade preditiva geral.",
                ha="center", fontsize=8)
    figure.tight_layout(rect=(0, .045, 1, 1))
    path = "figures/top10_exploratory_models_rmse.png"
    figure.savefig(artifact_path(output, path, write=True, verify=False), dpi=140, bbox_inches="tight")
    plt.close(figure)
    return path


def exploratory_figures(output, peptides, metrics, grouped, status=None):
    from .reporting import plt
    paths, audit = [], []

    def render(name, title, draw, reason=None, height=5.5):
        if reason:
            audit.append({"figure": name, "status": "skipped", "reason": reason})
            return
        figure, axis = plt.subplots(figsize=(9, height))
        draw(axis)
        label = ("EXPLORATORY — análise numérica; comparabilidade documentada" if metrics.comparable.all() else
                 "EXPLORATORY — comparabilidade com treinamento não comprovada")
        axis.set_title(title + "\n" + label, fontsize=10)
        figure.tight_layout()
        relative = "figures/" + name + ".png"
        match = re.match(r'exploratory_model_(\d+)_', name)
        context = None
        if match:
            identity = metrics.loc[metrics.model_id.eq(model_ids[int(match.group(1)) - 1])].iloc[0]
            context = {'algorithm': identity.algorithm, 'representation': identity.representation}
        figure.savefig(artifact_path(output, relative, write=True, verify=False, context=context), dpi=120)
        plt.close(figure)
        paths.append(relative)
        audit.append({"figure": name, "path": relative, "status": "generated", "reason": ""})

    model_ids = sorted(metrics.model_id.unique())
    for index, model in enumerate(model_ids, 1):
        raw = peptides.loc[peptides.model_id.eq(model)]
        f = raw.loc[raw.exploratory_eligible].sort_values("peptide", kind="stable")
        constant = "; previsão constante" if len(f) and f.predicted_score.nunique() == 1 else ""
        identity = metrics.loc[metrics.model_id.eq(model)]
        title = wrapped_model_labels(identity, width=55)[0] + constant
        base = f"exploratory_model_{index}_"
        missing = "nenhum par exploratório elegível" if f.empty else None
        def scatter(ax, x, y, xlabel, ylabel):
            inside = f.within_applicability_domain
            for mask, label, marker in ((inside, "No domínio", "o"), (~inside, "Fora do domínio (previsão bruta)", "x")):
                valid = mask & np.isfinite(pd.to_numeric(x)) & np.isfinite(pd.to_numeric(y))
                if valid.any():
                    ax.scatter(x.loc[valid], y.loc[valid], label=label, marker=marker, s=24, alpha=.8)
            ax.set(xlabel=xlabel, ylabel=ylabel)
            ax.legend(fontsize=8)
        render(base + "predicted_observed", title, lambda a: scatter(a, f.predicted_score, f.observed_docking_score, "Previsão registrada (escala original)", "Docking rank 1 (escala original)"), missing)
        render(base + "differences", title, lambda a: (a.hist(f.exploratory_signed_error, bins=min(20, max(1, len(f)))), a.set(xlabel="Diferença numérica: previsto − docking", ylabel="Pares")), missing)
        render(base + "ranking", title + "; empates por sequência", lambda a: scatter(a, f.exploratory_predicted_rank, f.exploratory_observed_rank, "Rank previsto", "Rank observado"), missing)
        render(base + "residuals", title, lambda a: scatter(a, f.predicted_score, f.exploratory_signed_error, "Previsão registrada", "Diferença numérica: previsto − docking"), missing)
        reason = missing or ("distância ao treinamento ausente/não finita" if not np.isfinite(pd.to_numeric(f.nearest_feature_distance)).any() else None)
        render(base + "error_distance", title, lambda a: scatter(a, f.nearest_feature_distance, f.exploratory_absolute_error, "Distância ao treinamento", "Diferença absoluta numérica"), reason)
        render(base + "error_length", title, lambda a: scatter(a, f.length, f.exploratory_absolute_error, "Comprimento do peptídeo", "Diferença absoluta numérica"), missing)
        render(base + "observed_distribution", title, lambda a: (a.hist(f.observed_docking_score, bins=min(20, max(1, len(f)))), a.set(xlabel="Docking rank 1", ylabel="Pares")), missing)
        t = f.loc[f.is_top10_candidate.fillna(False).astype(bool)].sort_values("exploratory_predicted_rank")
        render(base + "top10", title + "; Top 10 final com docking", lambda a: (a.bar(t.peptide, t.observed_docking_score), a.tick_params(axis="x", labelrotation=65), a.set(xlabel="Sequência na ordem prevista (entre observadas)", ylabel="Docking rank 1")), "nenhum candidato do Top 10 final com docking (ou arquivo ausente)" if t.empty else None)
        if status and (index % 10 == 0 or index == len(model_ids)):
            status(f'Figuras dos modelos: {index}/{len(model_ids)}; {len(paths)} imagens geradas.')
    for metric in ("rmse", "mae", "top_k_overlap_fraction"):
        f = metrics.loc[metrics["exploratory_" + metric].notna()]
        render("exploratory_models_" + metric, metric.upper() + " por modelo (todos os pares)",
               lambda a: (a.barh(np.arange(len(f)), f["exploratory_" + metric]), a.set_yticks(np.arange(len(f)), wrapped_model_labels(f)), a.set(xlabel=metric, ylabel="Algoritmo — atributos")),
               "nenhum modelo com métrica definida" if f.empty else None, height=max(5.5, sum(label.count('\n') + 1 for label in wrapped_model_labels(f)) * .3))
    for kind in ("algorithm", "representation"):
        f = grouped.loc[grouped.group_by.eq(kind)] if not grouped.empty else grouped
        render("exploratory_" + kind, "Comparação por " + kind + " (médias entre modelos)",
               lambda a: (a.barh(f.group, f.mean_model_rmse, label="RMSE médio"), a.barh(f.group, f.mean_model_mae, alpha=.6, label="MAE médio"), a.legend(), a.set(xlabel="Diferenças numéricas em escala original", ylabel=kind)),
               "nenhum modelo elegível" if f.empty else None)
    f = metrics
    render("exploratory_coverage", "Cobertura de docking por modelo", lambda a: (a.barh(np.arange(len(f)), f.coverage, label="Todos avaliados pelo AG"), a.barh(np.arange(len(f)), f.top10_coverage, alpha=.6, label="Top 10 final"), a.set_yticks(np.arange(len(f)), wrapped_model_labels(f)), a.legend(), a.set(xlabel="Fração coberta", ylabel="Algoritmo — atributos")), "nenhum modelo" if f.empty else None, height=max(5.5, sum(label.count('\n') + 1 for label in wrapped_model_labels(f)) * .3))
    # One observed reference per sequence: shared predictions are not independent docking observations.
    f = peptides.loc[peptides.exploratory_eligible].drop_duplicates("peptide")
    render("exploratory_docking_distribution", "Distribuição de docking (sequências únicas)", lambda a: (a.hist(f.observed_docking_score, bins=min(30, max(1, len(f)))), a.set(xlabel="Docking rank 1", ylabel="Sequências únicas")), "nenhuma referência elegível" if f.empty else None)
    ranking = top10_exploratory_models(metrics)
    ranking.to_csv(artifact_path(output, "external_validation_top10_models_rmse.csv", write=True, verify=False), index=False)
    path = top10_models_figure(output, metrics, ranking)
    if path:
        paths.append(path)
        audit.append({"figure": "top10_exploratory_models_rmse", "path": path, "status": "generated", "reason": ""})
    else:
        audit.append({"figure": "top10_exploratory_models_rmse", "status": "skipped", "reason": "nenhum modelo do conjunto A com RMSE exploratório finito e n_exploratory>0"})
    return paths, audit


def exploratory_report(output, metadata, protocol, metrics, top_metrics, peptides, grouped, warnings, figures, figure_audit, jobs=None):
    from .reporting import table
    def display(frame, columns):
        if frame.empty:
            return "Nenhum par elegível neste conjunto."
        return model_table(frame, columns).replace("NaN", "indefinido").replace("nan", "indefinido")
    matched = metrics.loc[metrics.n_docked.gt(0)]
    top_matched = top_metrics.loc[top_metrics.n_docked.gt(0)]
    cols = ["model_id", "n_exploratory", *["exploratory_" + key for key in ("rmse", "mae", "bias", "mse", "r2", "pearson", "spearman", "kendall")]]
    lines = ["# SAGAPEP — análise externa exploratória", "", "## 1. Resumo executivo", "",
             f"{peptides.peptide.nunique()} sequências, {len(peptides)} pares modelo–peptídeo e {len(matched)} modelos com docking. "
             f"{int(metrics.n_exploratory.sum())} pares exploratórios; {int(metrics.n_comparable.sum())} pares formalmente comparáveis no domínio.",
             interpretation("exploratory", bool(metrics.comparable.all())),
             "Diferenças numéricas calculáveis não comprovam calibração, equivalência de escala ou validade preditiva. Previsões brutas fora do domínio são identificadas e incluídas apenas na exploração.", "",
             "### Resultados exploratórios — conjunto A (todos os candidatos com docking)", "", display(matched, cols), "",
             "### Top 10 modelos surrogate — menor RMSE exploratório", "",
             "Ranking exclusivo do conjunto A: RMSE finito e n_exploratory>0, em ordem crescente de RMSE, config e model_id. "
             "Não é o Top 10 de peptídeos do conjunto B. Os modelos podem ter amostras diferentes; a ordem não comprova superioridade preditiva geral.", "",
             "[CSV do ranking](external_validation_top10_models_rmse.csv)", "",
             display(top10_exploratory_models(metrics), list(TOP_MODEL_COLUMNS)), "",
             ("![Top 10 Exploratory Models — RMSE](figures/top10_exploratory_models_rmse.png)" if
              "figures/top10_exploratory_models_rmse.png" in figures else "Nenhum modelo elegível para a figura de ranking."), "",
             "## 2. Experimento e protocolo", "", f"Experimento: `{metadata['experiment_id']}`; fingerprint: `{metadata['dataset_fingerprint']}`.",
             "```json", json.dumps(protocol, ensure_ascii=False, indent=2), "```", "",
             "### Fontes de docking e modelos associados", "",
             (model_table(jobs, list(jobs.columns)) if jobs is not None else "Associações: external_validation_jobs.csv."),
             "Uma fonte pode corresponder a vários surrogates; nenhuma origem única é atribuída por suposição.", "",
             "## 3. Modo e limites de interpretação", "", "EXPLORATORY. Nenhum treinamento, inferência nova, normalização/calibração ou docking é realizado. O protocolo armazenado e suas evidências não são modificados.", "",
             "## 4. Cobertura", "", display(metrics, ["model_id", "n_evaluated_unique", "n_docked_all", "coverage", "n_top10_selected", "n_docked_top10", "top10_coverage", "n_in_domain", "n_exploratory", "n_comparable"]),
             "Cobertura A = sequências com docking / sequências únicas avaliadas pelo AG, por modelo. Cobertura B = candidatos observados do Top 10 salvo / candidatos desse Top 10. Ausência do arquivo não é interpretada como Top 10 vazio. Repetições do AG não multiplicam observações.", "",
             "## 5. Métricas por modelo", "", "Bias e diferença = previsto − observado. MSE é a média das diferenças quadráticas; RMSE, MAE e demais fórmulas reutilizam predictive_metrics(). n_exploratory inclui previsões brutas finitas fora do domínio, identificadas no CSV; n_comparable mantém o filtro formal de domínio da baseline.", "",
             "## 6. Conjunto B — Top 10 final", "", display(top_matched, cols),
             display(top_matched, ["model_id", "k", "exploratory_selection_regret", "exploratory_top_k_overlap_fraction", "exploratory_precision_at_k"]),
             "Conjunto identificado exclusivamente por top10_by_model.csv; métricas usam somente candidatos com docking. Arquivo: external_validation_top10_metrics.csv.", "",
             "## 7. Comparação por algoritmo e representação", "", display(grouped, list(grouped.columns)),
             "Médias não ponderadas de métricas por modelo; n_defined_* informa quantos valores entraram. Não são métricas agrupadas de generalização nem critérios de seleção de modelos. Sequências compartilhadas não são observações independentes.", "",
             "## 8. Concordância dos rankings", "", display(matched, ["model_id", "k", "exploratory_selection_regret", "exploratory_top_k_overlap_count", "exploratory_top_k_overlap_fraction", "exploratory_top_k_jaccard", "exploratory_precision_at_k"]),
             "Objetivo vem do experimento. Empates previstos e observados são resolvidos por sequência em ordem lexicográfica, inclusive nos gráficos. Overlap = |TopK previsto ∩ TopK observado|; fração = overlap/K; Jaccard = overlap/(2K−overlap). Exigem n≥K, sem reduzir K. Regret usa o melhor docking disponível entre os pares, nunca candidatos sem docking. Precision@K exige limiar explícito; não é substituída pelo overlap.", "",
             "## 9. Domínio de aplicabilidade", "", display(matched, ["model_id", "n_in_domain", "n_rejected", *["exploratory_error_spearman_" + v for v in ERROR_ATTRIBUTES]]),
             "Correlações erro/atributo exigem pelo menos três pares finitos e variabilidade. Fitness penalizado não substitui a previsão bruta.", "",
             "## 10. Distribuições dos scores e diferenças", "", display(matched, ["model_id", *["exploratory_" + label + "_" + stat for label in ("predicted", "observed", "difference") for stat in ("mean", "median", "std")]]),
             "Estatísticas detalhadas (mínimo, máximo, quartis) estão no CSV. Desvio padrão amostral exige n≥2. Erros por candidato, ranks e condições de elegibilidade estão em external_validation_peptides.csv.", "",
             "## 11. Validação formal e indefinições", "", display(matched, ["model_id", "comparable", "n_comparable", "validation_status", "rmse", "mae", "bias"]),
             "As colunas oficiais mantêm os requisitos da baseline: protocolo documentado, método, pontuação, rank 1, alvo, objetivo e evidência de comparabilidade. Campanha declarada não comprova equivalência. Valores exploratórios não sobrescrevem as métricas oficiais.", "",
             "### Motivos verificáveis por métrica e conjunto", ""]
    for label, frame in (("A", metrics), ("B", top_metrics)):
        for row in frame.itertuples():
            reasons = json.loads(row.undefined_reasons)
            if reasons:
                name = getattr(row, 'model_label', row.model_id)
                lines.append(f"- Conjunto {label}, {name} (`{row.model_id}`): " + "; ".join(f"{key}: {why}" for key, why in reasons.items()))
    lines += ["", "R² exige variância observada e n≥2; previsões constantes ainda permitem RMSE/MAE/Bias e R² quando o observado varia. Correlações com vetores constantes ficam indefinidas. Não se troca NaN por zero. Com n<3, resultados são apenas descritivos.",
              *["- " + w for w in warnings], "", "## 12. Figuras", ""]
    lines += [f"![{path}]({path})" for path in figures if path != 'figures/top10_exploratory_models_rmse.png']
    lines += ["", "### Figuras não produzidas", ""]
    lines += [f"- {r['figure']}: {r['reason']}" for r in figure_audit if r["status"] == "skipped"] or ["Todas as figuras solicitadas com dados elegíveis foram produzidas."]
    lines += ["", "## 13. Conclusões e limitações", "", "O relatório descreve concordância numérica em candidatos selecionados pelo AG, com cobertura parcial. Não comprova atividade biológica, eficácia, afinidade experimental ou degradação temporal. O score ITScore não é energia livre experimental. Nenhuma linha y=x é usada como evidência de calibração na exploração. Consulte fontes, hashes, poses, jobs, protocolo e snapshots para auditoria."]
    report = artifact_path(output, "external_validation_report.md", write=True, verify=False)
    write_markdown(report, "\n\n".join(lines) + "\n")
    return report
