"""Descritores de sequência usados no SAGAPEP Framework.

AAL é contagem bruta (não frequência); AAC e os descritores CK são normalizados
por tamanho para manter escalas coerentes entre sequências.
"""

from __future__ import annotations

from collections.abc import Iterable
from itertools import product

import numpy as np

AMINO_ACIDS = "ACDEFGHIKLMNPQRSTVWY"
AA_INDEX = {residue: index for index, residue in enumerate(AMINO_ACIDS)}
DESCRIPTOR_VERSION = "sagapep-equations-8-12-v1"
GROUPS = ("G1", "G2", "G3", "G4", "G5")
GROUP_RESIDUES = {
    "G1": "GAVLMI",
    "G2": "FYW",
    "G3": "KRH",
    "G4": "DE",
    "G5": "STCPNQ",
}
AA_TO_GROUP = {
    residue: group for group, residues in GROUP_RESIDUES.items() for residue in residues
}
GROUP_INDEX = {group: index for index, group in enumerate(GROUPS)}


def _validate_sequence(sequence: str, *, min_length: int = 1) -> str:
    sequence = str(sequence).strip().upper()
    if len(sequence) < min_length:
        raise ValueError(f"A sequência precisa ter ao menos {min_length} resíduos.")
    invalid = sorted(set(sequence) - set(AMINO_ACIDS))
    if invalid:
        raise ValueError(f"Resíduos fora do alfabeto de 20 aminoácidos: {invalid}")
    return sequence


def aac(sequence: str) -> np.ndarray:
    """Composição normalizada dos 20 aminoácidos (AAC)."""
    sequence = _validate_sequence(sequence)
    encoded = np.fromiter((AA_INDEX[aa] for aa in sequence), dtype=np.intp)
    return np.bincount(encoded, minlength=20).astype(float) / len(sequence)


def aal(sequence: str) -> np.ndarray:
    """Contagem dos 400 pares adjacentes ordenados (AAL)."""
    sequence = _validate_sequence(sequence, min_length=2)
    encoded = np.fromiter((AA_INDEX[aa] for aa in sequence), dtype=np.intp)
    matrix = np.zeros((20, 20), dtype=float)
    np.add.at(matrix, (encoded[:-1], encoded[1:]), 1.0)
    return matrix.ravel()


def _spaced_pair_matrix(encoded: np.ndarray, alphabet_size: int, k: int) -> np.ndarray:
    """Conta pares distintos por posição inicial até a distância ``k``.

    O ``max`` nas Eqs. 11--12 significa que, para uma posição inicial e um
    par específico, há no máximo uma contribuição. Isto reproduz, por exemplo,
    CKSNAP(G,Y,5)=0.375 para RFGYGYGPY.
    """
    if not 1 <= k <= 5:
        raise ValueError("k deve estar entre 1 e 5, conforme o experimento original.")
    n = len(encoded)
    matrix = np.zeros((alphabet_size, alphabet_size), dtype=float)
    for start in range(n - 1):
        source = encoded[start]
        # Vários alvos iguais no intervalo contam uma única vez para este start.
        targets = np.unique(encoded[start + 1 : min(n, start + k + 1)])
        matrix[source, targets] += 1.0
    return matrix / (n - 1)


def cksnap(sequence: str, *, k: int = 5) -> np.ndarray:
    """Composição de pares de aminoácidos com espaçamento até ``k``."""
    sequence = _validate_sequence(sequence, min_length=2)
    encoded = np.fromiter((AA_INDEX[aa] for aa in sequence), dtype=np.intp)
    return _spaced_pair_matrix(encoded, 20, k).ravel()


def cksaagp(sequence: str, *, k: int = 1) -> np.ndarray:
    """Composição de pares de grupos de aminoácidos com espaçamento até ``k``."""
    sequence = _validate_sequence(sequence, min_length=2)
    encoded = np.fromiter(
        (GROUP_INDEX[AA_TO_GROUP[aa]] for aa in sequence), dtype=np.intp
    )
    return _spaced_pair_matrix(encoded, 5, k).ravel()


def descriptor_names(descriptor: str) -> list[str]:
    """Nomes de colunas na mesma ordem dos vetores retornados."""
    descriptor = canonical_descriptors((descriptor,))[0]
    name, _, suffix = descriptor.partition(":")
    k = int(suffix) if suffix else (5 if name == "CKSNAP" else 1)
    if name == "AAC":
        return [f"AAC_{aa}" for aa in AMINO_ACIDS]
    if name == "AAL":
        return [f"AAL_{left}{right}" for left, right in product(AMINO_ACIDS, repeat=2)]
    if name == "CKSNAP":
        return [f"CKSNAP_k{k}_{left}{right}" for left, right in product(AMINO_ACIDS, repeat=2)]
    if name == "CKSAAGP":
        return [f"CKSAAGP_{left}_{right}_k{k}" for left, right in product(GROUPS, repeat=2)]
    raise ValueError(f"Descritor desconhecido: {descriptor}")


def transform_sequences(sequences: Iterable[str], descriptors: tuple[str, ...]) -> np.ndarray:
    """Transforma uma coleção de sequências, concatenando descritores em lote."""
    descriptors = canonical_descriptors(descriptors)
    functions = []
    for descriptor in descriptors:
        name, _, suffix = descriptor.partition(":")
        k = int(suffix) if suffix else (5 if name == "CKSNAP" else 1)
        if name == "AAC":
            functions.append(aac)
        elif name == "AAL":
            functions.append(aal)
        elif name == "CKSNAP":
            functions.append(lambda sequence, k=k: cksnap(sequence, k=k))
        elif name == "CKSAAGP":
            functions.append(lambda sequence, k=k: cksaagp(sequence, k=k))
        else:
            raise ValueError(f"Descritor desconhecido: {descriptor}")
    rows = [np.concatenate([function(sequence) for function in functions]) for sequence in sequences]
    return np.vstack(rows) if rows else np.empty((0, len(feature_names(descriptors))))


def canonical_descriptors(descriptors: Iterable[str]) -> tuple[str, ...]:
    """Validate an ordered representation without changing its feature order."""
    result = []
    for descriptor in descriptors:
        name, separator, suffix = descriptor.strip().upper().partition(":")
        if name in {"AAC", "AAL"} and not separator:
            value = name
        elif name in {"CKSNAP", "CKSAAGP"}:
            k = int(suffix) if separator else (5 if name == "CKSNAP" else 1)
            if not 1 <= k <= 5:
                raise ValueError("k deve estar entre 1 e 5.")
            value = f"{name}:{k}"
        else:
            raise ValueError(f"Descritor inválido: {descriptor}")
        if value in result:
            raise ValueError(f"Descritor repetido na representação: {value}")
        result.append(value)
    if not result:
        raise ValueError("Selecione pelo menos um descritor.")
    return tuple(result)


def feature_names(descriptors: Iterable[str]) -> list[str]:
    return [name for descriptor in canonical_descriptors(descriptors) for name in descriptor_names(descriptor)]
