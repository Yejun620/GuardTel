import unittest
import numpy as np
from research.consistency import project_simplex, postprocess_release, feasibility


def release(counts, sums):
    return dict(counts=np.array(counts, float).reshape(1,1,2,1),
                sums=np.array(sums, float).reshape(1,1,2,1),
                byte_edges=np.array([0,10,21]), packet_edges=np.array([0,6]))


class ConsistencyTests(unittest.TestCase):
    def assert_feasible(self, result, total):
        d=feasibility(result,total)
        self.assertAlmostEqual(d['count_total_error'],0,delta=1e-7)
        self.assertEqual(d['max_negative_count'],0)
        self.assertEqual(d['max_lower_sum_violation'],0)
        self.assertEqual(d['max_upper_sum_violation'],0)

    def test_simplex_known_solution(self):
        np.testing.assert_allclose(project_simplex([-1,3,4],5),[0,2,3])
        np.testing.assert_array_equal(project_simplex([-5,-9],0),[0,0])
        np.testing.assert_allclose(project_simplex([-5,-9],2),[2,0])

    def test_feasible_identity_and_no_mutation(self):
        r=release([2,3],[5,45]);original={k:v.copy() for k,v in r.items()}
        for method in ('sequential','joint'):
            corrected,d=postprocess_release(r,5,method,count_noise_scale=2,sum_noise_scale=40)
            for k in r:np.testing.assert_array_equal(corrected[k],r[k])
            self.assertEqual(d['weighted_squared_objective'],0)
        for k in r:np.testing.assert_array_equal(original[k],r[k])

    def test_negative_measurements_zero_mass_and_cell_bounds(self):
        r=release([-3,15],[-100,10000])
        for method in ('sequential','joint'):
            corrected,d=postprocess_release(r,10,method,count_noise_scale=2,sum_noise_scale=40)
            self.assert_feasible(corrected,10)
            zero,_=postprocess_release(r,0,method)
            np.testing.assert_array_equal(zero['counts'],0)
            np.testing.assert_array_equal(zero['sums'],0)
            self.assertTrue(d['within_bin_bounds'])

    def test_deterministic_and_joint_no_worse_weighted_objective(self):
        r=release([-1,7],[1000,-500])
        kwargs=dict(count_noise_scale=2,sum_noise_scale=40)
        seq,ds=postprocess_release(r,8,'sequential',**kwargs)
        joint,dj=postprocess_release(r,8,'joint',**kwargs)
        repeat,_=postprocess_release(r,8,'joint',**kwargs)
        self.assert_feasible(joint,8)
        np.testing.assert_array_equal(joint['counts'],repeat['counts'])
        np.testing.assert_array_equal(joint['sums'],repeat['sums'])
        self.assertLessEqual(dj['weighted_squared_objective'],ds['weighted_squared_objective']+1e-6)

    def test_joint_matches_small_independent_dense_search(self):
        r=release([1,4],[15,25])
        result,d=postprocess_release(r,5,'joint',count_noise_scale=2,sum_noise_scale=40)
        c=np.linspace(0,5,100001)
        s1=np.clip(15,0,9*c);s2=np.clip(25,10*(5-c),20*(5-c))
        objective=.5*(((c-1)/2)**2+(((5-c)-4)/2)**2+((s1-15)/40)**2+((s2-25)/40)**2)
        self.assertLessEqual(d['weighted_squared_objective'],objective.min()+1e-7)
        self.assertAlmostEqual(float(result['counts'][0,0,0,0]),float(c[objective.argmin()]),delta=.0001)

    def test_large_release_mass_and_joint_objective(self):
        rng=np.random.default_rng(91)
        shape=(4,6,22,18)  # actual experiment order of magnitude: 9,504 cells
        edges=np.rint(np.linspace(0,1048577,23)).astype(int)
        counts=rng.poisson(50000/np.prod(shape),shape)+rng.laplace(0,2,shape)
        sums=rng.laplace(0,2097152,shape)+np.maximum(counts,0)*1000
        r=dict(counts=counts,sums=sums,byte_edges=edges,
               packet_edges=np.arange(19))
        sequential,ds=postprocess_release(r,50000,'sequential')
        joint,dj=postprocess_release(r,50000,'joint')
        self.assert_feasible(joint,50000)
        self.assertLessEqual(dj['weighted_squared_objective'],
                             ds['weighted_squared_objective']+1e-5)
        self.assertLessEqual(dj['iterations'],200)

    def test_invalid_inputs_fail(self):
        for bad in (release([np.nan,1],[1,1]),release([1,1],[np.inf,1])):
            with self.assertRaises(ValueError):postprocess_release(bad,2)
        r=release([1,1],[1,10])
        for kwargs in (dict(public_n=-1),dict(public_n=2,count_noise_scale=0),dict(public_n=2,method='unknown')):
            with self.assertRaises(ValueError):postprocess_release(r,**kwargs)
        r['byte_edges']=np.array([0,0,21])
        with self.assertRaises(ValueError):postprocess_release(r,2)

    def test_singleton_byte_bin_has_exact_sum(self):
        r=dict(counts=np.array([[[[2.]]]]),sums=np.array([[[[999.]]]]),
               byte_edges=np.array([7,8]),packet_edges=np.array([0,2]))
        for method in ('sequential','joint'):
            result,_=postprocess_release(r,3,method,count_noise_scale=2,sum_noise_scale=40)
            self.assert_feasible(result,3)
            self.assertAlmostEqual(float(result['sums'].item()),21)

if __name__=='__main__':unittest.main()
