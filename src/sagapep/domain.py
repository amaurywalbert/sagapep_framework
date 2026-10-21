"""Original nearest-neighbour applicability guard, shared by training and inference."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors
from sklearn.preprocessing import StandardScaler
from .descriptors import transform_sequences
from .config import label as _feature_set_label
from .surrogates import SurrogateConfig

def _domain_distances(X_train: np.ndarray, X_candidates: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    domain = ApplicabilityDomain.fit(X_train)
    return domain.distances(X_candidates), domain.training_distances


@dataclass
class ApplicabilityDomain:
    """Nearest-neighbour applicability domain in standardized feature space."""

    scaler: StandardScaler
    neighbors: NearestNeighbors
    training_distances: np.ndarray
    threshold: float
    threshold_percentile: float = 95.0

    @classmethod
    def fit(cls, X_train: np.ndarray, *, threshold_percentile: float = 95.0) -> "ApplicabilityDomain":
        if not 0.0 < threshold_percentile <= 100.0:
            raise ValueError("O percentil do domínio de aplicabilidade deve estar entre 0 e 100.")
        scaler = StandardScaler().fit(X_train)
        scaled_train = scaler.transform(X_train)
        neighbors = NearestNeighbors(n_neighbors=2).fit(scaled_train)
        training_distances = neighbors.kneighbors(scaled_train)[0][:, 1]
        return cls(
            scaler=scaler,
            neighbors=NearestNeighbors(n_neighbors=1).fit(scaled_train),
            training_distances=training_distances,
            threshold=float(np.percentile(training_distances, threshold_percentile)),
            threshold_percentile=threshold_percentile,
        )

    def distances(self, X_candidates: np.ndarray) -> np.ndarray:
        return self.neighbors.kneighbors(self.scaler.transform(X_candidates))[0][:, 0]

    def percentiles(self, distances: np.ndarray) -> np.ndarray:
        reference = np.sort(self.training_distances)
        return np.searchsorted(reference, distances, side="right") / len(reference)


class DomainConstrainedPredictor:
    """Use surrogate predictions only inside the observed descriptor domain.

    Outside the domain, an intentionally poor fitness prevents the GA from
    optimizing a numerical extrapolation. ``assess`` also returns the raw scores
    for auditing; callers must keep the domain decision separate from fitness.
    """

    def __init__(
        self,
        model: object,
        descriptors: tuple[str, ...],
        X_train: np.ndarray,
        y_train: np.ndarray,
    ) -> None:
        self.model = model
        self.descriptors = descriptors
        self.domain = ApplicabilityDomain.fit(X_train)
        span = max(float(np.ptp(y_train)), 1.0)
        self.rejection_fitness = float(np.max(y_train) + span)
        self.evaluated = 0
        self.accepted = 0

    def assess(self, sequences: list[str] | pd.Series) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        features = transform_sequences(sequences, self.descriptors)
        raw_scores = np.asarray(self.model.predict(features), dtype=float)
        distances = self.domain.distances(features)
        percentiles = self.domain.percentiles(distances)
        accepted = distances <= self.domain.threshold
        return raw_scores, distances, percentiles, accepted

    def __call__(self, sequences: list[str]) -> np.ndarray:
        raw_scores, _, _, accepted = self.assess(sequences)
        self.evaluated += len(sequences)
        self.accepted += int(accepted.sum())
        return np.where(accepted, raw_scores, self.rejection_fitness)

    def audit_row(self, config: SurrogateConfig) -> dict[str, float | int | str]:
        return {
            "config": config.name,
            "model": config.model,
            "descriptors": _feature_set_label(config.descriptors),
            "threshold_percentile": self.domain.threshold_percentile,
            "nearest_feature_distance_threshold": self.domain.threshold,
            "evaluated_by_ga": self.evaluated,
            "accepted_by_domain": self.accepted,
            "rejected_by_domain": self.evaluated - self.accepted,
            "acceptance_rate": self.accepted / self.evaluated if self.evaluated else np.nan,
            "rejection_fitness": self.rejection_fitness,
        }
