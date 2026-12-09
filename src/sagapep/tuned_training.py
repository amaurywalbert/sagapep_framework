"""Opt-in development-only training orchestration for the Duarte protocol."""
from __future__ import annotations
from .artifact_names import artifact_path

from dataclasses import asdict
import json
from pathlib import Path
from time import perf_counter, sleep

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import RepeatedKFold, train_test_split
from threadpoolctl import threadpool_limits

from .artifacts import digest, identifier, now, versions, write_json
from .artifact_names import publish_artifacts, begin_artifacts
from .config import label, representation_category, experiment_families
from .data import extractor_signature
from .domain import ApplicabilityDomain
from .registry import ModelBundle
from .representations import canonical_descriptors, feature_names, is_esm2, esm2_extractor
from .surrogates import SurrogateConfig, configuration_seed, fit_surrogate
from .tuning import (PROFILE, SPACES, PAPER_MODELS, PAPER_REPRESENTATIONS,
                     TIMEOUT_POLICY, random_search, runtime_environment)


def atomic_json(path, value):
    temporary = path.with_suffix(path.suffix + '.tmp')
    write_json(temporary, value)
    replace_checkpoint(temporary, path)


def replace_checkpoint(temporary, path):
    # Windows scanners may briefly hold a just-written checkpoint without
    # FILE_SHARE_DELETE. Keep the previous checkpoint intact and retry briefly.
    for attempt in range(6):
        try:
            temporary.replace(path)
            return
        except PermissionError as error:
            if getattr(error, 'winerror', None) not in (5, 32, 33) or attempt == 5:
                raise
            sleep(.01 * 2**attempt)


def atomic_csv(path, frame):
    temporary = path.with_suffix(path.suffix + '.tmp')
    frame.to_csv(temporary, index=False)
    replace_checkpoint(temporary, path)


def training_plan(dataset_id, config):
    models = tuple('SVR' if m == 'SVM' else m for m in config.models)
    representations = tuple(dict.fromkeys(canonical_descriptors(s) for s in config.descriptor_sets))
    searches = len(representations) * sum(m != 'BR' for m in models)
    complete = (set(models) == set(PAPER_MODELS) and set(representations) == set(PAPER_REPRESENTATIONS)
                and config.n_splits == 10 and config.n_repeats == 10
                and config.test_fraction == .1 and config.search_seconds == 300.)
    return {'profile': PROFILE, 'dataset_id': dataset_id,
            'grid_scope': 'full_paper_preset' if complete else 'customized',
            'random_dataset_is_framework_extension': 'random' in dataset_id.lower(),
            'representations': representations, 'models': config.models,
            'development_fraction': 1 - config.test_fraction, 'test_fraction': config.test_fraction,
            'cv': [config.n_splits, config.n_repeats], 'searches': searches,
            'default_br_evaluations': len(representations) if 'BR' in models else 0,
            'seconds_per_search': config.search_seconds, 'timeout_policy': TIMEOUT_POLICY}


