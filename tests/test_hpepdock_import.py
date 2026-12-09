"""Native HPEPDOCK packages: audited reference plus small synthetic fixtures."""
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
from sagapep.external_import import import_poses
from sagapep.external_validation import _pose_summary, validate_external
from sagapep.registry import ModelBundle

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "examples/hpepdock/BR_AAL.tar.gz"
FIXTURE = (ROOT / "tests/fixtures/hpepdock/native.out").read_text(encoding="utf-8")


def package(path, content=FIXTURE, *, job="job1", alternate=None, extras=None):
    files = {f"{job}/hpepdock_{job}.out": alternate if alternate is not None else content,
             f"{job}/hpepdock_all.out": content,
             f"{job}/model_1.pdb": "unscored structure, never a new observation",
             f"{job}/hpepdock_all.pdb": "multiple structures",
             f"{job}/hpepdock_all.fasta": ">peptide_1\nPYRYFRYFPF\n"}
    files.update(extras or {})
    with tarfile.open(path, "w:gz") as archive:
        for name, content in files.items():
            data = content.encode("utf-8")
            member = tarfile.TarInfo(name)
            member.size = len(data)
            archive.addfile(member, BytesIO(data))
    return path


def reference_csv(path):
    """Independent conversion of the five source columns, without importer reuse."""
    with tarfile.open(REFERENCE, "r:gz") as archive:
        member = next(m for m in archive if m.name.endswith("/hpepdock_all.out"))
        with archive.extractfile(member) as stream:
            raw = pd.read_csv(stream, sep=r"\s+", header=None, names=["hpepdock_peptide_id", "rank", "ligand_file", "docking_score", "peptide"])
    raw["method"] = "HPEPDOCK"
    raw["scoring_function"] = "ITScore"
    raw.to_csv(path, index=False)
    return raw


