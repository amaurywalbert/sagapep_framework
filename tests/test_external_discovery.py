"""Exact sequence discovery, ambiguity handling and the file-only user flow."""
from sagapep.artifact_names import artifact_path
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd

from sagapep.external_discovery import find_experiments, resolve_experiment
from sagapep.interactive import main
from interactive_test_support import terminal_answers

REFERENCE = Path(__file__).resolve().parents[1] / "examples/hpepdock/BR_AAL.tar.gz"


def frozen_experiment(root, name="experiment", sequences=("AA", "NA"), model="m1"):
    directory = artifact_path(root, name)
    directory.mkdir()
    (artifact_path(directory, "experiment.json")).write_text(json.dumps(dict(experiment_id=name, model_ids=[model])), encoding="utf-8")
    pd.DataFrame(dict(model_id=[model])).to_csv(artifact_path(directory, "selected_surrogates.csv"), index=False)
    pd.DataFrame(dict(peptide=sequences, model_id=model)).to_csv(artifact_path(directory, "ga_evaluations.csv"), index=False)
    for name in ("ga_history.csv", "applicability_domain.csv"):
        (artifact_path(directory, name)).write_text("fixture\n", encoding="utf-8")
    return directory.resolve()


class DiscoveryTests(unittest.TestCase):
    def test_exact_sequences_including_na_and_not_filename(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            expected = frozen_experiment(root, "unrelated_name")
            frozen_experiment(root, "BR_AAL", sequences=("AA", "NN"))
            poses = pd.DataFrame(dict(peptide=["AA", "NA", "AA"]))
            self.assertEqual(find_experiments(poses, root), [expected])
            self.assertEqual(resolve_experiment(poses, root), expected)

    def test_never_choose_latest_among_multiple_experiments(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            first, second = frozen_experiment(root, "old"), frozen_experiment(root, "new")
            poses = pd.DataFrame(dict(peptide=["AA"]))
            self.assertEqual(set(find_experiments(poses, root)), {first, second})
            with self.assertRaisesRegex(ValueError, "ambígua") as raised:
                resolve_experiment(poses, root)
            self.assertIn(str(first), str(raised.exception))
            self.assertIn(str(second), str(raised.exception))

    def test_explicit_model_and_experiment_scopes_filter_candidates(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = frozen_experiment(root, "one", model="m1")
            frozen_experiment(root, "two", model="m2")
            poses = pd.DataFrame(dict(peptide=["AA"], model_id=["m1"]))
            self.assertEqual(find_experiments(poses, root), [first])
            poses["experiment_id"] = "two"
            self.assertEqual(find_experiments(poses, root), [])
            poses["model_id"] = ""
            self.assertEqual(len(find_experiments(poses, root)), 1)

    def test_all_sequences_must_match_one_complete_experiment(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            frozen_experiment(root, "one", sequences=["AA"])
            frozen_experiment(root, "two", sequences=["GG"])
            incomplete = frozen_experiment(root, "incomplete", sequences=["AA", "GG"])
            (artifact_path(incomplete, "ga_history.csv")).unlink()
            with self.assertRaisesRegex(ValueError, "Nenhum experimento"):
                resolve_experiment(pd.DataFrame(dict(peptide=["AA", "GG"])), root)

    def test_inconsistent_ids_or_malformed_artifacts_are_not_candidates(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad = frozen_experiment(root)
            pd.DataFrame(dict(model_id=["wrong"])).to_csv(artifact_path(bad, "selected_surrogates.csv"), index=False)
            self.assertEqual(find_experiments(pd.DataFrame(dict(peptide=["AA"])), root), [])
            (artifact_path(bad, "experiment.json")).write_text("{bad", encoding="utf-8")
            self.assertEqual(find_experiments(pd.DataFrame(dict(peptide=["AA"])), root), [])
            with self.assertRaisesRegex(ValueError, "Raiz de busca inexistente"):
                find_experiments(pd.DataFrame(dict(peptide=["AA"])), (root / "absent"))


class SimpleMenuTests(unittest.TestCase):
    def test_default_requires_only_return_file_and_calls_same_cli(self):
        with patch("builtins.input", side_effect=terminal_answers(["6", "", f'"{REFERENCE}"', '2', 's', '0', '0'])) as inputs, patch(
                "sagapep.external_discovery.find_experiments", return_value=[Path("identified")]) as discover, patch(
                "sagapep.cli.main") as execute, patch("sys.stdout", new_callable=StringIO):
            main()
        self.assertEqual(inputs.call_count, 7)
        execute.assert_called_once_with(["validate-external", "--experiment", "identified", "--files", str(REFERENCE), '--analysis-mode', 'strict'])
        self.assertEqual(discover.call_args.args[1], Path("results"))
        self.assertEqual(discover.call_args.args[0].peptide.nunique(), 10)

    def test_ambiguous_menu_selection_and_cancellation(self):
        for choice, expected in ((["invalid", "3", "2", '2', 's'], "second"), (["0"], None)):
            with self.subTest(choice=choice), patch("builtins.input", side_effect=terminal_answers(["6", "1", str(REFERENCE), *choice])), patch(
                    "sagapep.external_discovery.find_experiments", return_value=[Path("first"), Path("second")]), patch(
                    "sagapep.cli.main") as execute, patch("sys.stdout", new_callable=StringIO) as printed:
                main()
            if expected:
                self.assertEqual(execute.call_args.args[0][2], expected)
            else:
                execute.assert_not_called()
            self.assertIn("nenhum será escolhido pela data", printed.getvalue())

    def test_no_match_or_failed_cli_can_exit_without_silent_success(self):
        for candidates in ([], [Path("identified")]):
            with self.subTest(candidates=candidates), patch("builtins.input", side_effect=terminal_answers(["6", "1", str(REFERENCE), *(['2','s','0'] if candidates else ['n'])])), patch(
                    "sagapep.external_discovery.find_experiments", return_value=candidates), patch(
                    "sagapep.cli.main", side_effect=SystemExit(2)) as execute, patch("sys.stdout", new_callable=StringIO) as printed:
                main()
            self.assertEqual(execute.call_count, bool(candidates))
            self.assertIn("não concluída", printed.getvalue())
