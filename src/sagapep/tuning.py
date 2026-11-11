"""Time-budgeted selection using shared repeated CV; no GA or catalog selection."""
from __future__ import annotations

from dataclasses import replace
from time import monotonic
import math
import os
import platform

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import BayesianRidge
from sklearn.neighbors import KNeighborsRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR
from threadpoolctl import threadpool_info

from .surrogates import CVFailed, CVInterrupted, repeated_cv

PROFILE = 'vinicius_random_search'
PAPER_REPRESENTATIONS = (('AAC',), ('AAL',), ('CKSNAP:5',), ('CKSAAGP:1',), ('esm2_vinicius',))
PAPER_MODELS = ('BR', 'RF', 'KNN', 'SVR', 'MLP')
# Integer log-uniform: discrete probability mass proportional to 1/k,
# including both endpoints. This is an implementation choice, not author code.
SPACES = {
    'RF': {'n_estimators': ('log_integer', 10, 100), 'max_depth': ('log_integer', 5, 50),
           'min_samples_split': ('log_integer', 2, 11), 'min_samples_leaf': ('log_integer', 1, 11),
           'criterion': ('categorical', 'squared_error', 'absolute_error'),
           'max_features': ('log_integer', 1, 13)},
    'KNN': {'n_neighbors': ('integer', 1, 20)},
    'SVR': {'C': ('log_real', .1, 50.), 'kernel': ('categorical', 'poly', 'rbf', 'sigmoid'),
            'epsilon': ('log_real', .001, 1.)},
    'MLP': {'hidden_layer_sizes': ('categorical', (4,), (16,), (64,), (256,)),
            'learning_rate_init': ('log_real', .0001, .01), 'alpha': ('log_real', .000001, .01)},
    'BR': {},
}
MLP_FIXED = dict(solver='adam', activation='relu', batch_size=512,
                 early_stopping=True, n_iter_no_change=3)
TIMEOUT_POLICY = 'soft_between_folds: finish current fold; exclude incomplete CV; complete final fold may overrun'


def canonical_model(model):
    return 'SVR' if model == 'SVM' else model


def early_stopping_sizes(rows):
    validation = math.ceil(MLPRegressor().validation_fraction * rows)
    return rows - validation, validation


def sample_parameters(model, rng):
    result = {}
    for name, (kind, *values) in SPACES[canonical_model(model)].items():
        if kind == 'categorical':
            result[name] = values[int(rng.integers(len(values)))]
        elif kind == 'integer':
            result[name] = int(rng.integers(values[0], values[1] + 1))
        elif kind == 'log_integer':
            support = np.arange(values[0], values[1] + 1)
            mass = 1. / support
            result[name] = int(rng.choice(support, p=mass / mass.sum()))
        else:
            result[name] = float(np.exp(rng.uniform(np.log(values[0]), np.log(values[1]))))
    return result


def validate_parameters(model, parameters, *, features=None, min_train_rows=None):
    model = canonical_model(model)
    space = SPACES[model]
    if set(parameters) != set(space):
        raise ValueError(f'Parâmetros devem corresponder exatamente ao espaço {model}: {list(space)}')
    for key, (kind, *values) in space.items():
        value = parameters[key]
        if kind == 'categorical':
            if key == 'hidden_layer_sizes' and isinstance(value, list):
                value = tuple(value)
            if key == 'hidden_layer_sizes' and (not isinstance(value, tuple) or any(type(v) is not int for v in value)):
                raise ValueError('hidden_layer_sizes deve ser uma das tuplas inteiras da Tabela II.')
            if value not in values or isinstance(value, bool):
                raise ValueError(f'{key}: opção fora da Tabela II.')
        elif kind in ('integer', 'log_integer'):
            if type(value) is not int or not values[0] <= value <= values[1]:
                raise ValueError(f'{key}: inteiro fora dos limites {values}.')
        elif (isinstance(value, bool) or not isinstance(value, (float, int))
                or not math.isfinite(value) or not values[0] <= value <= values[1]):
            raise ValueError(f'{key}: real finito fora dos limites {values}.')
    if model == 'RF' and features is not None and parameters['max_features'] > features:
        raise ValueError('max_features excede a dimensão da representação; candidato não foi ajustado.')
    if model == 'KNN' and min_train_rows is not None and parameters['n_neighbors'] > min_train_rows:
        raise ValueError('n_neighbors excede o menor treino de fold; candidato não foi ajustado.')
    if model == 'MLP' and min_train_rows is not None:
        training, validation = early_stopping_sizes(min_train_rows)
        if validation < 2 or training < 2:
            raise ValueError('MLP early stopping exige treino interno e validação interna com ao menos 2 observações.')


def build_profile_model(model, parameters, *, random_state):
    model = canonical_model(model)
    validate_parameters(model, parameters)
    classes = {'BR': BayesianRidge, 'RF': RandomForestRegressor, 'KNN': KNeighborsRegressor,
               'SVR': SVR, 'MLP': MLPRegressor}
    kwargs = dict(parameters)
    if 'hidden_layer_sizes' in kwargs:
        kwargs['hidden_layer_sizes'] = tuple(kwargs['hidden_layer_sizes'])
    if model == 'MLP':
        kwargs.update(MLP_FIXED)
    estimator = classes[model]()
    if 'random_state' in estimator.get_params():
        kwargs['random_state'] = random_state
    estimator.set_params(**kwargs)
    return Pipeline([('scale', StandardScaler()), ('model', estimator)])


