"""Treinamento e avaliação dos modelos surrogate do SAGAPEP."""

from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter

import numpy as np
import pandas as pd
from sklearn.base import RegressorMixin
from sklearn.ensemble import RandomForestRegressor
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


def build_model(model: str, *, random_state: int = 42) -> RegressorMixin:
    """Hiperparâmetros reportados na seção 4.1.2 da dissertação.

    ``StandardScaler`` substitui o antigo ``normalize=True`` do BayesianRidge,
    removido do scikit-learn sem mudar a intenção experimental.
    """
    if model == "BR":
        return Pipeline([("scale", StandardScaler()), ("model", BayesianRidge())])
    if model == "RF":
        return RandomForestRegressor(n_estimators=200, random_state=random_state, n_jobs=-1)
    if model == "KNN":
        return Pipeline([("scale", StandardScaler()), ("model", KNeighborsRegressor(n_neighbors=10))])
    if model in {"SVM", "SVR"}:
        return Pipeline([("scale", StandardScaler()), ("model", SVR(kernel="poly", degree=3, C=1.0))])
    if model == "MLP":
        return MLPRegressor(
            hidden_layer_sizes=(100, 300, 500),
            activation="tanh",
            max_iter=300,
            random_state=random_state,
        )
    raise ValueError(f"Modelo não suportado: {model}. Use BR, RF, KNN, SVM/SVR ou MLP.")


def fit_surrogate(X: np.ndarray, y: np.ndarray, config: SurrogateConfig, *, random_state: int = 42) -> RegressorMixin:
    model = build_model(config.model, random_state=random_state)
    model.fit(X, y)
    return model


def repeated_cv(
    X: np.ndarray,
    y: np.ndarray,
    config: SurrogateConfig,
    *,
    random_state: int = 42,
    n_splits: int = 10,
    n_repeats: int = 10,
    verbose: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """CV repetida 10x10 e previsões fora da dobra para auditoria."""
    splitter = RepeatedKFold(n_splits=n_splits, n_repeats=n_repeats, random_state=random_state)
    rows: list[dict[str, float | int | str]] = []
    predictions: list[dict[str, float | int]] = []
    for fold, (train, test) in enumerate(splitter.split(X), start=1):
        if verbose:
            print(f"Iniciando treinamento do fold {fold}...")
        started = perf_counter()
        model = fit_surrogate(X[train], y[train], config, random_state=random_state + fold)
        predicted = model.predict(X[test])
        rows.append({
            "config": config.name,
            "fold": fold,
            "rmse": float(np.sqrt(mean_squared_error(y[test], predicted))),
            "mae": float(mean_absolute_error(y[test], predicted)),
            "r2": float(r2_score(y[test], predicted)),
            "seconds": perf_counter() - started,
        })
        predictions.extend(
            {"fold": fold, "row": int(index), "observed": float(observed), "predicted": float(pred)}
            for index, observed, pred in zip(test, y[test], predicted)
        )
    return pd.DataFrame(rows), pd.DataFrame(predictions)
