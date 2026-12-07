"""Meaningful protocol, metric, GPU-budget and whole-pipeline regression checks."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]


def fixture(directory):
    """Run the actual serving/grading/statistics workers on synthetic toy data."""
    import numpy as np
    import pandas as pd
    from unittest.mock import patch
    import scripts.paper_common as common
    out=Path(directory)/'out';defs=Path(directory)/'defs'
    with patch.object(common,'OUT',out),patch.object(common,'DEFS',defs):
        from app.paper_stats import COLUMNS
        from scripts.paper_protocol import queries
        from scripts.paper_baselines import sketches
        from scripts.build_grid_synopsis import build,public_cuts
        from scripts.paper_serving_worker import run
        import scripts.paper_evaluate as evaluation
        values=(np.arange(800).reshape(100,8)%29).astype(np.int64)
        frame=pd.DataFrame(values,columns=COLUMNS)
        workload=[]
        for family in ('quantile','entropy','cardinality','frequency','count','sum'):
            candidates=[q for q in queries() if q['family']==family]
            for split in ('calibration','development','evaluation'):
                candidate=next(q for q in candidates if q['split']==split)
                workload.append(candidate)
        common.write(defs/'queries.json',workload)
        protocol=dict(archive=dict(rows=100),retained=dict(batches=5),
            queries_sha256=common.sha(defs/'queries.json'),
            protection=dict(coverage_grid=[.25,.5,.75,.9,1.0],primary_coverage=.75),
            serious_error=dict(sensitivity_tau_rel=[.1,.25,.5,1]),
            statistics=dict(bootstrap_replicates=25,bootstrap_seed=97))
        common.write(defs/'protocol.json',protocol)
        sketches(frame,out/'sketch');build(frame,public_cuts('medium'),out/'summary','toy-only')
        retained=[]
        for seed in common.SEEDS:
            a=(values+(seed%3)).astype(np.int64)
            for name in (f'retained/seed{seed}/bank.npz',f'copula/seed{seed}.npz'):
                path=out/name;path.parent.mkdir(parents=True,exist_ok=True)
                np.savez_compressed(path,values=a);retained.append(path)
        common.write(out/'stage7/completed.json',dict(retained_files={str(p):common.sha(p) for p in retained}))
        run()
        # audit probes have completed; scoring now occurs in the separate
        # parent process, since this worker's raw/label boundary is permanent.
        assert common.read(out/'serving/seal.json')['boundary']['raw_reads']==0


class PaperTests(unittest.TestCase):
    def test_official_adapter_preflight_and_sketch_repair(self):
        from scripts.paper_cpu_queue import unit_preflight,preflight_protection
        result=unit_preflight()
        self.assertEqual(result['unchanged_upstream'],[0,0,0])
        self.assertEqual(result['positional_update_variant'],[3,2,1])
        self.assertTrue(preflight_protection()['same_sample_off_on'])

    def test_workload_unique_groups_and_split_independence(self):
        from scripts.paper_protocol import queries
        workload=queries();self.assertEqual(len(workload),796)
        self.assertEqual(len({q['id'] for q in workload}),796)
        groups={}
        for q in workload: groups.setdefault(q['group'],set()).add(q['split'])
        self.assertTrue(all(len(parts)==1 for parts in groups.values()))
        for family in {q['family'] for q in workload}:
            self.assertEqual({q['split'] for q in workload if q['family']==family},
                             {'calibration','development','evaluation'})

    def test_point_math_and_strict_error_boundary(self):
        import numpy as np
        from app.paper_stats import Table,serious
        values=np.array([[1,53,17,100,3,1,2,0],[2,80,6,200,6,2,3,2],[2,53,17,300,9,3,4,4]])
        table=Table(values,30)
        q=dict(group='same-predicate',family='count',predicates=[dict(column='L4_DST_PORT',operator='eq',value=53)])
        self.assertEqual(table.evaluate(q),(20,2))
        self.assertEqual(table.evaluate(dict(q,family='sum')),(4000,2))
        self.assertFalse(serious(q,30,20));self.assertTrue(serious(q,30.1,20))
        self.assertFalse(serious(q,10,0));self.assertTrue(serious(q,11,0))

    def test_new_score_matches_frozen_g2_formula(self):
        import math
        from app.paper_stats import features
        from guardtel.features import FEATURE_NAMES
        from guardtel.gate import apply,fit_g2
        q=dict(family='count');f=features(q,100,17,[90,100,110],[100,180])
        x=[0.0]*len(FEATURE_NAMES)
        x[FEATURE_NAMES.index('log_support')]=math.log10(18)
        x[FEATURE_NAMES.index('log_d_seed')]=math.log1p(f['disagreement'])
        self.assertAlmostEqual(f['gate_score'],apply(fit_g2('d_seed',4),x))

    def test_hybrid_abstains_on_unresolved_conflict(self):
        from app.paper_stats import hybrid
        q=dict(family='count')
        self.assertEqual(hybrid(1000,True,dict(interval=[0,10],estimate=None),q),(None,'ABSTAIN'))
        self.assertEqual(hybrid(1000,True,dict(interval=[0,10],estimate=5),q),(5,'SUMMARY'))
        self.assertEqual(hybrid(50,True,None,q),(50,'MODEL'))

    def test_no_answer_risk_is_undefined(self):
        from scripts.paper_evaluate import metrics
        self.assertIsNone(metrics([dict(shown=False,serious=False)])['risk'])

    def test_gpu_shared_limits_and_safety_margin(self):
        from scripts.paper_gpu_queue import may_start
        self.assertFalse(may_start(dict(own_gpu_processes={1:300,2:300},own_job_limit=2,free_mib=8000)))
        self.assertFalse(may_start(dict(own_gpu_processes={},own_job_limit=2,free_mib=1023)))
        self.assertTrue(may_start(dict(own_gpu_processes={1:12000},own_job_limit=2,free_mib=3000)))

    def test_entropy_memory_guard(self):
        import numpy as np
        from scripts.paper_evaluate import automatic_bins_safe
        self.assertTrue(automatic_bins_safe(np.arange(1000)))
        self.assertFalse(automatic_bins_safe(np.array([0]*100+[1]*100+[10**15])))

    def test_matched_selection_ignores_labels(self):
        from scripts.paper_evaluate import matched_selection
        items=[dict(id=str(i),truth=10000-i,estimate=i,evidence=dict(support=1,simple_score=i)) for i in range(5)]
        queries=[dict(id=str(i)) for i in range(5)]
        first=matched_selection(items,queries,2,'simple_score')
        for r in items:r['truth']=-999;r['estimate']=999
        self.assertEqual(first,matched_selection(items,queries,2,'simple_score'))

    def test_whole_serving_grading_fidelity_statistics(self):
        import numpy as np
        import pandas as pd
        from unittest.mock import patch
        import scripts.paper_common as common
        import scripts.paper_evaluate as evaluation
        from app.paper_stats import COLUMNS
        with tempfile.TemporaryDirectory(prefix='guard-paper-test-') as directory:
            subprocess.run([sys.executable,'-B',str(Path(__file__)),'--fixture',directory],
                           cwd=ROOT,check=True,capture_output=True,text=True,timeout=180)
            out=Path(directory)/'out';defs=Path(directory)/'defs'
            frame=pd.DataFrame((np.arange(800).reshape(100,8)%29).astype(np.int64),columns=COLUMNS)
            with patch.object(evaluation,'OUT',out),patch.object(evaluation,'DEFS',defs),\
                 patch('scripts.paper_baselines.source',return_value=frame):
                scored=evaluation.score();self.assertGreater(scored['graded_rows'],0)
                self.assertEqual(len(evaluation.official_fidelity()),10)
                stats=evaluation.statistics();self.assertEqual(stats['independent_checks'],18)
                results=common.read(out/'statistics/results.json')
                pairs=results['matched_coverage']
                for a,b in zip(pairs[::2],pairs[1::2]):self.assertEqual(a['answered'],b['answered'])


if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--fixture':fixture(sys.argv[2])
    else:unittest.main()
