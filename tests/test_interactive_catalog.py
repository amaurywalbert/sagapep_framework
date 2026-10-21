"""Option 4 routes all three choices through existing CLI/catalog contracts."""
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from sagapep.artifacts import versions
from sagapep.cli import main as cli_main
from sagapep.config import DataConfig, FrameworkConfig
from sagapep.data import extractor_signature
from sagapep.interactive import main
from sagapep.registry import ModelCatalog

CATALOG = "catalog with spaces"
COMMON = ["--data", "data.csv", "--sequence-column", "peptide_fasta_sequence", "--target-column", "best_docking_score",
          "--dataset-id", "data", "--objective", "minimize"]


def inputs(mode="", *rest):
    return ["4", "data.csv", "", "", "", "", CATALOG, mode, *rest]


def dataset():
    return SimpleNamespace(fingerprint="compatible_data", directory=Path("cached dataset"),
                           config=DataConfig(path="data.csv", dataset_id="data"))


def entry(model_id, training_id="latest_training", created_at="2026-10-20T10:00:00+00:00", **overrides):
    return {"model_id": model_id, "training_id": training_id, "created_at": created_at,
        "dataset_fingerprint": "compatible_data", "extractor_signature": extractor_signature(), "versions": versions(),
        "dataset_id": "data", "target_column": "best_docking_score", "objective": "minimize", "algorithm": "BR",
        "representation": "AAC", "category": "custom", "config": model_id,
        "rmse_mean": None, "rmse_std": None, "mae_mean": None, "r2_mean": None, **overrides}


