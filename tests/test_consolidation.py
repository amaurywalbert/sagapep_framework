"""Regression cases found during the static-baseline consolidation audit."""
from sagapep.artifact_names import artifact_path
from dataclasses import asdict
from hashlib import sha256
from io import StringIO
import json
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from sagapep.artifacts import digest, file_digest, versions
from sagapep.cli import main as cli_main
from sagapep.config import DataConfig, FrameworkConfig
from sagapep.data import PreparedDataset, extractor_signature, prepare_data
from sagapep.external_import import import_poses
from sagapep.interactive import DESCRIPTOR_OPTIONS, _select_descriptor_sets, main as menu_main

ROOT = Path(__file__).resolve().parents[1]


class DataIdentityTests(unittest.TestCase):
    def test_literal_na_peptides_survive_cleaning_loading_and_feature_cache(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = artifact_path(root, "peptides.csv")
            source.write_text("seq,target\nNA,1\nNaN,2\nnan,2\nACD,3\n,4\n", encoding="utf-8")
            config = DataConfig(path=str(source), sequence_column="seq", target_column="target")
            data = prepare_data(config, (root / "cache"), (("AAC",),))
            self.assertEqual(data.frame.sequence.tolist(), ["NA", "NAN", "ACD"])
            manifest = json.loads((artifact_path(data.directory, "dataset.json")).read_text(encoding="utf-8"))
            self.assertEqual(manifest['cleaning_version'], 2)
            with patch("sagapep.data.transform_sequences", side_effect=AssertionError("unexpected recomputation")):
                restored = PreparedDataset.load(data.directory)
                self.assertEqual(restored.frame.sequence.tolist(), ["NA", "NAN", "ACD"])
                self.assertEqual(restored.features(("AAC",)).shape, (3, 20))
                self.assertEqual(prepare_data(config, (root / "cache"), ()).fingerprint, data.fingerprint)
            np.testing.assert_array_equal(data.frame.target, [1., 2., 3.])

    def test_unaffected_baseline_retains_legacy_fingerprint(self):
        with TemporaryDirectory() as tmp:
            config = DataConfig(path=str(artifact_path(ROOT, "data/base_uesb.csv")))
            data = prepare_data(config, Path(tmp), ())
            identity = dict(source_sha256=file_digest(Path(config.path)), config=asdict(config),
                            extractor_signature=extractor_signature(), cleaning_version=1)
            # New opt-in is absent from pre-0.8 fingerprints when disabled.
            identity['config'].pop('allow_singletons')
            self.assertEqual(data.fingerprint, digest(identity))
            self.assertEqual(len(data.frame), 295)

    def test_streamed_digest_is_identical_for_empty_small_and_multiblock_files(self):
        with TemporaryDirectory() as tmp:
            path = (Path(tmp) / "artifact")
            for content in (b"", b"scientific artifact", b"ACGT" * 600000):
                path.write_bytes(content)
                self.assertEqual(file_digest(path), sha256(content).hexdigest())


class MappingScopeTests(unittest.TestCase):
    def test_csv_id_mapping_restricts_model_experiment_and_pose_count(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            mapping, poses = artifact_path(root, "mapping.csv"), artifact_path(root, "poses.csv")
            mapping.write_text("peptide_id,peptide,model_id,experiment_id,expected_poses\np1,NA,m1,e1,1\n", encoding="utf-8")
            poses.write_text("peptide_id,docking_score\np1,-5\n", encoding="utf-8")
            frame, _ = import_poses([poses], mapping_path=mapping)
            self.assertEqual(frame.peptide.tolist(), ["NA"])
            self.assertEqual(frame.model_id.tolist(), ["m1"])
            self.assertEqual(frame.experiment_id.tolist(), ["e1"])
            self.assertEqual(frame.expected_poses.tolist(), [1])
            poses.write_text("peptide_id,docking_score,expected_poses\np1,-5,1.0\n", encoding="utf-8")
            self.assertEqual(len(import_poses([poses], mapping_path=mapping)[0]), 1)
            poses.write_text("peptide_id,peptide,model_id,docking_score\np1,NA,m2,-5\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "model_id.*diverge"):
                import_poses([poses], mapping_path=mapping)
            mapping.write_text("peptide_id,peptide,expected_poses\np1,NA,2\n", encoding="utf-8")
            poses.write_text("peptide_id,docking_score\np1,-5\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Número de poses divergente"):
                import_poses([poses], mapping_path=mapping)


class InterfaceValidationTests(unittest.TestCase):
    def test_package_cli_and_artifact_versions_are_synchronized(self):
        version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
        self.assertEqual(versions()["sagapep"], version)
        with self.assertRaises(SystemExit) as raised, patch("sys.stdout", new_callable=StringIO) as output:
            cli_main(["--version"])
        self.assertEqual(raised.exception.code, 0)
        self.assertEqual(output.getvalue().strip(), f"SAGAPEP {version}")

    def test_zero_negative_and_out_of_range_descriptor_choices_are_rejected(self):
        cases = ((["1", "0", "1", "-1", "1", str(len(DESCRIPTOR_OPTIONS) + 1), "1", "1,2"], (("AAC",), ("AAL",))),
                 (["2", "0,1", "2", "-1,1", "2", "1,2"], (("AAC", "AAL"),)))
        for answers, expected in cases:
            with self.subTest(answers=answers), patch("builtins.input", side_effect=answers), patch("sys.stdout", new_callable=StringIO):
                self.assertEqual(_select_descriptor_sets(), expected)

    def test_invalid_module_can_be_corrected_and_quoted_input_path_reaches_cli(self):
        path = str(artifact_path(ROOT, "folder with spaces/input.csv"))
        with patch("builtins.input", side_effect=["invalid", "2", f'"{path}"', "", "", "", "", "", 'n', 's', '0']), patch(
                "sagapep.cli.main") as execute, patch("sys.stdout", new_callable=StringIO) as output:
            menu_main()
        self.assertEqual(execute.call_args.args[0][2], path)
        self.assertIn("Escolha um módulo de 1 a 8", output.getvalue())

    def test_nonobject_configuration_has_actionable_error_instead_of_traceback(self):
        with TemporaryDirectory() as tmp:
            path = artifact_path(Path(tmp), "invalid.json")
            path.write_text("[]", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "deve conter um objeto"):
                FrameworkConfig.load(path)
            with self.assertRaises(SystemExit) as raised, patch("sys.stderr", new_callable=StringIO) as errors:
                cli_main(["prepare", "--config", str(path)])
            self.assertEqual(raised.exception.code, 2)
            self.assertIn("deve conter um objeto", errors.getvalue())
