"""Additive representation dispatch; historical descriptor code stays untouched."""
from . import descriptors as historical

ESM2 = 'esm2_vinicius'


def canonical_descriptors(descriptors):
    values = tuple(str(d).strip() for d in descriptors)
    if any(d.lower() == ESM2 for d in values):
        if len(values) != 1:
            raise ValueError('esm2_vinicius não pode ser concatenado com descritores.')
        return (ESM2,)
    return historical.canonical_descriptors(values)


def is_esm2(descriptors):
    return canonical_descriptors(descriptors) == (ESM2,)


def feature_names(descriptors):
    if is_esm2(descriptors):
        return [f'ESM2_{i:03d}' for i in range(320)]
    return historical.feature_names(descriptors)


def esm2_extractor(options=None, contract=None):
    from .esm2 import get_extractor
    return get_extractor(options, contract)