class InteractiveCatalogTests(unittest.TestCase):
    def test_three_choices_and_automatic_selection_are_unchanged(self):
        for choice in ("", "1"):
            with self.subTest(choice=choice), patch("builtins.input", side_effect=inputs(choice)), patch(
                    "sagapep.cli.main") as execute, patch.object(ModelCatalog, "select") as select, patch(
                    "sagapep.data.prepare_data") as prepare, patch("sys.stdout", new_callable=StringIO) as output:
                main()
            self.assertEqual(execute.call_args_list[0].args[0], ["models", "--catalog", CATALOG])
            self.assertEqual(execute.call_args_list[1].args[0], ["ga", *COMMON, "--catalog", CATALOG])
            select.assert_not_called()
            prepare.assert_not_called()
            for label in ("1 - Seleção automática (2 melhores simples + 2 melhores híbridos)",
                          "2 - Selecionar modelos por ID", "3 - Todos os modelos do treinamento compatível"):
                self.assertIn(label, output.getvalue())

    def test_manual_ids_are_required_trimmed_and_deduplicated_in_order(self):
        with patch("builtins.input", side_effect=inputs("2", "", " , , ", " model_B, model_A ,model_B, , model_A ")) as prompts, patch(
                "sagapep.cli.main") as execute, patch.object(ModelCatalog, "select") as select, patch("sys.stdout", new_callable=StringIO) as output:
            main()
        self.assertEqual(execute.call_args.args[0], ["ga", *COMMON, "--catalog", CATALOG, "--model-ids", "model_B,model_A"])
        self.assertEqual(output.getvalue().count("Informe pelo menos um ID"), 2)
        self.assertFalse(any("Executar AG com todos" in c.args[0] for c in prompts.call_args_list))
        select.assert_not_called()

    def test_invalid_selection_reprompts(self):
        values = inputs("9", "invalid", "2", "model_A")
        with patch("builtins.input", side_effect=values), patch("sagapep.cli.main") as execute, patch("sys.stdout", new_callable=StringIO) as output:
            main()
        self.assertEqual(output.getvalue().count("Escolha 1, 2 ou 3."), 2)
        self.assertEqual(execute.call_args.args[0][-2:], ["--model-ids", "model_A"])

    def test_all_trained_previews_fifty_and_forwards_existing_flags(self):
        selected = [SimpleNamespace(metadata={"model_id": f"model_{i}", "training_id": "latest_training"}) for i in range(50)]
        with patch("builtins.input", side_effect=inputs("3", "")) as prompts, patch("sagapep.cli.main") as execute, patch(
                "sagapep.data.prepare_data", return_value=dataset()) as prepare, patch.object(ModelCatalog, "select", return_value=selected) as select, patch(
                "sys.stdout", new_callable=StringIO) as output:
            main()
        select.assert_called_once_with("compatible_data", default=False)
        prepare.assert_called_once_with(dataset().config, Path(FrameworkConfig().output) / "datasets", ())
        argv = execute.call_args.args[0]
        self.assertEqual(argv, ["ga", *COMMON, "--catalog", CATALOG, "--all-trained", "--prepared", "cached dataset"])
        self.assertNotIn("--model-ids", argv)
        self.assertFalse(any("IDs dos modelos" in c.args[0] for c in prompts.call_args_list))
        self.assertEqual(prompts.call_args_list[-1].args[0], "Executar AG com todos os modelos selecionados? [S/n]: ")
        text = output.getvalue()
        for label in (f"Catálogo: {CATALOG}", "Quantidade efetiva de modelos selecionados: 50", "Treinamento: latest_training",
                      f"Execuções do AG por modelo: {FrameworkConfig().runs}", "mais recente", "sem misturar treinamentos"):
            self.assertIn(label, text)

    def test_cancel_all_does_not_start_ga(self):
        with patch("builtins.input", side_effect=inputs("3", "n")), patch("sagapep.cli.main") as execute, patch(
                "sagapep.data.prepare_data", return_value=dataset()), patch.object(ModelCatalog, "select", return_value=[SimpleNamespace(metadata={})]), patch(
                "sys.stdout", new_callable=StringIO) as output:
            main()
        execute.assert_called_once_with(["models", "--catalog", CATALOG])
        self.assertIn("Treinamento: não disponível", output.getvalue())
        self.assertIn("Execução do AG cancelada", output.getvalue())

    def test_catalog_failure_is_visible_and_allows_a_new_selection(self):
        with patch("builtins.input", side_effect=inputs("3", "2", "explicit_id")), patch("sagapep.cli.main") as execute, patch(
                "sagapep.data.prepare_data", return_value=dataset()), patch.object(ModelCatalog, "select", side_effect=ValueError("Artefato incompatível")), patch(
                "sys.stdout", new_callable=StringIO) as output:
            main()
        self.assertIn("Não foi possível selecionar todos os modelos: Artefato incompatível", output.getvalue())
        self.assertEqual(execute.call_args.args[0][-2:], ["--model-ids", "explicit_id"])
        self.assertNotIn("--all-trained", execute.call_args.args[0])

    def test_empty_selection_does_not_start_all_trained(self):
        with patch("builtins.input", side_effect=inputs("3", "1")), patch("sagapep.cli.main") as execute, patch(
                "sagapep.data.prepare_data", return_value=dataset()), patch.object(ModelCatalog, "select", return_value=[]), patch("sys.stdout", new_callable=StringIO) as output:
            main()
        self.assertIn("Não há modelos compatíveis selecionados", output.getvalue())
        self.assertNotIn("--all-trained", execute.call_args.args[0])

    def test_existing_catalog_selects_latest_fifty_without_mixing_or_rmse_filter(self):
        latest = [entry(f"latest_{i}") for i in range(50)]
        old = [entry(f"old_{i}", training_id="old_training", created_at="2026-10-01T00:00:00+00:00") for i in range(5)]
        incompatible = [entry("other_dataset", training_id="other_training", created_at="2026-12-01T00:00:00+00:00", dataset_fingerprint="other_data"),
                        entry("other_extractor", extractor_signature="different"), entry("other_version", versions={"scikit-learn": "different"})]
        entries = old + incompatible + latest
        by_id = {row["model_id"]: SimpleNamespace(metadata=row) for row in entries}
        selections, invocation_options = [], []
        def optimize(prepared, catalog, root, **kwargs):
            models = catalog.select(prepared.fingerprint, model_ids=kwargs['model_ids'], default=kwargs['default_selection'])
            selections.append([b.metadata['model_id'] for b in models])
            invocation_options.append(kwargs)
            return {"report": Path("mock_report.md")}
        with patch.object(ModelCatalog, "entries", return_value=entries), patch.object(ModelCatalog, "load", side_effect=by_id.__getitem__) as load, patch(
                "sagapep.data.prepare_data", return_value=dataset()), patch("sagapep.data.PreparedDataset.load", return_value=dataset()), patch(
                "sagapep.cli.optimize", side_effect=optimize), patch("sagapep.ga.GeneticAlgorithm.run", side_effect=AssertionError("real GA")), patch(
                "sagapep.training.fit_surrogate", side_effect=AssertionError("training")), patch("sys.stdout", new_callable=StringIO) as output:
            with patch("builtins.input", side_effect=inputs("3", "s")):
                main()
            cli_main(["ga", *COMMON, "--catalog", CATALOG, "--all-trained", "--prepared", "cached dataset"])
        expected = [row['model_id'] for row in latest]
        self.assertEqual(selections, [expected, expected])
        self.assertEqual(invocation_options[0], invocation_options[1])
        self.assertFalse(invocation_options[0]['default_selection'])
        self.assertEqual(invocation_options[0]['model_ids'], ())
        self.assertEqual(set(c.args[0] for c in load.call_args_list), set(expected))
        self.assertIn("Quantidade efetiva de modelos selecionados: 50", output.getvalue())
        self.assertIn("Treinamento: latest_training", output.getvalue())


if __name__ == "__main__":
    unittest.main()
