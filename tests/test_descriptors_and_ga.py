import unittest
import warnings
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPRegressor
from sklearn.neighbors import KNeighborsRegressor
from sklearn.svm import SVR

from sagapep.descriptors import aac, aal, cksaagp, cksnap
from sagapep.experiment import (
    DomainConstrainedPredictor,
    MODELS,
    SURROGATE_EXPERIMENTS,
    deduplicate_candidates,
    deduplicate_descriptor_equivalents,
    load_data,
    run_reproduction,
    select_top_surrogates,
    unique_peptide_ranking,
)
from sagapep.ga import GAConfig, GeneticAlgorithm
from sagapep.interactive import (
    AVAILABLE_MODELS,
    _select_descriptor_sets,
    descriptor_sets_for_all_combinations,
    run_selected_experiments,
)
from sagapep.surrogates import (
    LegacyFeatureNormalizer,
    SurrogateConfig,
    build_model,
    fit_surrogate,
    repeated_cv,
)


class DescriptorTests(unittest.TestCase):
    def test_examples_from_dissertation(self):
        sequence = "RFGYGYGPY"
        self.assertAlmostEqual(aac(sequence)["ACDEFGHIKLMNPQRSTVWY".index("G")], 3 / 9)
        self.assertEqual(aal(sequence).sum(), 8)
        self.assertAlmostEqual(cksnap(sequence, k=2)[5 * 20 + 19], 0.375)  # G,Y
        self.assertEqual(cksaagp(sequence, k=1).shape, (25,))

    def test_ga_minimizes_batched_fitness(self):
        def score_many(sequences):
            return np.array([-sequence.count("W") for sequence in sequences], dtype=float)

        ga = GeneticAlgorithm(
            GAConfig(population_size=20, tournament_size=3, generations=10, max_peptide_size=8),
            score_many,
            seed=7,
        )
        final, history = ga.run()
        self.assertLessEqual(final.predicted_score.iloc[0], history.best_fitness.iloc[0])
        self.assertEqual(len(history), 11)

    def test_ga_applies_both_independent_mutation_operators(self):
        ga = GeneticAlgorithm(
            GAConfig(population_size=4, tournament_size=2, mutation_rate=0.5),
            lambda sequences: np.zeros(len(sequences)),
            seed=3,
        )
        calls: list[str] = []
        ga._mutate_substitution = lambda sequence: calls.append("substitution") or sequence  # type: ignore[method-assign]
        ga._mutate_permutation = lambda sequence: calls.append("permutation") or sequence  # type: ignore[method-assign]
        ga._mutate(["AA", "AA", "AA", "AA"])
        self.assertEqual(calls.count("substitution"), 2)
        self.assertEqual(calls.count("permutation"), 2)

    def test_ga_reports_initial_and_final_progress(self):
        progress: list[tuple[int, int]] = []
        ga = GeneticAlgorithm(
            GAConfig(population_size=4, tournament_size=2, generations=3),
            lambda sequences: np.zeros(len(sequences)),
            seed=3,
        )
        ga.run(progress=lambda completed, total: progress.append((completed, total)))
        self.assertEqual(progress, [(0, 3), (1, 3), (2, 3), (3, 3)])


