import unittest
import numpy as np
from research.representations import public_edges,encode_bytes,release,answer


class ZeroNoise:
    def laplace(self,loc,scale,size): return np.zeros(size)


class RepresentationTests(unittest.TestCase):
    cfg=dict(byte_cap=1048576,bin_count=100,log_unit_bins=16,epsilon_total=2)

    def test_edges_boundaries_and_clipping(self):
        for kind in ('uniform','log'):
            e=public_edges(kind)
            self.assertEqual(len(e),101)
            idx,vals=encode_bytes([-1,0,e[1]-1,e[1],1048576,1048577],e)
            np.testing.assert_array_equal(idx,[0,0,0,1,99,99])
            self.assertEqual(vals[-1],1048576)

    def test_no_noise_group_sums_are_exact(self):
        for method in ('group_counts_sums','uniform_counts_group_sums','log_counts_group_sums'):
            a=release([0,0,1],[3,3,2],[10,30,100],method,ZeroNoise(),self.cfg)
            pred=answer(a)
            np.testing.assert_array_equal(pred[3],[2,40])
            np.testing.assert_array_equal(pred[8],[1,100])
            self.assertEqual(pred[:,0].sum(),3)
            self.assertEqual(pred[:,1].sum(),140)

    def test_replace_one_vector_sensitivity(self):
        cap=self.cfg['byte_cap']
        for method in ('group_counts_sums','log_counts_group_sums'):
            a=release([0],[0],[cap],method,ZeroNoise(),self.cfg)
            b=release([3],[5],[cap],method,ZeroNoise(),self.cfg)
            self.assertEqual(abs(a['counts']-b['counts']).sum(),2)
            self.assertEqual(abs(a['sums']-b['sums']).sum(),2*cap)

    def test_seeded_outputs_respect_bounds(self):
        for method in ('group_counts_sums','uniform_counts_group_sums','log_counts_group_sums'):
            pred=answer(release([0],[0],[100],method,np.random.default_rng(7),self.cfg))
            self.assertTrue(np.isfinite(pred).all())
            self.assertTrue((pred>=0).all())
            self.assertTrue((pred[:,1]<=self.cfg['byte_cap']*pred[:,0]+1e-6).all())

if __name__=='__main__':unittest.main()
