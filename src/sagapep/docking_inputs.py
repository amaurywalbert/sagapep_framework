"""Deterministic discovery of docking input files; parsing remains in external_import."""
from .artifact_names import artifact_path
import os
from pathlib import Path
import re
import stat


def supported_docking_file(path):
    path = Path(path)
    return path.suffix.lower() in {'.csv', '.out', '.pdb'} or bool(
        re.search(r'\.tar(?:\(\d+\))?\.gz$', path.name, re.I))


def _linked_entry(path):
    # Windows junctions/reparse points and symbolic links must not extend a directory scan.
    attributes = getattr(path.lstat(), 'st_file_attributes', 0)
    return path.is_symlink() or bool(attributes & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0))


def expand_docking_inputs(paths):
    """Expand directories recursively, retaining only supported regular files.

    Explicit file order is preserved; each directory is sorted by relative path.
    Overlapping directories/files are deduplicated by resolved path. No archive
    is extracted or parsed, and no database is opened during this discovery.
    """
    selected, seen = [], set()
    for supplied in paths:
        source = Path(supplied).expanduser().resolve(strict=True)
        if source.is_dir():
            candidates = []
            def unreadable(error):
                raise error
            for current, directories, files in os.walk(source, followlinks=False, onerror=unreadable):
                directory = Path(current)
                directories[:] = sorted(name for name in directories if not _linked_entry(artifact_path(directory, name, write=True, verify=False)))
                for name in files:
                    path = artifact_path(directory, name, write=True, verify=False)
                    if supported_docking_file(path) and not _linked_entry(path) and path.is_file():
                        candidates.append(path.resolve(strict=True))
            candidates.sort(key=lambda p: p.relative_to(source).as_posix())
            if not candidates:
                raise ValueError(f'Nenhum arquivo de docking compatível encontrado no diretório: {source}')
        elif source.is_file() and supported_docking_file(source):
            candidates = [source]
        else:
            raise ValueError(f'Entrada de docking não suportada: {source}. Use .tar.gz, .out, .pdb ou .csv.')
        for candidate in candidates:
            if candidate not in seen:
                seen.add(candidate)
                selected.append(candidate)
    if not selected:
        raise ValueError('Informe ao menos um arquivo ou diretório com resultados de docking.')
    return selected
