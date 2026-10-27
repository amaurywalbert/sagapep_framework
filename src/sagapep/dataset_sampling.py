"""Independent sequence sampling. No scores, descriptors or docking are computed."""
from dataclasses import asdict, dataclass
import inspect
import random

import numpy as np
from scipy.stats import qmc

from .descriptors import AMINO_ACIDS

ALGORITHM_VERSION = 'sequence-sampling-v1'
ARTICLE_296 = {1: 20, 2: 36, **{length: 30 for length in range(3, 11)}}


@dataclass(frozen=True)
class SamplingConfig:
    method: str = 'lhs'
    size: int = 296
    min_residues: int = 1
    max_residues: int = 10
    seed: int = 42
    allocation: dict[int, int] | None = None
    preset: str | None = None
    max_attempts: int = 1000

    def quotas(self):
        if self.method not in SAMPLERS:
            raise ValueError('Método implementado: random ou lhs; lhs-physchem/lhs-esm2 são futuros.')
        for name in ('size', 'min_residues', 'max_residues', 'seed', 'max_attempts'):
            if type(getattr(self, name)) is not int:
                raise ValueError(f'{name} deve ser inteiro.')
        if (self.size < 1 or self.min_residues < 1 or self.max_residues < self.min_residues
                or self.seed < 0 or self.max_attempts < 1):
            raise ValueError('Quantidade, limites, semente ou tentativas inválidos.')
        if self.preset:
            if self.preset != 'article-296' or self.allocation is not None:
                raise ValueError('Preset inválido ou combinado com alocação personalizada.')
            if (self.size, self.min_residues, self.max_residues) != (296, 1, 10):
                raise ValueError('article-296 exige size=296 e comprimentos 1–10.')
            quotas = dict(ARTICLE_296)
        elif self.allocation is not None:
            quotas = dict(self.allocation)
            if (not quotas or any(type(k) is not int or type(v) is not int or v < 0
                    or not self.min_residues <= k <= self.max_residues for k, v in quotas.items())
                    or sum(quotas.values()) != self.size):
                raise ValueError('Alocação exige comprimentos válidos e soma igual a size.')
        else:
            lengths = list(range(self.min_residues, self.max_residues + 1))
            if self.size > sum(20 ** length for length in lengths):
                raise ValueError('Quantidade excede o espaço combinatório disponível.')
            # Uniform length allocation with capacity saturation. Residual slots
            # go to shorter unsaturated lengths first, deterministically.
            quotas, remaining, active = dict.fromkeys(lengths, 0), self.size, lengths
            while remaining:
                quotient, remainder = divmod(remaining, len(active))
                saturated = [length for length in active if 20 ** length <= quotient]
                if saturated:
                    for length in saturated:
                        quotas[length] = 20 ** length
                        remaining -= quotas[length]
                    active = [length for length in active if length not in saturated]
                else:
                    for i, length in enumerate(active):
                        quotas[length] = quotient + (i < remainder)
                    remaining = 0
        if any(count > 20 ** length for length, count in quotas.items()):
            raise ValueError('Quantidade por comprimento excede o espaço combinatório disponível.')
        return dict(sorted(quotas.items()))


def discretize(points):
    values = np.asarray(points, dtype=float)
    if values.ndim != 2 or not np.isfinite(values).all() or np.any((values < 0) | (values >= 1)):
        raise ValueError('LHS exige uma matriz de coordenadas finitas em [0,1).')
    indices = np.floor(20 * values).astype(int)
    return [''.join(AMINO_ACIDS[i] for i in row) for row in indices]


def _random(length, count, seed, max_attempts):
    # Floyd's finite algorithm: uniform subset without replacement, including
    # spaces larger than sys.maxsize; O(count) memory and guaranteed termination.
    rng, selected, result = random.Random(seed), set(), []
    capacity = 20 ** length
    for upper in range(capacity - count, capacity):
        value = rng.randrange(upper + 1)
        value = upper if value in selected else value
        selected.add(value)
        digits = []
        for _ in range(length):
            value, digit = divmod(value, 20)
            digits.append(AMINO_ACIDS[digit])
        result.append(''.join(reversed(digits)))
    return result, {'attempts': 1, 'collisions': 0, 'policy': 'uniform-without-replacement-floyd'}


def _lhs(length, count, seed, max_attempts):
    # seed remains supported on SciPy 1.11; rng is the SPEC-007 API from 1.15.
    keyword = 'rng' if 'rng' in inspect.signature(qmc.LatinHypercube).parameters else 'seed'
    engine = qmc.LatinHypercube(d=length, scramble=True, strength=1,
                              optimization=None, **{keyword: seed})
    collisions, rejected = 0, []
    for attempt in range(1, max_attempts + 1):
        sequences = discretize(engine.random(n=count))
        duplicates = count - len(set(sequences))
        collisions += duplicates
        if not duplicates:
            return sequences, {'attempts': attempt, 'collisions': collisions,
                'rejected_block_collisions': rejected, 'policy': 'reject-entire-block',
                'qmc': {'scramble': True, 'strength': 1, 'optimization': None, 'seed_keyword': keyword}}
        rejected.append(duplicates)
    raise ValueError(f'LHS comprimento {length}: {max_attempts} blocos rejeitados, '
                     f'{collisions} colisões; tente outra seed ou cota. Nenhum fallback Random.')


# Future strategies implement the same (length,count,seed,max_attempts) contract.
SAMPLERS = {'random': _random, 'lhs': _lhs}


def sample_sequences(config):
    quotas = config.quotas()
    sequences, audit = [], {}
    for length, count in quotas.items():
        if not count:
            continue
        child_seed = int(np.random.SeedSequence([config.seed, length]).generate_state(1)[0])
        if config.preset == 'article-296' and length == 1:
            block, record = list(AMINO_ACIDS), {'attempts': 0, 'collisions': 0, 'policy': 'canonical-enumeration'}
        else:
            block, record = SAMPLERS[config.method](length, count, child_seed, config.max_attempts)
        sequences.extend(block)
        audit[str(length)] = {**record, 'seed': child_seed, 'count': count}
    return sequences, {'algorithm_version': ALGORITHM_VERSION, 'parameters': asdict(config),
                       'distribution': quotas, 'sampling_audit': audit}
