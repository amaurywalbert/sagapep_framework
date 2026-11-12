"""Post-hoc validation of frozen surrogate predictions against external docking."""
from __future__ import annotations
from .artifact_names import write_markdown

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import kendalltau, pearsonr, spearmanr

from .artifacts import file_digest, new_experiment, now, versions, write_json
from .artifact_names import identified_run, artifact_path, begin_artifacts
from .external_import import import_poses, read_csv
from .external_discovery import resolve_experiment
from .external_progress import ValidationProgress
from .registry import ModelCatalog


def predictive_metrics(predicted, observed, *, objective="minimize", k=10, relevance_threshold=None):
    """Bias = predicted - observed; regret is nonnegative in either objective."""
    predicted, observed = np.asarray(predicted, float), np.asarray(observed, float)
    if objective not in {"minimize", "maximize"} or k < 1:
        raise ValueError("Objetivo ou K inválido.")
    if predicted.shape != observed.shape or predicted.ndim != 1 or not (
            np.isfinite(predicted).all() and np.isfinite(observed).all()):
        raise ValueError("Previsões e scores observados devem ser vetores finitos de mesmo tamanho.")
    result = dict.fromkeys(("rmse", "mae", "bias", "r2", "pearson", "spearman", "kendall",
                            "selection_regret", "precision_at_k"), np.nan)
    result.update(n=len(predicted), k=k)
    reasons = []
    if not len(predicted):
        return {**result, "undefined_metrics": "nenhuma observação elegível comparável"}
    error = predicted - observed
    result.update(rmse=float(np.sqrt(np.mean(error ** 2))), mae=float(np.mean(np.abs(error))), bias=float(error.mean()))
    if len(observed) >= 2 and np.ptp(observed) > 0:
        result["r2"] = float(1 - np.sum(error ** 2) / np.sum((observed - observed.mean()) ** 2))
    else:
        reasons.append("r2: n<2 ou observado constante")
    if len(observed) >= 2 and np.ptp(observed) > 0 and np.ptp(predicted) > 0:
        result.update(pearson=float(pearsonr(predicted, observed).statistic),
                      spearman=float(spearmanr(predicted, observed).statistic),
                      kendall=float(kendalltau(predicted, observed).statistic))
    else:
        reasons.append("correlações: n<2 ou vetor constante")
    sign = 1 if objective == "minimize" else -1
    order = np.argsort(sign * predicted, kind="stable")
    result["selection_regret"] = float(sign * (observed[order[0]] - observed[np.argmin(sign * observed)]))
    if relevance_threshold is not None and np.isfinite(relevance_threshold) and len(observed) >= k:
        result["precision_at_k"] = float(np.mean(sign * observed[order[:k]] <= sign * relevance_threshold))
    else:
        reasons.append("precision_at_k: limiar explícito ausente ou n<K")
    result["undefined_metrics"] = "; ".join(reasons)
    return result


def _pose_summary(poses, objective):
    rows = []
    for peptide, group in poses.groupby("peptide", sort=True):
        values = group.docking_score.to_numpy(float)
        best = np.sort(values) if objective == "minimize" else np.sort(values)[::-1]
        rank1 = float(group.loc[group['rank'].eq(1), "docking_score"].iloc[0])
        row = {"peptide": peptide, "observed_docking_score": rank1, "n_poses": len(values),
               "best_pose_score": best[0], "worst_pose_score": best[-1],
               "pose_score_mean": float(values.mean()),
               "pose_score_std": float(values.std(ddof=1)) if len(values) > 1 else np.nan,
               "docking_sources": ";".join(sorted(group.source.unique()))}
        for k in (5, 10):
            mean = float(best[:k].mean()) if len(values) >= k else np.nan
            row[f"top{k}_score_mean"] = mean
            row[f"rank1_minus_top{k}_mean"] = rank1 - mean
        for column in ("model_id", "experiment_id", "method", "scoring_function"):
            row[f"docking_{column}"] = group[column].iloc[0] if column in group else ""
        rows.append(row)
    return pd.DataFrame(rows)


