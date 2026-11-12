"""Compare reduced deterministic runs from two source trees in one Python env.

Run from the repository root after installing its dependencies. The reference
tree must be a trusted checkout/archive. All outputs use a new directory.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys


def worker(source: Path, output: Path, data: Path):
    sys.path.insert(0, str(source.resolve()))
    import sagapep.artifact_names as naming
    from functools import partial
    artifact_path = naming.artifact_path
    if hasattr(naming, 'begin_artifacts'):
        naming.begin_artifacts(output, dataset=data.stem, algorithm=['BR','RF','KNN','SVM','MLP'],
            representation='AAC',stage='verificacao',run_id=output.name)
        artifact_path = partial(naming.artifact_path,write=True,verify=False)
    import pandas as pd
    from sagapep.config import DataConfig, FrameworkConfig, TrainingConfig
    from sagapep.external_validation import validate_external
    from sagapep.ga import GAConfig
    from sagapep.registry import ModelCatalog
    from sagapep.workflow import run_pipeline

    config = FrameworkConfig(data=DataConfig(path=str(data.resolve())), output=str(output),
        training=TrainingConfig(models=("BR", "RF", "KNN", "SVM", "MLP"), descriptor_sets=(("AAC",),),
            hyperparameters={"RF": {"n_estimators": 4}, "MLP": {"hidden_layer_sizes": [4], "max_iter": 2}},
            n_splits=2, n_repeats=1, seed=42), default_selection=False,
        ga=GAConfig(population_size=12, tournament_size=2, generations=3), runs=2, seed=42)
    result = run_pipeline(config, status=lambda _: None)
    experiment = result["output_dir"]
    (artifact_path(output, "experiment_path.txt")).write_text(str(experiment), encoding="utf-8")
    catalog = ModelCatalog(result["catalog"])
    predictions = {}
    for meta in catalog.entries():
        predictions[meta["config"]] = catalog.load(meta["model_id"]).predict(["AAG", "GAA", "WWS", "RFGYGYGPY"]).tolist()
    (artifact_path(output, "persisted_predictions.json")).write_text(json.dumps(predictions, sort_keys=True), encoding="utf-8")
    candidates = pd.read_csv(artifact_path(experiment, "ga_candidates.csv"), keep_default_na=False)
    # Synthetic observations exercise software contracts, not model accuracy.
    external = pd.DataFrame([dict(peptide=s, docking_score=-200. + sum(map(ord, s)) / 100.)
                             for s in sorted(candidates.peptide.unique())])
    external.to_csv(artifact_path(output, "synthetic_docking.csv"), index=False)
    protocol = artifact_path(output, "synthetic_protocol.json")
    protocol.write_text(json.dumps(dict(comparable_to_training=True, reference_definition="rank1",
        target_column="best_docking_score", objective="minimize", method="synthetic_fixture",
        scoring_function="synthetic_fixture", comparability_evidence="Synthetic test contract only; no real docking performed.")), encoding="utf-8")
    validated = validate_external(experiment, [artifact_path(output, "synthetic_docking.csv")], (output / "external"),
                                  protocol_path=protocol, status=lambda _: None)
    (artifact_path(output, "validation_path.txt")).write_text(str(validated["output_dir"]), encoding="utf-8")
    if hasattr(naming, 'begin_artifacts'):
        naming.publish_artifacts(output,dataset=data.stem,stage='verificacao')


def compare(reference: Path, candidate: Path, output: Path):
    from sagapep.artifact_names import artifact_path
    import numpy as np
    import pandas as pd

    def read(path):
        return pd.read_csv(path, keep_default_na=False, float_precision="round_trip")
    experiments = [Path((artifact_path(root, "experiment_path.txt")).read_text(encoding="utf-8")) for root in (reference, candidate)]
    identities = []
    for experiment in experiments:
        selected = read(artifact_path(experiment, "selected_surrogates.csv"))
        identities.append(dict(zip(selected.model_id, selected.training_config)))
    checks = []
    for filename in ("surrogate_cv_summary.csv", "surrogate_cv_folds.csv", "surrogate_cv_predictions.csv",
                     "ga_history.csv", "ga_evaluations.csv", "ga_final_populations.csv", "ga_candidates.csv",
                     "ga_candidates_by_model.csv", "top10_by_model.csv", "applicability_domain.csv"):
        frames = [read(artifact_path(e, filename)) for e in experiments]
        excluded = {"model_id", "seconds"}
        columns = [c for c in frames[0] if c not in excluded]
        for frame, ids in zip(frames, identities):
            frame["model_config"] = frame.model_id.map(ids)
        columns.append("model_config")
        pd.testing.assert_frame_equal(frames[0][columns], frames[1][columns], check_exact=True)
        checks.append(dict(artifact=filename, rows=len(frames[0]), equal="exact", columns=columns))
    for config, values in json.loads((artifact_path(reference, "persisted_predictions.json")).read_text()).items():
        actual = json.loads((artifact_path(candidate, "persisted_predictions.json")).read_text())[config]
        np.testing.assert_array_equal(values, actual)
    validations = [Path((artifact_path(root, "validation_path.txt")).read_text(encoding="utf-8")) for root in (reference, candidate)]
    frames = [read(artifact_path(v, "external_validation_metrics.csv")) for v in validations]
    excluded = {"model_id", "experiment_id", "undefined_metrics"}
    columns = [c for c in frames[0] if c not in excluded]
    for frame, ids in zip(frames, identities):
        frame["model_config"] = frame.model_id.map(ids)
    columns.append("model_config")
    frames = [f.sort_values("model_config").reset_index(drop=True) for f in frames]
    pd.testing.assert_frame_equal(frames[0][columns], frames[1][columns], check_exact=True)
    checks.append(dict(artifact="external_validation_metrics.csv", rows=len(frames[0]), equal="exact", columns=columns))
    (artifact_path(output, "comparison.json",write=True)).write_text(json.dumps(dict(checks=checks, persisted_predictions="exact", status="passed"), indent=2), encoding="utf-8")
    print(f"Comparação aprovada: {len(checks)} tabelas e previsões persistidas dos cinco algoritmos. Evidências: {output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference-source", type=Path)
    parser.add_argument("--candidate-source", type=Path, default=Path("src"))
    parser.add_argument("--data", type=Path, default=Path("data/base_uesb.csv"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        if not (args.worker / "sagapep").is_dir() or args.output.exists():
            parser.error("Worker exige uma árvore fonte válida e uma pasta de saída ainda inexistente.")
        worker(args.worker, args.output, args.data)
        return
    if not args.reference_source or not (args.reference_source / "sagapep").is_dir():
        parser.error("--reference-source deve indicar a pasta src de uma referência confiável.")
    if not (args.candidate_source / "sagapep").is_dir():
        parser.error("--candidate-source deve indicar uma pasta src válida.")
    args.output.mkdir(parents=True, exist_ok=False)
    roots = [args.output / "reference", args.output / "candidate"]
    for source, root in zip((args.reference_source, args.candidate_source), roots):
        subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker", str(source.resolve()),
                        "--data", str(args.data.resolve()), "--output", str(root.resolve())], check=True)
    from sagapep.artifact_names import begin_artifacts, publish_artifacts
    begin_artifacts(args.output,dataset=args.data.stem,stage='verificacao',run_id=args.output.name,
        configuration={'reference':str(args.reference_source.resolve()),'candidate':str(args.candidate_source.resolve())})
    compare(*roots, args.output)
    publish_artifacts(args.output,dataset=args.data.stem,stage='verificacao')


if __name__ == "__main__":
    main()
