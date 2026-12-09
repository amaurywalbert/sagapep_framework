"""SAGAPEP: framework auditável de descoberta de peptídeos."""

from ._version import __version__
from .descriptors import AMINO_ACIDS, descriptor_names, transform_sequences
from .ga import GAConfig, GeneticAlgorithm
from .surrogates import SurrogateConfig, fit_surrogate
from .config import DataConfig, FrameworkConfig, TrainingConfig

__all__ = [
    "__version__",
    "AMINO_ACIDS",
    "GAConfig",
    "GeneticAlgorithm",
    "SurrogateConfig",
    "descriptor_names",
    "fit_surrogate",
    "transform_sequences",
    "DataConfig",
    "FrameworkConfig",
    "TrainingConfig",
]
