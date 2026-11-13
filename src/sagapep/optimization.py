"""Module 3: independently run the original genetic operators with persisted models."""
from __future__ import annotations
from .artifact_names import artifact_path

from dataclasses import asdict, replace
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd

from .artifacts import identifier, new_experiment, now, versions, write_json
from .data import PreparedDataset
from .experiment import deduplicate_candidates, unique_peptide_ranking
from .figures import create_experiment_figures
from .ga import GAConfig, GeneticAlgorithm
from .registry import ModelBundle, ModelCatalog
from .surrogates import configuration_seed
from .artifact_names import identified_run, begin_artifacts
from .optimization_progress import OptimizationProgress


class PersistedPredictor:
    def __init__(self, bundle: ModelBundle, *, esm2_options=None, progress=None):
        bundle.validate()
        self.bundle = bundle
        self.esm2_options = esm2_options
        self.progress = progress
        y = bundle.training_targets
        span = max(float(np.ptp(y)), 1.0)
        self.rejection_fitness = float(y.max() + span if bundle.metadata["objective"] == "minimize" else y.min() - span)
        self.records: dict[str, dict] = {}

    def __call__(self, sequences: list[str]) -> np.ndarray:
        unseen = list(dict.fromkeys(s for s in sequences if s not in self.records))
        if unseen:
            if self.progress is not None:
                self.progress.phase(f'calculando atributos/embeddings e atualizando cache: {len(unseen)} sequências')
            X = (self.bundle.transform(unseen, esm2_options=self.esm2_options)
                 if self.esm2_options else self.bundle.transform(unseen))
            if self.progress is not None:
                self.progress.phase(f'calculando previsões: {len(unseen)} sequências')
            raw = self.bundle.estimator.predict(X)
            if self.progress is not None:
                self.progress.phase(f'verificando domínio: {len(unseen)} sequências')
            distances = self.bundle.domain.distances(X)
            percentiles = self.bundle.domain.percentiles(distances)
            for sequence, score, distance, percentile in zip(unseen, raw, distances, percentiles):
                accepted = bool(distance <= self.bundle.domain.threshold)
                self.records[sequence] = {"peptide": sequence, "predicted_score": float(score),
                    "fitness_used": float(score) if accepted else self.rejection_fitness,
                    "length": len(sequence), "nearest_feature_distance": float(distance),
                    "distance_percentile_vs_training": float(percentile), "within_applicability_domain": accepted}
        return np.array([self.records[s]["fitness_used"] for s in sequences])


