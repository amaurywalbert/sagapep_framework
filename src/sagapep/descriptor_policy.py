"""Versioned additive transformation; historical descriptors.py stays immutable.

zero_vector for canonical singletons follows the author's direct clarification
reported by the project owner. It indicates absence of residue pairs, not a
missing docking observation. No policy is inferred for legacy model artifacts.
"""
from pathlib import Path

import numpy as np

from .artifacts import file_digest
from . import descriptors as historical

ZERO_VECTOR = 'zero_vector'
POLICY_VERSION = 'singleton-pairs-v1'


def policy_contract():
    return {'singleton_pair_policy': ZERO_VECTOR, 'version': POLICY_VERSION,
            'source_sha256': file_digest(Path(__file__))}


def validate_contract(contract):
    """Missing contracts retain legacy semantics; unknown/changed contracts fail."""
    if not isinstance(contract, dict) or (contract and contract != policy_contract()):
        raise ValueError('Contrato da política de monômeros incompatível; prepare/treine novamente.')
    return contract


def transform_sequences(sequences, descriptors, *, singleton_pair_policy=None):
    if singleton_pair_policy is None:
        return historical.transform_sequences(sequences, descriptors)
    if singleton_pair_policy != ZERO_VECTOR:
        raise ValueError('singleton_pair_policy deve ser zero_vector ou None (histórica).')
    descriptors = historical.canonical_descriptors(descriptors)
    # Apply exactly the existing sequence validation/normalization BEFORE any
    # zero allocation. An invalid input must never become an all-zero feature row.
    sequences = [historical._validate_sequence(s) for s in sequences]
    widths = [len(historical.descriptor_names(d)) for d in descriptors]
    result = np.zeros((len(sequences), sum(widths)), dtype=float)
    longer = [i for i, s in enumerate(sequences) if len(s) >= 2]
    if longer:
        result[longer] = historical.transform_sequences([sequences[i] for i in longer], descriptors)
    for i, sequence in enumerate(sequences):
        if len(sequence) == 1:
            offset = 0
            for descriptor, width in zip(descriptors, widths):
                if descriptor == 'AAC':
                    result[i, offset:offset + width] = historical.aac(sequence)
                offset += width
    return result
