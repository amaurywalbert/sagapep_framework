"""Module 2: experimental validation followed by a separate full-data final fit."""
from __future__ import annotations
from .artifact_names import artifact_path

from dataclasses import asdict
import json
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split

from .artifacts import identifier, new_experiment, now, versions, write_json
from .config import TrainingConfig, label, representation_category, experiment_families
from .data import PreparedDataset, extractor_signature
from .representations import canonical_descriptors, feature_names, is_esm2, esm2_extractor
from .domain import ApplicabilityDomain
from .registry import ModelBundle, ModelCatalog
from .surrogates import SurrogateConfig, configuration_seed, fit_surrogate, repeated_cv
from .artifact_names import identified_run, begin_artifacts


@identified_run('treinamento')
def train_models(dataset: PreparedDataset, config: TrainingConfig, catalog: ModelCatalog,
                 output_root: Path, *, output_dir: Path | None = None, status=print, evaluate: bool = True,
                 artifact_run_id=None) -> dict:
    started = perf_counter()
    output = output_dir or new_experiment(Path(output_root), "training")
    output.mkdir(parents=True, exist_ok=True)
    if config.profile == 'vinicius_random_search':
        from .tuned_training import train_profile
        if not evaluate:
            raise ValueError('vinicius_random_search exige avaliação; não pode omitir CV/teste.')
        return train_profile(dataset, config, catalog, output, status=status, artifact_run_id=artifact_run_id)
    if (artifact_path(output, 'training_configuration.json')).exists():
        raise FileExistsError(f"Treinamento já registrado em {output}; escolha outra pasta.")
    training_id = identifier("training")
    artifact_run_id = artifact_run_id or training_id
    begin_artifacts(output, dataset=dataset.config.dataset_id, stage='treinamento', algorithm=config.models,
                    representation=[label(s) for s in config.descriptor_sets], run_id=artifact_run_id,
                    configuration={'config': asdict(config), 'seed': config.seed})
    indices = np.arange(len(dataset.frame))
    development, test = (train_test_split(indices, test_size=config.test_fraction, random_state=config.seed)
                         if config.test_fraction else (indices, np.array([], dtype=int)))
    if evaluate and (len(development) < 2 * config.n_splits or (len(test) and len(test) < 2)):
        raise ValueError("A CV exige pelo menos duas observações por dobra e o teste, quando usado, pelo menos duas.")
    write_json(artifact_path(output, "training_configuration.json", write=True, verify=False), {"training_id": training_id,
        "artifact_run_id": artifact_run_id,
        "dataset_fingerprint": dataset.fingerprint, "config": asdict(config), "versions": versions(),
        "created_at": now(), "evaluation_enabled": evaluate, "development_rows": development.tolist(), "test_rows": test.tolist(),
        **({'transformation_contract': dataset.transformation_contract} if dataset.transformation_contract else {})})
    y = dataset.frame.target.to_numpy(float)
    summaries, folds_all, predictions_all, ids = [], [], [], []
    def checkpoint_models():
        temporary = artifact_path(output, "trained_models.csv.tmp", write=True, verify=False)
        catalog.table(ids).to_csv(temporary, index=False)
        temporary.replace(artifact_path(output, "trained_models.csv", write=True, verify=False))
    checkpoint_models()
    for descriptors in dict.fromkeys(canonical_descriptors(s) for s in config.descriptor_sets):
        X = (dataset.features(descriptors, esm2_options=config.esm2_options)
             if is_esm2(descriptors) else dataset.features(descriptors))
        for algorithm in config.models:
            surrogate = SurrogateConfig(f"{algorithm}_{label(descriptors).replace('+', '_')}", algorithm,
                                        descriptors, config.hyperparameters.get(algorithm, {}))
            status(f"{'CV' if evaluate else 'Smoke sem CV'}: {surrogate.name}")
            folds = pd.DataFrame(columns=["rmse", "mae", "r2", "fit_status"])
            predictions = pd.DataFrame(columns=["row", "sequence", "observed", "predicted"])
            if evaluate:
                folds, predictions = repeated_cv(X[development], y[development], surrogate,
                    random_state=config.seed, n_splits=config.n_splits, n_repeats=config.n_repeats, verbose=False)
                predictions["row"] = development[predictions.row.to_numpy(int)]
                predictions["sequence"] = dataset.frame.sequence.iloc[predictions.row].to_numpy()
            metrics = {f"{metric}_{stat}": (float(getattr(folds[metric], stat)(**({"ddof": 1} if stat == "std" else {}))) if evaluate else None)
                       for metric in ("rmse", "mae", "r2") for stat in ("mean", "std")}
            model_seed = configuration_seed(config.seed, surrogate, purpose="model",
                                             pair_representations=config.paired_representation_seeds)
            test_metrics = {}
            if evaluate and len(test):
                evaluation_model = fit_surrogate(X[development], y[development], surrogate, random_state=model_seed)
                predicted = evaluation_model.predict(X[test])
                test_metrics = {"test_rmse": float(np.sqrt(mean_squared_error(y[test], predicted))),
                                "test_mae": float(mean_absolute_error(y[test], predicted)),
                                "test_r2": float(r2_score(y[test], predicted))}
                pd.DataFrame({"row": test, "sequence": dataset.frame.sequence.iloc[test],
                              "observed": y[test], "predicted": predicted}).to_csv(artifact_path(output, f"{surrogate.name}_test_predictions.csv", write=True, verify=False), index=False)
            # This final estimator is NOT used to report validation/test performance.
            final_model = fit_surrogate(X, y, surrogate, random_state=model_seed)
            model_id = identifier("model")
            metadata = {"model_id": model_id, "training_id": training_id, "config": surrogate.name,
                "artifact_run_id": artifact_run_id,
                "dataset_id": dataset.config.dataset_id, "dataset_fingerprint": dataset.fingerprint,
                "target_column": dataset.config.target_column, "sequence_column": dataset.config.sequence_column,
                "objective": dataset.config.objective, "algorithm": algorithm, "descriptors": list(descriptors),
                "representation": label(descriptors), "category": representation_category(descriptors),
                "feature_names": feature_names(descriptors), "extractor_signature": extractor_signature(),
                "seed": config.seed, "model_training_seed": model_seed, "hyperparameters": surrogate.hyperparameters,
                "estimator_parameters": {k: repr(v) for k, v in final_model.get_params(deep=True).items()},
                "validation_protocol": asdict(config), "selection_metric": "rmse_mean_validation",
                "evaluation_enabled": evaluate,
                "final_fit_rows": len(y), "validation_rows": len(development), "test_rows": len(test),
                "test_metrics": test_metrics, "created_at": now(), "versions": versions(),
                "training_artifacts": str(output.resolve()), "dataset_artifacts": str(dataset.directory.resolve()),
                "fit_status": "converged" if final_model.sagapep_converged else "maximum_iterations_reached",
                "convergence_warning": final_model.sagapep_convergence_warning,
                "mlp_max_iter_reached_folds": int(folds.fit_status.eq("maximum_iterations_reached").sum()),
                **metrics}
            if dataset.transformation_contract:
                metadata['transformation_contract'] = dict(dataset.transformation_contract)
            if is_esm2(descriptors):
                if dataset.embedding_preparation:
                    from .embedding_preparation import EmbeddingPreparation
                    preparation = EmbeddingPreparation.load(dataset.embedding_preparation)
                    metadata['representation_contract'] = preparation.metadata['representation_contract']
                    runtime = dict(preparation.metadata['representation_runtime'])
                    runtime.update(config.esm2_options)
                    metadata['representation_runtime'] = runtime
                    metadata['embedding_preparation'] = str(preparation.directory)
                else:
                    extractor = esm2_extractor(config.esm2_options)
                    metadata['representation_contract'] = extractor.contract
                    metadata['representation_runtime'] = extractor.runtime
            if config.paired_representation_seeds:
                metadata['paired_representation_seeds'] = True
            # JSON round-trip ensures catalog and bundle have identical serialization semantics.
            metadata = json.loads(json.dumps(metadata))
            try:
                catalog.save(ModelBundle(final_model, surrogate, metadata, ApplicabilityDomain.fit(X),
                                         tuple(dataset.frame.sequence), y))
            finally:
                # Also recover a completed save when interruption occurs just before return.
                directory = (catalog.root / model_id)
                if (artifact_path(directory, 'metadata.json')).exists() and (artifact_path(directory, 'model.joblib')).exists():
                    ids.append(model_id)
                    checkpoint_models()
            summary = {"model_id": model_id, "config": surrogate.name, "model": algorithm,
                       "descriptors": label(descriptors), "category": metadata["category"],
                       "experiments": ";".join(experiment_families(descriptors)),
                       "features": X.shape[1], **metrics, **test_metrics,
                       "mlp_max_iter_reached_folds": metadata["mlp_max_iter_reached_folds"]}
            summaries.append(summary)
            folds_all.append(folds.assign(model_id=model_id, model=algorithm, descriptors=label(descriptors)))
            predictions_all.append(predictions.assign(model_id=model_id, config=surrogate.name))
            # Checkpoint completed models so interrupted long grids remain inspectable.
            pd.DataFrame(summaries).sort_values(["rmse_mean", "config"]).to_csv(artifact_path(output, "surrogate_cv_summary.csv", write=True, verify=False), index=False)
    summary = pd.DataFrame(summaries).sort_values(["rmse_mean", "config"], kind="stable")
    all_folds = pd.concat(folds_all, ignore_index=True)
    all_folds.to_csv(artifact_path(output, "surrogate_cv_folds.csv", write=True, verify=False), index=False)
    for family in ("single_descriptors", "hybrid_descriptors", "cksnap_k_sweep", "cksaagp_k_sweep"):
        subset = summary.loc[summary.experiments.str.split(";").map(lambda names: family in names)]
        if not subset.empty:
            subset.assign(experiment=family).to_csv(artifact_path(output, f"{family}_summary.csv", write=True, verify=False), index=False)
            all_folds.loc[all_folds.model_id.isin(subset.model_id)].assign(experiment=family).to_csv(artifact_path(output, f"{family}_folds.csv", write=True, verify=False), index=False)
    predictions = pd.concat(predictions_all, ignore_index=True)
    predictions.to_csv(artifact_path(output, "surrogate_cv_predictions.csv", write=True, verify=False), index=False)
    from .reporting import training_report
    report = training_report(output, summary, predictions, dataset, config, perf_counter() - started)
    status(summary[["model_id", "config", "rmse_mean", "rmse_std", "mae_mean", "r2_mean"]].to_string(index=False))
    return {"output_dir": output, "report": report, "model_ids": ids, "summary": artifact_path(output, "surrogate_cv_summary.csv", write=True, verify=False)}