def _figures(output, peptides):
    from .reporting import plt
    from .external_labels import wrapped_model_labels
    paths = []
    for index, (model_id, frame) in enumerate(peptides.groupby("model_id", sort=True), 1):
        frame = frame.loc[frame.comparison_eligible].sort_values("peptide", kind="stable")
        if len(frame) < 2:
            continue
        for kind in ("predicted_observed", "residuals", "ranking", "error_distance"):
            if kind == "error_distance" and frame.nearest_feature_distance.notna().sum() < 2:
                continue
            figure, axis = plt.subplots(figsize=(7, 5))
            if kind == "predicted_observed":
                axis.scatter(frame.predicted_score, frame.observed_docking_score)
                limits = [min(frame.predicted_score.min(), frame.observed_docking_score.min()),
                          max(frame.predicted_score.max(), frame.observed_docking_score.max())]
                axis.plot(limits, limits, color="black", linewidth=1)
                axis.set(xlabel="Previsão registrada", ylabel="Score de docking (rank 1)")
            elif kind == "residuals":
                axis.scatter(frame.predicted_score, frame.signed_error)
                axis.axhline(0, color="black", linewidth=1)
                axis.set(xlabel="Previsão registrada", ylabel="Erro (previsto - docking)")
            elif kind == "ranking":
                ascending = frame.objective.iloc[0] == "minimize"
                axis.scatter(frame.predicted_score.rank(ascending=ascending, method="average"),
                             frame.observed_docking_score.rank(ascending=ascending, method="average"))
                axis.set(xlabel="Rank previsto (empates: média)", ylabel="Rank de docking (empates: média)")
            else:
                axis.scatter(frame.nearest_feature_distance, frame.absolute_error)
                axis.axvline(frame.domain_threshold.iloc[0], color="black", linestyle="--", label="Limite do domínio")
                axis.legend()
                axis.set(xlabel="Distância ao treinamento", ylabel="Erro absoluto")
            axis.set_title(wrapped_model_labels(frame.iloc[:1], width=55)[0] + '\nSTRICT — validação externa')
            figure.tight_layout()
            relative = f"figures/model_{index}_{kind}.png"
            figure.savefig(artifact_path(output, relative, write=True, verify=False,
                context={key: frame[key].iloc[0] for key in ('algorithm', 'representation') if key in frame}), dpi=140)
            plt.close(figure)
            paths.append(relative)
    return paths


