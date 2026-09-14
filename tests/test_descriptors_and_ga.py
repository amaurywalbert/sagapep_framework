import unittest

import numpy as np
from sklearn.neural_network import MLPRegressor

from sagapep.descriptors import aac, aal, cksaagp, cksnap
from sagapep.experiment import SURROGATE_EXPERIMENTS
from sagapep.ga import GAConfig, GeneticAlgorithm
from sagapep.surrogates import build_model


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


if __name__ == "__main__":
    unittest.main()
