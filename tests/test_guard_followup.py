import unittest
import numpy as np
from scripts.guard_followup_math import auc,auc_interval,risk_curve


class FollowupRankingTests(unittest.TestCase):
    def test_auc_handles_ties_and_direction(self):
        self.assertEqual(auc([0,1],[False,True]),1.)
        self.assertEqual(auc([1,0],[False,True]),0.)
        self.assertEqual(auc([1,1],[False,True]),.5)
        self.assertIsNone(auc([0,1],[True,True]))

    def test_risk_curve_never_breaks_score_ties(self):
        curve=risk_curve([.1,.1,.2,.3],[False,True,False,True])
        self.assertEqual([v['accepted'] for v in curve],[2,3,4])
        self.assertEqual(curve[0]['risk'],.5)
        self.assertEqual(curve[1]['hindsight_minimum_risk'],1/3)
        self.assertEqual(curve[0]['random_expected_risk'],.5)

    def test_cluster_replicas_do_not_inflate_bootstrap_group_count(self):
        a=auc_interval([0,0,1,1],[False,False,True,True],['a','a','b','b'],repeats=50)
        self.assertEqual(a['query_clusters'],2)
        self.assertEqual(a['auc'],1.)
        self.assertLess(a['defined_replicates'],50)

    def test_weighted_auc_matches_expanded_rows(self):
        s=np.array([1,2,2,4]);e=np.array([False,True,False,True]);w=np.array([1,2,3,2])
        self.assertAlmostEqual(auc(s,e,w),auc(np.repeat(s,w),np.repeat(e,w)))


if __name__=='__main__':unittest.main()