@identified_run('validacao_externa')
def validate_external(experiment_dir: Path | None, files, output_root: Path, *, catalog: ModelCatalog | None = None,
                      mapping_path=None, protocol_path=None, expected_poses=None, k=10,
                      relevance_threshold=None, search_root=Path("results"), status=print, database=None,
                      analysis_mode="strict") -> dict:
    if analysis_mode not in {"strict", "exploratory"}:
        raise ValueError("Modo de análise deve ser strict ou exploratory.")
    from .external_analysis import (add_analysis, exploratory_figures, exploratory_report,
                                    grouped_metrics, interpretation)
    progress = ValidationProgress(status, 6 if database is not None else 5)
    status = progress.message
    files = list(files or [])
    if database is not None:
        if files or mapping_path or experiment_dir is None or protocol_path is None:
            raise ValueError('SQLite exige --experiment e --protocol; --files/--mapping são alternativas exclusivas.')
        from .docking_repository import DockingRepository
        progress.stage(1, 'Lendo previsões registradas e consultando referências no SQLite...')
        recorded = read_csv(artifact_path(Path(experiment_dir), 'ga_evaluations.csv'))
        status(f'Consultando referências e auditando poses para as sequências de {len(recorded)} avaliações registradas; banco em somente leitura.')
        with DockingRepository(database, readonly=True) as repository:
            poses, warnings = repository.selected_poses(recorded.peptide, protocol_path, expected_poses=expected_poses)
    else:
        progress.stage(1, f'Importando e auditando {len(files)} arquivo(s) de docking...')
        poses, warnings = import_poses(files, mapping_path=mapping_path, expected_poses=expected_poses)
    # pandas propagates/deep-copies attrs on grouping and column operations. Keep
    # the potentially large audit snapshot once, outside the numerical table.
    pose_provenance = dict(poses.attrs)
    poses.attrs.clear()
    status(f'Docking recuperado: {poses.peptide.nunique()} sequências; {len(poses)} poses.')
    experiment = Path(experiment_dir).resolve() if experiment_dir is not None else resolve_experiment(poses, search_root)
    status(f"Experimento associado: {experiment}")
    progress.stage(2, 'Lendo artefatos do experimento e carregando modelos persistidos...')
    metadata = json.loads(artifact_path(experiment, "experiment.json").read_text(encoding="utf-8"))
    selected = read_csv(artifact_path(experiment, "selected_surrogates.csv"))
    evaluations = read_csv(artifact_path(experiment, "ga_evaluations.csv"))
    history = read_csv(artifact_path(experiment, "ga_history.csv"))
    domain = read_csv(artifact_path(experiment, "applicability_domain.csv"))
    protocol = json.loads(Path(protocol_path).read_text(encoding="utf-8")) if protocol_path else {}
    if not isinstance(protocol, dict):
        raise ValueError("O protocolo JSON deve conter um objeto.")
    if k < 1 or (relevance_threshold is not None and not np.isfinite(relevance_threshold)):
        raise ValueError("K deve ser positivo e limiar de relevância finito.")
    if set(selected.model_id) != set(metadata["model_ids"]) or selected.model_id.duplicated().any():
        raise ValueError("IDs dos modelos divergem do experimento.")
    if set(evaluations.model_id) - set(selected.model_id):
        raise ValueError("Avaliações contêm modelos desconhecidos.")
    # The default is the existing sibling catalog; no estimator is fitted or invoked.
    catalog = catalog or ModelCatalog((experiment.parent / "models"))
    status(f"Verificando {len(selected)} modelos persistidos e previsões registradas; nenhum modelo será treinado.")
    bundles = {model_id: catalog.load(model_id) for model_id in progress.iterate(selected.model_id, 'Modelos carregados')}
    objective = metadata["dataset"]["objective"]
    for model_id, bundle in bundles.items():
        m = bundle.metadata
        if (m["dataset_fingerprint"] != metadata["dataset_fingerprint"] or m["objective"] != objective
                or m["target_column"] != metadata["dataset"]["target_column"]):
            raise ValueError(f"Contrato do modelo diverge do experimento: {model_id}")
    missing_sequences = set(poses.peptide) - set(evaluations.peptide)
    if missing_sequences:
        raise ValueError(f"Sequências sem correspondência: {sorted(missing_sequences)}")
    for column, valid in (("model_id", set(bundles)), ("experiment_id", {metadata["experiment_id"]})):
        if column in poses and (set(poses[column]) - {""} - valid):
            raise ValueError(f"{column} externo sem correspondência.")
    comparable = (protocol.get("comparable_to_training") is True
                  and protocol.get("reference_definition") == "rank1"
                  and protocol.get("target_column") == metadata["dataset"]["target_column"]
                  and protocol.get("objective") == objective
                  and all(isinstance(protocol.get(key), str) and protocol[key].strip()
                          for key in ("comparability_evidence", "method", "scoring_function")))
    if not comparable:
        warnings.append("Comparabilidade não comprovada: métricas oficiais e melhoria frente ao treino ficam indefinidas. "
                        + ("Diferenças exploratórias não demonstram validade preditiva." if analysis_mode == "exploratory" else
                           "Modo strict preserva os requisitos da baseline."))
    for column in ("method", "scoring_function"):
        if column in poses and protocol.get(column) and (set(poses[column]) - {"", protocol[column]}):
            raise ValueError(f"{column} diverge do protocolo.")
        if column not in poses:
            poses[column] = protocol.get(column, "unknown")
    summary = _pose_summary(poses, objective)
    progress.stage(3, f'Conferindo previsões, domínio e associação ao docking em {len(bundles)} modelos...')
    rows, metrics_rows = [], []
    for model_id, bundle in progress.iterate(bundles.items(), 'Modelos processados'):
        evaluated = evaluations.loc[evaluations.model_id.eq(model_id)].copy()
        if not np.isfinite(pd.to_numeric(evaluated.predicted_score, errors="coerce")).all():
            raise ValueError("Score previsto registrado inválido.")
        if not set(evaluated.within_applicability_domain.astype(str).str.lower()) <= {"true", "false"}:
            raise ValueError("Registro do domínio inválido.")
        evaluated["within_applicability_domain"] = evaluated.within_applicability_domain.astype(str).str.lower().eq("true")
        consistency = evaluated.groupby("peptide", sort=False)[["predicted_score", "within_applicability_domain"]].nunique()
        if consistency.ne(1).any().any():
            raise ValueError("Previsões ou domínio inconsistentes entre execuções do mesmo modelo.")
        distinct = evaluated.sort_values(["peptide", "run"], kind="stable").drop_duplicates("peptide")
        frame = distinct.merge(summary, on="peptide", how="inner", validate="one_to_one")
        frame = frame.loc[frame.docking_model_id.isin(["", model_id])].copy()
        domain_record = domain.loc[domain.model_id.eq(model_id)]
        if len(domain_record) != 1:
            raise ValueError("Registro do domínio ausente ou duplicado.")
        threshold = float(domain_record.nearest_feature_distance_threshold.iloc[0])
        for column in ("nearest_feature_distance", "distance_percentile_vs_training"):
            if column not in frame:
                frame[column] = np.nan
        frame["domain_threshold"] = threshold
        frame["domain_margin"] = threshold - pd.to_numeric(frame.nearest_feature_distance)
        frame["distance_to_threshold_ratio"] = (pd.to_numeric(frame.nearest_feature_distance) / threshold if threshold > 0 else np.nan)
        frame["threshold_percentile"] = float(domain_record.threshold_percentile.iloc[0])
        frame["length"] = frame.peptide.str.len()
        frame["experiment_id"] = metadata["experiment_id"]
        for key in ("dataset_id", "dataset_fingerprint", "target_column", "objective", "algorithm", "representation", "training_id"):
            frame[key] = bundle.metadata[key]
        frame["docking_comparable"] = comparable
        frame["comparison_eligible"] = comparable & frame.within_applicability_domain
        frame["prediction_status"] = np.where(frame.within_applicability_domain, "accepted_prediction", "rejected_raw_prediction")
        frame["association_basis"] = np.where(frame.docking_model_id.ne(""), "explicit_model_id", "recorded_sequence")
        frame["signed_error"] = frame.predicted_score - frame.observed_docking_score if comparable else np.nan
        frame["absolute_error"] = frame.signed_error.abs()
        matched_evaluations = evaluated.loc[evaluated.peptide.isin(frame.peptide)]
        frame["runs_evaluated"] = frame.peptide.map(matched_evaluations.groupby("peptide").run.apply(lambda s: ";".join(map(str, sorted(s.unique())))))
        h = history.loc[history.model_id.eq(model_id)]
        best_generations = {peptide: ";".join(f"{r.run}:{r.generation}" for r in group.itertuples())
                            for peptide, group in h.groupby("best_peptide", sort=False)}
        frame["run_generation_as_best"] = frame.peptide.map(best_generations).fillna("")
        if "generation" in evaluated:
            frame["first_recorded_generation"] = frame.peptide.map(evaluated.groupby("peptide").generation.min())
        else:
            frame["first_recorded_generation"] = np.nan
        frame["best_training_observed"] = float(bundle.training_targets.min() if objective == "minimize" else bundle.training_targets.max())
        frame["docking_better_than_training"] = (np.where(objective == "minimize",
            frame.observed_docking_score < frame.best_training_observed,
            frame.observed_docking_score > frame.best_training_observed).astype(float) if comparable else np.nan)
        eligible = frame.loc[frame.comparison_eligible].sort_values("peptide", kind="stable")
        m = predictive_metrics(eligible.predicted_score, eligible.observed_docking_score,
            objective=objective, k=k, relevance_threshold=relevance_threshold)
        cv_rmse = bundle.metadata["rmse_mean"]
        m.update(model_id=model_id, experiment_id=metadata["experiment_id"], dataset_id=bundle.metadata["dataset_id"],
            representation=bundle.metadata["representation"], algorithm=bundle.metadata["algorithm"], objective=objective,
            n_docked=len(frame), n_rejected=int((~frame.within_applicability_domain).sum()),
            n_evaluated_unique=len(distinct), coverage=len(frame) / len(distinct), comparable=comparable,
            cv_rmse=cv_rmse, external_minus_cv_rmse=m["rmse"] - cv_rmse if cv_rmse is not None else np.nan,
            external_to_cv_rmse=m["rmse"] / cv_rmse if cv_rmse is not None and cv_rmse > 0 else np.nan,
            relevance_threshold=relevance_threshold,
            proportion_better_than_training=float(eligible.docking_better_than_training.mean()) if len(eligible) else np.nan)
        m["n_in_domain"] = int(frame.within_applicability_domain.sum())
        m["validation_status"] = ("no_matching_docking" if frame.empty else "protocol_required" if not comparable
                                  else "outside_domain" if eligible.empty else "comparable")
        if not frame.empty and not comparable:
            m["undefined_metrics"] = "protocolo de comparabilidade ausente ou incompleto; scores importados e associados"
        for variable in ("length", "nearest_feature_distance", "distance_percentile_vs_training",
                         "predicted_score", "domain_margin", "first_recorded_generation"):
            subset = eligible[[variable, "absolute_error"]].dropna()
            m[f"error_spearman_{variable}"] = (float(spearmanr(subset[variable], subset.absolute_error).statistic)
                if len(subset) >= 3 and subset[variable].nunique() > 1 and subset.absolute_error.nunique() > 1 else np.nan)
        metrics_rows.append(m)
        rows.append(frame)
    status(f'Associação concluída: {sum(len(frame) for frame in rows)} pares modelo/sequência.')
    peptides = pd.concat(rows, ignore_index=True)
    # A model-specific mapping must match an actual model/sequence evaluation.
    if set(poses.peptide) - set(peptides.peptide):
        raise ValueError("Mapeamento de modelo/sequência não corresponde às avaliações.")
    metrics = pd.DataFrame(metrics_rows)
    top_path = artifact_path(experiment, "top10_by_model.csv")
    top_pairs = None
    if top_path.is_file():
        top = read_csv(top_path)
        top_pairs = set(zip(top.model_id, top.peptide))
    peptides["is_top10_candidate"] = [(m, s) in top_pairs if top_pairs is not None else pd.NA
                                    for m, s in zip(peptides.model_id, peptides.peptide)]
    if top_pairs is not None:
        top = top.drop_duplicates(["model_id", "peptide"])
    metrics, top_metrics = add_analysis(peptides, metrics, top if top_pairs is not None else None,
        mode=analysis_mode, comparable=comparable, objective=objective, k=k,
        relevance_threshold=relevance_threshold)
    from .external_labels import annotate_models, model_descriptions, model_reference
    descriptions = model_descriptions(selected, bundles)
    for frame in (peptides, metrics, top_metrics):
        annotate_models(frame, descriptions)
    grouped = grouped_metrics(metrics)
    association_counts = peptides.groupby("peptide").model_id.nunique()
    peptides["matched_model_count"] = peptides.peptide.map(association_counts)
    if association_counts.gt(1).any():
        warnings.append(f"{int(association_counts.gt(1).sum())} sequências possuem previsão em vários modelos; "
                        "associação por sequência não comprova qual modelo originou a submissão.")
    jobs = _job_summary(poses, peptides, top_pairs)
    jobs["analysis_mode"] = analysis_mode
    jobs["interpretation_level"] = interpretation(analysis_mode, comparable)
    jobs['matched_model_labels'] = jobs.matched_model_ids.map(
        lambda value: '; '.join(descriptions[model]['model_label'] for model in value.split(';') if model))
    jobs['matched_model_configs'] = jobs.matched_model_ids.map(lambda value: json.dumps(
        [{key: descriptions[model][key] for key in ('model_id', 'algorithm', 'representation', 'config')}
         for model in value.split(';') if model], ensure_ascii=False))
    root = Path(output_root).resolve()
    if root == experiment or experiment in root.parents:
        raise ValueError("Saída deve ficar fora da pasta do experimento original.")
    for bundle in bundles.values():
        for protected in (catalog.root, Path(bundle.metadata["training_artifacts"]), Path(bundle.metadata["dataset_artifacts"])):
            if root == protected.resolve() or protected.resolve() in root.parents:
                raise ValueError("Saída deve ficar fora dos artefatos originais.")
    progress.stage(4, 'Gravando tabelas e calculando hashes dos arquivos de origem...')
    output = new_experiment(root, "external_validation")
    begin_artifacts(output, dataset=metadata['dataset'].get('dataset_id', list(bundles.values())[0].metadata['dataset_id']), stage='validacao_externa',
                    algorithm=[b.metadata['algorithm'] for b in bundles.values()],
                    representation=[b.metadata['representation'] for b in bundles.values()],
                    run_id=output.name, configuration={'model_sources': [b.metadata for b in bundles.values()]},
                    parent_run_id=metadata['experiment_id'])
    ((output / "figures")).mkdir()
    poses["experiment_id"] = metadata["experiment_id"]
    poses["analysis_mode"] = analysis_mode
    poses["interpretation_level"] = interpretation(analysis_mode, comparable)
    matches = peptides.groupby("peptide").model_id.apply(lambda s: ";".join(sorted(s.unique())))
    poses["matched_model_ids"] = poses.peptide.map(matches)
    peptides.to_csv(artifact_path(output, "external_validation_peptides.csv", write=True, verify=False), index=False)
    poses.to_csv(artifact_path(output, "external_validation_poses.csv", write=True, verify=False), index=False)
    metrics.to_csv(artifact_path(output, "external_validation_metrics.csv", write=True, verify=False), index=False)
    top_metrics.to_csv(artifact_path(output, "external_validation_top10_metrics.csv", write=True, verify=False), index=False)
    if analysis_mode == "exploratory":
        grouped.to_csv(artifact_path(output, "external_validation_groups.csv", write=True, verify=False), index=False)
    jobs.to_csv(artifact_path(output, "external_validation_jobs.csv", write=True, verify=False), index=False)
    source_paths = [artifact_path(experiment, name) for name in ("experiment.json", "selected_surrogates.csv", "ga_evaluations.csv", "ga_history.csv", "applicability_domain.csv")]
    if top_path.is_file():
        source_paths.append(top_path)
    source_paths += [Path(p).resolve() for p in files]
    source_paths += [Path(p).resolve() for p in (mapping_path, protocol_path) if p]
    source_paths += [artifact_path((catalog.root / model_id), name) for model_id in bundles for name in ("metadata.json", "model.joblib")]
    write_json(artifact_path(output, "external_validation.json", write=True, verify=False), {"created_at": now(), "versions": versions(),
        "experiment": str(experiment), "experiment_id": metadata["experiment_id"], "protocol": protocol,
        "experiment_resolution": "explicit" if experiment_dir is not None else "unique_exact_sequence_match",
        "search_root": str(Path(search_root).resolve()) if experiment_dir is None else None,
        "counts": {"poses": len(poses), "peptides": int(poses.peptide.nunique()), "matched_pairs": len(peptides),
                   "matched_models": int(peptides.model_id.nunique()), "comparable_pairs": int(metrics.n.sum()),
                   "exploratory_pairs": int(metrics.n_exploratory.sum()),
                   "docked_top10_pairs": int(metrics.n_docked_top10.sum()) if top_pairs is not None else None},
        "analysis_mode": analysis_mode, "interpretation_level": interpretation(analysis_mode, comparable),
        "models": list(descriptions.values()),
        "exploratory_eligibility": "finite recorded raw prediction, finite eligible rank-1 score, exact sequence; includes out-of-domain predictions with explicit domain flag",
        "comparable": comparable, "expected_poses": expected_poses, "k": k, "relevance_threshold": relevance_threshold,
        "sources": [{"path": str(p.resolve()), "sha256": file_digest(p)} for p in source_paths],
        "import_audit": pose_provenance.get("import_audit", []), "warnings": warnings})
    progress.stage(5, 'Gerando figuras e relatório de validação...')
    figure_audit = []
    if analysis_mode == "exploratory":
        figures, figure_audit = exploratory_figures(output, peptides, metrics, grouped, status=status)
    else:
        figures = _figures(output, peptides)
        if not comparable:
            figures += _docking_figures(output, poses, objective)
    status(f'Figuras geradas: {len(figures)}; escrevendo relatório...')
    if analysis_mode == "exploratory":
        report = exploratory_report(output, metadata, protocol, metrics, top_metrics, peptides, grouped,
                                    warnings, figures, figure_audit, jobs=jobs)
    else:
        report = _report(output, metadata, metrics, peptides, protocol, warnings, figures, jobs)
        with report.open('a', encoding='utf-8') as stream:
            stream.write('\nModo: STRICT. Métricas específicas do Top 10: external_validation_top10_metrics.csv.\n')
    with report.open('a', encoding='utf-8') as stream:
        stream.write('\n' + model_reference(descriptions) + '\n')
    if database is not None:
        progress.stage(6, 'Preservando snapshot dos dados e das previsões consultadas...')
        # Freeze the exact query, poses, experiment configuration and recorded predictions.
        # No original archive or current database state is needed to audit this snapshot.
        import shutil
        snapshot = (output / 'database_snapshot')
        snapshot.mkdir()
        write_json(artifact_path(snapshot, 'selection.json', write=True, verify=False), pose_provenance['database_snapshot'])
        poses.to_csv(artifact_path(snapshot, 'selected_poses.csv', write=True, verify=False), index=False)
        for name in ('experiment.json', 'selected_surrogates.csv', 'ga_evaluations.csv',
                     'ga_history.csv', 'applicability_domain.csv', 'top10_by_model.csv'):
            path = artifact_path(experiment, name)
            if path.is_file():
                shutil.copyfile(path, artifact_path(snapshot, name, write=True, verify=False))
        shutil.copyfile(protocol_path, artifact_path(snapshot, 'validation_protocol.json', write=True, verify=False))
        write_json(artifact_path(snapshot, 'manifest.json', write=True, verify=False), {'created_at': now(), 'experiment_id': metadata['experiment_id'],
            'analysis_mode': analysis_mode, 'k': k, 'relevance_threshold': relevance_threshold,
            'expected_poses': expected_poses,
            'files': {p.name: file_digest(p) for p in sorted(snapshot.iterdir())}})
        manifest_path = artifact_path(output, 'external_validation.json', write=True, verify=False)
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        manifest['database_snapshot'] = {'path': artifact_path(snapshot, 'manifest.json', verify=False).relative_to(output).as_posix(),
            'sha256': file_digest(artifact_path(snapshot, 'manifest.json')),
            'evaluation_ids': [e['evaluation_id'] for e in pose_provenance['database_snapshot']['evaluations']]}
        write_json(manifest_path, manifest)
    status(f"Importados: {len(poses)} poses, {poses.peptide.nunique()} peptídeos; "
           f"{len(peptides)} pares em {peptides.model_id.nunique()} modelos; {int(metrics.n.sum())} pares comparáveis.")
    if not comparable and analysis_mode == 'strict':
        status("Importação concluída. Métricas pendentes de protocolo: consulte scores, associações e gráficos descritivos no relatório.")
    numeric = [c for c in metrics if c.startswith('exploratory_')]
    calculated = sum(int(frame[numeric].notna().sum().sum()) for frame in (metrics, top_metrics))
    undefined = sum(int(frame[numeric].isna().sum().sum()) for frame in (metrics, top_metrics))
    manifest_path = artifact_path(output, 'external_validation.json', write=True, verify=False)
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    figure_records = figure_audit if analysis_mode == 'exploratory' else [{'path': f, 'status': 'generated'} for f in figures]
    for record in figure_records:
        if record.get('path'):
            role = record['path']
            record.update(role=role, path=artifact_path(output, role, verify=False).relative_to(output).as_posix())
    manifest.update(figures=figure_records,
                    calculated_exploratory_metrics=calculated, undefined_exploratory_metrics=undefined,
                    undefined_reasons={row['model_id']: json.loads(row['undefined_reasons']) for row in metrics.to_dict('records')},
                    top10_undefined_reasons={row['model_id']: json.loads(row['undefined_reasons']) for row in top_metrics.to_dict('records')})
    write_json(manifest_path, manifest)
    if analysis_mode == 'exploratory':
        status(f'EXPLORATORY: {int(metrics.n_exploratory.sum())} pares; {calculated} métricas/estatísticas calculadas; '
               f'{undefined} resultados indefinidos (conjuntos A e B); {len(figures)} gráficos gerados.')
        status(f'Métricas: {artifact_path(output, "external_validation_metrics.csv", write=True, verify=False)}; Top 10: {artifact_path(output, "external_validation_top10_metrics.csv", write=True, verify=False)}')
        status(f'Ranking dos modelos por RMSE exploratório: {artifact_path(output, "external_validation_top10_models_rmse.csv", write=True, verify=False)}; '
               'figura figures/top10_exploratory_models_rmse.png quando houver modelos elegíveis.')
    status(f'Tempo total de validação: {progress.elapsed()}.')
    status(f"Validação externa: {report}")
    return {"output_dir": output, "report": report}


