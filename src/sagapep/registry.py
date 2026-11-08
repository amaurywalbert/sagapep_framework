"""Persistent, inspectable model catalog; each bundle contains its inference contract."""
from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .artifacts import file_digest, versions, write_json
from .data import extractor_signature
from .descriptors import feature_names, transform_sequences
from .descriptor_policy import validate_contract, transform_sequences as transform_with_policy
from .domain import ApplicabilityDomain
from .surrogates import SurrogateConfig

MODEL_TABLE_COLUMNS = (
    "model_id", "dataset_id", "target_column", "objective", "algorithm",
    "representation", "category", "rmse_mean", "rmse_std", "mae_mean", "r2_mean", "created_at",
)


@dataclass
class ModelBundle:
    estimator: object
    config: SurrogateConfig
    metadata: dict
    domain: ApplicabilityDomain
    training_sequences: tuple[str, ...]
    training_targets: np.ndarray

    def validate(self) -> None:
        if self.metadata["extractor_signature"] != extractor_signature():
            raise ValueError("Modelo incompatível com a implementação atual dos descritores.")
        validate_contract(self.metadata.get('transformation_contract', {}))
        names = feature_names(self.config.descriptors)
        if names != self.metadata["feature_names"] or len(names) != self.estimator.n_features_in_:
            raise ValueError("Nomes, ordem ou quantidade de atributos incompatíveis com o modelo.")
        if self.metadata["versions"]["scikit-learn"] != versions()["scikit-learn"]:
            raise ValueError("Versão do scikit-learn diferente da usada para persistir o modelo.")

    def transform(self, sequences) -> np.ndarray:
        """One persisted transformation contract for prediction and the GA guard."""
        self.validate()
        contract = self.metadata.get('transformation_contract', {})
        if contract:
            return transform_with_policy(sequences, self.config.descriptors,
                                         singleton_pair_policy=contract['singleton_pair_policy'])
        return transform_sequences(sequences, self.config.descriptors)

    def predict(self, sequences) -> np.ndarray:
        return self.estimator.predict(self.transform(sequences))


class ModelCatalog:
    def __init__(self, root: Path):
        self.root = Path(root)

    def save(self, bundle: ModelBundle) -> str:
        bundle.validate()
        model_id = bundle.metadata["model_id"]
        directory = self.root / model_id
        directory.mkdir(parents=True, exist_ok=False)
        joblib.dump(bundle, directory / "model.joblib", compress=3)
        write_json(directory / "metadata.json", {**bundle.metadata, "artifact_sha256": file_digest(directory / "model.joblib")})
        return model_id

    def entries(self) -> list[dict]:
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(self.root.glob("*/metadata.json"))]

    def table(self, model_ids=None) -> pd.DataFrame:
        """Project persisted metadata; explicit IDs retain execution order."""
        entries = self.entries() if model_ids is None else [
            json.loads((self.root / model_id / "metadata.json").read_text(encoding="utf-8"))
            for model_id in model_ids]
        return pd.DataFrame([{key: m[key] for key in MODEL_TABLE_COLUMNS} for m in entries],
                            columns=MODEL_TABLE_COLUMNS)

    def load(self, model_id: str) -> ModelBundle:
        if Path(model_id).name != model_id or model_id in {".", ".."} or "/" in model_id or "\\" in model_id:
            raise ValueError("Identificador de modelo inválido.")
        directory = self.root / model_id
        if not (directory / "metadata.json").exists():
            raise ValueError(f"Modelo não encontrado no catálogo: {model_id}")
        metadata = json.loads((directory / "metadata.json").read_text(encoding="utf-8"))
        if metadata["artifact_sha256"] != file_digest(directory / "model.joblib"):
            raise ValueError("Artefato do modelo alterado ou incompleto.")
        # Only load locally produced, trusted artifacts: joblib uses Python pickle.
        bundle = joblib.load(directory / "model.joblib")
        if bundle.metadata != {k: v for k, v in metadata.items() if k != "artifact_sha256"}:
            raise ValueError("Metadados do catálogo divergem do modelo persistido.")
        bundle.validate()
        return bundle

    def select(self, fingerprint: str, *, model_ids=(), default: bool = True) -> list[ModelBundle]:
        entries = [m for m in self.entries() if m["dataset_fingerprint"] == fingerprint
                   and m["extractor_signature"] == extractor_signature()
                   and m["versions"]["scikit-learn"] == versions()["scikit-learn"]]
        if model_ids:
            by_id = {m["model_id"]: m for m in entries}
            if missing := set(model_ids) - set(by_id):
                raise ValueError(f"Modelos ausentes ou incompatíveis com dataset, alvo, objetivo ou descritores: {sorted(missing)}")
            selected = [by_id[i] for i in dict.fromkeys(model_ids)]
        else:
            if not entries:
                raise ValueError("Não há modelos compatíveis treinados. Execute o módulo train primeiro.")
            # Do not mix seeds, CV protocols, holdout splits or training experiments in automatic selection.
            protocols = {}
            for entry in entries:
                protocols.setdefault(entry["training_id"], []).append(entry)
            groups = sorted(protocols.values(), key=lambda group: max(m["created_at"] for m in group), reverse=True)
            if default:
                valid = lambda m: m.get("evaluation_enabled", True) and m["rmse_mean"] is not None and np.isfinite(m["rmse_mean"])
                groups = [g for g in groups if all(sum(m["category"] == c and valid(m) for m in g) >= 2 for c in ("simple", "hybrid"))]
                if not groups:
                    raise ValueError("Seleção padrão exige dois modelos simples e dois híbridos com RMSE de validação finito no mesmo treinamento. Treine a grade padrão ou selecione IDs explicitamente.")
                selected = []
                for category in ("simple", "hybrid"):
                    selected.extend(sorted((m for m in groups[0] if m["category"] == category and valid(m)),
                                           key=lambda m: (m["rmse_mean"], m["rmse_std"], m["config"]))[:2])
            else:
                selected = groups[0]
        return [self.load(m["model_id"]) for m in selected]
