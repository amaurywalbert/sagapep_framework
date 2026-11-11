"""Serializable configuration shared by the three independent modules."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from itertools import combinations
import json
from pathlib import Path

from .representations import canonical_descriptors
from .ga import GAConfig

PRIMARY_DESCRIPTORS = ("AAC", "AAL", "CKSNAP:5", "CKSAAGP:1")
DEFAULT_MODELS = ("BR", "RF", "KNN", "SVM")
ALL_DESCRIPTORS = ("AAC", "AAL", *(f"CKSNAP:{k}" for k in range(1, 6)),
                   *(f"CKSAAGP:{k}" for k in range(1, 6)))
PRIMARY_SETS = tuple((d,) for d in PRIMARY_DESCRIPTORS) + tuple(combinations(PRIMARY_DESCRIPTORS, 2))
# Keep the original main grid and both k sweeps; overlapping configurations run once.
DEFAULT_SETS = tuple(dict.fromkeys((*PRIMARY_SETS, *((d,) for d in ALL_DESCRIPTORS))))


def representation_category(descriptors: tuple[str, ...]) -> str:
    descriptors = canonical_descriptors(descriptors)
    if descriptors in PRIMARY_SETS[:4]:
        return "simple"
    if any(set(descriptors) == set(pair) for pair in PRIMARY_SETS[4:]):
        return "hybrid"
    return "custom"


def experiment_families(descriptors: tuple[str, ...]) -> tuple[str, ...]:
    category = representation_category(descriptors)
    families = ["single_descriptors"] if category == "simple" else ["hybrid_descriptors"] if category == "hybrid" else []
    if len(descriptors) == 1 and descriptors[0].startswith("CKSNAP:"):
        families.append("cksnap_k_sweep")
    if len(descriptors) == 1 and descriptors[0].startswith("CKSAAGP:"):
        families.append("cksaagp_k_sweep")
    return tuple(families)


def label(descriptors: tuple[str, ...]) -> str:
    return "+".join(d.replace(":", "_k") for d in descriptors)


@dataclass(frozen=True)
class DataConfig:
    path: str = "data/base_uesb.csv"
    dataset_id: str = "base_uesb"
    sequence_column: str = "peptide_fasta_sequence"
    target_column: str = "best_docking_score"
    objective: str = "minimize"
    invalid_policy: str = "drop"
    conflict_policy: str = "error"
    allow_singletons: bool = False

    def __post_init__(self):
        if type(self.allow_singletons) is not bool:
            raise ValueError('allow_singletons deve ser booleano.')
        if self.objective not in {"minimize", "maximize"}:
            raise ValueError("objective deve ser minimize ou maximize.")
        if self.invalid_policy not in {"drop", "error"} or self.conflict_policy not in {"drop", "error"}:
            raise ValueError("Políticas devem ser drop ou error.")
        if not self.dataset_id.strip() or not self.sequence_column or self.sequence_column == self.target_column:
            raise ValueError("Identificador e colunas distintas de sequência/alvo são obrigatórios.")


@dataclass(frozen=True)
class TrainingConfig:
    models: tuple[str, ...] = DEFAULT_MODELS
    descriptor_sets: tuple[tuple[str, ...], ...] = DEFAULT_SETS
    hyperparameters: dict[str, dict] = field(default_factory=dict)
    seed: int = 42
    n_splits: int = 10
    n_repeats: int = 10
    test_fraction: float | None = None
    esm2_options: dict = field(default_factory=dict)
    paired_representation_seeds: bool = False
    profile: str = 'historical'
    search_seconds: float = 300.0
    split_seed: int | None = None
    cv_seed: int | None = None
    sampling_seed: int | None = None
    estimator_seed: int | None = None
    search_threads: int = 1

    def __post_init__(self):
        if self.profile not in {'historical', 'vinicius_random_search'}:
            raise ValueError('Perfil deve ser historical ou vinicius_random_search.')
        if self.test_fraction is None:
            object.__setattr__(self, 'test_fraction', .1 if self.profile == 'vinicius_random_search' else 0.0)
        import math
        if (isinstance(self.search_seconds, bool) or not isinstance(self.search_seconds, (int, float))
                or not math.isfinite(self.search_seconds) or self.search_seconds <= 0):
            raise ValueError('search_seconds deve ser um número finito positivo.')
        for name in ('split_seed', 'cv_seed', 'sampling_seed', 'estimator_seed'):
            value = getattr(self, name)
            if value is not None and (type(value) is not int or not 0 <= value < 2**32):
                raise ValueError(f'{name} deve ser inteiro entre 0 e 2**32-1.')
        if type(self.search_threads) is not int or self.search_threads < 1:
            raise ValueError('search_threads deve ser inteiro positivo.')
        if self.profile == 'vinicius_random_search':
            if type(self.seed) is not int or not 0 <= self.seed < 2**32:
                raise ValueError('seed deve ser inteiro entre 0 e 2**32-1 no perfil de busca.')
            if type(self.n_splits) is not int or type(self.n_repeats) is not int:
                raise ValueError('Dobras e repetições devem ser inteiros.')
            if len(set('SVR' if m == 'SVM' else m for m in self.models)) != len(self.models):
                raise ValueError('SVM e SVR são aliases do mesmo regressor; selecione apenas um.')
            if self.hyperparameters:
                raise ValueError('O perfil de busca usa a Tabela II e defaults sklearn; não aceita overrides históricos.')
            if not 0 < self.test_fraction < 1:
                raise ValueError('O perfil de busca exige teste reservado: 0 < test_fraction < 1.')
        if type(self.paired_representation_seeds) is not bool:
            raise ValueError('paired_representation_seeds deve ser booleano.')
        if not isinstance(self.esm2_options, dict):
            raise ValueError('esm2_options deve ser um objeto de opções operacionais.')
        if self.esm2_options:
            from .esm2 import ESM2Options
            ESM2Options(**self.esm2_options)
        if not self.models or set(self.models) - {"BR", "RF", "KNN", "SVM", "SVR", "MLP"}:
            raise ValueError("Selecione BR, RF, KNN, SVM/SVR ou MLP.")
        if self.n_splits < 2 or self.n_repeats < 1 or not 0 <= self.test_fraction < 1 or self.seed < 0:
            raise ValueError("Configuração de CV, teste ou seed inválida.")
        if not self.descriptor_sets or len(set(self.models)) != len(self.models):
            raise ValueError("Representações são obrigatórias e modelos não podem repetir.")
        for ds in self.descriptor_sets:
            canonical_descriptors(ds)
        if set(self.hyperparameters) - set(self.models):
            raise ValueError("Hiperparâmetros fazem referência a algoritmo não selecionado.")


@dataclass(frozen=True)
class FrameworkConfig:
    data: DataConfig = field(default_factory=DataConfig)
    training: TrainingConfig = field(default_factory=TrainingConfig)
    ga: GAConfig = field(default_factory=GAConfig)
    runs: int = 10
    seed: int = 42
    output: str = "results/modular"
    model_ids: tuple[str, ...] = ()
    default_selection: bool = True

    @classmethod
    def load(cls, path: Path) -> "FrameworkConfig":
        raw = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw, dict):
            raise ValueError("A configuração JSON deve conter um objeto.")
        training = raw.pop("training", {})
        if "seed" in raw and "seed" not in training:
            training["seed"] = raw["seed"]
        if "models" in training:
            training["models"] = tuple(training["models"])
        if "descriptor_sets" in training:
            training["descriptor_sets"] = tuple(tuple(s) for s in training["descriptor_sets"])
        return cls(data=DataConfig(**raw.pop("data", {})), training=TrainingConfig(**training),
                   ga=GAConfig(**raw.pop("ga", {})), **raw)

    def as_dict(self) -> dict:
        return asdict(self)
