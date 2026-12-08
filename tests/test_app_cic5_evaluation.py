import unittest
import numpy as np
from unittest.mock import patch
from scripts.paper_cic5_resources import fingerprint


class FiveSeedEvaluationTests(unittest.TestCase):
    def test_cost_serving_obeys_certificate_empty_and_model_rules(self):
        from scripts.paper_cic5_resources import serve
        class Fixed:
            def __init__(self,value):self.value=value
            def evaluate(self,query):return self.value
        floors=dict(count=10,quantile=1)
        tables=[Fixed(dict(point=x,support=5)) for x in (17.,18.,19.)]
        g=dict(point=None,certified=False,empty_certified=False,nonempty_certified=True)
        q=dict(family='count')
        self.assertEqual(serve(q,'large_histogram_both',Fixed(g),tables,None,floors),(17.,1))
        rules=dict(count=dict(chosen=dict(cutoff=None)))
        self.assertEqual(serve(q,'large_histogram_calibrated',Fixed(g),tables,rules,floors),(None,0))
        rules['count']['chosen']['cutoff']=.25
        self.assertEqual(serve(q,'large_histogram_calibrated',Fixed(g),tables,rules,floors),(17.,1))
        self.assertEqual(serve(dict(family='quantile'),'large_histogram_both',Fixed(dict(g,nonempty_certified=False)),tables,None,floors),(None,0))
        empty=dict(g,empty_certified=True)
        self.assertEqual(serve(q,'large_histogram_both',Fixed(empty),tables,None,floors),(None,2))

    def test_fingerprint_handles_nan_none_and_status(self):
        self.assertEqual(fingerprint([1.,None],[1,0]),fingerprint(np.array([1.,np.nan]),np.array([1,0])))
        self.assertNotEqual(fingerprint([None],[0]),fingerprint([None],[2]))

    def test_large_histogram_uses_same_primary_point_and_nonempty_rule(self):
        from scripts.paper_cic5_eval_common import adapter
        w=adapter('previous3seed')
        qs=[dict(family='count',predicates=[],split='calibration',block='x')]
        native=dict(point=np.array([17.]),support=np.array([5]),batch_point=np.full((1,5),17.),batch_support=np.ones((1,5),int))
        features={'42':dict(native=native,tvae=dict(point=np.array([18.])),copula=dict(point=np.array([19.])))}
        summary=[dict(point=None,certified=False,empty_certified=False,nonempty_certified=True,interval=[0.,100.])]
        p=dict(gates=dict(min_defined_batches=3,min_defined_native_peers=3,score_quantile=.75))
        rules={'42':{'count':dict(chosen=dict(cutoff=None))}}
        with patch.dict(w.__dict__,floor_array=lambda _:np.ones(1)):
            result=w.select_arrays(qs,features,summary,rules,p,'large_histogram',False)
        both=list(result['methods']).index('large_histogram_both')
        self.assertEqual(result['points'][0,both,0],17.)
        self.assertEqual(result['status'][0,both,0],1)


if __name__=='__main__':unittest.main()
