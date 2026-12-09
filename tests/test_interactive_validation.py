"""Interaction-only tests and equivalence with the existing external-validation CLI."""
from sagapep.artifact_names import artifact_path
from contextlib import ExitStack
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from sagapep.artifacts import file_digest
from sagapep.cli import main as cli_main
from sagapep.external_import import import_poses
from sagapep.interactive import main
from sagapep.registry import ModelBundle
from interactive_test_support import terminal_answers

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT / "examples/hpepdock/BR_AAL.tar.gz"
REQUIRED = ("experiment.json", "selected_surrogates.csv", "ga_evaluations.csv", "ga_history.csv", "applicability_domain.csv")


def experiment_stub(root):
    experiment = (root / "experimento com espaços")
    experiment.mkdir()
    for name in REQUIRED:
        (artifact_path(experiment, name)).write_text("{}" if name.endswith(".json") else "fixture\n", encoding="utf-8")
    return experiment


def answers(experiment, docking, *, protocol="", options=None, confirm="s"):
    advanced = ['n'] if options is None else ['s', *options]
    return ["6", "2", str(experiment), str(docking), "n", str(protocol), '2', *advanced, confirm]


class InteractiveExternalTests(unittest.TestCase):
    def test_six_options_and_defaults_without_training_questions_or_empty_arguments(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment = experiment_stub(root)
            with patch("builtins.input", side_effect=terminal_answers(answers(experiment, REFERENCE))) as inputs, patch(
                    "sagapep.cli.main") as execute, patch("sys.stdout", new_callable=StringIO) as output:
                main()
            execute.assert_called_once_with(["validate-external", "--experiment", str(experiment), "--files", str(REFERENCE), '--analysis-mode', 'strict'])
            text = output.getvalue()
            for label in ("1 — Executar pipeline completo", "2 — Preparar dados e descritores", "3 — Treinar modelos surrogate", "4 — Executar AG com modelos treinados", "5 — Experimento padrão", "6 — Validar surrogates (HPEPDOCK, CSV ou SQLite)"):
                self.assertIn(label, text)
            prompts = "\n".join(c.args[0] for c in inputs.call_args_list)
            for forbidden in ("CSV de entrada", "Coluna de sequência", "Coluna-alvo", "Objetivo (", "Semente", "Modo do AG", "Surrogates:"):
                self.assertNotIn(forbidden, prompts)
            self.assertIn("O docking será importado e auditado, mas métricas dependentes da comprovação de comparabilidade com o treinamento permanecerão indefinidas.", text)
            self.assertIn("K: 10", text)
            self.assertIn("Poses esperadas: não especificadas", text)
            self.assertIn("Diretório de saída: results/external_validations", text)
            self.assertNotIn("comparable_to_training", execute.call_args.args[0])

    def test_multiple_files_spaces_quotes_and_all_parameters_reach_cli(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment = experiment_stub(root)
            first, second = artifact_path(root, "docking um.csv"), artifact_path(root, "docking dois.out")
            mapping, protocol = artifact_path(root, "mapa de sequências.csv"), artifact_path(root, "protocolo verificado.json")
            for path in (first, second, mapping):
                path.write_text("fixture", encoding="utf-8")
            protocol.write_text("{}", encoding="utf-8")
            catalog, output = (root / "catálogo de modelos"), (root / "novos resultados")
            catalog.mkdir()
            values = ["6", "2", f'"{experiment}"', f'"{first}"', "s", f"'{second}'", "n", f'"{protocol}"',
                      '2', 's', f'"{mapping}"', f'"{catalog}"', "100", "3", "-180,25", f'"{output}"', "s"]
            with patch("builtins.input", side_effect=terminal_answers(values)), patch("sagapep.cli.main") as execute, patch("sys.stdout", new_callable=StringIO) as printed:
                main()
            execute.assert_called_once_with(["validate-external", "--experiment", str(experiment), "--files", str(first), str(second),
                "--protocol", str(protocol), '--analysis-mode', 'strict', "--mapping", str(mapping), "--catalog", str(catalog),
                "--expected-poses", "100", "--k", "3", "--relevance-threshold", "-180.25", "--output", str(output)])
            self.assertIn(str(protocol), printed.getvalue())
            self.assertIn(str(mapping), printed.getvalue())
            self.assertIn(str(catalog), printed.getvalue())
            # A JSON object without comparability evidence must still show the scientific limitation.
            self.assertIn("permanecerão indefinidas", printed.getvalue())
            self.assertFalse(output.exists())  # Argument assembly creates no directory.

    def test_cancel_preserves_files_and_does_not_start_validation(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment = experiment_stub(root)
            destination = (root / "cancelled")
            before = {p: file_digest(p) for p in root.rglob("*") if p.is_file()}
            with patch("builtins.input", side_effect=terminal_answers(answers(experiment, REFERENCE, options=["", "", "", "", "", str(destination)], confirm="n"))), patch(
                    "sagapep.cli.main") as execute, patch("sys.stdout", new_callable=StringIO) as output:
                main()
            execute.assert_not_called()
            self.assertFalse(destination.exists())
            self.assertEqual(before, {p: file_digest(p) for p in root.rglob("*") if p.is_file()})
            self.assertIn("cancelada", output.getvalue())

    def test_invalid_inputs_can_be_corrected_locally(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment = experiment_stub(root)
            incomplete = (root / "incomplete")
            incomplete.mkdir()
            malformed = artifact_path(root, "protocolo inválido.json")
            malformed.write_text("{not json}", encoding="utf-8")
            mapping = artifact_path(root, "mapping.csv")
            mapping.write_text("source,peptide\n", encoding="utf-8")
            catalog = (root / "catalog")
            catalog.mkdir()
            destination = (root / "output")
            values = ["6", "2", str((root / "missing")), str(incomplete), str(experiment), str(artifact_path(root, "missing.csv")), str(REFERENCE),
                      "maybe", "n", str(malformed), "", '2', 's', str(artifact_path(root, "bad_mapping.csv")), str(mapping),
                      str((root / "bad_catalog")), str(catalog), "0", "101", "invalid", "2", "0", "invalid", "10",
                      "nan", "inf", "invalid", "-2.5", str(mapping), str(destination), "maybe", "n"]
            with patch("builtins.input", side_effect=terminal_answers(values)), patch("sagapep.cli.main") as execute, patch("sys.stdout", new_callable=StringIO) as output:
                main()
            execute.assert_not_called()
            text = output.getvalue()
            for expected in ("Pasta de experimento inexistente", "arquivos ausentes", "Arquivo não encontrado", "JSON de protocolo",
                             "Catálogo de modelos não localizado", "inteiro entre 1 e 100", "inteiro positivo", "número finito", "não é uma pasta", "Informe s"):
                self.assertIn(expected, text)
            self.assertFalse(destination.exists())

    def test_backend_error_keeps_configuration_and_allows_replacing_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment = experiment_stub(root)
            replacement = artifact_path(root, "replacement.csv")
            replacement.write_text("fixture", encoding="utf-8")
            values = answers(experiment, REFERENCE) + ["2", str(replacement), "n", "s"]
            with patch("builtins.input", side_effect=terminal_answers(values)), patch("sagapep.cli.main", side_effect=[SystemExit(2), None]) as execute, patch("sys.stdout", new_callable=StringIO) as output:
                main()
            self.assertEqual(execute.call_count, 2)
            self.assertEqual(execute.call_args_list[0].args[0][4], str(REFERENCE))
            self.assertEqual(execute.call_args_list[1].args[0], ["validate-external", "--experiment", str(experiment), "--files", str(replacement), '--analysis-mode', 'strict'])
            self.assertIn("não concluída", output.getvalue())

    def test_cli_scientific_errors_remain_visible_and_can_be_abandoned(self):
        with TemporaryDirectory() as tmp:
            experiment = experiment_stub(Path(tmp))
            for message in ("Sequências sem correspondência: ['AAA']", "Pacote HPEPDOCK malformado", "Mapeamento exige peptide e source ou peptide_id"):
                with self.subTest(message=message), patch("builtins.input", side_effect=terminal_answers(answers(experiment, REFERENCE) + ["0"])), patch(
                        "sagapep.external_validation.validate_external", side_effect=ValueError(message)) as validate, patch("sys.stderr", new_callable=StringIO) as errors, patch("sys.stdout", new_callable=StringIO):
                    main()
                validate.assert_called_once()
                self.assertIn(message, errors.getvalue())

    def test_omitted_options_use_actual_cli_defaults_and_display_results(self):
        with TemporaryDirectory() as tmp:
            experiment = experiment_stub(Path(tmp))
            result = {"output_dir": (Path(tmp) / "generated"), "report": artifact_path(Path(tmp), "generated/external_validation_report.md")}
            with patch("builtins.input", side_effect=terminal_answers(answers(experiment, REFERENCE))), patch("sagapep.external_validation.validate_external", return_value=result) as validate, patch(
                    "sys.stdout", new_callable=StringIO) as output:
                main()
            self.assertEqual(validate.call_args.args, (experiment, [REFERENCE], Path("results/external_validations")))
            self.assertEqual(validate.call_args.kwargs, dict(catalog=None, mapping_path=None, protocol_path=None, expected_poses=None, k=10, relevance_threshold=None, search_root=Path("results"), analysis_mode='strict'))
            self.assertIn(f"Pasta de resultados: {result['output_dir']}", output.getvalue())
            self.assertIn(f"Relatório: {result['report']}", output.getvalue())

    def test_original_five_options_keep_their_routes(self):
        for module in ("1", "2", "3", "4", "5"):
            with self.subTest(module=module):
                common = ["data.csv", "", "", "", ""]
                rest = {"1": ["1", "1", "1", "1", "", "", 'n', 's'], "2": ['', 'n', 's'], "3": ["1", "1", "1", '1', 'n', 's'], "4": ["", 'n', 's'], "5": ['n', 's']}[module]
                with patch("builtins.input", side_effect=terminal_answers([module, *common, *rest])), patch("sagapep.cli.main") as execute, patch(
                        "sagapep.workflow.run_pipeline", return_value={"report": Path("report.md")}) as pipeline, patch('sagapep.interactive_workflows.catalog_arguments', return_value=[]), patch("sys.stdout", new_callable=StringIO):
                    main()
                pipeline.assert_not_called()
                routes = [c.args[0][0] for c in execute.call_args_list]
                self.assertEqual(routes, {'1': ['pipeline'], "2": ["prepare"], "3": ["train"], "4": ["ga"], "5": ["pipeline"]}[module])


class InteractiveEquivalenceTests(unittest.TestCase):
    def test_menu_and_cli_produce_identical_scientific_csvs_without_fit_or_prediction(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            experiment = experiment_stub(root)
            poses, _ = import_poses([REFERENCE], expected_poses=100)
            sequences = sorted(poses.peptide.unique())
            metadata = dict(experiment_id="frozen_experiment", dataset_fingerprint="fixture_hash", model_ids=["frozen_model"],
                            dataset=dict(objective="minimize", target_column="best_docking_score"))
            (artifact_path(experiment, "experiment.json")).write_text(json.dumps(metadata), encoding="utf-8")
            pd.DataFrame(dict(model_id=["frozen_model"])).to_csv(artifact_path(experiment, "selected_surrogates.csv"), index=False)
            pd.DataFrame([dict(model_id="frozen_model", peptide=s, run=1, predicted_score=-240. + i, fitness_used=-240. + i,
                within_applicability_domain=True, nearest_feature_distance=float(i), distance_percentile_vs_training=i / 10)
                for i, s in enumerate(sequences)]).to_csv(artifact_path(experiment, "ga_evaluations.csv"), index=False)
            pd.DataFrame(dict(model_id=["frozen_model"], run=[1], generation=[0], best_peptide=[sequences[0]])).to_csv(artifact_path(experiment, "ga_history.csv"), index=False)
            pd.DataFrame(dict(model_id=["frozen_model"], nearest_feature_distance_threshold=[10.], threshold_percentile=[95.])).to_csv(artifact_path(experiment, "applicability_domain.csv"), index=False)
            protocol = artifact_path(root, "protocol.json")
            protocol.write_text(json.dumps(dict(comparable_to_training=True, reference_definition="rank1", target_column="best_docking_score",
                objective="minimize", method="HPEPDOCK", scoring_function="ITScore", comparability_evidence="Synthetic test contract only.")), encoding="utf-8")
            catalog = (root / "models")
            directory = catalog / "frozen_model"
            directory.mkdir(parents=True)
            for name in ("metadata.json", "model.joblib"):
                (artifact_path(directory, name)).write_text("fixture; loading mocked", encoding="utf-8")
            model_metadata = dict(model_id="frozen_model", dataset_id="fixture_dataset", dataset_fingerprint="fixture_hash",
                target_column="best_docking_score", objective="minimize", algorithm="BR", representation="AAL", training_id="fixture_training",
                rmse_mean=10., training_artifacts=str((root / "training")), dataset_artifacts=str((root / "dataset")))
            bundle = ModelBundle(None, None, model_metadata, None, tuple(sequences), np.array([-240., -200.]))
            protected = {p: file_digest(p) for p in root.rglob("*") if p.is_file()}
            protected[REFERENCE] = file_digest(REFERENCE)
            cli_output, menu_output = (root / "cli"), (root / "menu")
            with ExitStack() as stack:
                stack.enter_context(patch("sagapep.registry.ModelCatalog.load", return_value=bundle))
                for target in ("sagapep.training.fit_surrogate", "sagapep.domain.ApplicabilityDomain.fit", "sagapep.registry.ModelBundle.predict",
                               "sagapep.ga.GeneticAlgorithm.run", "sagapep.workflow.run_pipeline", "sagapep.cli.prepare_data"):
                    stack.enter_context(patch(target, side_effect=AssertionError("unexpected scientific execution")))
                stack.enter_context(patch("sys.stdout", new_callable=StringIO))
                cli_main(["validate-external", "--experiment", str(experiment), "--files", str(REFERENCE), "--protocol", str(protocol),
                          "--expected-poses", "100", "--k", "3", "--relevance-threshold", "-240.0", "--output", str(cli_output)])
                with patch("builtins.input", side_effect=terminal_answers(answers(experiment, REFERENCE, protocol=protocol,
                           options=["", "", "100", "3", "-240", str(menu_output)]))):
                    cli_main(["interactive"])
            self.assertEqual(protected, {p: file_digest(p) for p in protected})
            cli_result, menu_result = next(cli_output.iterdir()), next(menu_output.iterdir())
            for name in ("external_validation_peptides.csv", "external_validation_poses.csv", "external_validation_metrics.csv"):
                pd.testing.assert_frame_equal(pd.read_csv(artifact_path(cli_result, name), float_precision="round_trip"), pd.read_csv(artifact_path(menu_result, name), float_precision="round_trip"), check_exact=True)
            for original in (cli_result / "figures").glob("*.png"):
                from sagapep.artifact_names import artifact_record
                self.assertEqual(file_digest(original), file_digest(artifact_path(menu_result,artifact_record(original)['role'])))
            self.assertEqual(len(list((menu_result / "figures").glob("*.png"))), 4)
            self.assertTrue((artifact_path(menu_result, "external_validation_report.md")).is_file())


if __name__ == "__main__":
    unittest.main()
