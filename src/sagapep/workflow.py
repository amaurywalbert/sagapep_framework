"""Sequential composition of independently reusable data, training and GA modules."""
from __future__ import annotations
from .artifact_names import write_markdown

from pathlib import Path
from time import perf_counter
import shutil

from .artifacts import new_experiment, write_json
from .config import FrameworkConfig
from .data import prepare_data
from .experiment import SEQUENCE_COLUMN, TARGET_COLUMN, validate_stored_descriptors
from .optimization import optimize
from .registry import ModelCatalog
from .training import train_models
from .artifact_names import identified_run, artifact_path, begin_artifacts, link_artifact, artifact_record


@identified_run('pipeline')
def run_pipeline(config: FrameworkConfig, *, output_dir: Path | None = None,
                 evaluate: bool = True, status=print) -> dict:
    started = perf_counter()
    root = Path(config.output)
    output = output_dir or new_experiment(root, "pipeline")
    if output_dir is not None:
        output.mkdir(parents=True, exist_ok=False)
    begin_artifacts(output, dataset=config.data.dataset_id, stage='pipeline', algorithm=config.training.models,
                    representation=['+'.join(ds) for ds in config.training.descriptor_sets], run_id=output.name,
                    configuration=config.as_dict())
    write_json(artifact_path(output, "framework_configuration.json", write=True, verify=False), config.as_dict())
    dataset = prepare_data(config.data, (root / "datasets"), config.training.descriptor_sets,
                           **({'esm2_options': config.training.esm2_options} if config.training.esm2_options else {}))
    prepared_seconds = perf_counter() - started
    link_artifact(output, 'data_audit.csv', artifact_path(dataset.directory, 'data_audit.csv'))
    if (config.data.sequence_column == SEQUENCE_COLUMN and config.data.target_column == TARGET_COLUMN
            and Path(config.data.path).stem == "base_uesb"):
        legacy_frame = dataset.frame.rename(columns={"sequence": SEQUENCE_COLUMN, "target": TARGET_COLUMN})
        validate_stored_descriptors(legacy_frame, (Path(config.data.path).parent / "processed")).to_csv(artifact_path(output, "descriptor_validation.csv", write=True, verify=False), index=False)
    catalog = ModelCatalog((root / "models"))
    training_started = perf_counter()
    try:
        trained = train_models(dataset, config.training, catalog, root, output_dir=(output / "training"), status=status, evaluate=evaluate,
                               artifact_run_id=output.name)
    finally:
        history_path = artifact_path((output / "training"), "trained_models.csv", write=True, verify=False)
        if history_path.exists():
            link_artifact(output, 'trained_models.csv', history_path)
    training_seconds = perf_counter() - training_started
    model_ids = config.model_ids
    if not model_ids:
        if config.default_selection and evaluate:
            # Select only from this training run, even if another grid is written concurrently.
            trained_entries = [m for m in catalog.entries() if m["model_id"] in set(trained["model_ids"])]
            chosen = []
            for category in ("simple", "hybrid"):
                ranked = sorted((m for m in trained_entries if m["category"] == category), key=lambda m: (m["rmse_mean"], m["rmse_std"], m["config"]))[:2]
                if len(ranked) < 2:
                    raise ValueError("Seleção padrão exige dois modelos simples e dois híbridos. Use default_selection=false para executar uma grade personalizada.")
                chosen.extend(m["model_id"] for m in ranked)
            model_ids = tuple(chosen)
        else:
            model_ids = tuple(trained["model_ids"])
    result = optimize(dataset, catalog, root, model_ids=model_ids, ga_config=config.ga,
                      runs=config.runs, seed=config.seed, output_dir=output, status=status,
                      artifact_run_id=output.name,
                      **({'esm2_options': config.training.esm2_options} if config.training.esm2_options else {}))
    for artifact in ((output / "training")).glob("*.csv"):
        record = artifact_record(artifact)
        link_artifact(output, record['role'] if record else artifact.name, artifact)
    timing = {"preparation_seconds": prepared_seconds, "training_seconds": training_seconds,
              "pipeline_seconds": perf_counter() - started}
    write_json(artifact_path(output, "pipeline_timing.json", write=True, verify=False), timing)
    appendix = ("\n\n## Tempo total do pipeline\n\n"
        f"Preparação: {prepared_seconds:.2f} s; treinamento/avaliação: {training_seconds:.2f} s; "
        f"pipeline completo: {timing['pipeline_seconds']:.2f} s.\n\n"
        "[Relatório de treinamento e diagnósticos](training/training_report.md). "
        "Os tempos em experiment.json correspondem à otimização e suas figuras.\n")
    for filename in ("experiment_report.md", "scientific_interpretation.md"):
        path = artifact_path(output, filename, write=True, verify=False)
        write_markdown(path, path.read_text(encoding="utf-8") + appendix)
    return {**result, "training_report": trained["report"], "dataset": dataset.directory, "catalog": catalog.root}