def _job_summary(poses, peptides, top_pairs):
    records = []
    for source, group in poses.groupby("source", sort=True):
        sequences = set(group.peptide)
        paired = peptides.loc[peptides.peptide.isin(sequences)]
        labels = []
        for model_id, frame in paired.groupby("model_id", sort=True):
            overlap = (f"{sum((model_id, s) in top_pairs for s in frame.peptide)}/{len(sequences)}"
                       if top_pairs is not None else "indisponível")
            labels.append(f"{model_id}: {overlap}")
        rank1 = group.loc[group['rank'].eq(1)]
        records.append(dict(source=source, n_peptides=len(sequences), n_poses=len(group),
            matched_model_ids=";".join(sorted(paired.model_id.unique())),
            top10_overlap="; ".join(labels), rank1_min=rank1.docking_score.min(), rank1_max=rank1.docking_score.max()))
    return pd.DataFrame(records)


def _docking_figures(output, poses, objective):
    """Observed scores only: these plots make no cross-protocol comparison."""
    from .reporting import plt
    paths = []
    for index, (source, group) in enumerate(poses.groupby("source", sort=True), 1):
        frame = group.loc[group['rank'].eq(1)].sort_values("docking_score", ascending=objective == "minimize").head(20)
        figure, axis = plt.subplots(figsize=(8, max(4, len(frame) * .3)))
        axis.barh(frame.peptide, frame.docking_score)
        axis.invert_yaxis()
        axis.set(xlabel="Score observado (rank 1)", title=f"Docking importado — fonte {index} (até 20 sequências)")
        figure.tight_layout()
        relative = f"figures/docking_{index}_rank1.png"
        figure.savefig(artifact_path(output, relative, write=True, verify=False), dpi=140)
        plt.close(figure)
        paths.append(relative)
    return paths