def train_profile(dataset, config, catalog, output, *, status=print, artifact_run_id=None):
    started = perf_counter()
    if (artifact_path(output, 'training_configuration.json')).exists():
        raise FileExistsError(f'Treinamento já registrado em {output}; escolha outra pasta.')
    training_id = identifier('training')
    artifact_run_id = artifact_run_id or training_id
    begin_artifacts(output, dataset=dataset.config.dataset_id, stage='treinamento', algorithm=config.models,
                    representation=[label(s) for s in config.descriptor_sets], run_id=artifact_run_id,
                    configuration={'config': asdict(config), 'seed': config.seed})
    seeds = {name: (getattr(config, name + '_seed') if getattr(config, name + '_seed') is not None else config.seed)
             for name in ('split', 'cv', 'sampling', 'estimator')}
    rows = np.arange(len(dataset.frame))
    development, test = train_test_split(rows, test_size=config.test_fraction, random_state=seeds['split'])
    if len(development) < 2 * config.n_splits or len(test) < 2:
        raise ValueError('CV exige duas observações por validação e teste reservado com ao menos duas.')
    splits = list(RepeatedKFold(n_splits=config.n_splits, n_repeats=config.n_repeats,
                              random_state=seeds['cv']).split(development))
    split_document = {'dataset_fingerprint': dataset.fingerprint, 'seeds': seeds,
        'development_rows': development.tolist(), 'test_rows': test.tolist(),
        'index_namespace': 'cleaned_data.csv zero-based row; local folds index development_rows',
        'folds': [{'fold': i, 'repeat': (i-1)//config.n_splits+1,
                   'train_local': train.tolist(), 'validation_local': valid.tolist(),
                   'train_rows': development[train].tolist(), 'validation_rows': development[valid].tolist(),
                   'estimator_seed': (seeds['estimator'] + i) % 2**32}
                  for i, (train, valid) in enumerate(splits, 1)]}
    split_id = digest(split_document)
    atomic_json(artifact_path(output, 'split_and_folds.json', write=True, verify=False), {**split_document, 'split_id': split_id})
    pd.DataFrame({'row': rows, 'sequence': dataset.frame.sequence, 'target': dataset.frame.target,
                  'partition': np.where(np.isin(rows, test), 'test', 'development')}).to_csv(
                      artifact_path(output, 'partition_rows.csv', write=True, verify=False), index=False)
    plan = training_plan(dataset.config.dataset_id, config)
    status('Plano de treinamento: ' + json.dumps(plan, ensure_ascii=False))
    atomic_json(artifact_path(output, 'training_configuration.json', write=True, verify=False), {'training_id': training_id,
        'artifact_run_id': artifact_run_id, 'profile': PROFILE, 'dataset_fingerprint': dataset.fingerprint,
        'config': asdict(config), 'plan': plan, 'seeds': seeds, 'split_id': split_id,
        'development_rows': development.tolist(), 'test_rows': test.tolist(),
        'created_at': now(), 'versions': versions(), 'evaluation_enabled': True,
        'fit_scope': 'development_only', 'transformation_contract': dataset.transformation_contract})
    y = dataset.frame.target.to_numpy(float)
    matrices, feature_times = {}, {}
    # Materialize ALL raw representations before starting any search budget.
    for ds in dict.fromkeys(canonical_descriptors(s) for s in config.descriptor_sets):
        mark = perf_counter()
        matrices[ds] = (dataset.features(ds, esm2_options=config.esm2_options)
                        if is_esm2(ds) else dataset.features(ds))
        feature_times[label(ds)] = perf_counter() - mark
    atomic_json(artifact_path(output, 'preparation_times.json', write=True, verify=False), {'raw_matrix_seconds': feature_times,
        'includes_csv_cleaning': False, 'all_matrices_ready_before_search': True})
    summaries, folds_all, predictions_all, ids, combinations = [], [], [], [], []
    cancelled = False

    def checkpoint():
        atomic_csv(artifact_path(output, 'trained_models.csv', write=True, verify=False), catalog.table(ids))
        summary_frame = pd.DataFrame(summaries, columns=None if summaries else ['model_id', 'config', 'rmse_mean'])
        atomic_csv(artifact_path(output, 'surrogate_cv_summary.csv', write=True, verify=False), summary_frame.sort_values(['rmse_mean', 'config'], kind='stable'))
        if folds_all:
            atomic_csv(artifact_path(output, 'surrogate_cv_folds.csv', write=True, verify=False), pd.concat(folds_all, ignore_index=True))
            atomic_csv(artifact_path(output, 'surrogate_cv_predictions.csv', write=True, verify=False), pd.concat(predictions_all, ignore_index=True))
        atomic_json(artifact_path(output, 'training_progress.json', write=True, verify=False), {'training_id': training_id, 'model_ids': ids,
                     'combinations': combinations, 'cancelled': cancelled})

    checkpoint()
    with threadpool_limits(limits=config.search_threads):
        atomic_json(artifact_path(output, 'environment.json', write=True, verify=False), {**runtime_environment(), 'thread_limit': config.search_threads,
                     'versions': versions()})
        for ds, X in matrices.items():
            for algorithm in config.models:
                name = f"{algorithm}_{label(ds).replace('+', '_')}"
                surrogate = SurrogateConfig(name, algorithm, ds)
                combination = artifact_path((output / 'searches'), name, write=True, verify=False)
                combination.mkdir(parents=True)
                begin_artifacts(combination, dataset=dataset.config.dataset_id, stage='tuning',
                                algorithm=algorithm, representation=label(ds), run_id=artifact_run_id,
                                configuration={'seed': config.seed, 'profile': PROFILE})
                sampling_seed = configuration_seed(seeds['sampling'], surrogate, purpose='hyperparameter_sampling')
                atomic_json(artifact_path(combination, 'search_space.json', write=True, verify=False), {'space': SPACES['SVR' if algorithm == 'SVM' else algorithm],
                    'integer_log_uniform': 'P(k)=(1/k)/sum(1/j), inclusive endpoints',
                    'cv_interpretation': 'same materialized repeated CV for every candidate; no nested CV',
                    'sampling_seed': sampling_seed, 'estimator_seed': seeds['estimator'],
                    'split_id': split_id, 'profile': PROFILE})
                def trial_checkpoint(trial):
                    atomic_json(artifact_path(combination, f"trial_{trial['trial']:06d}.json", write=True, verify=False), trial)
                status(f'Busca: {name}; orçamento {config.search_seconds:g} s '
                       '(BR: not_applicable); matrizes brutas já disponíveis.')
                search = random_search(X[development], y[development], surrogate, splits=splits,
                    n_splits=config.n_splits, n_repeats=config.n_repeats,
                    budget_seconds=config.search_seconds, sampling_seed=sampling_seed,
                    estimator_seed=seeds['estimator'], checkpoint=trial_checkpoint, progress=status)
                search_metadata = {k: v for k, v in search.items() if k not in ('best', 'trials')}
                best = search['best']
                search_metadata.update(best_trial=best['trial'] if best else None,
                    best_parameters=best['parameters'] if best else None,
                    selection_criterion='mean_fold_rmse_on_development', split_id=split_id,
                    preparation_seconds=feature_times[label(ds)], profile=PROFILE)
                atomic_json(artifact_path(combination, 'search_result.json', write=True, verify=False), search_metadata)
                # Individual JSON checkpoints contain fold metrics/warnings. CSV is a compact index.
                pd.DataFrame([{k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in t.items()
                               if k not in ('fold_metrics', 'partial_fold_metrics')}
                              for t in search['trials']]).to_csv(artifact_path(combination, 'trials.csv', write=True, verify=False), index=False)
                row = {'config': name, 'model': algorithm, 'descriptors': label(ds),
                       'profile': PROFILE, 'status': search['status'], 'model_id': None,
                       'grid_scope': plan['grid_scope'], 'search_seconds': search['actual_seconds'],
                       'completed_trials': search['completed_trials']}
                combinations.append(row)
                cancelled = search['cancelled']
                if best is None or cancelled:
                    checkpoint()
                    publish_artifacts(combination, dataset=dataset.config.dataset_id, algorithm=algorithm,
                        representation=label(ds), stage='busca', run_id=artifact_run_id,
                        configuration=search_metadata, inputs=[{'split_id': split_id}])
                    if cancelled:
                        break
                    continue
                selected = SurrogateConfig(name, algorithm, ds, best['parameters'])
                refit_start = perf_counter()
                # This exact estimator is evaluated once and persisted. Never refit on 100%.
                try:
                    estimator = fit_surrogate(X[development], y[development], selected,
                                              random_state=seeds['estimator'], training_profile=PROFILE)
                    refit_seconds = perf_counter() - refit_start
                    evaluation_start = perf_counter()
                    predicted = estimator.predict(X[test])
                    test_metrics = {'test_rmse': float(np.sqrt(mean_squared_error(y[test], predicted))),
                                    'test_mae': float(mean_absolute_error(y[test], predicted)),
                                    'test_r2': float(r2_score(y[test], predicted))}
                    if not np.isfinite(list(test_metrics.values())).all():
                        raise ValueError('Métricas de teste não finitas.')
                    evaluation_seconds = perf_counter() - evaluation_start
                except (Exception, KeyboardInterrupt) as error:
                    row.update(status='refit_or_test_failed', error=f'{type(error).__name__}: {error}')
                    cancelled = isinstance(error, KeyboardInterrupt)
                    atomic_json(artifact_path(combination, 'final_fit_status.json', write=True, verify=False), row)
                    checkpoint()
                    if cancelled:
                        break
                    continue
                folds = best['folds']
                predictions = best['predictions'].copy()
                predictions['row'] = development[predictions.row.to_numpy(int)]
                predictions['sequence'] = dataset.frame.sequence.iloc[predictions.row].to_numpy()
                metrics = {f'{metric}_{stat}': float(getattr(folds[metric], stat)(
                           **({'ddof': 1} if stat == 'std' else {})))
                           for metric in ('rmse', 'mae', 'r2') for stat in ('mean', 'std')}
                mid = identifier('model')
                meta = {'model_id': mid, 'training_id': training_id, 'artifact_run_id': artifact_run_id,
                    'config': name, 'dataset_id': dataset.config.dataset_id, 'dataset_fingerprint': dataset.fingerprint,
                    'fit_dataset_fingerprint': digest({'source': dataset.fingerprint, 'rows': development.tolist()}),
                    'target_column': dataset.config.target_column, 'sequence_column': dataset.config.sequence_column,
                    'objective': dataset.config.objective, 'algorithm': algorithm, 'descriptors': list(ds),
                    'representation': label(ds), 'category': representation_category(ds), 'feature_names': feature_names(ds),
                    'extractor_signature': extractor_signature(), 'seed': config.seed,
                    'model_training_seed': seeds['estimator'], 'seeds': seeds,
                    'hyperparameters': selected.hyperparameters,
                    'estimator_parameters': {k: repr(v) for k, v in estimator.get_params(deep=True).items()},
                    'validation_protocol': asdict(config), 'training_profile': PROFILE, 'grid_scope': plan['grid_scope'],
                    'selection_metric': 'rmse_mean_validation', 'metrics_role': 'hyperparameter_selection_non_nested',
                    'evaluation_enabled': True, 'fit_scope': 'development_only',
                    'final_fit_rows': len(development), 'fit_row_positions': development.tolist(),
                    'validation_rows': len(development), 'test_rows': len(test), 'test_row_positions': test.tolist(),
                    'split_id': split_id, 'test_metrics': test_metrics,
                    'test_metrics_estimator': 'this_persisted_development_estimator',
                    'tuning': search_metadata, 'timings': {'preparation_seconds': feature_times[label(ds)],
                        'search_seconds': search['actual_seconds'], 'refit_seconds': refit_seconds,
                        'test_seconds': evaluation_seconds},
                    'created_at': now(), 'versions': versions(),
                    'training_artifacts': str(output.resolve()), 'dataset_artifacts': str(dataset.directory.resolve()),
                    'fit_status': 'converged' if estimator.sagapep_converged else 'maximum_iterations_reached',
                    'convergence_warning': estimator.sagapep_convergence_warning,
                    'fit_warnings': estimator.sagapep_fit_warnings,
                    'mlp_max_iter_reached_folds': int(folds.fit_status.eq('maximum_iterations_reached').sum()), **metrics}
                if dataset.transformation_contract:
                    meta['transformation_contract'] = dict(dataset.transformation_contract)
                if config.paired_representation_seeds:
                    meta['paired_representation_seeds'] = True
                if is_esm2(ds):
                    if dataset.embedding_preparation:
                        from .embedding_preparation import EmbeddingPreparation
                        prep = EmbeddingPreparation.load(dataset.embedding_preparation)
                        meta.update(representation_contract=prep.metadata['representation_contract'],
                                    representation_runtime=prep.metadata['representation_runtime'],
                                    embedding_preparation=str(prep.directory))
                    else:
                        extractor = esm2_extractor(config.esm2_options)
                        meta.update(representation_contract=extractor.contract, representation_runtime=extractor.runtime)
                meta = json.loads(json.dumps(meta))
                try:
                    catalog.save(ModelBundle(estimator, selected, meta, ApplicabilityDomain.fit(X[development]),
                                             tuple(dataset.frame.sequence.iloc[development]), y[development]))
                finally:
                    if (artifact_path(catalog.root / mid, 'metadata.json')).exists() and (artifact_path(catalog.root / mid, 'model.joblib')).exists():
                        ids.append(mid)
                        checkpoint()
                pd.DataFrame({'row': test, 'sequence': dataset.frame.sequence.iloc[test],
                              'observed': y[test], 'predicted': predicted}).to_csv(
                                  artifact_path(output, f'{name}_test_predictions.csv', write=True, verify=False), index=False)
                row.update(model_id=mid, status='available', **metrics, **test_metrics,
                           refit_seconds=refit_seconds, test_seconds=evaluation_seconds,
                           features=X.shape[1], category=meta['category'],
                           experiments=';'.join(experiment_families(ds)),
                           mlp_max_iter_reached_folds=meta['mlp_max_iter_reached_folds'])
                summaries.append(dict(row))
                folds_all.append(folds.assign(model_id=mid, model=algorithm, descriptors=label(ds)))
                predictions_all.append(predictions.assign(model_id=mid, config=name))
                atomic_json(artifact_path(combination, 'selected_model.json', write=True, verify=False), {'model_id': mid, 'parameters': best['parameters'],
                            'test_metrics': test_metrics, 'fit_scope': 'development_only'})
                publish_artifacts(combination, dataset=dataset.config.dataset_id, algorithm=algorithm,
                    representation=label(ds), stage='busca', run_id=artifact_run_id,
                    configuration=search_metadata, inputs=[{'split_id': split_id, 'model_id': mid}])
                checkpoint()
            if cancelled:
                break
    checkpoint()
    summary = pd.DataFrame(summaries)
    predictions = pd.concat(predictions_all, ignore_index=True) if predictions_all else pd.DataFrame()
    from .reporting import training_report
    report = training_report(output, summary, predictions, dataset, config, perf_counter() - started)
    status('Modelos disponíveis neste treinamento (nenhuma seleção para o AG):')
    status(summary.to_string(index=False) if len(summary) else 'Nenhum modelo concluído; consulte training_progress.json.')
    return {'output_dir': output, 'report': report, 'model_ids': ids,
            'summary': artifact_path(output, 'surrogate_cv_summary.csv', write=True, verify=False), 'cancelled': cancelled}
