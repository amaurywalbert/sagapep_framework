"""Treinamento e avaliação dos modelos surrogate do SAGAPEP."""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import blake2s
from time import perf_counter
from typing import Callable
import warnings

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, RegressorMixin, TransformerMixin
from sklearn.ensemble import RandomForestRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import BayesianRidge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import RepeatedKFold
from sklearn.neural_network import MLPRegressor
from sklearn.neighbors import KNeighborsRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR


@dataclass(frozen=True)
class SurrogateConfig:
    name: str
    model: str
    descriptors: tuple[str, ...]
    hyperparameters: dict = field(default_factory=dict)


def configuration_seed(
    base_seed: int,
    config: SurrogateConfig,
    *,
    purpose: str,
    run: int = 0,
    pair_representations: bool = False,
) -> int:
    """Return a stable seed for a configuration, independent of its menu order.

    The configuration signature, not its menu position, is the source of the
    seed in both interactive and integral execution modes.
    """
    descriptors = () if pair_representations else config.descriptors
    signature = "|".join((str(base_seed), purpose, config.model, *descriptors, str(run)))
    return int.from_bytes(blake2s(signature.encode("utf-8"), digest_size=4).digest(), "big")


class LegacyFeatureNormalizer(BaseEstimator, TransformerMixin):
    """Replica o pré-processamento de ``normalize=True`` do scikit-learn legado.

    Esse argumento foi removido do scikit-learn moderno: antes do ajuste, as
    colunas eram centralizadas e divididas pela respectiva norma L2. Não é
    equivalente a ``StandardScaler``; o transformador torna a escolha explícita
    para BR sem alterar a escala dos demais surrogates.
    """

    def fit(self, X: np.ndarray, y: np.ndarray | None = None) -> "LegacyFeatureNormalizer":
        values = np.asarray(X, dtype=float)
        self.n_features_in_ = values.shape[1]
        self.offset_ = values.mean(axis=0)
        self.scale_ = np.sqrt(np.square(values - self.offset_).sum(axis=0))
        self.scale_[self.scale_ == 0.0] = 1.0
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        return (np.asarray(X, dtype=float) - self.offset_) / self.scale_


def build_model(model: str, *, random_state: int = 42, hyperparameters: dict | None = None) -> RegressorMixin:
    """Hiperparâmetros padrão dos surrogates.

    ``LegacyFeatureNormalizer`` substitui o antigo ``normalize=True`` do
    BayesianRidge, removido do scikit-learn, reproduzindo sua normalização L2
    por atributo. Os demais modelos recebem os descritores originais.
    """
    if hyperparameters:
        estimator = build_model(model, random_state=random_state)
        params = {(f"model__{key}" if model == "BR" and "__" not in key else key): value
                  for key, value in hyperparameters.items()}
        if any(key.endswith("random_state") for key in params):
            raise ValueError("Configure a seed pelo experimento, não por hiperparâmetros.")
        return estimator.set_params(**params)
    if model == "BR":
        return Pipeline([("normalize", LegacyFeatureNormalizer()), ("model", BayesianRidge())])
    if model == "RF":
        return RandomForestRegressor(n_estimators=200, random_state=random_state, n_jobs=1)
    if model == "KNN":
        return KNeighborsRegressor(n_neighbors=10)
    if model in {"SVM", "SVR"}:
        return SVR(kernel="poly", degree=3, C=1.0)
    if model == "MLP":
        return MLPRegressor(
            hidden_layer_sizes=(100, 300, 500),
            activation="tanh",
            max_iter=300,
            random_state=random_state,
        )
    raise ValueError(f"Modelo não suportado: {model}. Use BR, RF, KNN, SVM/SVR ou MLP.")