def _report(output, metadata, metrics, peptides, protocol, warnings, figures, jobs):
    from .external_labels import model_table as table
    top_only = False
    original = Path(json.loads((artifact_path(output, 'external_validation.json')).read_text(encoding="utf-8"))["experiment"])
    top_path = artifact_path(original, "top10_by_model.csv")
    if top_path.exists():
        top = read_csv(top_path)
        accepted = peptides.loc[peptides.within_applicability_domain]
        top_only = set(zip(accepted.model_id, accepted.peptide)) <= set(zip(top.model_id, top.peptide))
    unsubmitted = int(metrics.n_docked.eq(0).sum())
    metrics = metrics.loc[metrics.n_docked.gt(0)]
    paired_columns = ["algorithm", "representation", "model_id", "peptide", "predicted_score", "observed_docking_score",
                      "within_applicability_domain", "is_top10_candidate", "matched_model_count"]
    lines = ["# SAGAPEP Static Baseline — validação externa", "",
        "## Resultado da importação", "",
        f"Importação concluída: {int(jobs.n_poses.sum())} poses, {peptides.peptide.nunique()} peptídeos únicos, "
        f"{len(peptides)} pares em {len(metrics)} modelos. {unsubmitted} modelos do experimento não têm docking correspondente.",
        ("Comparação habilitada pelo protocolo informado." if metrics.comparable.all() else
         "Comparação pendente: os scores foram importados e associados. RMSE, erros e correlações ficam vazios porque falta comprovação documentada da comparabilidade com o treinamento. Não significa falha de importação."),
        "As tabelas abaixo mostram apenas modelos com docking; o CSV de métricas conserva também os modelos sem correspondência e seu validation_status.", "",
        table(metrics, ["algorithm", "representation", "model_id", "n_docked", "n_in_domain", "n", "validation_status"]), "",
        "### Retornos e associação ao Top 10", "",
        table(jobs, list(jobs.columns)), "",
        "A sobreposição com o Top 10 é contada por sequência exata, sem usar o nome do pacote. Uma correspondência parcial ou integral não certifica a origem da submissão. Uma sequência pode ter previsões em mais de um modelo; esses pares são preservados e identificados. Para restringir o escopo, informe model_id no CSV/mapeamento.", "",
        "### Previsões registradas e scores observados", "",
        "Scores lado a lado para auditoria; diferenças de escala/protocolo impedem interpretar sua diferença como erro até haver comparabilidade. is_top10_candidate refere-se ao Top 10 salvo no experimento, não ao rank de pose.", "",
        table(peptides.sort_values(["algorithm", "representation", "peptide"]), paired_columns), "",
        "## 1. Experimento, modelos e datasets", "", f"Experimento: `{metadata['experiment_id']}`; fingerprint: `{metadata['dataset_fingerprint']}`.",
        table(metrics, ["model_id", "dataset_id", "algorithm", "representation", "objective", "n_evaluated_unique", "n_docked", "n", "n_rejected", "coverage"]), "",
        "## 2. Proveniência e limitações do docking", "", "```json", json.dumps(protocol, ensure_ascii=False, indent=2), "```", "",
        "Fontes, hashes e avisos: external_validation.json. Poses: external_validation_poses.csv. Referência principal: pose de rank 1, nunca a média das poses. Desvio padrão de poses é amostral (ddof=1); top5/top10 são os melhores scores segundo o objetivo e exigem pelo menos 5/10 poses.",
        "A comparabilidade é uma declaração documentada do responsável pelo docking; o programa verifica os campos, mas não certifica o protocolo experimental.",
        "O score de docking não é energia livre experimental em kcal/mol. Previsão do surrogate, score do docking e evidência estrutural têm papéis distintos. Coordenadas importadas não são avaliadas quanto à qualidade estrutural.",
        *[f"- {warning}" for warning in warnings], "",
        "## 3. Métricas preditivas e de ranqueamento", "",
        table(metrics, ["model_id", "rmse", "mae", "bias", "r2", "pearson", "spearman", "kendall", "cv_rmse", "external_minus_cv_rmse", "external_to_cv_rmse"]),
        "Bias e resíduo = previsto − docking. R² exige n≥2 e variância observada; correlações exigem dois vetores não constantes. NaN indica métrica não definida, nunca zero artificial. Pearson com n=2 é apenas descritivo.",
        table(metrics, ["model_id", "undefined_metrics"]),
        "O RMSE externo descreve candidatos selecionados pelo AG; eles não são uma amostra aleatória independente. Sua diferença ou razão frente à CV não estima isoladamente degradação ou generalização populacional.", "",
        "## 4. Seleção dos melhores candidatos", "",
        table(metrics, ["model_id", "selection_regret", "precision_at_k", "k", "relevance_threshold"]),
        "Regret compara o docking do melhor previsto com o melhor docking disponível no subconjunto elegível avaliado externamente; zero é melhor. Empates previstos são resolvidos pela sequência. Não estima o ótimo de candidatos sem docking. Precision@K exige n≥K e limiar explícito: relevante é docking ≤ limiar na minimização ou ≥ na maximização.", "",
        "## 5. Erro e domínio de aplicabilidade", "",
        "Métricas e figuras principais incluem apenas previsões aceitas no domínio e docking comparável. Candidatos rejeitados permanecem identificados como rejected_raw_prediction no CSV; fitness penalizado não é previsão. Uma sequência por modelo conta uma única vez, mesmo se aparecer em várias execuções.",
        table(metrics, ["model_id", "error_spearman_length", "error_spearman_nearest_feature_distance", "error_spearman_distance_percentile_vs_training", "error_spearman_predicted_score", "error_spearman_domain_margin"]),
        "As associações de erro são exploratórias (n≥3, vetores não constantes), sem inferência causal. O CSV conserva distância, percentil empírico em [0,1], limite do domínio, margem, comprimento e execuções.", "",
        "## 6. Evidências e limites da degradação preditiva", "",
        ("Docking restrito ao Top 10 final: só é possível relatar erro externo dos candidatos selecionados; não é possível concluir degradação ao longo das gerações." if top_only else
         "A cobertura externa é parcial ou distribuída entre candidatos; isso, por si só, não comprova degradação ao longo das gerações."),
        "run_generation_as_best registra apenas as gerações em que a sequência foi o melhor indivíduo, conforme ga_history.csv; não é a geração da primeira avaliação. Os registros atuais do AG não fornecem a geração de cada avaliação. first_recorded_generation só é preenchida quando a fonte contém generation. Repetições não são novas observações independentes de docking.",
        "Para investigar degradação temporal são necessárias avaliações distribuídas ao longo da evolução, com desenho amostral e proveniência de geração. Os artefatos originais e hashes permitem futuras comparações com modelos adaptativos.", "",
        "## 7. Comparação com o treinamento", "",
        table(metrics, ["model_id", "proportion_better_than_training"]),
        "A proporção usa apenas docking comparável de candidatos elegíveis e o melhor alvo observado no treino do modelo, no sentido dos metadados. Melhor previsão não comprova melhor docking.", "",
        "## 8. Conclusões e recomendações", "",
        f"Foram associados {peptides.peptide.nunique()} peptídeos únicos; {int(metrics['n'].sum())} pares modelo/peptídeo são elegíveis para comparação. Consulte métricas e indefinições por modelo antes de priorizar candidatos.",
        "Resultados descrevem concordância computacional neste conjunto selecionado. Não demonstram atividade biológica, afinidade experimental ou eficácia. Recomenda-se verificar poses e protocolo com especialistas e ampliar avaliações ao longo da evolução antes de concluir perda de confiabilidade.", "",
        "## Figuras", ""]
    for path in figures:
        lines += [f"![{path}]({path})", ""]
    if not figures:
        lines.append("Amostras comparáveis insuficientes para figuras (mínimo de dois pares por modelo).")
    report = artifact_path(output, "external_validation_report.md", write=True, verify=False)
    write_markdown(report, "\n".join(lines) + "\n")
    return report
