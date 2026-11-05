import unittest
import numpy as np
from research.bn_expectation import enumerate_bn, rounded_uniform_mean


class ExactBNTests(unittest.TestCase):
    def test_integer_rounding_not_just_midpoint(self):
        self.assertAlmostEqual(float(rounded_uniform_mean(0,.75)),1/3)
        self.assertAlmostEqual(float(rounded_uniform_mean(0,2)),1)

    def test_conditional_and_missing_parent_fallback(self):
        def attr(bins,cat=True):
            return dict(distribution_bins=bins, distribution_probabilities=[.25,.75],
                        is_categorical=cat,data_type='Integer',max=4)
        d=dict(attribute_description={'parent':attr([0,1]),'bytes':attr([0,2],False)},
               bayesian_network=[['bytes',['parent']]],
               conditional_probabilities={'parent':[.6,.4],'bytes':{'[0]':[1,0]}})
        prob,val=enumerate_bn(d)
        # For parent 0, byte mean is 1; for parent 1 fallback mean is .25*1+.75*3.
        self.assertAlmostEqual(float(np.dot(prob,val['bytes'])),.6*1+.4*2.5)
        self.assertAlmostEqual(float(prob[val['parent']==1].sum()),.4)

    def test_mass_validation_and_enumeration_cap(self):
        d=dict(attribute_description={'x':dict(distribution_bins=[0,1],is_categorical=True),
                                     'y':dict(distribution_bins=[0,1],is_categorical=True,distribution_probabilities=[.5,.5])},
               bayesian_network=[['y',['x']]],conditional_probabilities={'x':[.5,.5],'y':{}})
        with self.assertRaises(ValueError): enumerate_bn(d,max_cells=3)
        d['conditional_probabilities']['x']=[.5,.1]
        with self.assertRaises(ValueError): enumerate_bn(d)

if __name__=='__main__':unittest.main()
