import tempfile
from pathlib import Path
import unittest
import itertools
import numpy as np
import pandas as pd
from app.conditional_stats import ConditionalTable,ConditionalSynopsis,real_certificate
from app.paper_stats import COLUMNS,BIN_STARTS
from scripts.paper_common import write,sha
from scripts.build_grid_synopsis import build,public_cuts


def make_summary(values,directory):
    data={}
    for i in range(8):data[f'c{i}_values'],data[f'c{i}_counts']=np.unique(values[:,i],return_counts=True)
    pairs=list(itertools.combinations(range(8),2));codes=np.column_stack([np.searchsorted(BIN_STARTS[c],values[:,i],side='right')-1 for i,c in enumerate(COLUMNS)])
    data['joint_bins']=np.asarray([np.bincount(codes[:,i]*9+codes[:,j],minlength=81) for i,j in pairs])
    data['distinct_counts']=np.asarray([len(np.unique(values[:,[i,j]],axis=0)) for i,j in pairs])
    np.savez_compressed(directory/'arrays.npz',**data)
    build(pd.DataFrame(values,columns=COLUMNS),public_cuts('fine'),directory/'fine_grid','toy')
    write(directory/'metadata.json',dict(rows=len(values),arrays_sha256=sha(directory/'arrays.npz'),privacy_guarantee_claimed=False))


class ConditionalTests(unittest.TestCase):
    def test_filter_is_applied_and_empty_is_not_numeric(self):
        values=np.ones((6,8),dtype='int64');values[:,2]=[6,6,6,17,17,17];values[:,3]=[1,2,3,100,200,300]
        table=ConditionalTable(values,6)
        q=dict(family='quantile',fields=['IN_BYTES'],q=.5,predicates=[dict(column='PROTOCOL',operator='eq',value=6)])
        self.assertEqual(table.evaluate(q)['point'],2.)
        q['predicates'][0]['value']=17;self.assertEqual(table.evaluate(q)['point'],200.)
        q['predicates'][0]['value']=99;self.assertIsNone(table.evaluate(q)['point'])
        self.assertEqual(table.evaluate(dict(family='count',predicates=q['predicates']))['point'],0.)

    def test_frequency_uses_conditional_denominator(self):
        values=np.ones((4,8),dtype='int64');values[:,2]=[6,6,17,17];values[:,3]=[64,500,500,500]
        q=dict(family='frequency',fields=['IN_BYTES','OUT_PKTS'],bins=[2,1],predicates=[dict(column='PROTOCOL',operator='eq',value=6)])
        self.assertEqual(ConditionalTable(values,4).evaluate(q)['point'],.5)

    def test_outer_bounds_and_certificates_against_raw(self):
        rng=np.random.default_rng(71);values=rng.integers(0,2200,(157,8),dtype='int64')
        values[:,2]=rng.choice([6,17],len(values));values[:,1]=rng.choice([53,80,443],len(values))
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);make_summary(values,root);summary=ConditionalSynopsis(root);raw=ConditionalTable(values,len(values))
            for k in range(60):
                predicates=[dict(column='PROTOCOL',operator='eq',value=int(rng.choice([6,17,99]))),
                    dict(column='FLOW_DURATION_MILLISECONDS',operator='ge',value=int(rng.integers(0,2500)))]
                for family in ('count','sum','quantile','frequency'):
                    q=dict(family=family,predicates=predicates,fields=['IN_BYTES'],q=float(rng.choice([.05,.5,.95,1.])))
                    if family=='frequency':q.update(fields=['IN_BYTES','OUT_PKTS'],bins=[int(rng.integers(0,9)),int(rng.integers(0,9))])
                    result=summary.evaluate(q);reference=raw.evaluate(q)
                    if reference['point'] is not None:
                        self.assertIsNotNone(result['interval'])
                        lo,hi=result['interval'];self.assertLessEqual(lo,reference['point']+1e-10);self.assertGreaterEqual(hi,reference['point']-1e-10)
                    if result['certified']:
                        self.assertIsNotNone(reference['point'])
                        from app.paper_stats import tolerance
                        self.assertLessEqual(abs(result['point']-reference['point']),tolerance(q,reference['point'])+1e-9)
                    if result['empty_certified']:self.assertEqual(reference['support'],0)

    def test_fractional_interval_and_invalid_operator(self):
        from fractions import Fraction
        q=dict(family='frequency')
        self.assertIsNotNone(real_certificate(q,.2,.3))
        self.assertAlmostEqual(real_certificate(q,Fraction(1,3),Fraction(1,3)),1/3)
        self.assertIsNone(real_certificate(q,0.,1.))
        with self.assertRaises(ValueError):ConditionalTable(np.ones((3,8),dtype='int64'),3).evaluate(dict(family='entropy'))


if __name__=='__main__':unittest.main()