class NativeImportTests(unittest.TestCase):
    def test_real_package_has_ten_sequences_and_one_thousand_poses(self):
        before = file_digest(REFERENCE)
        poses, notices = import_poses([REFERENCE], expected_poses=100)
        self.assertEqual(len(poses), 1000)
        self.assertEqual(poses.peptide.nunique(), 10)
        self.assertTrue(poses.groupby("peptide").size().eq(100).all())
        for _, group in poses.groupby("peptide"):
            self.assertEqual(group['rank'].tolist(), list(range(1, 101)))
        rank1 = poses.loc[poses['rank'].eq(1)].set_index("peptide").docking_score
        self.assertEqual(rank1["PYRYFRYFPF"], -242.056)
        self.assertEqual(rank1["PYRYFRYFGF"], -251.078)
        self.assertTrue(poses.source.str.endswith("hpepdock_all.out").all())
        self.assertTrue(poses.method.eq("HPEPDOCK").all())
        self.assertTrue(poses.scoring_function.eq("ITScore").all())
        self.assertEqual(set(poses.job_id), {"6ad6b2794b3d6"})
        self.assertNotIn("model_id", poses)
        audit = poses.attrs['import_audit'][-1]
        self.assertEqual(len(audit['redundant_score_files']), 1)
        self.assertEqual(len(audit['ignored_files']), 103)
        self.assertEqual(audit['poses'], 1000)
        self.assertTrue(notices)
        self.assertEqual(before, file_digest(REFERENCE))

    def test_reference_matches_independently_converted_csv(self):
        with TemporaryDirectory() as tmp:
            csv = artifact_path(Path(tmp), "audited.csv")
            reference_csv(csv)
            native, _ = import_poses([REFERENCE], expected_poses=100)
            converted, _ = import_poses([csv], expected_poses=100)
            columns = ["peptide", "rank", "docking_score", "hpepdock_peptide_id", "ligand_file", "method", "scoring_function"]
            pd.testing.assert_frame_equal(native[columns].reset_index(drop=True), converted[columns].reset_index(drop=True), check_exact=True)
            pd.testing.assert_frame_equal(_pose_summary(native, "minimize").drop(columns="docking_sources"),
                                          _pose_summary(converted, "minimize").drop(columns="docking_sources"), check_exact=True)

    def test_native_out_and_download_suffix_do_not_require_mapping(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = artifact_path(root, "arbitrary.out")
            out.write_text(FIXTURE, encoding="utf-8")
            native, _ = import_poses([out], expected_poses=3)
            packed, _ = import_poses([package(artifact_path(root, "BR_AAL.tar(1).gz"))], expected_poses=3)
            columns = ["peptide", "rank", "docking_score"]
            pd.testing.assert_frame_equal(native[columns].reset_index(drop=True), packed[columns].reset_index(drop=True))
            self.assertFalse(((root / "job1")).exists())
            self.assertEqual(_pose_summary(packed, "minimize").iloc[0].observed_docking_score, -251.078)

    def test_redundant_tables_allow_spacing_and_row_order_but_reject_conflicts(self):
        with TemporaryDirectory() as tmp:
            path = artifact_path(Path(tmp), "out.tar.gz")
            reordered = "\n".join("\t".join(line.split()) for line in reversed(FIXTURE.splitlines()))
            poses, _ = import_poses([package(path, alternate=reordered)], expected_poses=3)
            self.assertEqual(len(poses), 6)
            for alternate in (FIXTURE.replace("-242.056", "-242.057"), "\n".join(FIXTURE.splitlines()[:-1])):
                with self.subTest(alternate=alternate), self.assertRaisesRegex(ValueError, "divergentes"):
                    import_poses([package(path, alternate=alternate)], expected_poses=3)

    def test_multiple_jobs_require_nonoverlapping_sequences(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            one = package(artifact_path(root, "first.tar.gz"))
            two = package(artifact_path(root, "second.tar.gz"), FIXTURE.replace("PYRYFRYFPF", "AAG").replace("PYRYFRYFGF", "GAA"), job="job2")
            poses, _ = import_poses([one, two], expected_poses=3)
            self.assertEqual(len(poses), 12)
            self.assertEqual(set(poses.job_id), {"job1", "job2"})
            for content in (FIXTURE, FIXTURE.replace("-242.056", "-200.0")):
                package(two, content, job="job2")
                with self.subTest(content=content), self.assertRaisesRegex(ValueError, "entre jobs"):
                    import_poses([one, two], expected_poses=3)

    def test_native_bad_records_are_rejected(self):
        variations = (
            FIXTURE.replace("1 1 peptide_1.pdb -242.056 PYRYFRYFPF", "1 1 peptide_1.pdb -242.056"),
            FIXTURE.replace("1 2 peptide_1.pdb", "1 4 peptide_1.pdb"),
            FIXTURE.replace("1 2 peptide_1.pdb -239.555 PYRYFRYFPF", "1 2 peptide_1.pdb -239.555 AAG"),
            FIXTURE.replace("-242.056", "nan"), FIXTURE.replace("-242.056", "1e999"),
            FIXTURE.replace("peptide_1.pdb", "peptide_9.pdb"),
            FIXTURE.replace("1 1 peptide_1.pdb", "0 1 peptide_1.pdb"),
            FIXTURE.replace("1 1 peptide_1.pdb", "1 1.5 peptide_1.pdb"),
            FIXTURE.replace("PYRYFRYFPF", "PYRXFRYFPF"),
            FIXTURE + FIXTURE.splitlines()[0] + "\n",
        )
        with TemporaryDirectory() as tmp:
            path = artifact_path(Path(tmp), "bad.out")
            for content in variations:
                path.write_text(content, encoding="utf-8")
                with self.subTest(content=content), self.assertRaises(ValueError):
                    import_poses([path])
            path.write_text(FIXTURE, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "poses divergente"):
                import_poses([path], expected_poses=100)

    def test_same_job_identity_conflicts_across_packages(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            one = package(artifact_path(root, "one.tar.gz"))
            two = package(artifact_path(root, "two.tar.gz"), FIXTURE.replace("PYRYFRYFPF", "AAG").replace("PYRYFRYFGF", "GAA"))
            with self.assertRaisesRegex(ValueError, "divergente entre arquivos"):
                import_poses([one, two], expected_poses=3)

    def test_native_archive_without_all_out_uses_explicit_sequences(self):
        with TemporaryDirectory() as tmp:
            path = artifact_path(Path(tmp), "job.tar.gz")
            with tarfile.open(path, "w:gz") as archive:
                data = FIXTURE.encode("utf-8")
                member = tarfile.TarInfo("job1/hpepdock_job1.out")
                member.size = len(data)
                archive.addfile(member, BytesIO(data))
            poses, _ = import_poses([path], expected_poses=3)
            self.assertEqual(len(poses), 6)
            self.assertTrue(poses.source.str.endswith("hpepdock_job1.out").all())

    def test_malformed_archives_unsafe_paths_and_limits(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = artifact_path(root, "bad.tar.gz")
            for data in (b"not a gzip archive", package(artifact_path(root, "good.tar.gz")).read_bytes()[:-8]):
                path.write_bytes(data)
                with self.subTest(data_size=len(data)), self.assertRaisesRegex(ValueError, "malformado"):
                    import_poses([path])
            for name in ("../escape.pdb", "/absolute.pdb", "job1/../escape.pdb", "C:/escape.pdb", "job1\\escape.pdb"):
                package(path, extras={name: "untrusted"})
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "inseguro"):
                    import_poses([path])
            package(path)
            with patch("sagapep.external_import.MAX_MEMBER_BYTES", 1), self.assertRaisesRegex(ValueError, "limite"):
                import_poses([path])
            with tarfile.open(path, "w:gz") as archive:
                member = tarfile.TarInfo("link")
                member.type = tarfile.SYMTYPE
                member.linkname = "/tmp/untrusted"
                archive.addfile(member)
            with self.assertRaisesRegex(ValueError, "inseguro"):
                import_poses([path])


class NativeValidationTests(unittest.TestCase):
    def test_native_archive_preserves_metrics_figures_and_recorded_predictions(self):
        # Minimal trusted frozen bundle/experiment; no training or GA is invoked.
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment = (root / "experiment")
            experiment.mkdir()
            poses = reference_csv(artifact_path(root, "audited.csv"))
            sequences = poses.peptide.drop_duplicates().tolist()
            meta = dict(experiment_id="experiment_fixture", dataset_fingerprint="fixture_hash",
                        model_ids=["frozen_model"], dataset=dict(objective="minimize", target_column="best_docking_score"))
            (artifact_path(experiment, "experiment.json")).write_text(json.dumps(meta), encoding="utf-8")
            pd.DataFrame(dict(model_id=["frozen_model"])).to_csv(artifact_path(experiment, "selected_surrogates.csv"), index=False)
            pd.DataFrame([dict(model_id="frozen_model", peptide=s, run=1, predicted_score=-240. + i,
                fitness_used=-240. + i if i < 9 else 1000., within_applicability_domain=i < 9,
                nearest_feature_distance=float(i), distance_percentile_vs_training=i / 10)
                for i, s in enumerate(sequences)]).to_csv(artifact_path(experiment, "ga_evaluations.csv"), index=False)
            pd.DataFrame(dict(model_id=["frozen_model"], run=[1], generation=[0], best_peptide=[sequences[0]])).to_csv(artifact_path(experiment, "ga_history.csv"), index=False)
            pd.DataFrame(dict(model_id=["frozen_model"], nearest_feature_distance_threshold=[8.5], threshold_percentile=[95.])).to_csv(artifact_path(experiment, "applicability_domain.csv"), index=False)
            protocol = artifact_path(root, "protocol.json")
            protocol.write_text(json.dumps(dict(comparable_to_training=True, reference_definition="rank1", target_column="best_docking_score",
                objective="minimize", method="HPEPDOCK", scoring_function="ITScore", comparability_evidence="Synthetic test contract; not a claim about the original training protocol.")), encoding="utf-8")
            model_directory = (root / "models/frozen_model")
            model_directory.mkdir(parents=True)
            for name in ("metadata.json", "model.joblib"):
                (artifact_path(model_directory, name)).write_text("fixture only; load is mocked", encoding="utf-8")
            training, data = (root / "training"), (root / "dataset")
            training.mkdir()
            data.mkdir()
            bundle_meta = dict(model_id="frozen_model", dataset_id="fixture_dataset", dataset_fingerprint="fixture_hash",
                target_column="best_docking_score", objective="minimize", algorithm="BR", representation="AAL", training_id="fixture_training",
                rmse_mean=10., training_artifacts=str(training), dataset_artifacts=str(data))
            bundle = ModelBundle(None, None, bundle_meta, None, tuple(sequences), np.array([-200., -240.]))
            before = {p: file_digest(p) for p in root.rglob("*") if p.is_file()}
            results = []
            with patch("sagapep.registry.ModelCatalog.load", return_value=bundle), patch.object(ModelBundle, "predict", side_effect=AssertionError("new prediction")), patch(
                "sagapep.training.fit_surrogate", side_effect=AssertionError("training")), patch("sagapep.domain.ApplicabilityDomain.fit", side_effect=AssertionError("domain fit")):
                for supplied, explicit in ((REFERENCE, experiment), (artifact_path(root, "audited.csv"), experiment), (REFERENCE, None)):
                    result = validate_external(explicit, [supplied], (root / "validation"), protocol_path=protocol, search_root=root,
                        expected_poses=100, k=3, relevance_threshold=-240., status=lambda _: None)
                    results.append(result)
                with patch("builtins.print"):
                    main(["validate-external", "--experiment", str(experiment), "--files", str(REFERENCE),
                          "--expected-poses", "100", "--output", str((root / "cli_validation"))])
            self.assertEqual(before, {p: file_digest(p) for p in before})
            frames = [pd.read_csv(artifact_path(r['output_dir'], "external_validation_metrics.csv"), float_precision="round_trip") for r in results]
            for frame in frames[1:]:
                pd.testing.assert_frame_equal(frames[0], frame, check_exact=True)
            self.assertEqual(frames[0].n.iloc[0], 9)
            self.assertEqual(frames[0].n_rejected.iloc[0], 1)
            for result in results:
                self.assertEqual(len(list(((result['output_dir'] / "figures")).glob("*.png"))), 4)
                self.assertEqual(len(pd.read_csv(artifact_path(result['output_dir'], "external_validation_poses.csv"))), 1000)
                self.assertEqual(len(pd.read_csv(artifact_path(result['output_dir'], "external_validation_peptides.csv"))), 10)
            manifest = json.loads((artifact_path(results[0]['output_dir'], "external_validation.json")).read_text(encoding="utf-8"))
            self.assertEqual(manifest['import_audit'][-1]['poses'], 1000)
            cli = next(((root / "cli_validation")).iterdir())
            self.assertTrue(pd.read_csv(artifact_path(cli, "external_validation_metrics.csv")).rmse.isna().all())
            pending = pd.read_csv(artifact_path(cli, "external_validation_metrics.csv"))
            self.assertEqual(pending.n_docked.iloc[0], 10)
            self.assertEqual(pending.n_in_domain.iloc[0], 9)
            self.assertEqual(pending.validation_status.iloc[0], "protocol_required")
            self.assertEqual(len(list((cli / "figures").glob("*__docking_*rank1*.png"))), 1)
            self.assertEqual(pd.read_csv(artifact_path(cli, "external_validation_jobs.csv")).n_poses.iloc[0], 1000)
            text = (artifact_path(cli, "external_validation_report.md")).read_text(encoding="utf-8")
            self.assertIn("Não significa falha de importação", text)
            self.assertIn("Previsões registradas e scores observados", text)
            self.assertIn(sequences[0], text)
            self.assertTrue(pd.read_csv(artifact_path(cli, "external_validation_peptides.csv")).is_top10_candidate.isna().all())
            self.assertIn("indisponível", pd.read_csv(artifact_path(cli, "external_validation_jobs.csv")).top10_overlap.iloc[0])
            automatic = json.loads((artifact_path(results[2]['output_dir'], "external_validation.json")).read_text(encoding="utf-8"))
            self.assertEqual(automatic['experiment_resolution'], "unique_exact_sequence_match")


if __name__ == "__main__":
    unittest.main()
