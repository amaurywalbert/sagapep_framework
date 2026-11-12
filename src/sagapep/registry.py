"""Persistent, inspectable model catalog; each bundle contains its inference contract."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from collections import Counter
import json
import pickle
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd

from .artifacts import file_digest, versions, write_json
from .data import extractor_signature
from .descriptors import transform_sequences
from .representations import feature_names, is_esm2, esm2_extractor
from .descriptor_policy import validate_contract, transform_sequences as transform_with_policy
from .domain import ApplicabilityDomain
from .surrogates import SurrogateConfig
from .artifact_names import artifact_path, publish_artifacts, begin_artifacts, artifact_directories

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
        if is_esm2(self.config.descriptors):
            from .esm2 import validate_contract as validate_esm2
            validate_esm2(self.metadata.get('representation_contract'))
            from sklearn.pipeline import Pipeline
            from sklearn.preprocessing import StandardScaler
            if (not isinstance(self.estimator, Pipeline)
                    or not isinstance(self.estimator.named_steps.get('scale'), StandardScaler)
                    or len(self.estimator.steps) != 2):
                raise ValueError('Surrogate ESM-2 exige pipeline StandardScaler + regressor.')
        elif self.metadata.get('representation_contract'):
            raise ValueError('Contrato ESM-2 associado a descritores históricos.')
        names = feature_names(self.config.descriptors)
        if names != self.metadata["feature_names"] or len(names) != self.estimator.n_features_in_:
            raise ValueError("Nomes, ordem ou quantidade de atributos incompatíveis com o modelo.")
        if self.metadata["versions"]["scikit-learn"] != versions()["scikit-learn"]:
            raise ValueError("Versão do scikit-learn diferente da usada para persistir o modelo.")

    def transform(self, sequences, *, esm2_options=None) -> np.ndarray:
        """One persisted transformation contract for prediction and the GA guard."""
        self.validate()
        if is_esm2(self.config.descriptors):
            options = {k: v for k, v in self.metadata.get('representation_runtime', {}).items() if k != 'device_used'}
            options.update(esm2_options or {})
            extractor = esm2_extractor(options, self.metadata['representation_contract'])
            sequences = list(sequences)
            values = extractor.transform(sequences)
            from .embedding_preparation import publish_cache
            publish_cache(extractor, sequences)
            return values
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
        directory = (self.root / model_id)
        directory.mkdir(parents=True, exist_ok=False)
        begin_artifacts(directory, dataset=bundle.metadata['dataset_id'], stage='treinamento',
                        algorithm=bundle.config.model, representation=bundle.metadata['representation'],
                        run_id=bundle.metadata.get('artifact_run_id', bundle.metadata['training_id']), configuration=bundle.metadata)
        joblib.dump(bundle, artifact_path(directory, "model.joblib", write=True, verify=False), compress=3)
        write_json(artifact_path(directory, "metadata.json", write=True, verify=False), {**bundle.metadata, "artifact_sha256": file_digest(artifact_path(directory, 'model.joblib'))})
        publish_artifacts(directory, dataset=bundle.metadata['dataset_id'], algorithm=bundle.metadata['algorithm'],
            representation=bundle.metadata['representation'], stage='treinamento',
            run_id=bundle.metadata.get('artifact_run_id', bundle.metadata['training_id']),
            configuration=bundle.metadata, inputs=[{'model_id': model_id, 'training_id': bundle.metadata['training_id'],
                'dataset_fingerprint': bundle.metadata['dataset_fingerprint']}])
        return model_id

    def entries(self) -> list[dict]:
        directories = artifact_directories(self.root, 'metadata.json', recursive=False)
        return [json.loads(artifact_path(p, 'metadata.json').read_text(encoding='utf-8')) for p in directories]

    def table(self, model_ids=None) -> pd.DataFrame:
        """Project persisted metadata; explicit IDs retain execution order."""
        entries = self.entries() if model_ids is None else [
            json.loads(artifact_path((self.root / model_id), "metadata.json").read_text(encoding="utf-8"))
            for model_id in model_ids]
        return pd.DataFrame([{key: m[key] for key in MODEL_TABLE_COLUMNS} for m in entries],
                            columns=MODEL_TABLE_COLUMNS)

    def load(self, model_id: str) -> ModelBundle:
        if Path(model_id).name != model_id or model_id in {".", ".."} or "/" in model_id or "\\" in model_id:
            raise ValueError("Identificador de modelo inválido.")
        directory = (self.root / model_id)
        if not artifact_path(directory, "metadata.json").exists():
            raise ValueError(f"Modelo não encontrado no catálogo: {model_id}")
        metadata = json.loads(artifact_path(directory, "metadata.json").read_text(encoding="utf-8"))
        model_path = artifact_path(directory, 'model.joblib')
        if not model_path.is_file():
            raise ValueError(f'Artefato do modelo ausente: {model_id}/model.joblib')
        if metadata["artifact_sha256"] != file_digest(model_path):
            raise ValueError("Artefato do modelo alterado ou incompleto.")
        if metadata.get('extractor_signature') != extractor_signature():
            raise ValueError('Modelo incompatível com a implementação atual dos descritores.')
        stored_versions = metadata.get('versions') or {}
        stored_sklearn = stored_versions.get('scikit-learn') if isinstance(stored_versions, dict) else None
        current_sklearn = versions()['scikit-learn']
        if stored_sklearn != current_sklearn:
            raise ValueError(f'scikit-learn incompatível: registrado={stored_sklearn}, atual={current_sklearn}; Python ativo={sys.executable}. Use o ambiente do treinamento.')
        validate_contract(metadata.get('transformation_contract', {}))
        # Only load locally produced, trusted artifacts: joblib uses Python pickle.
        try:
            bundle = joblib.load(model_path)
        except (pickle.UnpicklingError, EOFError, KeyError, ValueError, TypeError, AttributeError) as error:
            raise ValueError(f'Bundle ilegível ou incompatível: {model_id}: {error}') from error
        if not isinstance(bundle, ModelBundle):
            raise ValueError(f'Objeto persistido não é ModelBundle: {model_id}')
        if bundle.metadata != {k: v for k, v in metadata.items() if k != "artifact_sha256"}:
            raise ValueError("Metadados do catálogo divergem do modelo persistido.")
        bundle.validate()
        return bundle

    def diagnose(self, fingerprint: str, *, dataset=None, verify=False) -> dict:
        """Shared compatibility decisions; optional trusted-artifact verification.

        Metadata checks never unpickle models. Verification refuses a different
        sklearn version before loading, but still checks the artifact's hash.
        """
        runtime = versions()
        signature = extractor_signature()
        invalid = []
        try:
            entries = self.entries()
        except (OSError, ValueError, TypeError):
            entries = []
            for directory in artifact_directories(self.root, 'metadata.json', recursive=False):
                path = artifact_path(directory, 'metadata.json', verify=False)
                try:
                    entry = json.loads(path.read_text(encoding='utf-8'))
                    if not isinstance(entry, dict):
                        raise ValueError('Metadados devem ser um objeto JSON.')
                    entries.append(entry)
                except (OSError, ValueError, TypeError) as error:
                    invalid.append({'model_id': path.parent.name, 'metadata': {},
                        'compatible': False, 'reasons': [{'criterion': 'metadata', 'actual': str(error), 'expected': 'JSON válido'}]})
        rows = []
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict):
                invalid.append({'model_id': f'invalid_entry_{index}', 'metadata': {}, 'compatible': False,
                    'reasons': [{'criterion': 'metadata', 'actual': entry, 'expected': 'objeto JSON'}]})
                continue
            reasons = []
            def check(key, actual, expected):
                if actual != expected:
                    reasons.append({'criterion': key, 'actual': actual, 'expected': expected})
            check('dataset_fingerprint', entry.get('dataset_fingerprint'), fingerprint)
            check('extractor_signature', entry.get('extractor_signature'), signature)
            stored_versions = entry.get('versions') or {}
            stored_sklearn = stored_versions.get('scikit-learn') if isinstance(stored_versions, dict) else None
            check('sklearn_version', stored_sklearn, runtime['scikit-learn'])
            for required in ('model_id', 'training_id', 'created_at', 'algorithm', 'representation', 'category', 'config'):
                if not isinstance(entry.get(required), str) or not entry[required]:
                    reasons.append({'criterion': 'metadata', 'actual': entry.get(required), 'expected': f'{required} válido'})
            contract = entry.get('transformation_contract', {})
            policy_valid = True
            try:
                validate_contract(contract)
            except ValueError as error:
                policy_valid = False
                reasons.append({'criterion': 'transformation_contract', 'actual': contract, 'expected': str(error)})
            if dataset is not None:
                for field in ('dataset_id', 'target_column', 'sequence_column', 'objective'):
                    check(field, entry.get(field), getattr(dataset.config, field))
                if policy_valid:
                    check('transformation_contract', contract, getattr(dataset, 'transformation_contract', {}))
            if 'descriptors' in entry or 'feature_names' in entry:
                try:
                    check('feature_names', entry.get('feature_names'), feature_names(entry.get('descriptors', ())))
                    if is_esm2(entry.get('descriptors', ())):
                        from .esm2 import validate_contract as validate_esm2
                        validate_esm2(entry.get('representation_contract'))
                except (ValueError, TypeError) as error:
                    reasons.append({'criterion': 'feature_names', 'actual': str(error), 'expected': 'Representação válida'})
            row = {'model_id': entry.get('model_id', ''), 'metadata': entry, 'reasons': reasons}
            if verify:
                mid = row['model_id']
                safe = isinstance(mid, str) and mid not in ('', '.', '..') and '/' not in mid and '\\' not in mid
                artifact = artifact_path((self.root / mid), 'model.joblib', verify=False) if safe else None
                try:
                    intact = artifact is not None and artifact.is_file() and file_digest(artifact) == entry.get('artifact_sha256')
                except OSError:
                    intact = False
                row['artifact_integrity'] = intact
                if not intact:
                    reasons.append({'criterion': 'artifact_integrity', 'actual': 'ausente ou SHA-256 divergente', 'expected': 'artefato íntegro'})
                if intact and stored_sklearn == runtime['scikit-learn'] and entry.get('extractor_signature') == signature and policy_valid:
                    try:
                        bundle = self.load(row['model_id'])
                        if not np.isfinite(bundle.predict(['AA', 'NA', 'NAN'])).all():
                            raise ValueError('Predições não finitas na verificação.')
                        row['load_and_inference'] = True
                    except (OSError, ValueError, TypeError, KeyError, AttributeError, EOFError) as error:
                        row['load_and_inference'] = False
                        reasons.append({'criterion': 'artifact_validation', 'actual': str(error), 'expected': 'bundle válido'})
                else:
                    row['load_and_inference'] = None
            row['compatible'] = not reasons
            rows.append(row)
        rows += invalid
        associated = [r for r in rows if r['metadata'].get('dataset_id') == dataset.config.dataset_id] if dataset is not None else rows
        compatible = [r['metadata'] for r in rows if r['compatible']]
        groups = {}
        for entry in compatible:
            groups.setdefault(entry['training_id'], []).append(entry)
        trainings = []
        for tid, members in groups.items():
            protocol = members[0].get('validation_protocol', {})
            trainings.append({'training_id': tid, 'created_at': max(m['created_at'] for m in members),
                'count': len(members), 'algorithms': sorted({m['algorithm'] for m in members}),
                'representations': sorted({m['representation'] for m in members}),
                'validation_protocol': protocol, 'evaluation_enabled': members[0].get('evaluation_enabled', True)})
        return {'catalog': str(self.root.resolve()), 'python': sys.executable, 'versions': runtime,
            'dataset_id': dataset.config.dataset_id if dataset is not None else None,
            'expected': {'dataset_fingerprint': fingerprint, 'extractor_signature': signature,
                'config': asdict(dataset.config) if dataset is not None else None,
                'transformation_contract': getattr(dataset, 'transformation_contract', {}) if dataset is not None else None},
            'dataset_fingerprint': fingerprint, 'registered': len(rows), 'associated': len(associated),
            'compatible': len(compatible), 'incompatible': len(rows) - len(compatible),
            'exclusions': dict(Counter(reason['criterion'] for row in rows for reason in row['reasons'])),
            'trainings': sorted(trainings, key=lambda t: t['created_at'], reverse=True), 'models': rows}

    @staticmethod
    def compatibility_message(report, model_ids=(), training_id=None):
        if model_ids:
            rows = {r['model_id']: r for r in report['models']}
            details = []
            for model_id in model_ids:
                row = rows.get(model_id)
                why = '; '.join(f"{r['criterion']}: registrado={r['actual']}, esperado={r['expected']}" for r in row['reasons']) if row else 'ID não cadastrado'
                if row and not why:
                    why = f"training_id: registrado={row['metadata'].get('training_id')}, esperado={training_id}"
                details.append(f'{model_id}: {why}')
            return 'Modelos ausentes ou incompatíveis: ' + ' | '.join(details)
        message = (f"Compatibilidade: {report['registered']} cadastrados, "
                   f"{report['compatible']} compatíveis. Exclusões (podem se sobrepor): {report['exclusions']}. "
                   f"Python ativo: {report['python']}; scikit-learn atual: {report['versions']['scikit-learn']}.")
        if report['exclusions'].get('sklearn_version'):
            required = sorted({str(reason['actual']) for row in report['models'] for reason in row['reasons']
                               if reason['criterion'] == 'sklearn_version'})
            message += f" Versões registradas: {', '.join(required)}. Execute com o ambiente do treinamento; não altere os bundles nem retreine somente para trocar de interpretador."
        return message

    def select(self, fingerprint: str, *, model_ids=(), default: bool = True, training_id=None, dataset=None) -> list[ModelBundle]:
        report = self.diagnose(fingerprint, dataset=dataset)
        entries = [r['metadata'] for r in report['models'] if r['compatible']]
        if training_id is not None:
            entries = [m for m in entries if m['training_id'] == training_id]
            if not entries:
                raise ValueError(f'Treinamento {training_id} sem modelos compatíveis. ' + self.compatibility_message(report))
        if model_ids:
            by_id = {m["model_id"]: m for m in entries}
            if missing := set(model_ids) - set(by_id):
                raise ValueError(self.compatibility_message(report, sorted(missing), training_id=training_id))
            selected = [by_id[i] for i in dict.fromkeys(model_ids)]
        else:
            if not entries:
                raise ValueError('Não há modelos compatíveis para esta seleção. ' + self.compatibility_message(report))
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
