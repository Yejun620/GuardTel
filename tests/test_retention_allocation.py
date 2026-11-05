import itertools,unittest
import numpy as np
from research.four_field import FIELDS
from research.privacy_allocation import public_weights,release_marginals
from research.marginals import answer_marginals

class AllocationTests(unittest.TestCase):
    def setUp(self):
        self.edges={'bytes':np.array([0,10,21]),'packets':np.array([0,2,6])}
        self.families=[list(x) for x in itertools.combinations(FIELDS,3)]
        self.queries=[dict(aggregate='count',predicates=[dict(field='protocol',op='eq',value=0),dict(field='port',op='eq',value=1),dict(field='packets',op='range',value=[2,6])])]
        self.rows=np.array([[0,1,5,1],[0,1,12,3],[1,2,17,4]],float)
    def test_weights_are_public_positive_and_budget_sums(self):
        for policy in ('uniform','frequency','cell_weighted'):
            weights=public_weights(self.queries,self.edges,self.families,policy)
            self.assertAlmostEqual(sum(weights.values()),1)
            self.assertTrue(all(w>0 for w in weights.values()))
            m,d=release_marginals(self.rows,self.edges,self.families,weights,byte_cap=20,public_n=3)
            self.assertAlmostEqual(sum(x['count_epsilon']+x['sum_epsilon'] for x in d.values()),2)
            self.assertIsNotNone(answer_marginals(m,self.edges,self.queries[0])['value'])
    def test_projected_counts_and_bounds_and_determinism(self):
        weights=public_weights(self.queries,self.edges,self.families,'cell_weighted')
        a,d=release_marginals(self.rows,self.edges,self.families,weights,byte_cap=20,public_n=3)
        b,_=release_marginals(self.rows,self.edges,self.families,weights,byte_cap=20,public_n=3)
        for key in a:
            self.assertAlmostEqual(a[key]['counts'].sum(),3)
            np.testing.assert_array_equal(a[key]['counts'],b[key]['counts'])
            np.testing.assert_array_equal(a[key]['sums'],b[key]['sums'])
            self.assertEqual(d[key]['max_lower_violation'],0)
            self.assertEqual(d[key]['max_upper_violation'],0)
    def test_invalid_budget_weights_fail(self):
        weights=public_weights(self.queries,self.edges,self.families)
        weights[next(iter(weights))]+=1e-6
        with self.assertRaises(ValueError):release_marginals(self.rows,self.edges,self.families,weights,byte_cap=20,public_n=3)
        weights=public_weights(self.queries,self.edges,self.families)
        weights[next(iter(weights))]=0
        with self.assertRaises(ValueError):release_marginals(self.rows,self.edges,self.families,weights,byte_cap=20,public_n=3)

if __name__=='__main__':unittest.main()