def fit_surrogate(X: np.ndarray, y: np.ndarray, config: SurrogateConfig, *, random_state: int = 42,
                  training_profile: str = 'historical') -> RegressorMixin:
    """Treina o surrogate e registra se o MLP esgotou seu orçamento de épocas.

    O limite padrão do MLP é 300 épocas. O scikit-learn emite um
    :class:`~sklearn.exceptions.ConvergenceWarning` se o otimizador ainda não
    atingiu seu critério interno nesse ponto. Isso não invalida a previsão, mas
    é informação relevante para auditoria; por isso o aviso é capturado e
    exposto no resultado da validação cruzada, sem poluir o terminal a cada dobra.
    """
    kwargs = {"hyperparameters": config.hyperparameters} if config.hyperparameters else {}
    from .representations import is_esm2
    if training_profile == 'vinicius_random_search':
        from .tuning import build_profile_model
        model = build_profile_model(config.model, config.hyperparameters, random_state=random_state)
    elif training_profile != 'historical':
        raise ValueError(f'Perfil de treinamento desconhecido: {training_profile}')
    elif is_esm2(config.descriptors):
        # BR's historical L2 normalizer must not precede/follow StandardScaler.
        if config.model == 'BR':
            params = {k.removeprefix('model__'): v for k, v in config.hyperparameters.items()}
            if any('__' in k or k == 'random_state' for k in params):
                raise ValueError('Hiperparâmetros ESM-2 devem configurar apenas o regressor.')
            regressor = BayesianRidge(**params)
        else:
            regressor = build_model(config.model, random_state=random_state, **kwargs)
        model = Pipeline([('scale', StandardScaler()), ('model', regressor)])
    else:
        model = build_model(config.model, random_state=random_state, **kwargs)
    with warnings.catch_warnings(record=True) as captured_warnings:
        warnings.simplefilter("always", ConvergenceWarning)
        model.fit(X, y)
    convergence_messages = [
        str(item.message)
        for item in captured_warnings
        if issubclass(item.category, ConvergenceWarning)
    ]
    # Os atributos são deliberadamente anexados ao estimador já treinado para
    # não alterar a API pública de ``fit_surrogate`` nem a serialização padrão
    # dos estimadores do scikit-learn.
    model.sagapep_converged = not convergence_messages  # type: ignore[attr-defined]
    model.sagapep_convergence_warning = " | ".join(convergence_messages) or None  # type: ignore[attr-defined]
    if training_profile != 'historical':
        model.sagapep_fit_warnings = [f'{item.category.__name__}: {item.message}' for item in captured_warnings]
    return model


class CVInterrupted(Exception):
    """Partial folds are audit evidence, never a comparable selection score."""

    def __init__(self, rows, predictions, reason='budget'):
        super().__init__(reason)
        self.folds = pd.DataFrame(rows)
        self.predictions = pd.DataFrame(predictions)
        self.reason = reason


class CVFailed(CVInterrupted):
    """Retain successfully completed folds when a later fold fails."""


def repeated_cv(
    X: np.ndarray,
    y: np.ndarray,
    config: SurrogateConfig,
    *,
    random_state: int = 42,
    n_splits: int = 10,
    n_repeats: int = 10,
    verbose: bool = True,
    progress: Callable[[int, int], None] | None = None,
    splits=None,
    estimator_seed: int | None = None,
    training_profile: str = 'historical',
    should_stop: Callable[[], bool] | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """CV repetida 10x10 e previsões fora da dobra para auditoria."""
    splitter = RepeatedKFold(n_splits=n_splits, n_repeats=n_repeats, random_state=random_state)
    rows: list[dict[str, float | int | str]] = []
    predictions: list[dict[str, float | int]] = []
    total_folds = n_splits * n_repeats
    if n_splits < 2 or n_repeats < 1 or len(y) < 2 * n_splits:
        raise ValueError("A CV exige ao menos duas observações por dobra para calcular R².")
    fold_splits = list(splitter.split(X)) if splits is None else splits
    if len(fold_splits) != total_folds:
        raise ValueError('Quantidade de folds materializados diverge da CV configurada.')
    for fold, (train, test) in enumerate(fold_splits, start=1):
        if should_stop is not None and should_stop():
            raise CVInterrupted(rows, predictions)
        if verbose:
            print(f"Iniciando treinamento do fold {fold}...")
        started = perf_counter()
        try:
            fit_options = ({'training_profile': training_profile} if training_profile != 'historical' else {})
            fold_seed = (random_state if estimator_seed is None else estimator_seed) + fold
            if training_profile != 'historical':
                fold_seed %= 2**32
            model = fit_surrogate(X[train], y[train], config, random_state=fold_seed, **fit_options)
            predicted = model.predict(X[test])
        except KeyboardInterrupt:
            if should_stop is None:
                raise
            raise CVInterrupted(rows, predictions, 'user_interrupt') from None
        except Exception as error:
            if training_profile == 'historical':
                raise
            raise CVFailed(rows, predictions, f'{type(error).__name__}: {error}') from error
        converged = bool(getattr(model, "sagapep_converged", True))
        convergence_warning = getattr(model, "sagapep_convergence_warning", None)
        rows.append({
            "config": config.name,
            "fold": fold,
            "rmse": float(np.sqrt(mean_squared_error(y[test], predicted))),
            "mae": float(mean_absolute_error(y[test], predicted)),
            "r2": float(r2_score(y[test], predicted)),
            "seconds": perf_counter() - started,
            "fit_status": "converged" if converged else "maximum_iterations_reached",
            "convergence_warning": convergence_warning,
            **({'fit_warnings': getattr(model, 'sagapep_fit_warnings', [])} if training_profile != 'historical' else {}),
        })
        predictions.extend(
            {"fold": fold, "row": int(index), "observed": float(observed), "predicted": float(pred)}
            for index, observed, pred in zip(test, y[test], predicted)
        )
        if progress is not None:
            progress(fold, total_folds)
    return pd.DataFrame(rows), pd.DataFrame(predictions)
