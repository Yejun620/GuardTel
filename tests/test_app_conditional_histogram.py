import tempfile
from pathlib import Path
import unittest
import numpy as np
from app.conditional_histogram import HistogramSynopsis
from app.submission_stats import ConditionalTable,ConditionalSynopsis
from tests.test_app_conditional_stats import make_summary
from scripts.paper_common import write,sha


class ConditionalHistogramTests(unittest.TestCase):
    def test_histogram_mass_checks_and_valid_conditional_bounds(self):
        rng=np.random.default_rng(305);values=rng.integers(0,140,(131,8),dtype='int64')
        values[:,2]=rng.choice([6,17],len(values));values[:,1]=rng.choice([53,80],len(values))
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);make_summary(values,root)
            base=ConditionalSynopsis(root)
            codes=np.column_stack([np.searchsorted(base.grid.meta['cuts'][c],values[:,i],side='right')-1 for i,c in enumerate(base.grid.columns)])
            unique,inverse=np.unique(codes,axis=0,return_inverse=True)
            pairs,counts=np.unique(np.column_stack([inverse,values[:,3]]),axis=0,return_counts=True)
            np.savez_compressed(root/'histograms.npz',h_cells=pairs[:,0],h_values=pairs[:,1],h_counts=counts)
            write(root/'histogram_metadata.json',dict(fields={'IN_BYTES':'h'},sha256=sha(root/'histograms.npz'),archive_sha256='toy'))
            hist=HistogramSynopsis(root);raw=ConditionalTable(values,len(values))
            for proto in (6,17,99):
                for cutoff in (0,33,127,200):
                    for q in (0.,.5,.95,1.):
                        query=dict(family='quantile',fields=['IN_BYTES'],q=q,predicates=[dict(column='PROTOCOL',operator='eq',value=proto),dict(column='IN_PKTS',operator='ge',value=cutoff)])
                        result=hist.evaluate(query);truth=raw.evaluate(query)
                        if truth['defined']:
                            lo,hi=result['interval'];self.assertLessEqual(lo,truth['point']+1e-9);self.assertGreaterEqual(hi,truth['point']-1e-9)
                        if result['empty_certified']:self.assertEqual(truth['support'],0)
            meta=root/'histogram_metadata.json';record=__import__('json').loads(meta.read_text());record['archive_sha256']='wrong';write(meta,record)
            with self.assertRaises(ValueError):HistogramSynopsis(root)


if __name__=='__main__':unittest.main()
