"""Integration and scientific-contract checks for the three reusable modules."""
from sagapep.artifact_names import artifact_path
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from sagapep.cli import main
from sagapep.config import ALL_DESCRIPTORS, DataConfig, FrameworkConfig, TrainingConfig
from sagapep.data import PreparedDataset, prepare_data
from sagapep.descriptors import canonical_descriptors, feature_names, transform_sequences
from sagapep.domain import DomainConstrainedPredictor
from sagapep.experiment import validate_stored_descriptors
from sagapep.ga import GAConfig, GeneticAlgorithm
from sagapep.optimization import PersistedPredictor, optimize
from sagapep.registry import ModelCatalog
from sagapep.surrogates import LegacyFeatureNormalizer, SurrogateConfig, configuration_seed, fit_surrogate
from sagapep.training import train_models
from sagapep.workflow import run_pipeline

ROOT = Path(__file__).resolve().parents[1]
SOURCE = artifact_path(ROOT, "data/base_uesb.csv")
QUIET = lambda _: None


class DataModuleTests(unittest.TestCase):
    def test_original_csv_features_match_all_eight_available_reference_matrices(self):
        with TemporaryDirectory() as temp:
            data = prepare_data(DataConfig(path=str(SOURCE)), Path(temp))
            legacy = data.frame.rename(columns={"sequence": "peptide_fasta_sequence", "target": "best_docking_score"})
            checks = validate_stored_descriptors(legacy, ROOT / "data/processed")
            self.assertEqual(len(checks), 8)
            self.assertTrue(checks.status.eq("ok").all(), checks.to_string())
            for descriptor in ALL_DESCRIPTORS:
                actual = data.features((descriptor,))
                self.assertEqual(actual.shape, (295, len(feature_names((descriptor,)))))
            # Cache hits must not compute descriptors again or change output files.
            stamps = {p: p.stat().st_mtime_ns for p in data.directory.glob("*.csv")}
            with patch("sagapep.data.transform_sequences", side_effect=AssertionError("cache miss")):
                again = prepare_data(DataConfig(path=str(SOURCE)), Path(temp))
                np.testing.assert_array_equal(again.features(("AAC",)), transform_sequences(data.frame.sequence, ("AAC",)))
            self.assertEqual(stamps, {p: p.stat().st_mtime_ns for p in data.directory.glob("*.csv")})

    def test_cleaning_audits_missing_invalid_duplicates_and_conflicting_targets(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            path = artifact_path(root, "input.csv")
            pd.DataFrame({"seq": [" acd ", "ACD", None, "AX", "GGA", "GGA", "WWW", "KLM"],
                          "affinity": [1, 1, 2, 3, 4, 5, np.inf, 7]}).to_csv(path, index=False)
            config = DataConfig(path=str(path), dataset_id="targetB", sequence_column="seq", target_column="affinity", objective="maximize", conflict_policy="drop")
            data = prepare_data(config, (root / "cache"), (("AAC",),))
            self.assertEqual(data.frame.sequence.tolist(), ["ACD", "KLM"])
            log = pd.read_csv(artifact_path(data.directory, "validation_log.csv"))
            for reason in ("trim_and_uppercase", "duplicate_sequence_and_target", "missing_sequence", "invalid_sequence", "conflicting_targets", "invalid_target"):
                self.assertTrue(log.reason.str.contains(reason).any(), reason)
            with self.assertRaisesRegex(ValueError, "Inconsistências"):
                prepare_data(replace(config, conflict_policy="error"), (root / "cache"), ())
            with self.assertRaisesRegex(ValueError, "Inconsistências"):
                prepare_data(replace(config, invalid_policy="error"), (root / "cache"), ())
            changed = replace(config, objective="minimize")
            self.assertNotEqual(data.fingerprint, prepare_data(changed, (root / "cache"), ()).fingerprint)
            csv = next(data.directory.glob("*__AAC__cache_descritores__*.csv"))
            csv.write_text("tampered", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Cache"):
                data.features(("AAC",))

    def test_invalid_descriptor_configuration_fails_before_inference(self):
        for invalid in (("AAC:2",), ("CKSNAP:0",), ("CKSAAGP:6",), ("AAC", "AAC"), ()):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                canonical_descriptors(invalid)


class ModelModuleTests(unittest.TestCase):
    def test_all_algorithms_persist_exact_predictions_and_final_models(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            dataset = prepare_data(DataConfig(path=str(SOURCE)), (root / "datasets"), ())
            config = TrainingConfig(models=("BR", "RF", "KNN", "SVM", "MLP"), descriptor_sets=(("AAC",),),
                hyperparameters={"RF": {"n_estimators": 4}, "MLP": {"hidden_layer_sizes": [4], "max_iter": 2}},
                n_splits=2, n_repeats=1, test_fraction=.2, seed=17)
            catalog = ModelCatalog((root / "models"))
            saved = []
            original_save = catalog.save
            def save(bundle):
                saved.append((bundle.metadata["model_id"], bundle.predict(["ACD", "WWA", "RFGYGYGPY"])))
                return original_save(bundle)
            with patch.object(catalog, "save", side_effect=save):
                result = train_models(dataset, config, catalog, root, status=QUIET)
            self.assertEqual(len(catalog.table()), 5)
            for model_id, expected in saved:
                bundle = catalog.load(model_id)
                np.testing.assert_array_equal(expected, bundle.predict(["ACD", "WWA", "RFGYGYGPY"]))
                self.assertEqual(bundle.metadata["final_fit_rows"], 295)
                self.assertEqual(bundle.metadata["test_rows"], 59)
                self.assertIn("test_rmse", bundle.metadata["test_metrics"])
                self.assertEqual(bundle.metadata["selection_metric"], "rmse_mean_validation")
                bundle.metadata["feature_names"] = list(reversed(bundle.metadata["feature_names"]))
                with self.assertRaisesRegex(ValueError, "atributos"):
                    bundle.predict(["ACD"])
            protocol = json.loads((artifact_path(result["output_dir"], "training_configuration.json")).read_text(encoding="utf-8"))
            predictions = pd.read_csv(artifact_path(result["output_dir"], "surrogate_cv_predictions.csv"))
            self.assertFalse(set(predictions.row) & set(protocol["test_rows"]))
            self.assertTrue((artifact_path(result["output_dir"], "figures/validation_predictions_residuals.png")).exists())

    def test_normalizer_fits_only_fold_training_then_final_data(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            data = prepare_data(DataConfig(path=str(SOURCE)), (root / "data"), ())
            sizes = []
            original = LegacyFeatureNormalizer.fit
            def fit(normalizer, X, y=None):
                sizes.append(len(X))
                return original(normalizer, X, y)
            with patch.object(LegacyFeatureNormalizer, "fit", new=fit):
                train_models(data, TrainingConfig(models=("BR",), descriptor_sets=(("AAC",),),
                    n_splits=2, n_repeats=1, test_fraction=.2), ModelCatalog((root / "models")), root, status=QUIET)
            self.assertEqual(sizes, [118, 118, 236, 295])

    def test_default_selection_uses_validation_not_test_and_rejects_incompatibility(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            data = prepare_data(DataConfig(path=str(SOURCE)), (root / "data"), ())
            config = TrainingConfig(models=("BR",), descriptor_sets=(("AAC",), ("AAL",), ("AAC", "AAL"), ("AAC", "CKSAAGP:1")), n_splits=2, n_repeats=1, test_fraction=.2)
            catalog = ModelCatalog((root / "models"))
            train_models(data, config, catalog, root, status=QUIET)
            selected = catalog.select(data.fingerprint)
            self.assertEqual([b.metadata["category"] for b in selected], ["simple", "simple", "hybrid", "hybrid"])
            for group in (selected[:2], selected[2:]):
                self.assertLessEqual(group[0].metadata["rmse_mean"], group[1].metadata["rmse_mean"])
            entries = catalog.entries()
            # Reverse holdout scores in metadata: selection order must remain based on validation.
            modified = [{**m, "test_metrics": {"test_rmse": -m["rmse_mean"]}} for m in entries]
            with patch.object(catalog, "entries", return_value=modified):
                self.assertEqual([b.metadata["model_id"] for b in selected], [b.metadata["model_id"] for b in catalog.select(data.fingerprint)])
            with self.assertRaisesRegex(ValueError, "Não há modelos"):
                catalog.select("another_dataset")
            with self.assertRaisesRegex(ValueError, "incompatíveis"):
                catalog.select("another_dataset", model_ids=[entries[0]["model_id"]])


class OptimizationModuleTests(unittest.TestCase):
    def test_loaded_ga_matches_original_guard_and_seeded_trajectory(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            data = prepare_data(DataConfig(path=str(SOURCE)), (root / "datasets"), ())
            config = SurrogateConfig("BR_AAL", "BR", ("AAL",))
            X = data.features(config.descriptors)
            y = data.frame.target.to_numpy(float)
            legacy_model = fit_surrogate(X, y, config, random_state=configuration_seed(19, config, purpose="model"))
            predictor = DomainConstrainedPredictor(legacy_model, config.descriptors, X, y)
            ga_config = GAConfig(population_size=8, tournament_size=2, generations=2, max_peptide_size=4)
            legacy = GeneticAlgorithm(ga_config, predictor, seed=configuration_seed(19, config, purpose="ga", run=1))
            final, history = legacy.run()
            # Baseline observed before this refactor, same original seed and operators.
            self.assertEqual(final.peptide.iloc[0], "WWS")
            self.assertAlmostEqual(final.predicted_score.iloc[0], -180.7655, places=4)
            catalog = ModelCatalog((root / "models"))
            trained = train_models(data, TrainingConfig(models=("BR",), descriptor_sets=(("AAL",),),
                seed=19, n_splits=2, n_repeats=1), catalog, root, status=QUIET)
            with patch("sagapep.training.fit_surrogate", side_effect=AssertionError("No training during GA")), patch("sagapep.domain.ApplicabilityDomain.fit", side_effect=AssertionError("No domain refit")):
                first = optimize(data, catalog, root, model_ids=trained["model_ids"], ga_config=ga_config, seed=19, runs=1, status=QUIET)
                second = optimize(data, catalog, root, model_ids=trained["model_ids"], ga_config=ga_config, seed=19, runs=1, status=QUIET)
            new_history = pd.read_csv(artifact_path(first["output_dir"], "ga_history.csv"))
            np.testing.assert_allclose(history.best_fitness, new_history.best_fitness, rtol=0, atol=2e-12)
            for artifact in ("ga_history.csv", "ga_candidates.csv", "ga_evaluations.csv", "top10_by_model.csv"):
                pd.testing.assert_frame_equal(pd.read_csv(artifact_path(first["output_dir"], artifact)), pd.read_csv(artifact_path(second["output_dir"], artifact)))
            self.assertNotEqual(first["output_dir"], second["output_dir"])

    def test_maximization_top10_uses_all_evaluations_and_preserves_distinct_sequences(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            dataset = prepare_data(DataConfig(path=str(SOURCE), dataset_id="max_target", objective="maximize"), (root / "datasets"), ())
            catalog = ModelCatalog((root / "models"))
            trained = train_models(dataset, TrainingConfig(models=("BR",), descriptor_sets=(("AAC",),),
                n_splits=2, n_repeats=1), catalog, root, status=QUIET)
            def run(ga, **_kwargs):
                # More than ten distinct profiles; final population intentionally omits the best.
                sequences = ["AAG", "GAA", *[aa * 3 for aa in "CDEFGHIKLMNPQRSTVWY"]]
                scores = ga._fitness(sequences)
                final = pd.DataFrame({"peptide": sequences[:2], "predicted_score": scores[:2], "length": [3, 3]})
                return final, pd.DataFrame([ga._record(0, sequences, scores)])
            def predict(predictor, seqs):
                for i, seq in enumerate(seqs):
                    predictor.records[seq] = {"peptide": seq, "predicted_score": float(i if i > 1 else 0),
                        "fitness_used": float(i if i > 1 else 0), "length": len(seq), "nearest_feature_distance": 0.,
                        "distance_percentile_vs_training": 0., "within_applicability_domain": True}
                return np.array([predictor.records[s]["fitness_used"] for s in seqs])
            with patch.object(GeneticAlgorithm, "run", new=run), patch.object(PersistedPredictor, "__call__", new=predict):
                result = optimize(dataset, catalog, root, model_ids=trained["model_ids"], runs=1, status=QUIET)
            top = pd.read_csv(artifact_path(result["output_dir"], "top10_by_model.csv"))
            self.assertEqual(len(top), 10)
            self.assertTrue(top.predicted_score.is_monotonic_decreasing)
            self.assertEqual(top.peptide.iloc[0], "YYY")
            all_candidates = pd.read_csv(artifact_path(result["output_dir"], "ga_candidates_by_model.csv"))
            self.assertEqual(len(all_candidates), 21)
            self.assertEqual(len(all_candidates.loc[all_candidates.peptide.isin(["AAG", "GAA"])]), 2)
            self.assertFalse(all_candidates.peptide.duplicated().any())
            self.assertTrue(top.score_origin.eq("surrogate_prediction").all())
            self.assertIn("Top 10 por modelo", result["report"].read_text(encoding="utf-8"))
            self.assertEqual(len(list(((result["output_dir"] / "figures")).glob("*.png"))), 4)

    def test_maximization_and_stopping_are_reproducible(self):
        cfg = GAConfig(population_size=10, tournament_size=2, generations=8, objective="maximize", patience=2)
        score = lambda seqs: np.array([s.count("W") for s in seqs], dtype=float)
        first = GeneticAlgorithm(cfg, score, seed=3)
        final, history = first.run()
        second = GeneticAlgorithm(cfg, score, seed=3)
        other, other_history = second.run()
        pd.testing.assert_frame_equal(final, other)
        pd.testing.assert_frame_equal(history, other_history)
        self.assertTrue(history.best_fitness.is_monotonic_increasing)
        self.assertIn(first.stop_reason, {"patience", "max_generations"})
        ga = GeneticAlgorithm(replace(cfg, target_fitness=0), score, seed=3)
        _, hist = ga.run()
        self.assertEqual(len(hist), 1)
        self.assertEqual(ga.stop_reason, "target_fitness")

    def test_two_member_population_still_selects_distinct_parents(self):
        ga = GeneticAlgorithm(GAConfig(population_size=2, tournament_size=2, generations=1),
                              lambda s: np.zeros(len(s)), seed=1)
        self.assertEqual(set(ga._select_parents(["AA", "CC"], np.array([0., 1.]))), {"AA", "CC"})

    def test_no_eligible_candidate_still_produces_explicit_empty_rankings(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            data = prepare_data(DataConfig(path=str(SOURCE)), (root / "datasets"), ())
            catalog = ModelCatalog((root / "models"))
            trained = train_models(data, TrainingConfig(models=("BR",), descriptor_sets=(("AAC",),),
                n_splits=2, n_repeats=1), catalog, root, status=QUIET)
            with patch("sagapep.domain.ApplicabilityDomain.distances", side_effect=lambda X: np.full(len(X), 1e12)):
                result = optimize(data, catalog, root, model_ids=trained["model_ids"],
                    ga_config=GAConfig(population_size=4, tournament_size=2, generations=1), runs=1, status=QUIET)
            self.assertTrue(pd.read_csv(artifact_path(result["output_dir"], "top10_by_model.csv")).empty)
            self.assertTrue(pd.read_csv(artifact_path(result["output_dir"], "ga_candidates.csv")).empty)
            self.assertIn("Nenhum candidato elegível", result["report"].read_text(encoding="utf-8"))

    def test_pipeline_default_categories_and_alternative_cli(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            cfg = FrameworkConfig(data=DataConfig(path=str(SOURCE)), output=str(root),
                training=TrainingConfig(models=("BR",), n_splits=2, n_repeats=1),
                ga=GAConfig(population_size=8, tournament_size=2, generations=1), runs=1)
            result = run_pipeline(cfg, status=QUIET)
            selected = pd.read_csv(result["selected_surrogates"])
            self.assertEqual(selected.category.tolist(), ["simple", "simple", "hybrid", "hybrid"])
            summary = pd.read_csv(artifact_path(result["output_dir"], "surrogate_cv_summary.csv"))
            for category in ("simple", "hybrid"):
                self.assertEqual(selected.loc[selected.category.eq(category), "training_config"].tolist(),
                    summary.loc[summary.category.eq(category)].sort_values(["rmse_mean", "rmse_std", "config"]).head(2).config.tolist())
            with patch("builtins.print"):
                main(["models", "--output", str(root)])
                main(["ga", "--prepared", str(result["dataset"]), "--output", str(root),
                      "--model-ids", selected.model_id.iloc[0], "--runs", "1", "--generations", "1", "--population-size", "6"])
            with self.assertRaises(FileExistsError):
                run_pipeline(cfg, output_dir=result["output_dir"], status=QUIET)


if __name__ == "__main__":
    unittest.main()
