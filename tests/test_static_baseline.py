"""Static baseline checkpoints, exact-sequence rankings and post-hoc validation."""
from sagapep.artifact_names import artifact_path
from io import BytesIO
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from sagapep.artifacts import file_digest
from sagapep.cli import main
from sagapep.config import DataConfig, FrameworkConfig, TrainingConfig
from sagapep.data import prepare_data
from sagapep.experiment import deduplicate_candidates, unique_peptide_ranking
from sagapep.external_import import import_poses
from sagapep.external_validation import _pose_summary, predictive_metrics, validate_external
from sagapep.ga import GAConfig, GeneticAlgorithm
from sagapep.optimization import PersistedPredictor
from sagapep.registry import MODEL_TABLE_COLUMNS, ModelBundle, ModelCatalog
from sagapep.training import train_models
from sagapep.workflow import run_pipeline

SOURCE = artifact_path(Path(__file__).resolve().parents[1], "data/base_uesb.csv")
QUIET = lambda _: None
TRAINING = TrainingConfig(models=("RF", "BR"), descriptor_sets=(("AAC",),),
    n_splits=2, n_repeats=1, hyperparameters={"RF": {"n_estimators": 3}})


class CheckpointTests(unittest.TestCase):
    def test_history_uses_persisted_metadata_in_training_order_and_survives_interrupt(self):
        for interrupt_after_save in (False, True):
            with self.subTest(after_save=interrupt_after_save), TemporaryDirectory() as tmp:
                root = Path(tmp)
                dataset = prepare_data(DataConfig(path=str(SOURCE)), (root / "datasets"), ())
                catalog = ModelCatalog((root / "models"))
                output = (root / "training")
                original = catalog.save
                ids = []
                def save(bundle):
                    if ids and not interrupt_after_save:
                        raise KeyboardInterrupt()
                    result = original(bundle)
                    ids.append(result)
                    if interrupt_after_save:
                        raise KeyboardInterrupt()
                    return result
                with patch.object(catalog, "save", side_effect=save), self.assertRaises(KeyboardInterrupt):
                    train_models(dataset, TRAINING, catalog, root, output_dir=output, status=QUIET)
                history = pd.read_csv(artifact_path(output, "trained_models.csv"), float_precision="round_trip")
                self.assertEqual(tuple(history.columns), MODEL_TABLE_COLUMNS)
                self.assertEqual(len(MODEL_TABLE_COLUMNS), 12)
                self.assertEqual(history.model_id.tolist(), ids)
                pd.testing.assert_frame_equal(history, catalog.table(ids))

    def test_pipeline_history_and_interruption_copy(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = FrameworkConfig(data=DataConfig(path=str(SOURCE)), training=TRAINING,
                output=str(root), default_selection=False, runs=1,
                ga=GAConfig(population_size=4, tournament_size=2, generations=1))
            result = run_pipeline(cfg, status=QUIET)
            history = pd.read_csv(artifact_path(result['output_dir'], "trained_models.csv"), float_precision="round_trip")
            self.assertEqual(history.algorithm.tolist(), ["RF", "BR"])
            self.assertEqual(tuple(history.columns), MODEL_TABLE_COLUMNS)
            pd.testing.assert_frame_equal(history, ModelCatalog((root / "models")).table(history.model_id))
            self.assertEqual(file_digest(artifact_path(result['output_dir'], "trained_models.csv")),
                             file_digest(artifact_path(result['output_dir'], "training/trained_models.csv")))
            def status(message):
                if message == "CV: BR_AAC":
                    raise KeyboardInterrupt()
            interrupted = (root / "interrupted")
            with self.assertRaises(KeyboardInterrupt):
                run_pipeline(cfg, output_dir=interrupted, status=status)
            self.assertEqual(pd.read_csv(artifact_path(interrupted, "trained_models.csv")).algorithm.tolist(), ["RF"])

    def test_exact_duplicates_and_equal_scores_keep_model_identity_and_stable_sequence_ties(self):
        rows = []
        for model_id, score in (("first", -2.), ("second", -3.)):
            for run in (1, 2):
                for sequence in ("GAA", "AAG", "AAG"):
                    rows.append(dict(model_id=model_id, config="same", model="RF", descriptors="AAC",
                                     peptide=sequence, run=run, predicted_score=score))
        candidates = deduplicate_candidates(pd.DataFrame(rows))
        self.assertEqual(len(candidates), 4)
        self.assertTrue(candidates.runs_found.eq(2).all())
        self.assertTrue(candidates.loc[candidates.peptide.eq("AAG"), "occurrences"].eq(4).all())
        ranking = unique_peptide_ranking(candidates)
        self.assertEqual(ranking.peptide.tolist(), ["AAG", "GAA"])
        self.assertTrue(ranking.model_id.eq("second").all())


class DockingImportTests(unittest.TestCase):
    def test_raw_out_pdb_and_archive_require_mapping(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = artifact_path(root, "arbitrary.out")
            out.write_text("rank docking_score\n1 -10\n2 -9\n", encoding="utf-8")
            pdb = artifact_path(root, "unknown.pdb")
            pdb.write_text("REMARK RANK 1\nREMARK DOCKING SCORE -7.5\nATOM ...\n", encoding="utf-8")
            archive_path = artifact_path(root, "result.tar.gz")
            content = b"rank score\n1 -8\n"
            with tarfile.open(archive_path, "w:gz") as archive:
                member = tarfile.TarInfo("job/poses.out")
                member.size = len(content)
                archive.addfile(member, BytesIO(content))
            mapping = artifact_path(root, "map.csv")
            pd.DataFrame([{"source": str(out.resolve()), "peptide": "AAG"},
                          {"source": str(pdb.resolve()), "peptide": "GAA"},
                          {"source": f"{archive_path.resolve()}!job/poses.out", "peptide": "AAA"}]).to_csv(mapping, index=False)
            with self.assertRaisesRegex(ValueError, "Mapeamento"):
                import_poses([out])
            poses, _ = import_poses([out, pdb, archive_path], mapping_path=mapping)
            self.assertEqual(len(poses), 4)
            self.assertEqual(set(poses.peptide), {"AAG", "GAA", "AAA"})
            self.assertFalse(((root / "job")).exists())
            bad = artifact_path(root, "unsafe.tar.gz")
            with tarfile.open(bad, "w:gz") as archive:
                member = tarfile.TarInfo("../outside.out")
                member.size = len(content)
                archive.addfile(member, BytesIO(content))
            with self.assertRaisesRegex(ValueError, "inseguro"):
                import_poses([bad], mapping_path=mapping)

    def test_invalid_scores_duplicates_rank_gaps_and_counts(self):
        with TemporaryDirectory() as tmp:
            path = artifact_path(Path(tmp), "poses.csv")
            for frame in (
                pd.DataFrame(dict(peptide=["AAG"], docking_score=[np.inf])),
                pd.DataFrame(dict(peptide=["AAG", "AAG"], rank=[1, 1], docking_score=[-1, -1])),
                pd.DataFrame(dict(peptide=["AAG", "AAG"], rank=[1, 3], docking_score=[-1, -2])),
                pd.DataFrame(dict(peptide=[" aag"], docking_score=[-1])),
                pd.DataFrame(dict(peptide=["AAG"], rank=[1.5], docking_score=[-1])),
            ):
                frame.to_csv(path, index=False)
                with self.subTest(frame=frame), self.assertRaises(ValueError):
                    import_poses([path])
            pd.DataFrame(dict(peptide=["AAG"], docking_score=[-1])).to_csv(path, index=False)
            with self.assertRaisesRegex(ValueError, "poses divergente"):
                import_poses([path], expected_poses=100)
            with self.assertRaises(FileNotFoundError):
                import_poses([path.with_name("absent.csv")])

    def test_id_mapping_and_100_poses(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            mapping = artifact_path(root, "mapping.csv")
            pd.DataFrame(dict(peptide_id=["job1"], peptide=["AAG"])).to_csv(mapping, index=False)
            path = artifact_path(root, "poses.csv")
            pd.DataFrame(dict(peptide_id=["job1"] * 100, rank=range(1, 101),
                              docking_score=np.arange(-100., 0.))).to_csv(path, index=False)
            poses, warnings = import_poses([path], mapping_path=mapping, expected_poses=100)
            self.assertEqual(len(poses), 100)
            self.assertEqual(warnings, [])


class ExternalMetricsTests(unittest.TestCase):
    def test_pose_reference_is_rank_one_even_when_scores_are_not_monotonic(self):
        poses = pd.DataFrame(dict(peptide=["AAG"] * 5, rank=range(1, 6),
            docking_score=[-10., -20., -5., -30., 1.], source="fixture"))
        minimum = _pose_summary(poses, "minimize").iloc[0]
        maximum = _pose_summary(poses, "maximize").iloc[0]
        self.assertEqual(minimum.observed_docking_score, -10.)
        self.assertEqual(maximum.observed_docking_score, -10.)
        self.assertEqual(minimum.best_pose_score, -30.)
        self.assertEqual(maximum.best_pose_score, 1.)
        self.assertTrue(np.isnan(minimum.top10_score_mean))
        self.assertAlmostEqual(minimum.pose_score_std, np.std(poses.docking_score, ddof=1))

    def test_metrics_and_objective_sensitive_regret_precision(self):
        observed, predicted = [-10, -20, -30], [-30, -20, -10]
        m = predictive_metrics(predicted, observed, k=2, relevance_threshold=-15)
        self.assertAlmostEqual(m["rmse"], np.sqrt(800 / 3))
        self.assertAlmostEqual(m["mae"], 40 / 3)
        self.assertEqual(m["bias"], 0)
        self.assertEqual(m["r2"], -3)
        for metric in ("pearson", "spearman", "kendall"):
            self.assertAlmostEqual(m[metric], -1)
        self.assertEqual(m["selection_regret"], 20)
        self.assertEqual(m["precision_at_k"], .5)
        m = predictive_metrics([1, 3, 2], [3, 2, 1], objective="maximize", k=2, relevance_threshold=2)
        self.assertEqual(m["selection_regret"], 1)
        self.assertEqual(m["precision_at_k"], .5)

    def test_undefined_metrics_are_nan(self):
        for predicted, observed in (([], []), ([1], [2]), ([1, 1], [2, 2])):
            m = predictive_metrics(predicted, observed)
            for metric in ("r2", "pearson", "spearman", "kendall", "precision_at_k"):
                self.assertTrue(np.isnan(m[metric]))
            self.assertTrue(m["undefined_metrics"])


class ExternalIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cfg = FrameworkConfig(data=DataConfig(path=str(SOURCE)), output=str(cls.root),
            training=TRAINING, default_selection=False, runs=2,
            ga=GAConfig(population_size=4, tournament_size=2, generations=1))
        def run(ga, **kwargs):
            seqs = ["AAG", "GAA", "AAA", "WWW"]
            values = ga._fitness(seqs)
            return pd.DataFrame(dict(peptide=seqs, predicted_score=values, length=3)), pd.DataFrame([ga._record(0, seqs, values)])
        def predict(predictor, seqs):
            for i, seq in enumerate(seqs):
                predictor.records[seq] = dict(peptide=seq, predicted_score=float(i), fitness_used=float(i) if i < 3 else 1000.,
                    length=3, nearest_feature_distance=float(i), distance_percentile_vs_training=i / 4,
                    within_applicability_domain=i < 3)
            return np.array([predictor.records[s]["fitness_used"] for s in seqs])
        with patch.object(GeneticAlgorithm, "run", new=run), patch.object(PersistedPredictor, "__call__", new=predict):
            cls.experiment = run_pipeline(cfg, status=QUIET)["output_dir"]
        cls.files = artifact_path(cls.root, "docking.csv")
        pd.DataFrame([dict(peptide=sequence, rank=rank, docking_score=offset + rank)
                      for sequence, offset in (("AAG", -10), ("GAA", -20), ("AAA", -30), ("WWW", -1000))
                      for rank in range(1, 11)]).to_csv(cls.files, index=False)
        cls.protocol = artifact_path(cls.root, "protocol.json")
        cls.protocol.write_text(json.dumps(dict(comparable_to_training=True, reference_definition="rank1",
            target_column="best_docking_score", objective="minimize", method="HPEPDOCK2",
            scoring_function="fixture_score", comparability_evidence="Synthetic fixture only; same target and reference.")), encoding="utf-8")

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_external_is_read_only_no_fit_and_separates_rejected_predictions(self):
        protected = [p for directory in (self.experiment, (self.root / "models"), (self.root / "datasets")) for p in directory.rglob("*") if p.is_file()]
        before = {p: file_digest(p) for p in protected}
        with patch("sagapep.training.fit_surrogate", side_effect=AssertionError("training")), patch.object(
                ModelBundle, "predict", side_effect=AssertionError("prediction recomputed")), patch(
                "sagapep.domain.ApplicabilityDomain.fit", side_effect=AssertionError("domain fit")):
            result = validate_external(self.experiment, [self.files], (self.root / "external"), protocol_path=self.protocol,
                expected_poses=10, k=2, relevance_threshold=-15, status=QUIET)
        self.assertEqual(before, {p: file_digest(p) for p in protected})
        output = result['output_dir']
        peptides = pd.read_csv(artifact_path(output, "external_validation_peptides.csv"))
        self.assertEqual(len(peptides), 8)  # once per model, not once per GA run
        metrics = pd.read_csv(artifact_path(output, "external_validation_metrics.csv"))
        self.assertTrue(metrics.n.eq(3).all())
        self.assertTrue(metrics.n_rejected.eq(1).all())
        rejected = peptides.loc[peptides.peptide.eq("WWW")]
        self.assertTrue(rejected.prediction_status.eq("rejected_raw_prediction").all())
        self.assertFalse(rejected.comparison_eligible.any())
        self.assertTrue(rejected.fitness_used.eq(1000).all())
        aag = peptides.loc[peptides.peptide.eq("AAG")].iloc[0]
        self.assertEqual(aag.observed_docking_score, -9)
        self.assertEqual(aag.n_poses, 10)
        self.assertEqual(aag.top5_score_mean, -7)
        self.assertEqual(aag.top10_score_mean, -4.5)
        self.assertEqual(aag.rank1_minus_top5_mean, -2)
        self.assertEqual(len(pd.read_csv(artifact_path(output, "external_validation_poses.csv"))), 40)
        self.assertEqual(len(list(((output / "figures")).glob("*.png"))), 8)
        self.assertIn("não é possível concluir degradação", result['report'].read_text(encoding="utf-8"))
        top = pd.read_csv(artifact_path(self.experiment, "top10_by_model.csv"))
        self.assertEqual(set(top.peptide), {"AAA", "AAG", "GAA"})
        final = pd.read_csv(artifact_path(self.experiment, "ga_final_populations.csv"))
        self.assertTrue(final.predicted_score.eq(final.fitness_used).all())
        outside = final.loc[final.peptide.eq("WWW")]
        self.assertTrue(outside.surrogate_predicted_score.eq(3.).all())
        self.assertTrue(outside.fitness_used.eq(1000.).all())
        self.assertFalse(outside.within_applicability_domain.any())

    def test_no_comparability_disables_metrics_and_cli_is_independent(self):
        result = validate_external(self.experiment, [self.files], (self.root / "external"), status=QUIET)
        metrics = pd.read_csv(artifact_path(result['output_dir'], "external_validation_metrics.csv"))
        self.assertTrue(metrics.rmse.isna().all())
        self.assertFalse(metrics.comparable.any())
        with patch("builtins.print"), patch("sagapep.cli.prepare_data", side_effect=AssertionError("prepare")):
            main(["validate-external", "--experiment", str(self.experiment), "--files", str(self.files),
                  "--output", str((self.root / "cli_external")), "--protocol", str(self.protocol), "--k", "2"])

    def test_unmatched_sequence_and_original_output_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "fora da pasta"):
            validate_external(self.experiment, [self.files], self.experiment / "validation", status=QUIET)
        path = artifact_path(self.root, "unmatched.csv")
        pd.DataFrame(dict(peptide=["RRRRR"], docking_score=[-10])).to_csv(path, index=False)
        with self.assertRaisesRegex(ValueError, "sem correspondência"):
            validate_external(self.experiment, [path], (self.root / "external"), status=QUIET)

    def test_model_mapping_and_scoring_provenance_are_checked(self):
        path = artifact_path(self.root, "bad_scope.csv")
        frame = pd.read_csv(self.files)
        frame["model_id"] = "unknown_model"
        frame.to_csv(path, index=False)
        with self.assertRaisesRegex(ValueError, "model_id"):
            validate_external(self.experiment, [path], (self.root / "external"), status=QUIET)
        frame = frame.drop(columns="model_id")
        frame["scoring_function"] = "different_score"
        frame.to_csv(path, index=False)
        with self.assertRaisesRegex(ValueError, "scoring_function"):
            validate_external(self.experiment, [path], (self.root / "external"), protocol_path=self.protocol, status=QUIET)

    def test_nonobject_external_protocol_is_rejected_before_creating_output(self):
        protocol = artifact_path(self.root, "invalid_protocol.json")
        protocol.write_text("[]", encoding="utf-8")
        output = (self.root / "invalid_protocol_output")
        with self.assertRaisesRegex(ValueError, "protocolo JSON deve conter um objeto"):
            validate_external(self.experiment, [self.files], output, protocol_path=protocol, status=QUIET)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
