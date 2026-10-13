import unittest
import warnings
from unittest.mock import patch

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPRegressor
from sklearn.neighbors import KNeighborsRegressor
from sklearn.svm import SVR

from sagapep.descriptors import aac, aal, cksaagp, cksnap
from sagapep.experiment import SURROGATE_EXPERIMENTS
from sagapep.ga import GAConfig, GeneticAlgorithm
from sagapep.interactive import AVAILABLE_MODELS, descriptor_sets_for_all_combinations
from sagapep.surrogates import (
    LegacyFeatureNormalizer,
    SurrogateConfig,
    build_model,
    fit_surrogate,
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


class ExperimentCoverageTests(unittest.TestCase):
    def test_all_experiments_from_the_dissertation_are_enumerated(self):
        self.assertEqual(len(SURROGATE_EXPERIMENTS["single_descriptors"]), 20)
        self.assertEqual(len(SURROGATE_EXPERIMENTS["hybrid_descriptors"]), 30)
        self.assertEqual(len(SURROGATE_EXPERIMENTS["cksnap_k_sweep"]), 25)
        self.assertEqual(len(SURROGATE_EXPERIMENTS["cksaagp_k_sweep"]), 25)
        self.assertEqual(sum(map(len, SURROGATE_EXPERIMENTS.values())), 100)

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


if __name__ == "__main__":
    unittest.main()
