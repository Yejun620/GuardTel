import unittest
from scripts.paper_followup_analysis import workload,check_answers,bootstrap


class AnalysisTests(unittest.TestCase):
    def test_workload_is_public_and_group_disjoint(self):
        a=workload();self.assertEqual(a,workload());self.assertEqual(len(a),796)
        groups={}
        for q in a:groups.setdefault(q['group'],set()).add(q['split'])
        self.assertTrue(all(len(s)==1 for s in groups.values()))
        for family in {q['family'] for q in a}:
            self.assertEqual({q['split'] for q in a if q['family']==family},{'calibration','development','evaluation'})
        from scripts.paper_protocol import queries
        old={q['id'] for q in queries() if q['family'] in ('count','sum')}
        new={q['id'] for q in a if q['family'] in ('count','sum')}
        self.assertFalse(old&new)

    def test_independent_mismatch_stops(self):
        check_answers({'a':3.},{'a':3.+1e-13},'fixture')
        with self.assertRaises(ValueError):check_answers({'a':3.},{'a':4.},'fixture')
        with self.assertRaises(ValueError):check_answers({'a':3.},{'b':3.},'fixture')

    def test_paired_bootstrap_identical_and_abstain(self):
        rows=[]
        for method in ('off','guard@0.75','simple@0.75','hybrid'):
            for i in range(5):rows.append(dict(method=method,family='count',group=str(i),shown=True,serious=i==1))
        result=bootstrap(rows,[],30)
        self.assertTrue(all(r['risk_change_ci95']==[0.,0.] for r in result['paired_risk_changes']))
        for r in rows:r['shown']=False;r['serious']=False
        result=bootstrap(rows,[],30)
        self.assertTrue(all(r['risk_ci95'] is None for r in result['cluster_bootstrap']))

    def test_sealed_serving_toy_end_to_end(self):
        import shutil
        import subprocess
        import tempfile
        import copy
        import numpy as np
        import pandas as pd
        from scripts.paper_followup_common import ROOT,OUT,DEFS,BASE_DEFS,BASELINE_PYTHON,CPU_ENV,SEEDS,read,write,sha
        from scripts.build_grid_synopsis import build,public_cuts
        from scripts.paper_baselines import sketches
        from app.paper_stats import COLUMNS
        label='_toy_followup_serving'
        out=OUT/'cohorts'/label;defs=DEFS/'cohorts'/label
        if out.exists() or defs.exists():self.fail('Prior toy fixture preserved; inspect before retrying')
        try:
            rng=np.random.default_rng(73);values=rng.integers(0,100,(100,8),dtype='int64')
            values[:,1]=rng.choice([53,80,443],100);values[:,2]=rng.choice([6,17],100)
            frame=pd.DataFrame(values,columns=COLUMNS);out.mkdir(parents=True)
            raw=out/'fixture.csv';frame.to_csv(raw,index=False)
            build(frame,public_cuts('medium'),out/'summary','toy');sketches(frame,out/'sketch')
            for seed in SEEDS:
                for dest in [out/f'retained/seed{seed}/bank.npz',out/f'tvae/seed{seed}/bank.npz',out/f'copula/seed{seed}.npz']:
                    dest.parent.mkdir(parents=True,exist_ok=True);np.savez_compressed(dest,values=values)
            p=copy.deepcopy(read(BASE_DEFS/'protocol.json'))
            p['archive'].update(rows=100,path=str(raw.relative_to(ROOT)),sha256=sha(raw))
            p['retained'].update(batches=5,total_rows=100,rows_per_batch=20)
            queries=workload();write(defs/'queries.json',queries);p['queries_sha256']=sha(defs/'queries.json')
            write(defs/'protocol.json',p)
            retained={str(f.relative_to(ROOT)):sha(f) for f in out.rglob('*') if f.is_file()}
            write(out/'stage7/completed.json',dict(retained_files=retained))
            result=subprocess.run([BASELINE_PYTHON,'-B','scripts/paper_followup_serving.py','--cohort',label,'--variant','toy'],
                                  cwd=ROOT,env=CPU_ENV,capture_output=True,text=True,timeout=90)
            self.assertEqual(result.returncode,0,result.stderr[-3000:])
            seal=read(out/'serving/seal.json');tvseal=read(out/'serving/tvae_seal.json')
            self.assertEqual(seal['predictions_sha256'],sha(out/'serving/predictions.json'))
            self.assertEqual(tvseal['predictions_sha256'],sha(out/'serving/tvae_predictions.json'))
            self.assertEqual(seal['boundary']['raw_reads'],0);self.assertEqual(seal['boundary']['label_reads'],0)
            self.assertFalse((out/'offline_labels').exists())
            predictions=read(out/'serving/tvae_predictions.json')['predictions']
            self.assertEqual(sum(map(len,predictions.values())),796*3)
            code=('import scripts.paper_common as c; from pathlib import Path; '
                  'c.OUT=Path('+repr(str(out))+');c.DEFS=Path('+repr(str(defs))+');c.SEEDS=[42,43,44]; '
                  'from scripts.paper_evaluate import score; score()')
            result=subprocess.run([BASELINE_PYTHON,'-B','-c',code],cwd=ROOT,env=CPU_ENV,capture_output=True,text=True,timeout=90)
            self.assertEqual(result.returncode,0,result.stderr[-2000:])
            from scripts.paper_completion_audit import independent_answers
            check_answers(read(out/'offline_labels/truth.json')['truths'],independent_answers(values,queries),'toy truth')
            for seed in SEEDS:
                check_answers({r['id']:r['point'] for r in predictions[str(seed)]},independent_answers(values,queries),'toy TVAE')
        finally:
            shutil.rmtree(out,ignore_errors=True);shutil.rmtree(defs,ignore_errors=True)

    def test_label_ports_remove_discrete_one_hot(self):
        import subprocess
        from scripts.paper_followup_common import ROOT,BASELINE_PYTHON,CPU_ENV
        code='''import numpy as np, pandas as pd
from scripts.paper_tvae_train import make_synth
from app.paper_stats import COLUMNS
from rdt.transformers import LabelEncoder
rng=np.random.default_rng(33)
frame=pd.DataFrame(rng.integers(0,1000,(1000,8)),columns=COLUMNS)
frame['PROTOCOL']=rng.choice([6,17],1000)
synth,meta=make_synth(frame,1,gpu=False)
synth.update_transformers({c:LabelEncoder(add_noise=True) for c in COLUMNS[:2]})
processed=synth.preprocess(frame)
detector=synth._fit.__globals__['detect_discrete_columns']
discrete=detector(synth.metadata,processed,synth._data_processor._hyper_transformer.field_transformers)
assert not set(COLUMNS[:2]) & set(discrete), discrete
assert all(type(synth.get_transformers()[c]).__name__=='LabelEncoder' for c in COLUMNS[:2])
print('Label ports are numeric; one-hot hazard absent')
'''
        result=subprocess.run([BASELINE_PYTHON,'-B','-c',code],cwd=ROOT,env=CPU_ENV,capture_output=True,text=True,timeout=90)
        self.assertEqual(result.returncode,0,result.stderr[-3000:])


if __name__=='__main__':unittest.main()
