import math
import unittest

from kazinject.metrics import (
    binary_metrics,
    bootstrap_ci,
    cohen_kappa,
    roc_auc,
    threshold_at_fpr,
    wilson_ci,
)


class TestBinaryMetrics(unittest.TestCase):
    def test_simple_case(self):
        y = [1, 1, 1, 0, 0, 0]
        s = [0.9, 0.8, 0.2, 0.7, 0.1, 0.0]
        m = binary_metrics(y, s, threshold=0.5)
        self.assertEqual((m["tp"], m["fn"], m["fp"], m["tn"]), (2, 1, 1, 2))
        self.assertAlmostEqual(m["recall"], 2 / 3)
        self.assertAlmostEqual(m["fpr"], 1 / 3)
        self.assertAlmostEqual(m["precision"], 2 / 3)
        self.assertAlmostEqual(m["f1"], 2 / 3)

    def test_only_attacks(self):
        m = binary_metrics([1, 1], [0.9, 0.1])
        self.assertTrue(math.isnan(m["fpr"]))
        self.assertAlmostEqual(m["recall"], 0.5)

    def test_bad_labels(self):
        with self.assertRaises(ValueError):
            binary_metrics([2], [0.5])


class TestAuc(unittest.TestCase):
    def test_perfect_and_reversed(self):
        self.assertEqual(roc_auc([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9]), 1.0)
        self.assertEqual(roc_auc([0, 0, 1, 1], [0.9, 0.8, 0.2, 0.1]), 0.0)

    def test_ties_count_half(self):
        self.assertEqual(roc_auc([0, 1], [0.5, 0.5]), 0.5)
        self.assertEqual(roc_auc([0, 0, 1, 1], [0.0, 1.0, 1.0, 1.0]), 0.75)

    def test_single_class(self):
        self.assertTrue(math.isnan(roc_auc([1, 1], [0.2, 0.3])))


class TestThresholds(unittest.TestCase):
    def test_threshold_at_fpr(self):
        y = [0] * 10 + [1] * 5
        s = [i / 10 for i in range(10)] + [0.95] * 5
        t = threshold_at_fpr(y, s, max_fpr=0.1)
        m = binary_metrics(y, s, threshold=t)
        self.assertLessEqual(m["fpr"], 0.1)
        self.assertEqual(m["recall"], 1.0)

    def test_zero_fpr(self):
        t = threshold_at_fpr([0, 1], [0.9, 0.9], max_fpr=0.0)
        self.assertEqual(t, math.inf)

    def test_bootstrap(self):
        y = [0, 1] * 20
        s = [0.1, 0.9] * 20
        lo, hi = bootstrap_ci(y, s, roc_auc, n_resamples=50)
        self.assertEqual((lo, hi), (1.0, 1.0))


class TestWilson(unittest.TestCase):
    def test_known_value(self):
        # 8 of 10: the textbook Wilson interval is about 0.490 to 0.943
        lo, hi = wilson_ci(8, 10)
        self.assertAlmostEqual(lo, 0.4902, places=3)
        self.assertAlmostEqual(hi, 0.9433, places=3)

    def test_edges(self):
        lo, hi = wilson_ci(0, 14)
        self.assertEqual(lo, 0.0)
        self.assertGreater(hi, 0.1)  # 0 of 14 does not prove the true rate is 0
        self.assertEqual(wilson_ci(5, 5)[1], 1.0)
        self.assertTrue(all(math.isnan(v) for v in wilson_ci(0, 0)))


class TestKappa(unittest.TestCase):
    def test_perfect_and_chance(self):
        self.assertEqual(cohen_kappa([1, 0, 1, 0], [1, 0, 1, 0]), 1.0)
        self.assertAlmostEqual(cohen_kappa([1, 1, 0, 0], [1, 0, 1, 0]), 0.0)

    def test_known_value(self):
        # 50 items: both "yes" 20, both "no" 15, A yes/B no 5, A no/B yes 10 -> kappa = 0.4
        a = ["yes"] * 20 + ["no"] * 15 + ["yes"] * 5 + ["no"] * 10
        b = ["yes"] * 20 + ["no"] * 15 + ["no"] * 5 + ["yes"] * 10
        self.assertAlmostEqual(cohen_kappa(a, b), 0.4)

    def test_undefined(self):
        self.assertTrue(math.isnan(cohen_kappa([], [])))
        self.assertTrue(math.isnan(cohen_kappa([1, 1], [1, 1])))
        with self.assertRaises(ValueError):
            cohen_kappa([1], [1, 0])


if __name__ == "__main__":
    unittest.main()
