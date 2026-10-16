"""Algoritmo genético do SAGAPEP, com avaliação em lote e cache de fitness."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Callable

import numpy as np
import pandas as pd

from .descriptors import AMINO_ACIDS


@dataclass(frozen=True)
class GAConfig:
    population_size: int = 50
    tournament_size: int = 3
    crossover_rate: float = 1.0
    mutation_rate: float = 0.30
    generations: int = 50
    min_peptide_size: int = 2
    max_peptide_size: int = 10


class GeneticAlgorithm:
    """Implementação fiel aos operadores descritos nas seções 3.3.1--3.3.7."""

    def __init__(self, config: GAConfig, predict_many: Callable[[list[str]], np.ndarray], *, seed: int):
        if config.population_size < 2 or config.tournament_size < 2:
            raise ValueError("População e torneio devem ter pelo menos dois indivíduos.")
        if config.tournament_size > config.population_size:
            raise ValueError("O tamanho do torneio não pode exceder a população.")
        if not 0.0 <= config.crossover_rate <= 1.0 or not 0.0 <= config.mutation_rate <= 1.0:
            raise ValueError("As taxas de cruzamento e mutação devem estar entre 0 e 1.")
        if config.min_peptide_size < 2 or config.max_peptide_size < config.min_peptide_size:
            raise ValueError("Os tamanhos de peptídeo devem obedecer 2 <= mínimo <= máximo.")
        self.config = config
        self.predict_many = predict_many
        self.rng = np.random.default_rng(seed)
        self.cache: dict[str, float] = {}

    def _random_peptide(self) -> str:
        length = int(self.rng.integers(self.config.min_peptide_size, self.config.max_peptide_size + 1))
        return "".join(self.rng.choice(list(AMINO_ACIDS), size=length).tolist())

    def _fitness(self, sequences: list[str]) -> np.ndarray:
        unseen = list(dict.fromkeys(sequence for sequence in sequences if sequence not in self.cache))
        if unseen:
            scores = self.predict_many(unseen)
            self.cache.update(zip(unseen, map(float, scores)))
        return np.array([self.cache[sequence] for sequence in sequences], dtype=float)

    def _select_parents(self, population: list[str], fitness: np.ndarray) -> list[str]:
        # Um vencedor não participa de novo torneio; os demais competidores voltam a ficar disponíveis.
        available = list(range(len(population)))
        parents: list[str] = []
        while len(available) >= 2:
            contestants = self.rng.choice(available, size=min(self.config.tournament_size, len(available)), replace=False)
            winner = int(contestants[np.argmin(fitness[contestants])])
            parents.append(population[winner])
            available.remove(winner)
        return parents

    def _crossover(self, first: str, second: str) -> tuple[str, str]:
        upper = min(len(first), len(second))
        points = np.sort(self.rng.choice(upper + 1, size=2, replace=False))
        left, right = map(int, points)
        return (
            first[:left] + second[left:right] + first[right:],
            second[:left] + first[left:right] + second[right:],
        )

    def _mutate_substitution(self, sequence: str) -> str:
        positions = self.rng.choice(len(sequence), size=2, replace=False)
        letters = self.rng.choice(list(AMINO_ACIDS), size=2)
        values = list(sequence)
        for position, letter in zip(positions, letters):
            values[int(position)] = str(letter)
        return "".join(values)

    def _mutate_permutation(self, sequence: str) -> str:
        first, second = map(int, self.rng.choice(len(sequence), size=2, replace=False))
        values = list(sequence)
        values[first], values[second] = values[second], values[first]
        return "".join(values)

    def _mutate(self, children: list[str]) -> list[str]:
        """Aplica os dois operadores de mutação independentes do SAGAPEP.

        A Seção 3.3.5 define substituição e permutação como operadores
        independentes.  Portanto, para cada um deles são realizados ``mut_rate``
        eventos sobre os filhos, que podem inclusive atingir o mesmo indivíduo.
        """
        children = children.copy()
        events = int(np.ceil(self.config.mutation_rate * len(children)))
        for _ in range(events):
            index = int(self.rng.integers(len(children)))
            children[index] = self._mutate_substitution(children[index])
        for _ in range(events):
            index = int(self.rng.integers(len(children)))
            children[index] = self._mutate_permutation(children[index])
        return children

    @staticmethod
    def _record(generation: int, population: list[str], fitness: np.ndarray) -> dict[str, float | int | str]:
        best = int(np.argmin(fitness))
        return {
            "generation": generation,
            "best_fitness": float(fitness[best]),
            "best_peptide": population[best],
            "mean_fitness": float(fitness.mean()),
            "std_fitness": float(fitness.std()),
            "unique_sequences": len(set(population)),
            "mean_length": float(np.mean([len(sequence) for sequence in population])),
        }

    def run(self, *, progress: Callable[[int, int], None] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
        population = [self._random_peptide() for _ in range(self.config.population_size)]
        fitness = self._fitness(population)
        history = [self._record(0, population, fitness)]
        if progress is not None:
            progress(0, self.config.generations)
        for generation in range(1, self.config.generations + 1):
            parents = self._select_parents(population, fitness)
            children: list[str] = []
            for first, second in zip(parents[::2], parents[1::2]):
                if self.rng.random() <= self.config.crossover_rate:
                    children.extend(self._crossover(first, second))
                else:
                    children.extend((first, second))
            children = self._mutate(children)
            child_fitness = self._fitness(children)
            # Reinserção ordenada: melhores entre pais e filhos (minimização) sobrevivem.
            joined = sorted(zip(population + children, np.r_[fitness, child_fitness]), key=lambda pair: pair[1])
            selected = joined[: self.config.population_size]
            population = [sequence for sequence, _ in selected]
            fitness = np.array([score for _, score in selected], dtype=float)
            history.append(self._record(generation, population, fitness))
            if progress is not None:
                progress(generation, self.config.generations)
        final = pd.DataFrame({"peptide": population, "predicted_score": fitness})
        final["length"] = final.peptide.str.len()
        final = final.sort_values("predicted_score", kind="stable").reset_index(drop=True)
        return final, pd.DataFrame(history)

    def metadata(self) -> dict[str, int | float]:
        return asdict(self.config) | {"cached_evaluations": len(self.cache)}
