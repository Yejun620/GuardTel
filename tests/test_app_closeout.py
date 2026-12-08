import unittest
import numpy as np
from scripts.paper_closeout_common import sampling_jobs,STAGES
from scripts.paper_closeout_worker import metric


class CloseoutTests(unittest.TestCase):
    def test_disjoint_valid_rng_streams(self):
        jobs=sampling_jobs();seeds=[s for j in jobs for s in j['generation_seeds']]
        self.assertEqual(len(jobs),24);self.assertEqual(len(set(seeds)),120)
        self.assertTrue(all(0<=s<2**32 for s in seeds))
        self.assertTrue(all(len(set(j['generation_seeds']))==5 for j in jobs))

    def test_undefined_answer_and_false_empty_are_unsafe(self):
        truth=dict(point=np.array([100.,np.nan,50.]),support=np.array([2,0,1]),floor=np.ones(3))
        result=metric(np.array([150.,4.,np.nan]),np.array([1,1,2]),truth)
        self.assertEqual(result['serious_errors'],0)  # exact error-budget boundary is accepted
        self.assertEqual(result['invalid_numeric_on_undefined'],1)
        self.assertEqual(result['unsafe_answers'],2)
        self.assertEqual(result['service_risk'],2/3)

    def test_repeated_seeds_preserve_denominators(self):
        truth=dict(point=np.array([10.,20.]),support=np.array([1,1]),floor=np.ones(2))
        result=metric(np.array([[10.,np.nan],[10.,40.]]),np.array([[1,0],[1,1]]),truth)
        self.assertEqual(result['query_seed_pairs'],4)
        self.assertEqual(result['numeric_answers'],3)
        self.assertEqual(result['numeric_coverage'],.75)
        self.assertEqual(result['numeric_risk'],1/3)
        subset=metric(np.array([[10.,np.nan],[10.,40.]]),np.array([[1,0],[1,1]]),truth,np.array([True,False]))
        self.assertEqual(subset['query_seed_pairs'],2)
        self.assertEqual(subset['numeric_coverage'],1)

    def test_publish_requires_every_scientific_stage(self):
        self.assertEqual(STAGES[-1][1],list(range(1,8)))
        self.assertIn(4,STAGES[6][1])


if __name__=='__main__':unittest.main()
