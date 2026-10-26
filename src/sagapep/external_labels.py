"""Presentation of existing model metadata; no inference from technical IDs."""
from __future__ import annotations

from collections import Counter
import json
import textwrap

import pandas as pd


def format_model_label(metadata):
    algorithm = metadata.get("algorithm") or "algoritmo não informado"
    representation = metadata.get("representation") or "atributos não informados"
    return f"{algorithm} — {representation}"


def model_descriptions(selected, bundles):
    records = {}
    for model_id, bundle in bundles.items():
        metadata = bundle.metadata
        selection = selected.loc[selected.model_id.eq(model_id)].iloc[0].to_dict()
        def persisted(key):
            value = selection.get(key)
            return value if isinstance(value, str) and value.strip() else ""
        config = persisted("config") or metadata.get("config") or getattr(bundle.config, "name", "")
        records[model_id] = dict(model_id=model_id, algorithm=metadata.get("algorithm", ""),
            representation=metadata.get("representation", ""), config=config,
            training_config=persisted("training_config") or metadata.get("config") or getattr(bundle.config, "name", ""),
            hyperparameters=metadata.get("hyperparameters"), estimator_parameters=metadata.get("estimator_parameters"))
    counts = Counter(format_model_label(row) for row in records.values())
    suffixes = Counter(model_id[-8:] for model_id in records)
    for model_id, row in records.items():
        label = format_model_label(row)
        if counts[label] > 1:
            suffix = model_id[-8:] if suffixes[model_id[-8:]] == 1 else model_id
            label += f" [{suffix}]"
        row["model_label"] = label
    return records


def annotate_models(frame, descriptions):
    """Add descriptive fields, preserving any previously recorded config values."""
    for column in ("algorithm", "representation", "config", "training_config", "model_label"):
        values = frame.model_id.map({key: row[column] for key, row in descriptions.items()})
        if column not in frame:
            frame[column] = values


def display_model_labels(frame):
    """Also supports presentation of prior outputs that predate model_label."""
    return (frame.model_label if "model_label" in frame else
            frame.apply(lambda row: format_model_label(row.to_dict()), axis=1))


def wrapped_model_labels(frame, width=38):
    return [textwrap.fill(str(label), width, break_long_words=True, break_on_hyphens=False)
            for label in display_model_labels(frame)]


def model_table(frame, columns=None):
    from .reporting import table
    columns = list(frame.columns if columns is None else columns)
    if "model_id" in frame:
        descriptive = [key for key in ("model_label", "algorithm", "representation", "config") if key in frame]
        columns = descriptive + [c for c in columns if c not in descriptive and c != "model_id"] + ["model_id"]
    elif 'matched_model_labels' in frame:
        readable = ['matched_model_labels', 'matched_model_configs']
        columns = readable + [c for c in columns if c not in readable]
    return table(frame, columns)


def model_reference(descriptions):
    rows = list(descriptions.values())
    frame = pd.DataFrame(rows)
    lines = ["## Referência dos modelos", "", model_table(frame,
        ["algorithm", "representation", "config", "training_config", "model_id"]), "",
        "Configuração e hiperparâmetros vêm dos artefatos persistidos. Campos não disponíveis não são inferidos do ID. "
        "Rótulos repetidos recebem um identificador distintivo, conservando o model_id completo nesta referência.", ""]
    for row in rows:
        lines += [f"<details><summary>{row['model_label']} — {row['model_id']}</summary>", "",
                  "```json", json.dumps(row, ensure_ascii=False, indent=2), "```", "", "</details>", ""]
    return "\n".join(lines)
