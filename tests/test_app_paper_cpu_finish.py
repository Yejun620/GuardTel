import unittest
from scripts.paper_cpu_finish import veto_decision,matched_decisions,RANKS


class FinishTests(unittest.TestCase):
    def test_veto_components_are_independent(self):
        q=dict(family='count');item=dict(point=100.,base_accepted=True,other_points=dict(tvae=100.,copula=300.))
        summary=dict(point=None,interval=None)
        self.assertEqual(veto_decision(q,item,summary,['tvae']),(100.,'MODEL'))
        self.assertEqual(veto_decision(q,item,summary,['copula']),(None,'ABSTAIN'))
        self.assertEqual(veto_decision(q,item,summary,['tvae','copula']),(None,'ABSTAIN'))

    def test_matched_counts_same_summary_and_family(self):
        queries=[];items=[];summaries=[]
        for i,family in enumerate(['count','entropy','entropy','entropy']):
            queries.append(dict(id=str(i),family=family,split='evaluation'))
            items.append(dict(id=str(i),point=100.,base_accepted=True,other_points=dict(tvae=100.,copula=100. if i!=2 else 1000.),
                evidence=dict(support=1,gate_score=float(i),variation=float(4-i))))
            summaries.append(dict(id=str(i),point=100 if i==0 else None,interval=[100,100] if i==0 else None))
        outputs,counts=matched_decisions(queries,items,summaries)
        self.assertEqual(counts,{'entropy':2})
        self.assertTrue(all(len(rows)==3 and rows['0']==(100,'SUMMARY') for rows in outputs.values()))
        self.assertEqual(len(outputs),len(RANKS)+1)

    def test_schema_summary_matches_exact_general_statistics(self):
        import tempfile
        from pathlib import Path
        import numpy as np
        import pandas as pd
        import itertools
        from app.paper_stats import COLUMNS,BIN_STARTS,Table
        from app.paper_schema_summary import SchemaSummary
        from scripts.paper_common import write,sha
        from scripts.build_grid_synopsis import build,public_cuts
        values=np.random.default_rng(77).integers(0,30,(101,8),dtype='int64');frame=pd.DataFrame(values,columns=COLUMNS)
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);data={}
            for i in range(8):data[f'c{i}_values'],data[f'c{i}_counts']=np.unique(values[:,i],return_counts=True)
            pairs=list(itertools.combinations(range(8),2));codes=np.column_stack([np.searchsorted(BIN_STARTS[c],values[:,i],side='right')-1 for i,c in enumerate(COLUMNS)])
            data['joint_bins']=np.asarray([np.bincount(codes[:,i]*9+codes[:,j],minlength=81) for i,j in pairs])
            data['distinct_counts']=np.asarray([len(np.unique(values[:,[i,j]],axis=0)) for i,j in pairs])
            np.savez_compressed(root/'arrays.npz',**data)
            build(frame,public_cuts('fine'),root/'fine_grid','toy')
            write(root/'metadata.json',dict(rows=len(values),arrays_sha256=sha(root/'arrays.npz'),privacy_guarantee_claimed=False))
            s=SchemaSummary(root);table=Table(values,len(values))
            for c in COLUMNS:
                for quantile in (0.,.001,.5,.925,1.):
                    q=dict(family='quantile',fields=[c],q=quantile,group='quantile:'+c)
                    self.assertAlmostEqual(s.evaluate(q),table.evaluate(q)[0])
                q=dict(family='entropy',fields=[c],group='entropy:'+c)
                self.assertAlmostEqual(s.evaluate(q),table.evaluate(q)[0])
            for i,j in pairs:
                q=dict(family='cardinality',fields=[COLUMNS[i],COLUMNS[j]],group=f'card:{i}:{j}')
                self.assertEqual(s.evaluate(q),table.evaluate(q)[0])
                q=dict(family='frequency',fields=[COLUMNS[i],COLUMNS[j]],bins=[0,0],group=f'freq:{i}:{j}')
                self.assertEqual(s.evaluate(q),table.evaluate(q)[0])


if __name__=='__main__':unittest.main()