class ExperimentCoverageTests(unittest.TestCase):
    def test_experiment_grid_covers_each_enabled_model_and_feature_set(self):
        for experiment, feature_count in (
            ("single_descriptors", 4),
            ("hybrid_descriptors", 6),
            ("cksnap_k_sweep", 5),
            ("cksaagp_k_sweep", 5),
        ):
            configurations = SURROGATE_EXPERIMENTS[experiment]
            self.assertEqual(len(configurations), feature_count * len(MODELS))
            self.assertEqual(len({config.name for config in configurations}), len(configurations))
            for model in MODELS:
                self.assertEqual(sum(config.model == model for config in configurations), feature_count)

    def test_mlp_uses_the_reported_hyperparameters(self):
        model = build_model("MLP", random_state=7)
        self.assertIsInstance(model, MLPRegressor)
        self.assertEqual(model.hidden_layer_sizes, (100, 300, 500))
        self.assertEqual(model.activation, "tanh")
        self.assertEqual(model.max_iter, 300)
        self.assertEqual(model.random_state, 7)

    def test_only_bayesian_ridge_uses_the_reported_legacy_normalization(self):
        model = build_model("BR")
        self.assertIsInstance(model.named_steps["normalize"], LegacyFeatureNormalizer)
        transformed = model.named_steps["normalize"].fit_transform(
            np.array([[1.0, 5.0], [3.0, 5.0], [5.0, 5.0]])
        )
        np.testing.assert_allclose(transformed[:, 0], [-np.sqrt(0.5), 0.0, np.sqrt(0.5)])
        np.testing.assert_allclose(transformed[:, 1], [0.0, 0.0, 0.0])
        self.assertIsInstance(build_model("KNN"), KNeighborsRegressor)
        self.assertIsInstance(build_model("SVR"), SVR)

    def test_interactive_all_combinations_are_the_ten_published_feature_sets(self):
        combinations = descriptor_sets_for_all_combinations()
        self.assertEqual(AVAILABLE_MODELS, ("BR", "RF", "SVR", "MLP"))
        self.assertEqual(len(combinations), 10)
        self.assertIn(("AAL", "CKSAAGP:1"), combinations)

    def test_individual_descriptor_menu_accepts_multiple_numbers(self):
        with patch("sagapep.interactive._ask", side_effect=["1", "1,2,7,8"]):
            selected = _select_descriptor_sets()
        self.assertEqual(selected, (("AAC",), ("AAL",), ("CKSNAP:5",), ("CKSAAGP:1",)))

    def test_candidate_tables_keep_one_row_per_sequence_and_configuration(self):
        candidates = pd.DataFrame([
            {"config": "BR_AAL", "model": "BR", "descriptors": "AAL", "run": 1, "peptide": "AAA", "predicted_score": -10.0},
            {"config": "BR_AAL", "model": "BR", "descriptors": "AAL", "run": 1, "peptide": "AAA", "predicted_score": -10.0},
            {"config": "BR_AAL", "model": "BR", "descriptors": "AAL", "run": 2, "peptide": "AAA", "predicted_score": -10.0},
            {"config": "RF_AAC", "model": "RF", "descriptors": "AAC", "run": 1, "peptide": "AAA", "predicted_score": -9.0},
        ])
        distinct = deduplicate_candidates(candidates)
        self.assertEqual(len(distinct), 2)
        br = distinct.loc[distinct.config.eq("BR_AAL")].iloc[0]
        self.assertEqual(br.occurrences, 3)
        self.assertEqual(br.runs_found, 2)
        self.assertEqual(len(unique_peptide_ranking(distinct)), 1)

    def test_candidate_table_condenses_sequences_with_identical_descriptor_vectors(self):
        configurations = (SurrogateConfig("RF_AAC", "RF", ("AAC",)),)
        candidates = pd.DataFrame([
            {"config": "RF_AAC", "model": "RF", "descriptors": "AAC", "run": 1, "peptide": "AAG", "predicted_score": -10.0},
            {"config": "RF_AAC", "model": "RF", "descriptors": "AAC", "run": 2, "peptide": "GAA", "predicted_score": -10.0},
        ])
        condensed = deduplicate_descriptor_equivalents(
            deduplicate_candidates(candidates), configurations
        )
        self.assertEqual(len(condensed), 1)
        self.assertEqual(condensed.descriptor_profile_sequences.iloc[0], 2)

    def test_domain_guard_rejects_extreme_cksnap_extrapolation(self):
        root = Path(__file__).resolve().parents[1]
        data = load_data(root / "data" / "base_uesb.csv")
        y = data.best_docking_score.to_numpy(float)
        config = SurrogateConfig("BR_CKSNAP_k5", "BR", ("CKSNAP:5",))
        from sagapep.descriptors import transform_sequences

        X = transform_sequences(data.peptide_fasta_sequence, config.descriptors)
        model = fit_surrogate(X, y, config, random_state=42)
        predictor = DomainConstrainedPredictor(model, config.descriptors, X, y)
        raw, _, _, accepted = predictor.assess(["WWWWCMF"])
        guarded = predictor(["WWWWCMF"])
        self.assertLess(raw[0], y.min())
        self.assertFalse(accepted[0])
        self.assertEqual(guarded[0], predictor.rejection_fitness)

    def test_full_execution_selects_two_simple_and_two_hybrid_surrogates_by_rmse(self):
        summary = pd.DataFrame([
            {"experiment": "single_descriptors", "config": "BR_AAC", "rmse_mean": 3.0, "rmse_std": 1.0},
            {"experiment": "single_descriptors", "config": "RF_AAC", "rmse_mean": 1.0, "rmse_std": 2.0},
            {"experiment": "single_descriptors", "config": "KNN_AAC", "rmse_mean": 2.0, "rmse_std": 1.0},
            {"experiment": "hybrid_descriptors", "config": "BR_AAC_AAL", "rmse_mean": 6.0, "rmse_std": 1.0},
            {"experiment": "hybrid_descriptors", "config": "RF_AAC_AAL", "rmse_mean": 4.0, "rmse_std": 1.0},
            {"experiment": "hybrid_descriptors", "config": "KNN_AAC_AAL", "rmse_mean": 5.0, "rmse_std": 1.0},
        ])
        configurations, selected = select_top_surrogates(summary)
        self.assertEqual(
            tuple(config.name for config in configurations),
            ("RF_AAC", "KNN_AAC", "RF_AAC_AAL", "KNN_AAC_AAL"),
        )
        self.assertEqual(selected.selection_group.tolist(), ["simples", "simples", "híbridos", "híbridos"])

    def test_interactive_and_full_reproduction_share_the_same_br_trajectory(self):
        root = Path(__file__).resolve().parents[1]
        ga_config = GAConfig(population_size=8, tournament_size=2, generations=2, max_peptide_size=4)
        with TemporaryDirectory() as temporary:
            output = Path(temporary)
            full = output / "full"
            interactive = output / "interactive"
            run_reproduction(
                root / "data" / "base_uesb.csv",
                full,
                runs=1,
                seed=19,
                include_cv=False,
                ga_config=ga_config,
            )
            run_selected_experiments(
                root / "data" / "base_uesb.csv",
                interactive,
                models=("BR",),
                descriptor_sets=(("AAL",),),
                runs=1,
                seed=19,
                n_splits=2,
                n_repeats=1,
                ga_config=ga_config,
                status=lambda _message: None,
            )
            full_row = pd.read_csv(full / "ga_runs.csv").query("config == 'BR_AAL'").iloc[0]
            interactive_row = pd.read_csv(interactive / "ga_runs.csv").iloc[0]
            report = (interactive / "experiment_report.md").read_text(encoding="utf-8")
            candidates = pd.read_csv(interactive / "ga_candidates.csv")
            ranking = pd.read_csv(interactive / "experiment_ranking.csv")
            figures = sorted((interactive / "figures").glob("figura_*.png"))
        self.assertEqual(full_row.seed, interactive_row.seed)
        self.assertEqual(full_row.best_peptide, interactive_row.best_peptide)
        self.assertAlmostEqual(full_row.predicted_score, interactive_row.predicted_score)
        self.assertIn("## Sumário da configuração", report)
        self.assertIn("## Candidatos priorizados (sem duplicatas)", report)
        self.assertFalse(candidates.peptide.duplicated().any())
        self.assertNotIn("ga_best_peptide", ranking.columns)
        self.assertEqual(len(figures), 4)

    def test_mlp_convergence_warning_is_recorded_not_emitted(self):
        class WarningRegressor:
            def fit(self, X, y):
                warnings.warn("maximum iterations reached", ConvergenceWarning)
                return self

        config = SurrogateConfig("MLP_AAC", "MLP", ("AAC",))
        with patch("sagapep.surrogates.build_model", return_value=WarningRegressor()):
            with warnings.catch_warnings(record=True) as captured:
                model = fit_surrogate(np.ones((2, 1)), np.ones(2), config)
        self.assertFalse(model.sagapep_converged)
        self.assertIn("maximum iterations reached", model.sagapep_convergence_warning)
        self.assertFalse(any(issubclass(item.category, ConvergenceWarning) for item in captured))

    def test_cross_validation_reports_fold_progress(self):
        progress: list[tuple[int, int]] = []
        repeated_cv(
            np.arange(8, dtype=float).reshape(4, 2),
            np.array([-1.0, -2.0, -3.0, -4.0]),
            SurrogateConfig("BR_AAC", "BR", ("AAC",)),
            n_splits=2,
            n_repeats=1,
            progress=lambda completed, total: progress.append((completed, total)),
            verbose=False,
        )
        self.assertEqual(progress, [(1, 2), (2, 2)])


if __name__ == "__main__":
    unittest.main()
