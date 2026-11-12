"""Explicit unvalidated smoke path kept for compatibility with --skip-cv."""
from .artifact_names import artifact_path, begin_artifacts
from pathlib import Path

from .config import DataConfig, TrainingConfig
from .data import prepare_data
from .experiment import SMOKE_CONFIGURATIONS, validate_stored_descriptors, load_data
from .optimization import optimize
from .registry import ModelCatalog
from .training import train_models


def run_smoke(data_path, output_dir, *, runs, seed, ga_config):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=False)
    begin_artifacts(output_dir, dataset=Path(data_path).stem, stage='pipeline',
                    algorithm=[c.model for c in SMOKE_CONFIGURATIONS],
                    representation=['+'.join(c.descriptors) for c in SMOKE_CONFIGURATIONS], run_id=output_dir.name)
    dataset = prepare_data(DataConfig(path=str(data_path)), (output_dir / "datasets"), ())
    catalog = ModelCatalog((output_dir / "models"))
    ids = []
    for config in SMOKE_CONFIGURATIONS:
        trained = train_models(dataset, TrainingConfig(models=(config.model,), descriptor_sets=(config.descriptors,), seed=seed),
            catalog, (output_dir / "training"), evaluate=False)
        ids.extend(trained["model_ids"])
    validate_stored_descriptors(load_data(data_path), (Path(data_path).parent / "processed")).to_csv(artifact_path(output_dir, "descriptor_validation.csv", write=True, verify=False), index=False)
    return optimize(dataset, catalog, output_dir, model_ids=ids, ga_config=ga_config,
                    runs=runs, seed=seed, output_dir=output_dir)
