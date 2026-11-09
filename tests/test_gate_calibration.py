"""Calibration correctness and leakage boundaries using invented records only."""
import copy
import importlib.util
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel import calibration,calibration_workload as workload
from guardtel.query_spec import FIELDS,answer,canonical,validate_query,validate_rows
from guardtel.offline_oracle import labels
from guardtel.gate_features import features_from_batches,validate_feature
from guardtel.gating import decide


def row(**values):
    result={key:0 for key in FIELDS};result.update(values);return result


def query(identifier='q',fn='count',predicates=None):
    return dict(id=identifier,aggregate=dict(function=fn,column=None if fn=='count' else 'IN_BYTES' if fn=='sum' else 'FLOW_DURATION_MILLISECONDS'),predicates=predicates or [])


def feature(identifier,estimate=10,support=10,se=.1):
    return dict(query_id=identifier,estimate=estimate,defined=estimate is not None,
                support_min=support,support_total=support*5,relative_se=se,replicates=5,sample_rows=500)


class QueryTests(unittest.TestCase):
    def test_scaled_counts_sums_and_unscaled_means(self):
        rows=[row(IN_BYTES=3,FLOW_DURATION_MILLISECONDS=10),row(IN_BYTES=7,FLOW_DURATION_MILLISECONDS=30)]
        self.assertEqual(answer(rows,query(),20)['estimate'],20)
        self.assertEqual(answer(rows,query(fn='sum'),20)['estimate'],100)
        self.assertEqual(answer(rows,query(fn='mean'),20)['estimate'],20)

    def test_empty_mean_and_exact_integer_sums(self):
        rows=[row(IN_BYTES=2**55),row(IN_BYTES=1)]
        q=query(fn='mean',predicates=[dict(column='PROTOCOL',operator='eq',value=17)])
        self.assertIsNone(answer(rows,q,2)['estimate'])
        self.assertEqual(answer(rows,query(fn='sum'),2)['estimate'],2**55+1)

    def test_invalid_query_and_rows(self):
        for value in (True,float('nan'),float('inf'),2**10000):
            q=query(predicates=[dict(column='IN_BYTES',operator='ge',value=value)])
            with self.assertRaises(ValueError):validate_query(q)
        for change in ({'truth':1},{'id':''}):
            q=query();q.update(change)
            with self.assertRaises(ValueError):validate_query(q)
        with self.assertRaises(ValueError):validate_rows([row(PROTOCOL=256)])
        with self.assertRaises(ValueError):validate_rows([row(IN_BYTES=True)])

    def test_canonical_ignores_id_order_and_integral_float_spelling(self):
        p=[dict(column='IN_BYTES',operator='ge',value=1),dict(column='PROTOCOL',operator='eq',value=6)]
        a=query(predicates=p);b=query('other',predicates=list(reversed(copy.deepcopy(p))));b['predicates'][1]['value']=1.0
        self.assertEqual(canonical(a),canonical(b))


class WorkloadTests(unittest.TestCase):
    def test_public_counts_disjoint_families_and_reserved_identity_exclusion(self):
        qs=workload.load(enforce_reserved=True);families={}
        for role in workload.ROLES:
            self.assertEqual(len(qs[role]),180)
            for fn in ('count','sum','mean'):
                for arity in (1,2,3):
                    self.assertEqual(sum(q['aggregate']['function']==fn and len(q['predicates'])==arity for q in qs[role]),20)
            families[role]={tuple(sorted(p['column'] for p in q['predicates'])) for q in qs[role]}
        self.assertFalse(families['calibration']&families['validation'])
        self.assertFalse({canonical(q) for role in qs for q in qs[role]}&workload.reserved_definitions())

    def test_tampered_final_query_rejected_before_reference_access(self):
        from guardtel import offline_oracle
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp)
            for name in ('calibration.json','validation.json','manifest.json'):
                (d/name).write_bytes((workload.DIRECTORY/name).read_bytes())
            payload=json.loads((d/'calibration.json').read_text());q=json.loads((workload.RESERVED/'final_queries.json').read_text())['queries'][0]
            q['id']='calibration_injected';payload['queries'][0]=q
            (d/'calibration.json').write_text(json.dumps(payload));m=json.loads((d/'manifest.json').read_text());m['sha256']['calibration.json']=workload.digest(d/'calibration.json');(d/'manifest.json').write_text(json.dumps(m))
            with patch.object(offline_oracle,'read_reference',side_effect=AssertionError('Raw data accessed')) as read:
                with self.assertRaises(ValueError):offline_oracle.build(d/'fake.csv',ROOT/'runs/never_created_oracle',d)
                read.assert_not_called()


