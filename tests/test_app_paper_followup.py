import unittest
from scripts.paper_followup_common import planned_jobs,prerequisites
from scripts.paper_followup_prepare import select_indices


class FollowupTests(unittest.TestCase):
    def test_schedule_and_barrier(self):
        jobs=planned_jobs();self.assertEqual(len(jobs),24)
        self.assertEqual(sum(j['phase']=='A' for j in jobs),8)
        self.assertEqual(len({j['id'] for j in jobs}),24)
        expensive=next(j for j in jobs if j.get('resource_dependency'))
        self.assertFalse(prerequisites(expensive,set(),True))
        self.assertTrue(prerequisites(expensive,{'profile_scale200k'},True))
        self.assertFalse(prerequisites(expensive,{'profile_scale200k'},False))

    def test_row_disjoint_nested_deterministic(self):
        import numpy as np
        a=select_indices(1000,np.arange(100),200,71)
        b=select_indices(1000,np.arange(100),200,71)
        self.assertTrue(np.array_equal(a,b));self.assertEqual(len(set(a)),200)
        self.assertFalse(set(a)&set(range(100)))
        self.assertTrue(set(a[:50])<=set(a[:100])<=set(a))
        with self.assertRaises(ValueError):select_indices(10,[0,0],2,1)


if __name__=='__main__':unittest.main()