def runtime_environment():
    return {'platform': platform.platform(), 'machine': platform.machine(),
            'processor': platform.processor(), 'logical_cpus': os.cpu_count(),
            'parallel_candidates': 1, 'parallel_folds': 1, 'threadpools': threadpool_info(),
            'thread_environment': {k: os.environ.get(k) for k in
                                   ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS')}}


def frame_records(frame):
    # pandas 3 string columns represent a missing warning as NaN when mixed
    # with actual messages. JSON checkpoints must use null, never nonstandard NaN.
    return frame.astype(object).where(frame.notna(), None).to_dict('records')


def random_search(X, y, surrogate, *, splits, n_splits, n_repeats,
                  budget_seconds, sampling_seed, estimator_seed, checkpoint=lambda trial: None,
                  progress=lambda message: None, clock=None, sampler=sample_parameters):
    """Soft deadline checked between fold fits. Only complete CV is selectable.

    BR has no search budget: its one default configuration receives the same CV.
    User interruption preserves partial evidence and requests grid cancellation.
    """
    clock = clock or monotonic
    rng = np.random.default_rng(sampling_seed)
    start = clock()
    deadline = start + budget_seconds
    trials, best = [], None
    minimum = min(len(train) for train, _ in splits)
    is_br = canonical_model(surrogate.model) == 'BR'
    interrupted = False

    def record(trial):
        trials.append(trial)
        checkpoint(trial)
        progress(f"Tentativa {trial['trial']}: {trial['state']}; "
                 f"folds {trial['completed_folds']}/{len(splits)}; "
                 f"tempo {trial['elapsed_seconds']:.3f}/{budget_seconds:g} s")

    while is_br and not trials or not is_br and clock() < deadline:
        attempt_start = clock()
        parameters = {} if is_br else sampler(surrogate.model, rng)
        trial = {'trial': len(trials) + 1, 'parameters': parameters, 'state': 'running',
                 'completed_folds': 0, 'expected_folds': len(splits),
                 'sampling_seed': sampling_seed, 'estimator_seed_base': estimator_seed,
                 'fold_estimator_seeds': [(estimator_seed + i) % 2**32 for i in range(1, len(splits) + 1)],
                 'selection_rmse_mean': None, 'started_after_seconds': attempt_start - start}
        checkpoint(trial)
        try:
            validate_parameters(surrogate.model, parameters, features=X.shape[1], min_train_rows=minimum)
        except ValueError as error:
            trial.update(state='invalid', error=str(error))
            # Every MLP candidate has the same insufficient early-stopping data.
            invalid_data = canonical_model(surrogate.model) == 'MLP' and min(early_stopping_sizes(minimum)) < 2
        else:
            invalid_data = False
            try:
                def cv_progress(done, total):
                    if total >= 10 and done % max(1, total // 10) == 0:
                        progress(f"Tentativa {trial['trial']}: fold {done}/{total}; tempo {clock()-start:.3f} s")
                folds, predictions = repeated_cv(X, y, replace(surrogate, hyperparameters=parameters),
                    n_splits=n_splits, n_repeats=n_repeats, verbose=False, splits=splits,
                    training_profile=PROFILE, estimator_seed=estimator_seed,
                    progress=cv_progress,
                    should_stop=(None if is_br else lambda: clock() >= deadline))
                if len(folds) != len(splits) or not np.isfinite(folds[['rmse', 'mae', 'r2']].to_numpy()).all():
                    raise ValueError('CV incompleta ou métricas não finitas.')
                score = float(folds.rmse.mean())
                trial.update(state='completed', completed_folds=len(folds), selection_rmse_mean=score,
                             fold_metrics=frame_records(folds),
                             metrics={f'{m}_{s}': float(getattr(folds[m], s)(**({'ddof': 1} if s == 'std' else {})))
                                      for m in ('rmse', 'mae', 'r2') for s in ('mean', 'std')})
                if best is None or score < best['score']:
                    best = dict(parameters=parameters, score=score, folds=folds, predictions=predictions,
                                trial=trial['trial'])
            except CVFailed as error:
                trial.update(state='failed', error=error.reason, completed_folds=len(error.folds),
                             partial_fold_metrics=frame_records(error.folds))
            except CVInterrupted as error:
                interrupted = error.reason == 'user_interrupt'
                trial.update(state='interrupted', reason=error.reason, completed_folds=len(error.folds),
                             partial_fold_metrics=frame_records(error.folds))
            except KeyboardInterrupt:
                interrupted = True
                trial.update(state='interrupted', reason='user_interrupt')
            except Exception as error:
                trial.update(state='failed', error=f'{type(error).__name__}: {error}')
        end = clock()
        trial.update(seconds=end - attempt_start, elapsed_seconds=end - start,
                     overrun_seconds=0. if is_br else max(0., end - deadline))
        record(trial)
        if interrupted or invalid_data or trial['state'] == 'interrupted':
            break
    elapsed = clock() - start
    status = ('interrupted' if interrupted else 'not_applicable' if is_br and best is not None
              else 'completed' if best is not None else 'no_completed_candidate')
    return dict(status=status, trials=trials, best=best, cancelled=interrupted,
                search_applicability='not_applicable' if is_br else 'random_search',
                requested_seconds=None if is_br else budget_seconds,
                actual_seconds=elapsed, overrun_seconds=0. if is_br else max(0., elapsed - budget_seconds),
                timeout_policy='not_applicable' if is_br else TIMEOUT_POLICY,
                completed_trials=sum(t['state'] == 'completed' for t in trials))
