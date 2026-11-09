"""Final lifecycle, feature-only choices and metric semantics on invented records."""
import copy
import contextlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from guardtel.final_protocol import BASE_KEY,BASE_POLICY,answer_sets,load_final_queries,validate_choices
from guardtel.gate_features import features_from_batches
from guardtel.offline_oracle import labels
from guardtel.query_spec import FIELDS,answer

spec=importlib.util.spec_from_file_location('final_runner',ROOT/'scripts/run_guardtel_final.py')
runner=importlib.util.module_from_spec(spec);spec.loader.exec_module(runner)


def row(protocol=0,value=0):
    r={key:0 for key in FIELDS};r.update(PROTOCOL=protocol,IN_BYTES=value,FLOW_DURATION_MILLISECONDS=value);return r


def query(i,fn='count',protocol=6):
    return dict(id=i,aggregate=dict(function=fn,column=None if fn=='count' else 'IN_BYTES'),
                predicates=[dict(column='PROTOCOL',operator='eq',value=protocol)])


def feature(i,estimate=0,support=0,se=0):
    return dict(query_id=i,estimate=estimate,defined=estimate is not None,support_min=support//5,
                support_total=support,relative_se=se,replicates=5,sample_rows=20480)


def auxiliary(i,vote=0):return dict(query_id=i,support_by_training_seed={'43':vote,'44':0})


def policies():
    return {BASE_KEY:copy.deepcopy(BASE_POLICY),'support_only;target=0.5':dict(name='support_only',min_support=0,max_relative_se=None),
            'variance_only;target=0.5':dict(name='variance_only',min_support=0,max_relative_se=.02),
            'combined;target=0.9':None}


