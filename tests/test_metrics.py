"""P2-4/P2-5: labels, selective risk with ties, curves, AUROC, bootstrap, baseline scores."""
import math
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
try:
    import numpy as np
    from guardtel.contract import load_contract
    from guardtel import metrics as M
    from guardtel.baselines import score
    HAVE = True
except ImportError:
    HAVE = False

COUNT = {'aggregate': {'function': 'count', 'column': None}}
SUM = {'aggregate': {'function': 'sum', 'column': 'IN_BYTES'}}
MEAN = {'aggregate': {'function': 'mean', 'column': 'FLOW_DURATION_MILLISECONDS'}}


@unittest.skipUnless(HAVE, 'numpy/scipy not installed')
class Labels(unittest.TestCase):
    def setUp(self):
        self.c = load_contract()

    def test_count_relative_and_floor(self):
        self.assertFalse(M.serious(149, 100, COUNT, self.c))   # 49 < 50
        self.assertTrue(M.serious(151, 100, COUNT, self.c))    # 51 > 50
        self.assertFalse(M.serious(12, 3, COUNT, self.c))      # 9 < floor 10
        self.assertTrue(M.serious(15, 3, COUNT, self.c))
        self.assertFalse(M.serious(10, 0, COUNT, self.c))      # zero truth: serious iff > 10
        self.assertTrue(M.serious(10.5, 0, COUNT, self.c))

    def test_sum_floor_and_mean_cases(self):
        self.assertFalse(M.serious(49000, 0, SUM, self.c))
        self.assertTrue(M.serious(50000, 0, SUM, self.c))
        self.assertIsNone(M.serious(None, 5.0, MEAN, self.c))  # forced abstention
        self.assertIsNone(M.serious(None, None, MEAN, self.c))
        self.assertTrue(M.serious(3.0, None, MEAN, self.c))    # mean of empty true set
        self.assertFalse(M.serious(9.0, 0.5, MEAN, self.c))    # 8.5 < 10 ms floor

    def test_sensitivity_override(self):
        self.assertTrue(M.serious(130, 100, COUNT, self.c, tau_rel=0.25))


@unittest.skipUnless(HAVE, 'numpy/scipy not installed')
class SelectiveRisk(unittest.TestCase):
    def test_simple_order(self):
        r = M.risk_at([1, 2, 3, 4], [0, 0, 1, 1], [1, 1, 1, 1], 2)
        self.assertEqual(r['risk'], 0.0)
        r = M.risk_at([1, 2, 3, 4], [0, 0, 1, 1], [1, 1, 1, 1], 3)
        self.assertAlmostEqual(r['risk'], 1 / 3)

    def test_tie_split_by_cutoff_is_fractional(self):
        # group {0.5,0.5,0.5} holds one serious; answering 2 of it adds 2/3 expected serious
        r = M.risk_at([0.1, 0.5, 0.5, 0.5], [0, 1, 0, 0], [1, 1, 1, 1], 3)
        self.assertAlmostEqual(r['expected_serious'], 2 / 3)
        self.assertAlmostEqual(r['risk'], (2 / 3) / 3)

    def test_forced_abstentions_never_answered(self):
        r = M.risk_at([5, 1, 2], [0, 1, 0], [1, 0, 1], 3)
        self.assertEqual(r['answered'], 2)
        self.assertFalse(r['feasible'])
        self.assertEqual(r['risk'], 0.0)

    def test_answer_count_rounding(self):
        self.assertEqual(M.answer_count(96, 0.7), 67)
        self.assertEqual(M.answer_count(384, 0.7), 269)
        self.assertEqual(M.answer_count(10, 0.25), 3)  # 2.5 rounds half up

    def test_curve_matches_point_queries_and_aurc(self):
        s, y, a = [3, 1, 2, 2, 9], [1, 0, 1, 0, 1], [1, 1, 1, 1, 0]
        cov, risk = M.risk_coverage_curve(s, y, a)
        for k in range(1, 5):
            self.assertAlmostEqual(risk[k - 1], M.risk_at(s, y, a, k)['risk'])
            self.assertAlmostEqual(cov[k - 1], k / 5)
        self.assertAlmostEqual(M.aurc(s, y, a), float(np.mean(risk)))

    def test_all_or_none_serious(self):
        self.assertEqual(M.selective_risk([1, 2, 3], [1, 1, 1], [1, 1, 1], 0.7)['risk'], 1.0)
        self.assertEqual(M.selective_risk([1, 2, 3], [0, 0, 0], [1, 1, 1], 0.7)['risk'], 0.0)


@unittest.skipUnless(HAVE, 'numpy/scipy not installed')
class RankingAndBootstrap(unittest.TestCase):
    def test_auroc(self):
        self.assertEqual(M.auroc([1, 2, 3, 4], [0, 0, 1, 1]), 1.0)
        self.assertEqual(M.auroc([4, 3, 2, 1], [0, 0, 1, 1]), 0.0)
        self.assertEqual(M.auroc([1, 1, 1, 1], [0, 1, 0, 1]), 0.5)
        self.assertEqual(M.auroc([1, math.inf, 2], [0, 1, 0]), 1.0)
        self.assertIsNone(M.auroc([1, 2], [1, 1]))

    def test_bootstrap_reproducible_and_stratified(self):
        strata = [0] * 3 + [1] * 5
        a = [x.tolist() for x in M.bootstrap_indices(8, 5, 310, strata=strata)]
        b = [x.tolist() for x in M.bootstrap_indices(8, 5, 310, strata=strata)]
        self.assertEqual(a, b)
        for idx in a:
            self.assertEqual(sum(i < 3 for i in idx), 3)

    def test_cluster_bootstrap_keeps_clusters_whole(self):
        clusters = ['a', 'a', 'b', 'c', 'c', 'c']
        for idx in M.bootstrap_indices(6, 20, 1, clusters=clusters):
            picked = [clusters[i] for i in idx]
            for c in set(picked):
                self.assertEqual(picked.count(c) % clusters.count(c), 0)

    def test_baseline_directions(self):
        lo = {'support': 1000, 's_var': 0.1, 'd_seed': 0.1, 'd_all': 0.2}
        hi = {'support': 2, 's_var': 3.0, 'd_seed': math.inf, 'd_all': 5.0}
        for policy in ('support_only', 'variance_only', 'disagreement_seed', 'disagreement_all'):
            self.assertLess(score(policy, lo), score(policy, hi), policy)


if __name__ == '__main__':
    unittest.main()
