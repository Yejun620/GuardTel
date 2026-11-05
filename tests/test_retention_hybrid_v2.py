import unittest
import numpy as np
from research.marginals import build_marginals,answer_marginals
from research.hybrid import serialize_summary,select_summaries,metadata_bytes

class ZeroNoise:
    def laplace(self,loc,scale,size):return np.zeros(size)

class ExpandedHybridTests(unittest.TestCase):
    def test_three_field_query_exact_sum_and_count(self):
        data=np.array([[0,1,5,1],[0,1,12,3],[1,2,17,4]],float)
        edges={'bytes':np.array([0,10,21]),'packets':np.array([0,2,6])}
        m=build_marginals(data,edges,[['protocol','port','packets']],ZeroNoise(),cap=20)
        q=dict(aggregate='sum_bytes',predicates=[dict(field='protocol',op='eq',value=0),dict(field='port',op='eq',value=1),dict(field='packets',op='range',value=[2,6])])
        self.assertEqual(answer_marginals(m,edges,q)['value'],12)
        q['aggregate']='count';self.assertEqual(answer_marginals(m,edges,q)['value'],1)
        q['predicates'][-1]['value']=[3,6]
        self.assertIsNone(answer_marginals(m,edges,q)['value'])
    def test_summary_only_budget_and_unsupported_not_zero(self):
        m={'protocol':dict(fields=['protocol'],counts=np.ones(4),sums=np.ones(4))}
        blobs={k:serialize_summary(v) for k,v in m.items()};base=dict(archive_rows_public=4,continuous_caps=[20])
        q=dict(aggregate='count',predicates=[dict(field='packets',op='range',value=[0,2])])
        cap=len(metadata_bytes(base,['protocol'],m))+len(blobs['protocol'])
        chosen,_=select_summaries(m,blobs,{},[q],[10],base,0,cap,'uniform',7)
        self.assertEqual(chosen,['protocol'])
        answer=answer_marginals(m,{},q)
        self.assertIsNone(answer['value']);self.assertEqual(answer['status'],'unsupported')

if __name__=='__main__':unittest.main()