class FinalProtocolTests(unittest.TestCase):
    def test_final_catalogue_identity_is_read_without_any_raw_reference_access(self):
        qs=load_final_queries(ROOT/'configs/evaluation/query_split_v1/final_queries.json')
        self.assertEqual(len(qs),96)
        self.assertEqual(sum(q['aggregate']['function']=='count' for q in qs),48)
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'fake.json';p.write_text(json.dumps(dict(queries=qs[:-1])))
            with self.assertRaises(ValueError):load_final_queries(p)

    def test_choices_refuse_seed_threshold_budget_and_privacy_changes(self):
        cfg=json.loads((ROOT/'configs/evaluation/guardtel_final_v1.json').read_text())
        self.assertEqual(validate_choices(cfg),cfg)
        for key,value in [('inference_seeds',[1,2,3,4,5]),('rows_per_seed',20000),('serious_error_threshold',.6),
                          ('minimum_candidate_coverage',.25),('primary_training_seed',43),('privacy_guarantee_claimed',True),
                          ('training_seed_repetition',True),('reruns_allowed',True)]:
            bad=copy.deepcopy(cfg);bad[key]=value
            with self.assertRaises(ValueError):validate_choices(bad)

    def test_sets_use_synthetic_features_only_and_preserve_infeasible_targets(self):
        qs=[query('correct_zero'),query('caught_miss'),query('shared_miss'),query('positive'),query('empty_mean','mean')]
        fs=[feature('correct_zero'),feature('caught_miss'),feature('shared_miss'),feature('positive',10,50,.01),feature('empty_mean',None,0,None)]
        aux=[auxiliary(q['id'],1 if q['id']=='caught_miss' else 0) for q in qs]
        p=policies();before=copy.deepcopy((fs,aux,p))
        sets=answer_sets(qs,fs,aux,p)
        self.assertEqual(sets['consensus'],['correct_zero','shared_miss','positive'])
        self.assertEqual(sets['zero_support_v2'],['positive'])
        self.assertIsNone(sets['fixed_policies']['combined;target=0.9'])
        self.assertEqual((fs,aux,p),before)
        for target in (.25,.5,.75,.9,1.):
            rows=[r for r in sets['matched_coverage'] if r['target_coverage']==target]
            self.assertEqual(len({len(r['answered']) for r in rows}),1)
        self.assertTrue(all(r['quota_limited'] for r in sets['matched_coverage'] if r['target_coverage']==1))

    def test_rank_ties_are_public_ids_not_input_order_or_truth(self):
        qs=[query('z'),query('a')];fs=[feature('z'),feature('a')];aux=[auxiliary('z'),auxiliary('a')]
        sets=answer_sets(qs,fs,aux,policies())
        for r in sets['matched_coverage']:
            if r['target_coverage']==.25:self.assertEqual(r['answered'],['a'])
        with self.assertRaises(ValueError):answer_sets(qs,fs+[fs[0]],aux,policies())
        bad=copy.deepcopy(fs);bad[0]['truth_support']=0
        with self.assertRaises(ValueError):answer_sets(qs,bad,aux,policies())

    def test_single_attempt_and_tracked_completion_both_block_restarts(self):
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp);attempt=d/'attempt.json';completion=d/'completion.json'
            runner.require_unattempted(attempt,completion)
            attempt.write_text('started even if interrupted')
            with self.assertRaises(FileExistsError):runner.require_unattempted(attempt,completion)
            self.assertEqual(attempt.read_text(),'started even if interrupted')
            # A fresh workspace with a tracked completion also refuses execution.
            runner.require_unattempted(d/'absent',d/'also_absent')
            completion.write_text('completed')
            with self.assertRaises(FileExistsError):runner.require_unattempted(d/'absent',completion)

    def test_existing_attempt_stops_execute_before_source_reads_or_oracle(self):
        with patch.object(runner,'require_unattempted',side_effect=FileExistsError('closed')), \
                patch.object(runner,'read_json',side_effect=AssertionError('Read before final guard')) as read:
            with self.assertRaises(FileExistsError):runner.execute()
            read.assert_not_called()

    def test_source_drift_detected(self):
        with patch.object(runner,'digest',return_value='changed'):
            with self.assertRaisesRegex(ValueError,'drift'):runner.verify_sources({'some_source':'expected'})

    def test_worker_guard_denies_all_final_and_development_labels(self):
        code='''import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from collect_guardtel_final import protect_final_features
root=Path(sys.argv[2]);protect_final_features(root)
for path in [root/'data/a.csv',root/'research/runs/a.json',root/'any/final_truth.json',root/'any/validation_truth.json',root/'any/calibration_truth.json',root/'any/development_truth.json']:
    try:open(path)
    except PermissionError:continue
    raise AssertionError('Offline source was not denied')
print('blocked')
'''
        with tempfile.TemporaryDirectory() as temp:
            done=subprocess.run([sys.executable,'-B','-S','-c',code,str(ROOT/'scripts'),temp],capture_output=True,text=True)
            self.assertEqual(done.returncode,0,done.stderr);self.assertIn('blocked',done.stdout)

    def test_invented_reference_truths_and_frozen_scores_are_independent_checks(self):
        # Real final query identities are not evaluated on real records in tests.
        qs=[query('tcp'),query('absent','count',0),query('sum','sum'),query('mean','mean',17)]
        raw=[row(6,10),row(6,30),row(17,50)]
        batches=[[row(6,10),row(6,10)],[row(6,10),row(6,10)]]
        # Small invented batches deliberately omit the real UDP row.
        fs=features_from_batches(batches,qs,3)
        truth=dict(reference_rows=3,labels=labels(raw,qs))
        self.assertEqual([r['truth'] for r in truth['labels']],[2,0,40,50])
        self.assertEqual([r['estimate'] for r in fs],[3,0,30,None])
        aux=[auxiliary(q['id']) for q in qs]
        synthetic=dict(features=fs,answer_sets=answer_sets(qs,fs,aux,policies()))
        with patch('guardtel.calibration.fit',side_effect=AssertionError('No final fitting')):
            result=runner.score_sets(qs,synthetic,truth)
        self.assertEqual(result['candidate']['total_queries'],4)
        self.assertEqual(result['candidate']['undefined_estimate_queries'],1)
        self.assertEqual(result['candidate']['answered'],3)
        self.assertEqual(result['candidate']['serious_answered'],0)  # COUNT error exactly50% is not >50%.
        self.assertEqual(result['candidate']['coverage'],.75)
        self.assertNotIn('query_id',json.dumps(result))

    def test_shared_zero_error_and_correct_zero_loss_are_reported_without_reselection(self):
        qs=[query('shared'),query('caught'),query('correct')]
        fs=[feature(q['id']) for q in qs];aux=[auxiliary('shared'),auxiliary('caught',1),auxiliary('correct',1)]
        truth=dict(reference_rows=20000,labels=[dict(query_id=i,truth=value,truth_defined=True,truth_support=value)
                                              for i,value in [('shared',10),('caught',10),('correct',0)]])
        synthetic=dict(features=fs,answer_sets=answer_sets(qs,fs,aux,policies()))
        r=runner.score_sets(qs,synthetic,truth)
        self.assertEqual((r['candidate']['answered'],r['candidate']['serious_answered']),(1,1))
        self.assertEqual(r['primary_zero_partition']['auxiliary_disagreement']['serious'],1)
        self.assertEqual(r['primary_zero_partition']['auxiliary_disagreement']['exact_correct_zeros'],1)
        self.assertFalse(r['joint_descriptive_criterion_met'])

    def test_one_complete_controller_attempt_seals_before_oracle_and_refuses_second(self):
        # A full lifecycle in a temporary tree; every record/query is invented.
        cfg=json.loads((ROOT/'configs/evaluation/guardtel_final_v1.json').read_text())
        qs=[query(f'count_{i}','count',i+6) for i in range(48)]
        qs += [query(f'sum_{i}','sum',i+6) for i in range(24)]
        qs += [query(f'mean_{i}','mean',i+6) for i in range(24)]
        fs=[feature(q['id'],None if q['aggregate']['function']=='mean' else 0,
                    se=None if q['aggregate']['function']=='mean' else 0) for q in qs]
        aux=[auxiliary(q['id']) for q in qs]
        synthetic=dict(role='final',inference_seeds=cfg['inference_seeds'],rows_per_seed=4096,
                       reference_rows=20000,fresh_primary_inference=True,feature_read_guard=True,
                       workload_sha256=cfg['suite_sha256'],bundle_artifact_version=cfg['bundle_artifact_version'],
                       features=fs,auxiliary=aux,answer_sets=answer_sets(qs,fs,aux,policies()))
        actual_require=runner.require_unattempted;actual_digest=runner.digest
        with tempfile.TemporaryDirectory() as temp, contextlib.ExitStack() as stack:
            root=Path(temp);run=root/'runs/final';run.mkdir(parents=True)
            public=root/'docs/results/final';public.mkdir(parents=True)
            attempt=root/'runs/attempt.json';completion=public/'completion.json'
            reference=root/'invented.csv';reference.write_text('Never parsed; mocked invented source')
            for name,value in [('ROOT',root),('RUN',run),('ATTEMPT',attempt),('PUBLIC',public),('COMPLETION',completion)]:
                stack.enter_context(patch.object(runner,name,value))
            plan=dict(choices=cfg,branch='codex/bilol-guardtel-calibration',source_revision='invented_revision',
                      queries='invented_queries.json',reference='invented.csv',bundle='bundle',
                      bundle_manifest_sha256='invented',runtime={'test':True},source_hashes={},saved_policies=policies())
            (run/'plan.json').write_text(json.dumps(plan))
            (public/'freeze.json').write_text(json.dumps(runner.public_freeze(plan)))
            stack.enter_context(patch.object(runner,'require_unattempted',side_effect=lambda:actual_require(attempt,completion)))
            stack.enter_context(patch.object(runner,'runtime',return_value={'test':True}))
            stack.enter_context(patch.object(runner,'verify_bundle',return_value={}))
            stack.enter_context(patch.object(runner,'load_final_queries',return_value=qs))
            stack.enter_context(patch.object(runner,'git',side_effect=lambda *args:'' if args[0]=='status' else 'codex/bilol-guardtel-calibration' if args[0]=='branch' else 'invented_revision'))
            stack.enter_context(patch.object(runner,'digest',side_effect=lambda p:cfg['reference_sha256'] if Path(p)==reference else actual_digest(p)))
            def collect(*args,**kwargs):
                self.assertFalse((run/'final_truth.json').exists())
                (run/'synthetic.json').write_text(json.dumps(synthetic))
            worker=stack.enter_context(patch.object(runner.subprocess,'run',side_effect=collect))
            def invented_reference(path):
                self.assertEqual(path,reference)
                seal=json.loads((run/'decision_seal.json').read_text())
                self.assertFalse(seal['final_labels_read'])
                for name,sha in seal['sha256'].items():self.assertEqual(actual_digest(run/name),sha)
                return [row() for _ in range(20000)],cfg['reference_sha256']
            raw=stack.enter_context(patch('guardtel.offline_oracle.read_reference',side_effect=invented_reference))
            oracle=stack.enter_context(patch('guardtel.offline_oracle.labels',wraps=labels))
            runner.execute()
            self.assertTrue(attempt.exists());self.assertTrue(completion.exists())
            self.assertTrue((run/'seal.json').exists())
            report=json.loads((run/'results.json').read_text())
            self.assertEqual(report['candidate']['total_queries'],96)
            self.assertEqual(report['candidate']['answered'],72)
            self.assertEqual(report['candidate']['serious_answered'],0)
            with self.assertRaises(FileExistsError):runner.execute()
            self.assertEqual(worker.call_count,1);self.assertEqual(raw.call_count,1);self.assertEqual(oracle.call_count,1)


if __name__=='__main__':unittest.main()
