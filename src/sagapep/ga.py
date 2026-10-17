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
    objective: str = "minimize"
    elitism: int | None = None
    patience: int | None = None
    min_delta: float = 0.0
    target_fitness: float | None = None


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
        if config.objective not in {"minimize", "maximize"}:
            raise ValueError("objective deve ser minimize ou maximize.")
        if config.generations < 1 or (config.elitism is not None and not 0 <= config.elitism <= config.population_size):
            raise ValueError("Gerações devem ser positivas e elitismo deve estar entre 0 e população.")
        if (config.patience is not None and config.patience < 1) or not np.isfinite(config.min_delta) or config.min_delta < 0:
            raise ValueError("patience deve ser positiva e min_delta finito e não negativo.")
        if config.target_fitness is not None and not np.isfinite(config.target_fitness):
            raise ValueError("target_fitness deve ser finito.")
        self.config = config
        self.predict_many = predict_many
        self.rng = np.random.default_rng(seed)
        self.cache: dict[str, float] = {}
        self.sign = 1 if config.objective == "minimize" else -1
        self.stop_reason = "max_generations"

    def _random_peptide(self) -> str:
        length = int(self.rng.integers(self.config.min_peptide_size, self.config.max_peptide_size + 1))
        return "".join(self.rng.choice(list(AMINO_ACIDS), size=length).tolist())

    def _fitness(self, sequences: list[str]) -> np.ndarray:
        unseen = list(dict.fromkeys(sequence for sequence in sequences if sequence not in self.cache))
        if unseen:
            scores = np.asarray(self.predict_many(unseen), dtype=float)
            if scores.shape != (len(unseen),) or not np.isfinite(scores).all():
                raise ValueError("O avaliador deve retornar um score finito por sequência.")
            self.cache.update(zip(unseen, map(float, scores)))
        return np.array([self.cache[sequence] for sequence in sequences], dtype=float)

    def _select_parents(self, population: list[str], fitness: np.ndarray) -> list[str]:
        # Um vencedor não participa de novo torneio; os demais competidores voltam a ficar disponíveis.
        available = list(range(len(population)))
        parents: list[str] = []
        while len(available) >= 2:
            contestants = self.rng.choice(available, size=min(self.config.tournament_size, len(available)), replace=False)
            winner = int(contestants[np.argmin(self.sign * fitness[contestants])])
            parents.append(population[winner])
            available.remove(winner)
        if len(parents) == 1 and available:
            # A two-member population still needs a distinct second parent.
            parents.append(population[available[0]])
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

    def _record(self, generation: int, population: list[str], fitness: np.ndarray) -> dict[str, float | int | str]:
        best = int(np.argmin(self.sign * fitness))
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
        best_seen = self.sign * history[-1]["best_fitness"]
        stagnant = 0
        if progress is not None:
            progress(0, self.config.generations)
        for generation in range(1, self.config.generations + 1):
            if self.config.target_fitness is not None and self.sign * history[-1]["best_fitness"] <= self.sign * self.config.target_fitness:
                self.stop_reason = "target_fitness"
                break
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
            joined = sorted(zip(population + children, np.r_[fitness, child_fitness]), key=lambda pair: self.sign * pair[1])
            if self.config.elitism is None:
                selected = joined[: self.config.population_size]
            else:
                # Keep exactly the requested parents; prefer the best offspring next.
                parent_order = sorted(range(len(population)), key=lambda i: self.sign * fitness[i])
                elites = parent_order[:self.config.elitism]
                selected = [(population[i], fitness[i]) for i in elites]
                offspring = sorted(zip(children, child_fitness), key=lambda pair: self.sign * pair[1])
                selected += offspring[:self.config.population_size - len(selected)]
                selected += [(population[i], fitness[i]) for i in parent_order[self.config.elitism:]][:self.config.population_size - len(selected)]
            population = [sequence for sequence, _ in selected]
            fitness = np.array([score for _, score in selected], dtype=float)
            history.append(self._record(generation, population, fitness))
            if progress is not None:
                progress(generation, self.config.generations)
            current = self.sign * history[-1]["best_fitness"]
            if current < best_seen - self.config.min_delta:
                best_seen, stagnant = current, 0
            else:
                stagnant += 1
            if self.config.target_fitness is not None and self.sign * history[-1]["best_fitness"] <= self.sign * self.config.target_fitness:
                self.stop_reason = "target_fitness"
                break
            if self.config.patience is not None and stagnant >= self.config.patience:
                self.stop_reason = "patience"
                break
        final = pd.DataFrame({"peptide": population, "predicted_score": fitness})
        final["length"] = final.peptide.str.len()
        final = final.sort_values("predicted_score", ascending=self.sign == 1, kind="stable").reset_index(drop=True)
        return final, pd.DataFrame(history)

    def metadata(self) -> dict[str, int | float]:
        return asdict(self.config) | {"cached_evaluations": len(self.cache), "stop_reason": self.stop_reason}
