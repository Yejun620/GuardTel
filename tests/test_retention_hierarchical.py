import unittest
import numpy as np
from research.hierarchical_baseline import hierarchy_levels,reconcile_hierarchy,release_hierarchical

class HierarchicalTests(unittest.TestCase):
    def test_noiseless_reconciliation_identity(self):
        levels=hierarchy_levels(np.array([1.,2.,3.,4.,5.]),4)
        corrected=reconcile_hierarchy(levels,15,4)
        for before,after in zip(levels,corrected):np.testing.assert_allclose(before,after,atol=1e-12)
        self.assertEqual(len(levels[-1]),16)
    def test_matches_independent_constrained_weighted_least_squares(self):
        levels=[np.array([999.]),np.array([3.,12.]),np.array([-1.,4.,5.,9.])]
        actual=reconcile_hierarchy(levels,10,2,variances=[1,3,2])[-1]
        A=np.vstack([np.array([[1,1,0,0],[0,0,1,1]]),np.eye(4)])
        y=np.r_[levels[1],levels[2]];w=np.r_[np.repeat(1/3,2),np.repeat(1/2,4)]
        gram=A.T@(w[:,None]*A);rhs=A.T@(w*y)
        K=np.block([[gram,np.ones((4,1))],[np.ones((1,4)),np.zeros((1,1))]])
        reference=np.linalg.solve(K,np.r_[rhs,10])[:4]
        np.testing.assert_allclose(actual,reference,atol=1e-12)
        self.assertAlmostEqual(actual.sum(),10)
    def test_mass_bounds_determinism_and_budget_ledger(self):
        data=np.array([[0,1,5,1],[0,1,12,3],[1,2,17,4]],float)
        edges={'bytes':np.array([0,10,21]),'packets':np.array([0,2,6])}
        a,d=release_hierarchical(data,edges,7,3,byte_cap=20)
        b,_=release_hierarchical(data,edges,7,3,byte_cap=20)
        np.testing.assert_array_equal(a['counts'],b['counts'])
        np.testing.assert_array_equal(a['sums'],b['sums'])
        self.assertAlmostEqual(a['counts'].sum(),3)
        self.assertTrue((a['counts']>=0).all())
        self.assertEqual(d['max_lower_sum_violation'],0)
        self.assertEqual(d['max_upper_sum_violation'],0)
        self.assertEqual(d['epsilon_total'],2)
        self.assertEqual(d['count_l1_sensitivity'],2*d['nonroot_levels'])
        self.assertEqual(d['count_noise_scale'],2*d['nonroot_levels'])
        self.assertEqual(d['sum_noise_scale'],40)
        self.assertEqual(d['padded_leaves'],256)
        self.assertEqual(d['real_leaves'],96)
    def test_zero_public_archive(self):
        edges={'bytes':np.array([0,10,21]),'packets':np.array([0,2,6])}
        r,d=release_hierarchical(np.empty((0,4)),edges,7,0,byte_cap=20)
        np.testing.assert_array_equal(r['counts'],0);np.testing.assert_array_equal(r['sums'],0)
    def test_neighbor_count_query_vector_sensitivity_bound(self):
        # A replacement moves one unit between leaf positions; inspect ALL levels.
        for size in (3,5,16):
            for i in range(size):
                a=np.zeros(size);a[i]=1
                b=np.zeros(size);b[(i+1)%size]=1
                la=hierarchy_levels(a,4);lb=hierarchy_levels(b,4)
                sensitivity=sum(np.abs(x-y).sum() for x,y in zip(la[1:],lb[1:]))
                self.assertLessEqual(sensitivity,2*(len(la)-1))
    def test_public_root_ignores_input_root_measurement(self):
        a=[np.array([1000]),np.array([1.,2.,3.,4.])]
        b=[np.array([-1000]),np.array([1.,2.,3.,4.])]
        np.testing.assert_array_equal(reconcile_hierarchy(a,10,4)[-1],reconcile_hierarchy(b,10,4)[-1])

if __name__=='__main__':unittest.main()
