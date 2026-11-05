import unittest
import numpy as np
from research.hybrid import serialize_summary,metadata_bytes,select_summaries,predict_hybrid

class HybridTests(unittest.TestCase):
    def setUp(self):
        self.c={'protocol':dict(fields=['protocol'],counts=np.array([10.,20.,30.,40.]),sums=np.array([100.,200.,300.,400.]))}
        self.blobs={k:serialize_summary(v) for k,v in self.c.items()}
        self.base={'archive_rows_public':100,'continuous_caps':[1000,100]}
        self.q=[{'aggregate':'count','predicates':[{'field':'protocol','op':'eq','value':0}]}]
    def test_exact_budget_accounting(self):
        cap=100+len(metadata_bytes(self.base,['protocol'],self.c))+len(self.blobs['protocol'])
        chosen,_=select_summaries(self.c,self.blobs,{},self.q,[20],self.base,100,cap,'discrepancy',7)
        self.assertEqual(chosen,['protocol'])
        chosen,_=select_summaries(self.c,self.blobs,{},self.q,[20],self.base,100,cap-1,'discrepancy',7)
        self.assertEqual(chosen,[])
    def test_infeasible_model_and_generator_only(self):
        c,_=select_summaries(self.c,self.blobs,{},self.q,[20],self.base,100,1,'uniform',7)
        self.assertIsNone(c)
        c,_=select_summaries(self.c,self.blobs,{},self.q,[20],self.base,100,10000,'generator_only',7)
        self.assertEqual(c,[])
    def test_summary_and_fallback_route(self):
        qs=self.q+[{'aggregate':'count','predicates':[{'field':'port','op':'eq','value':0}]}]
        values,routes=predict_hybrid(['protocol'],self.c,{},qs,[99,77])
        self.assertEqual(values,[10,77]);self.assertEqual(routes,['protocol','generator'])
    def test_discrepancy_is_from_private_input(self):
        _,scores=select_summaries(self.c,self.blobs,{},self.q,[10],self.base,100,10000,'discrepancy',7)
        self.assertEqual(scores['protocol'],0)
        _,scores=select_summaries(self.c,self.blobs,{},self.q,[20],self.base,100,10000,'discrepancy',7)
        self.assertAlmostEqual(scores['protocol'],.1/len(self.blobs['protocol']))

if __name__=='__main__':unittest.main()