class FeatureTests(unittest.TestCase):
    def test_mean_pools_matching_rows_instead_of_averaging_batch_means(self):
        q=query(fn='mean',predicates=[dict(column='PROTOCOL',operator='eq',value=6)])
        a=[row(PROTOCOL=6,FLOW_DURATION_MILLISECONDS=100),row(PROTOCOL=17)]
        b=[row(PROTOCOL=6),row(PROTOCOL=6)]
        f=features_from_batches([a,b],[q],20)[0]
        self.assertAlmostEqual(f['estimate'],100/3)
        self.assertEqual(f['support_min'],1)
        self.assertEqual(f['support_total'],3)

    def test_undefined_replicate_mean_is_unknown_uncertainty(self):
        q=query(fn='mean',predicates=[dict(column='PROTOCOL',operator='eq',value=6)])
        f=features_from_batches([[row(PROTOCOL=6,FLOW_DURATION_MILLISECONDS=5)],[row(PROTOCOL=17)]],[q],20)[0]
        self.assertTrue(f['defined']);self.assertIsNone(f['relative_se'])
        self.assertFalse(decide(f,dict(name='variance_only',min_support=0,max_relative_se=None))['answer'])

    def test_truth_fields_cannot_enter_gate_features(self):
        f=feature('q');f['truth_support']=500
        with self.assertRaises(ValueError):validate_feature(f)
        with self.assertRaises(ValueError):decide(f,dict(name='answer_all',min_support=0,max_relative_se=None))

    def test_python_read_boundary_rejects_raw_and_truth_files(self):
        code='''import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from guardtel.feature_boundary import protect_feature_process
protect_feature_process(Path(sys.argv[2]))
for path in [Path(sys.argv[2])/'data/private.csv',Path(sys.argv[2])/'anywhere/calibration_truth.json']:
    try:open(path)
    except PermissionError:continue
    raise AssertionError('Forbidden source was not rejected')
print('blocked')
'''
        result=subprocess.run([sys.executable,'-B','-S','-c',code,str(ROOT/'src'),str(ROOT)],capture_output=True,text=True,check=True)
        self.assertEqual(result.stdout.strip(),'blocked')


class CalibrationTests(unittest.TestCase):
    def setup_inputs(self):
        qs=[query('q'+str(i)) for i in range(4)]
        fs=[feature(q['id'],estimate=10,support=1+i*10,se=.5/(i+1)) for i,q in enumerate(qs)]
        ts=[dict(query_id=q['id'],truth=10 if i>1 else 1,truth_defined=True,truth_support=10 if i>1 else 1) for i,q in enumerate(qs)]
        return qs,fs,ts

    def test_calibration_selected_once_and_validation_labels_do_not_reselect(self):
        qs,fs,ts=self.setup_inputs();fitted=calibration.fit(qs,fs,ts,20);before=copy.deepcopy(fitted)
        a=calibration.validate(qs,fs,ts,fitted,20)
        swapped=[dict(t,truth=100) for t in ts];b=calibration.validate(qs,fs,swapped,fitted,20)
        self.assertEqual(fitted,before)
        self.assertEqual({k:v['policy'] if v else None for k,v in a['fixed_policies'].items()},
                         {k:v['policy'] if v else None for k,v in b['fixed_policies'].items()})
        self.assertFalse(a['validation_reselection'])
        for target in calibration.TARGETS:
            values=[x['metrics']['coverage'] for x in a['matched_coverage'] if x['target_coverage']==target]
            self.assertEqual(len(set(values)),1)

    def test_ranked_answer_sets_are_independent_of_validation_truths(self):
        qs,fs,ts=self.setup_inputs();fitted=calibration.fit(qs,fs,ts,20);original=calibration.metrics;captured=[]
        def record(q,f,t,answered,n):
            captured.append(tuple(sorted(answered)));return original(q,f,t,answered,n)
        with patch.object(calibration,'metrics',side_effect=record):
            calibration.validate(qs,fs,ts,fitted,20);first=list(captured);captured.clear()
            calibration.validate(qs,fs,[dict(t,truth=1000) for t in ts],fitted,20)
        self.assertEqual(first,captured)

    def test_no_answers_have_undefined_risk_and_infeasible_coverage_is_explicit(self):
        qs,fs,ts=self.setup_inputs();fs=[dict(f,estimate=None,defined=False,relative_se=None) for f in fs]
        fitted=calibration.fit(qs,fs,ts,20)
        self.assertTrue(all(v is None for v in fitted['selected'].values()))
        m=calibration.metrics(qs,fs,ts,[],20)
        self.assertEqual(m['coverage'],0);self.assertIsNone(m['serious_error_rate'])
        result=calibration.validate(qs,fs,ts,fitted,20)
        self.assertTrue(all(x['quota_limited'] for x in result['matched_coverage']))

    def test_zero_truth_and_undefined_mean_are_not_silently_removed(self):
        qs=[query('zero'),query('undefined','mean')]
        fs=[feature('zero',estimate=5),feature('undefined',estimate=10)]
        ts=[dict(query_id='zero',truth=0,truth_defined=True,truth_support=0),dict(query_id='undefined',truth=None,truth_defined=False,truth_support=0)]
        m=calibration.metrics(qs,fs,ts,['zero','undefined'],20)
        self.assertEqual(m['serious_error_rate'],1)
        self.assertEqual(m['answered_undefined_truth'],1)
        self.assertIsNone(m['mean_relative_error_nonzero_truth'])
        self.assertEqual(m['strata']['support_0']['answered'],2)

    def test_zero_sampling_variance_is_not_a_model_accuracy_guarantee(self):
        q=query('missed',predicates=[dict(column='PROTOCOL',operator='eq',value=6)])
        f=features_from_batches([[row(PROTOCOL=17)],[row(PROTOCOL=17)]],[q],20)[0]
        self.assertEqual(f['relative_se'],0)
        self.assertTrue(decide(f,dict(name='variance_only',min_support=0,max_relative_se=.1))['answer'])
        t=[dict(query_id='missed',truth=10,truth_defined=True,truth_support=10)]
        self.assertEqual(calibration.metrics([q],[f],t,['missed'],20)['serious_error_rate'],1)

    def test_offline_oracle_matches_independent_tiny_counts(self):
        rows=[row(PROTOCOL=6,IN_BYTES=3),row(PROTOCOL=17,IN_BYTES=9),row(PROTOCOL=6,IN_BYTES=5)]
        q=query('tcp_sum','sum',[dict(column='PROTOCOL',operator='eq',value=6)])
        self.assertEqual(labels(rows,[q]),[dict(query_id='tcp_sum',truth=8,truth_defined=True,truth_support=2)])

    def test_duplicate_or_missing_labels_rejected(self):
        qs,fs,ts=self.setup_inputs()
        with self.assertRaises(ValueError):calibration.fit(qs,fs,ts[:-1],20)
        with self.assertRaises(ValueError):calibration.fit(qs,fs,ts[:-1]+[ts[0]],20)


