import unittest
import numpy as np
from research.four_field import build_release,sample_release,answer_cells,answer_rows
from research.evaluator import evaluate

class ZeroNoise:
    def laplace(self,loc,scale,size):return np.zeros(size)

class FourFieldTests(unittest.TestCase):
    def setUp(self):
        self.data=np.array([[0,1,5,1],[0,1,12,3],[1,2,17,4]],float)
        self.edges={'bytes':np.array([0,10,21]),'packets':np.array([0,2,6])}
        self.cfg=dict(epsilon_count=1,epsilon_sum=1,byte_cap=20)
        self.release=build_release(self.data,self.edges,ZeroNoise(),self.cfg)
    def test_stored_sums_packet_and_byte_coverage(self):
        q=dict(aggregate='sum_bytes',predicates=[dict(field='packets',op='range',value=[2,6])])
        self.assertEqual(answer_cells(self.release,q),29)
        q['predicates'].append(dict(field='bytes',op='range',value=[10,21]))
        self.assertEqual(answer_cells(self.release,q),29)
        q['predicates'][-1]['value']=[11,21]
        self.assertIsNone(answer_cells(self.release,q))
    def test_independent_evaluator_agreement(self):
        q=dict(aggregate='sum_bytes',predicates=[dict(field='protocol',op='eq',value=0),dict(field='packets',op='range',value=[2,6])])
        rows=[dict(zip(['protocol','port','bytes','packets'],r)) for r in self.data]
        expected=evaluate(rows,[('protocol','eq',0),('packets','range',[2,6])],archive_rows=30,byte_cap=20)['sum_bytes']
        self.assertEqual(answer_rows(self.data,q,30),expected)
    def test_sampling_support_and_count_normalization(self):
        rows=sample_release(self.release,30000,np.random.default_rng(11))
        self.assertTrue(((rows[:,2]>=0)&(rows[:,2]<=20)).all())
        self.assertTrue(((rows[:,3]>=0)&(rows[:,3]<=5)).all())
        q=dict(aggregate='count',predicates=[])
        self.assertEqual(answer_rows(rows,q,3),3)
        q['predicates']=[dict(field='protocol',op='eq',value=1)]
        self.assertAlmostEqual(answer_rows(rows,q,3),1,delta=.04)

if __name__=='__main__':unittest.main()
