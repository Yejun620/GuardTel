"""Independent verification and conditional draft generation tests."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]


def serving_fixture(directory):
    import numpy as np
    from scripts.paper_common import write,sha
    from scripts.paper_protocol import queries
    import scripts.paper_tvae_evaluate as worker
    directory=Path(directory)
    worker.OUT=directory/'out';worker.DEFS=directory/'defs'
    worker.BASE_OUT=directory/'base_out';worker.BASE_DEFS=directory/'base_defs'
    workload=[]
    for family in ('quantile','entropy','cardinality','frequency','count','sum'):
        for split in ('calibration','development','evaluation'):
            workload.append(next(q for q in queries() if q['family']==family and q['split']==split))
    write(worker.BASE_DEFS/'queries.json',workload)
    write(worker.BASE_DEFS/'protocol.json',dict(queries_sha256=sha(worker.BASE_DEFS/'queries.json')))
    write(worker.DEFS/'protocol.json',dict(archive=dict(rows=100),retained=dict(total_rows=100)))
    write(worker.DEFS/'analysis_manifest.json',dict(files={str(Path(worker.__file__).relative_to(ROOT)):sha(worker.__file__)}))
    for seed in worker.SEEDS:
        path=worker.OUT/f'models/seed{seed}/bank.npz';path.parent.mkdir(parents=True)
        np.savez_compressed(path,values=(np.arange(800).reshape(100,8)%29).astype('int64'))
        write(path.parent/'completed.json',dict(bank_sha256=sha(path)))
    worker.serve()


class SupplementTests(unittest.TestCase):
    def test_official_summary_uses_shared_entropy_fields(self):
        from scripts.paper_completion_audit import official_summary
        results=[]
        for method in ('native','GaussianCopula','TVAE-UniformPorts'):
            results.append(dict(method=method,upstream_entropy={'PROTOCOL':.2,'IN_BYTES':None if method=='native' else .9},
                upstream_ks={'PROTOCOL':{'Max-quantile-difference':.1}},
                upstream_mean_cdf_distance={'PROTOCOL':{'mean_quantile_error':.05}},
                upstream_cross_dim={"('a','b')":{'cardinality_err_rate':.3,'freq_err_2d':.4},
                                    'mean':{'cardinality_err_rate':.99,'freq_err_2d':.99}}))
        for item in official_summary(results):
            self.assertEqual(item['entropy_common_fields'],['PROTOCOL'])
            self.assertAlmostEqual(item['entropy_relative_error_common'],.2)
            self.assertAlmostEqual(item['cardinality_relative_error'],.3)

    def test_actual_sealed_serving_scoring_and_official_metrics(self):
        import numpy as np
        import pandas as pd
        from app.paper_stats import COLUMNS,Table
        from scripts.paper_common import read,write,CPU_ENV
        import scripts.paper_tvae_evaluate as worker
        with tempfile.TemporaryDirectory(prefix='tvae_test_',dir=ROOT/'runs') as directory:
            result=subprocess.run([sys.executable,'-B',str(Path(__file__)),'--fixture',directory],
                cwd=ROOT,env=CPU_ENV,capture_output=True,text=True,timeout=120)
            self.assertEqual(result.returncode,0,result.stderr)
            directory=Path(directory);out=directory/'out';defs=directory/'defs'
            base_out=directory/'base_out';base_defs=directory/'base_defs'
            seal=read(out/'serving/seal.json');self.assertEqual(seal['boundary']['raw_reads'],0)
            self.assertEqual(seal['boundary']['label_reads'],0)
            values=(np.arange(800).reshape(100,8)%29).astype('int64');table=Table(values,100)
            workload=read(base_defs/'queries.json')
            write(base_out/'offline_labels/truth.json',dict(truths={q['id']:table.evaluate(q)[0] for q in workload}))
            with patch.object(worker,'OUT',out),patch.object(worker,'DEFS',defs),\
                 patch.object(worker,'BASE_OUT',base_out),patch.object(worker,'BASE_DEFS',base_defs),\
                 patch.object(worker,'verify',return_value=None),\
                 patch('scripts.paper_baselines.source',return_value=pd.DataFrame(values,columns=COLUMNS)):
                worker.run()
            self.assertEqual(len(read(out/'evaluation/graded.json')['rows']),5*len(workload))
            self.assertEqual(len(read(out/'evaluation/official_fidelity.json')['results']),5)

    def test_independent_sqlite_and_stdlib_all_families(self):
        import numpy as np
        from app.paper_stats import Table
        from scripts.paper_completion_audit import independent_answers
        values=np.array([[1,53,17,100,5,1,2,0],[2,80,6,200,6,2,3,2],
                         [2,53,17,300,7,3,4,4],[3,80,6,400,8,4,5,6]])
        queries=[dict(id='c',group='filter',family='count',predicates=[dict(column='L4_DST_PORT',operator='eq',value=53)]),
                 dict(id='s',group='filter',family='sum',predicates=[dict(column='L4_DST_PORT',operator='eq',value=53)]),
                 dict(id='q',group='quantile',family='quantile',fields=['IN_BYTES'],q=.25),
                 dict(id='e',group='entropy',family='entropy',fields=['PROTOCOL']),
                 dict(id='d',group='distinct',family='cardinality',fields=['L4_DST_PORT','PROTOCOL']),
                 dict(id='f',group='frequency',family='frequency',fields=['L4_DST_PORT','PROTOCOL'],bins=[3,4])]
        expected=independent_answers(values,queries);table=Table(values,len(values))
        self.assertEqual(expected['c'],2);self.assertEqual(expected['s'],400)
        self.assertEqual(expected['q'],175);self.assertEqual(expected['d'],2)
        for q in queries:self.assertAlmostEqual(expected[q['id']],table.evaluate(q)[0])

    def test_draft_has_ieee_rows_and_no_pending_numeric_placeholders(self):
        from scripts.paper_write_draft import make_source,NAMES
        families=['ALL','count','sum','quantile','entropy','cardinality','frequency']
        report=dict(metrics=[dict(method=m,family=f,coverage=.6,risk=.1) for m in NAMES for f in families],
            capabilities={m:families[1:] for m in NAMES},
            costs=[dict(method=m,retained_serving_bytes=1024,optional_generator_artifact_bytes=0) for m in NAMES],failures=[],
            official_fidelity_summary=[dict(method=m,ks=.1,mean_cdf_distance=.1,entropy_relative_error_common=.1,
              cardinality_relative_error=.1,upstream_flattened_frequency=.1,entropy_common_fields=['PROTOCOL'])
              for m in ('native','GaussianCopula','TVAE-UniformPorts')])
        source=make_source(report)
        self.assertIn(r'\documentclass[conference]{IEEEtran}',source)
        self.assertNotIn('@@',source)
        line=next(line for line in source.splitlines() if line.startswith('PrvTel OFF &'))
        self.assertTrue(line.endswith('\\\\'))
        self.assertIn('five sampling',source.replace('five sampling repeats','five sampling'))

    def test_draft_does_not_start_before_five_criteria(self):
        import json
        import scripts.paper_write_draft as writer
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory)
            (out/'completion_audit.json').write_text(json.dumps(dict(ready_for_draft=False,criteria=[])))
            with patch.object(writer,'OUT',out):
                with self.assertRaises(RuntimeError):writer.run()
            self.assertFalse((out/'paper').exists())


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--fixture':serving_fixture(sys.argv[2])
    else:unittest.main()