class PolicyBundleTests(unittest.TestCase):
    def inputs(self):
        from guardtel.gate_features import SEEDS,SAMPLE_ROWS
        qid=workload.load()['calibration'][0]['id']
        f=feature(qid,estimate=10);f['sample_rows']=len(SEEDS)*SAMPLE_ROWS
        payload=dict(role='calibration',backend='fresh',fresh_vae_inference=True,
             model_artifact_version='fixture',inference_seeds=list(SEEDS),rows_per_seed=SAMPLE_ROWS,
             reference_rows=20000,features=[f],scope='fixture',workload_sha256=workload.digest(workload.DIRECTORY/'calibration.json'),
             feature_read_guard=True,final_queries_evaluated=False)
        parameters=dict(version=1,model_artifact_version='fixture',backend='fresh',reference_rows=20000,
             workload_manifest_sha256=workload.digest(workload.DIRECTORY/'manifest.json'),policies={'combined;target=0.5':dict(name='combined',min_support=5,max_relative_se=.2)})
        return payload,parameters

    def test_saved_policy_answers_or_abstains_without_truth_and_enforces_budget(self):
        from guardtel.gate_policy import apply_saved_policy
        payload,parameters=self.inputs();self.assertTrue(apply_saved_policy(payload,parameters)[0]['answer'])
        payload['features'][0]['relative_se']=.5
        decision=apply_saved_policy(payload,parameters)[0];self.assertFalse(decision['answer']);self.assertIsNone(decision['estimate'])
        payload['rows_per_seed']=100
        with self.assertRaises(ValueError):apply_saved_policy(payload,parameters)

    def test_saved_policy_rejects_raw_truth_model_drift_and_infeasible_targets(self):
        from guardtel.gate_policy import apply_saved_policy
        for change in ({'truth':1},{'model_artifact_version':'wrong'}):
            payload,parameters=self.inputs();payload.update(change)
            with self.assertRaises(ValueError):apply_saved_policy(payload,parameters)
        payload,parameters=self.inputs()
        with self.assertRaises(ValueError):apply_saved_policy(payload,parameters,target=1.0)

    def test_saved_policy_rejects_wrong_workload_and_unknown_query(self):
        from guardtel.gate_policy import apply_saved_policy
        payload,parameters=self.inputs();payload['workload_sha256']='wrong'
        with self.assertRaises(ValueError):apply_saved_policy(payload,parameters)
        payload,parameters=self.inputs();payload['features'][0]['query_id']='final_injected'
        with self.assertRaises(ValueError):apply_saved_policy(payload,parameters)


if __name__=='__main__':unittest.main()
