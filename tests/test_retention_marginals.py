import unittest
import numpy as np
from research.marginals import build_marginals,project_marginals,answer_marginals
from research.four_field import build_release,answer_cells

class ZeroNoise:
    def __init__(self):self.scales=[]
    def laplace(self,loc,scale,size):self.scales.append(scale);return np.zeros(size)

class MarginalTests(unittest.TestCase):
    def setUp(self):
        self.edges={'bytes':np.array([0,10,21]),'packets':np.array([0,2,6])}
        self.data=np.array([[0,1,5,1],[0,1,12,3],[1,2,17,4]],float)
        self.families=[['protocol','port'],['bytes'],['packets']]
    def test_shared_budget_and_exact_noiseless_sum(self):
        rng=ZeroNoise();m=build_marginals(self.data,self.edges,self.families,rng,epsilon=2,cap=20)
        self.assertEqual(rng.scales,[6,120,6,120,6,120])
        q={'aggregate':'sum_bytes','predicates':[{'field':'packets','op':'range','value':[2,6]}]}
        self.assertEqual(answer_marginals(m,self.edges,q)['value'],29)
    def test_projection_preserves_covered_full_grid_answers(self):
        full=build_release(self.data,self.edges,np.random.default_rng(4),dict(epsilon_count=1,epsilon_sum=1,byte_cap=20))
        m=project_marginals(full,self.families)
        for agg in ('count','sum_bytes'):
            q={'aggregate':agg,'predicates':[{'field':'protocol','op':'eq','value':0}]}
            self.assertAlmostEqual(answer_marginals(m,self.edges,q)['value'],answer_cells(full,q))
    def test_single_summary_routing_and_unsupported_combination(self):
        m=build_marginals(self.data,self.edges,self.families,ZeroNoise(),epsilon=2,cap=20)
        q={'aggregate':'count','predicates':[]}
        self.assertEqual(answer_marginals(m,self.edges,q)['value'],3)
        q['predicates']=[{'field':'bytes','op':'range','value':[0,10]},{'field':'packets','op':'range','value':[0,2]}]
        self.assertIsNone(answer_marginals(m,self.edges,q)['value'])

if __name__=='__main__':unittest.main()