@identified_run('otimizacao')
def optimize(dataset: PreparedDataset, catalog: ModelCatalog, output_root: Path, *, model_ids=(),
             default_selection: bool = True, ga_config: GAConfig = GAConfig(), runs: int = 10,
             seed: int = 42, output_dir: Path | None = None, status=print, training_id=None,
             esm2_options=None, artifact_run_id=None) -> dict:
    if runs < 1 or seed < 0:
        raise ValueError("runs deve ser positivo e seed não negativa.")
    started = perf_counter()
    progress = OptimizationProgress(status)
    progress.message('AG: conferindo o dataset e carregando os modelos selecionados...')
    bundles = catalog.select(dataset.fingerprint, model_ids=model_ids, default=default_selection,
                             dataset=dataset, **({'training_id': training_id} if training_id is not None else {}))
    from .representations import is_esm2, esm2_extractor
    representation_runtimes = {}
    for bundle in bundles:
        if is_esm2(bundle.config.descriptors):
            options = {k: v for k, v in bundle.metadata['representation_runtime'].items() if k != 'device_used'}
            options.update(esm2_options or {})
            extractor = esm2_extractor(options, bundle.metadata['representation_contract'])
            representation_runtimes[bundle.metadata['model_id']] = extractor.runtime
    # The dataset/model objective is authoritative, including when GAConfig uses its default.
    ga_config = replace(ga_config, objective=dataset.config.objective)
    GeneticAlgorithm(ga_config, lambda s: np.zeros(len(s)), seed=seed)  # validate before creating artifacts
    output = output_dir or new_experiment(Path(output_root), "optimization")
    output.mkdir(parents=True, exist_ok=True)
    if (artifact_path(output, 'experiment.json')).exists():
        raise FileExistsError(f"Experimento já registrado em {output}; escolha outra pasta.")
    experiment_id = identifier("experiment")
    names = [b.config.name for b in bundles]
    name_by_id = {b.metadata["model_id"]: (b.config.name if names.count(b.config.name) == 1
                  else f"{b.config.name}_{b.metadata['model_id']}") for b in bundles}
    metadata = {"experiment_id": experiment_id, "dataset": asdict(dataset.config),
        "artifact_run_id": artifact_run_id or experiment_id,
        "dataset_fingerprint": dataset.fingerprint, "dataset_artifacts": str(dataset.directory.resolve()),
        "model_ids": [b.metadata["model_id"] for b in bundles], "ga": asdict(ga_config),
        "seed": seed, "runs": runs, "created_at": now(), "versions": versions(),
        "ranking_aggregation": "best eligible prediction per sequence across models; no averaging",
        "score_origin": "surrogate_prediction"}
    if representation_runtimes:
        metadata['representation_runtimes'] = representation_runtimes
    begin_artifacts(output, dataset=dataset.config.dataset_id, stage='otimizacao',
                    algorithm=['AG-' + b.config.model for b in bundles],
                    representation=[b.metadata['representation'] for b in bundles],
                    run_id=metadata['artifact_run_id'], configuration={'seed': seed, 'model_sources': [b.metadata for b in bundles]})
    write_json(artifact_path(output, "experiment.json", write=True, verify=False), metadata)
    pd.DataFrame([{**metadata, "ga": str(metadata["ga"]), "dataset": str(metadata["dataset"])}]).to_csv(artifact_path(output, "configuration_manifest.csv", write=True, verify=False), index=False)
    selected = pd.DataFrame([{**b.metadata, "model": b.config.model,
        "config": name_by_id[b.metadata["model_id"]], "training_config": b.config.name,
        "descriptors": b.metadata["representation"],
        "selection_group": {"simple": "simples", "hybrid": "híbridos", "custom": "personalizado"}[b.metadata["category"]],
        "selection_rank": i} for i, b in enumerate(bundles, 1)])
    selected.to_csv(artifact_path(output, "selected_surrogates.csv", write=True, verify=False), index=False)
    details, histories, candidates, run_rows, finals, domain_rows = [], [], [], [], [], []
    for model_number, bundle in enumerate(bundles, 1):
        config = bundle.config
        model_id = bundle.metadata["model_id"]
        predictor = PersistedPredictor(bundle, esm2_options=esm2_options, progress=progress)
        shared = {"config": name_by_id[model_id], "model_id": model_id, "model": config.model,
                  "training_config": config.name, "descriptors": bundle.metadata["representation"]}
        for run in range(1, runs + 1):
            run_seed = configuration_seed(seed, config, purpose="ga", run=run,
                pair_representations=bundle.metadata.get('paired_representation_seeds', False))
            ga = GeneticAlgorithm(ga_config, predictor, seed=run_seed)
            with progress.running(f"AG: {config.name} ({model_id}), execução {run}/{runs}; modelo {model_number}/{len(bundles)}"):
                final, history = ga.run(progress=progress.generation)
            histories.append(history.assign(**shared, run=run, seed=run_seed))
            # Retain GA's historical predicted_score column (actually fitness),
            # while making raw prediction and rejection explicit for consumers.
            finals.append(final.assign(**shared, run=run, fitness_used=final.predicted_score,
                surrogate_predicted_score=final.peptide.map(lambda s: predictor.records[s]["predicted_score"]),
                within_applicability_domain=final.peptide.map(lambda s: predictor.records[s]["within_applicability_domain"])))
            evaluated = pd.DataFrame([predictor.records[s] for s in ga.cache]).assign(**shared, run=run)
            evaluated["score_origin"] = "surrogate_prediction"
            evaluated["requires_external_docking"] = True
            evaluated["seen_in_training"] = evaluated.peptide.isin(set(bundle.training_sequences))
            observed_best = float(bundle.training_targets.min() if ga_config.objective == "minimize" else bundle.training_targets.max())
            evaluated["improvement_vs_best_training_predicted"] = ((observed_best - evaluated.predicted_score)
                if ga_config.objective == "minimize" else (evaluated.predicted_score - observed_best))
            candidates.append(evaluated)
            eligible = evaluated.loc[evaluated.within_applicability_domain].sort_values(
                ["predicted_score", "peptide"], ascending=[ga_config.objective == "minimize", True], kind="stable")
            best = eligible.iloc[0] if len(eligible) else None
            run_rows.append({**shared, "run": run, "seed": run_seed,
                "best_peptide": best.peptide if best is not None else "",
                "predicted_score": best.predicted_score if best is not None else np.nan,
                "length": best.length if best is not None else np.nan, "eligible_candidates": len(eligible),
                **ga.metadata()})
            details.append({**shared, "run": run, "model_training_seed": bundle.metadata["model_training_seed"], "ga_seed": run_seed})
        accepted = sum(r["within_applicability_domain"] for r in predictor.records.values())
        domain_rows.append({**shared, "threshold_percentile": bundle.domain.threshold_percentile,
            "nearest_feature_distance_threshold": bundle.domain.threshold, "evaluated_by_ga": len(predictor.records),
            "accepted_by_domain": accepted, "rejected_by_domain": len(predictor.records) - accepted,
            "acceptance_rate": accepted / len(predictor.records), "rejection_fitness": predictor.rejection_fitness})
    progress.message('AG: avaliações concluídas; gravando tabelas e rankings...')
    evaluated = pd.concat(candidates, ignore_index=True)
    evaluated.to_csv(artifact_path(output, "ga_evaluations.csv", write=True, verify=False), index=False)
    eligible = evaluated.loc[evaluated.within_applicability_domain]
    by_model = deduplicate_candidates(eligible, objective=ga_config.objective)
    if by_model.empty:
        # Keep a usable schema even when the domain rejects every candidate.
        by_model = by_model.assign(occurrences=pd.Series(dtype=int), runs_found=pd.Series(dtype=int))
    by_model = by_model.sort_values(["predicted_score", "peptide"], ascending=[ga_config.objective == "minimize", True], kind="stable")
    by_model.to_csv(artifact_path(output, "ga_candidates_by_model.csv", write=True, verify=False), index=False)
    ranking = unique_peptide_ranking(by_model, objective=ga_config.objective)
    ranking.to_csv(artifact_path(output, "ga_candidates.csv", write=True, verify=False), index=False)
    top10 = by_model.groupby("model_id", sort=False).head(10).copy()
    top10["rank"] = top10.groupby("model_id").cumcount() + 1
    top_dir = (output / "top10_by_model")
    top_dir.mkdir(exist_ok=False)
    for bundle in bundles:
        model_id = bundle.metadata["model_id"]
        top10.loc[top10.model_id.eq(model_id)].to_csv(artifact_path(top_dir, f"{model_id}.csv", write=True, verify=False), index=False)
    top10.to_csv(artifact_path(output, "top10_by_model.csv", write=True, verify=False), index=False)
    history = pd.concat(histories, ignore_index=True)
    run_frame = pd.DataFrame(run_rows)
    history.to_csv(artifact_path(output, "ga_history.csv", write=True, verify=False), index=False)
    run_frame.to_csv(artifact_path(output, "ga_runs.csv", write=True, verify=False), index=False)
    pd.concat(finals, ignore_index=True).to_csv(artifact_path(output, "ga_final_populations.csv", write=True, verify=False), index=False)
    pd.DataFrame(details).to_csv(artifact_path(output, "configuration_details.csv", write=True, verify=False), index=False)
    pd.DataFrame(domain_rows).to_csv(artifact_path(output, "applicability_domain.csv", write=True, verify=False), index=False)
    agg = "min" if ga_config.objective == "minimize" else "max"
    experiment_ranking = selected.merge(run_frame.groupby("model_id", as_index=False).agg(
        ga_best_predicted_score=("predicted_score", agg), ga_mean_best_predicted_score=("predicted_score", "mean")), on="model_id")
    experiment_ranking.sort_values("rmse_mean", kind="stable").to_csv(artifact_path(output, "experiment_ranking.csv", write=True, verify=False), index=False)
    progress.message('AG: gerando figuras e relatório...')
    figures = create_experiment_figures(output, training_scores=dataset.frame.target,
        training_lengths=dataset.frame.sequence.str.len(), selected=selected, history=history,
        candidates_by_configuration=by_model, objective=ga_config.objective,
        target_label=dataset.config.target_column)
    from .reporting import optimization_report
    elapsed = perf_counter() - started
    metadata["elapsed_seconds"] = elapsed
    write_json(artifact_path(output, "experiment.json", write=True, verify=False), metadata)
    report = optimization_report(output, metadata, selected, run_frame, ranking, top10, history, pd.DataFrame(domain_rows))
    progress.message(f"Concluído: {report}")
    return {"output_dir": output, "report": report, "selected_surrogates": artifact_path(output, "selected_surrogates.csv", write=True, verify=False),
            "figures_dir": figures["figures_dir"], "ranking": artifact_path(output, "experiment_ranking.csv", write=True, verify=False)}
