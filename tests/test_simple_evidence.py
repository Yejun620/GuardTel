"""New simple/evidence comparison: invented-data policies and lifecycle only."""
import copy
from contextlib import ExitStack
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import simple_evidence as simple
from guardtel import retained_evidence as evidence
from guardtel.gate_features import features_from_batches
from guardtel.query_spec import FIELDS,canonical


def runner():
    spec=importlib.util.spec_from_file_location('simple_runner',ROOT/'scripts/run_simple_evidence.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def row(protocol=6,port=443,packets=2,duration=100):
    return dict(zip(FIELDS,(12345,port,protocol,100,50,packets,1,duration)))


def query(function='count',predicates=None,id='invented'):
    return dict(id=id,aggregate=dict(function=function,column={'count':None,'sum':'IN_BYTES','mean':'FLOW_DURATION_MILLISECONDS'}[function]),predicates=predicates or [])


class SimplePolicies(unittest.TestCase):
    def test_shared_false_zero_is_vetoed_and_fallback_uses_exact_evidence(self):
        q=query(predicates=[dict(column='PROTOCOL',operator='eq',value=17)])
        primary=features_from_batches([[row()]]*5,[q],5)
        state=evidence.build([row(17,53)]*5)
        result=simple.freeze([q],primary,state)
        self.assertEqual(result['sets']['simple_variance'],['invented'])
        self.assertEqual(result['sets']['simple_summary_veto'],[])
        self.assertEqual(result['estimates']['simple_summary_fallback']['invented'],5)
        self.assertEqual(result['sets']['summary_only'],['invented'])

    def test_exact_undefined_mean_abstains_and_unresolved_mean_stays_undefined(self):
        rows=[row()]
        for predicate in (dict(column='PROTOCOL',operator='eq',value=17),dict(column='IN_PKTS',operator='gt',value=100)):
            q=query('mean',[predicate]);f=features_from_batches([rows]*5,[q],1)
            result=simple.freeze([q],f,evidence.build(rows))
            self.assertEqual(result['sets']['simple_summary_fallback'],[])

    def test_variance_threshold_is_fixed_and_inputs_are_not_mutated(self):
        rows=[row()];q=query(predicates=[dict(column='IN_PKTS',operator='gt',value=0)])
        f=features_from_batches([rows]*5,[q],1);state=evidence.build(rows)
        f[0]['relative_se']=.02;before=copy.deepcopy((f,state))
        self.assertEqual(simple.freeze([q],f,state)['sets']['simple_variance'],['invented'])
        self.assertEqual((f,state),before)
        f[0]['relative_se']=.020001
        self.assertEqual(simple.freeze([q],f,state)['sets']['simple_variance'],[])

    def test_missing_duplicate_or_label_injected_features_are_rejected(self):
        q=query();f=features_from_batches([[row()]]*5,[q],1);state=evidence.build([row()])
        for bad in ([],f+f,[dict(f[0],truth=1)]):
            with self.assertRaises(ValueError):simple.freeze([q],bad,state)

    def test_reservation_excludes_current_and_all_prior_canonical_definitions(self):
        m=runner();study=m.read(ROOT/'configs/evaluation/simple_evidence_v1/study.json')
        qs=m.read(ROOT/'configs/evaluation/simple_evidence_v1/queries.json')['queries']
        m.validate_workload(study,qs)
        self.assertEqual(study['prior_canonical_count'],1904)
        self.assertEqual(len({canonical(q) for q in qs}),360)


class IsolationAndStorage(unittest.TestCase):
    def test_origin_provenance_seal_rejects_a_changed_training_plan(self):
        m=runner()
        with tempfile.TemporaryDirectory() as temp,patch.object(m,'ROOT',Path(temp)):
            origin=m.ROOT/'prior';origin.mkdir()
            names=('plan.json','tree_model.json','evidence.bin','parameters.json')
            for name in names:(origin/name).write_text('invented')
            m.write(origin/'model_seal.json',m.seal_files(origin,names,'synthetic_features_collected'))
            study=dict(runtime=m.runtime(),frozen_inputs={},origin_model_seal='prior/model_seal.json')
            m.verify_inputs(study)
            (origin/'plan.json').write_text('changed')
            with self.assertRaises(ValueError):m.verify_inputs(study)

    def test_simple_process_denies_learned_inputs_and_all_workers_deny_truth(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);out=root/'runs/new';out.mkdir(parents=True)
            paths={'params':out/'learned_parameters.json','prediction':out/'learned_predictions.json',
                   'simple_prediction':out/'simple_predictions.json',
                   'raw':root/'data/raw.csv','truth':out/'new_truth.json',
                   'aux':root/'runs/bundle/aux.csv','old':root/'runs/old/metrics.json'}
            for p in paths.values():p.parent.mkdir(parents=True,exist_ok=True);p.write_text('invented')
            code="""import importlib.util,json,sys
from pathlib import Path
spec=importlib.util.spec_from_file_location('isolation',sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
m.ROOT=Path(sys.argv[2]);out=Path(sys.argv[3]);role=sys.argv[4];paths=json.loads(sys.argv[5])
m.protect(role,out,{'auxiliary_outputs':[{'path':'runs/bundle/aux.csv'}]})
result={}
for name,path in paths.items():
 try:Path(path).read_text();result[name]=True
 except PermissionError:result[name]=False
print(json.dumps(result))
"""
            for role in ('simple','learned'):
                p=subprocess.run([sys.executable,'-B','-S','-c',code,str(ROOT/'scripts/run_simple_evidence.py'),str(root),str(out),role,json.dumps({k:str(p) for k,p in paths.items()})],capture_output=True,text=True,check=True)
                result=json.loads(p.stdout)
                self.assertFalse(result['raw']);self.assertFalse(result['truth']);self.assertFalse(result['old'])
                self.assertEqual(result['aux'],role=='learned')
                self.assertEqual(result['params'],role=='learned')
                self.assertEqual(result['prediction'],role=='learned')
                self.assertEqual(result['simple_prediction'],role=='simple')

    def test_simple_entrypoint_does_not_import_learned_modules(self):
        code="""import importlib.util,json,sys
spec=importlib.util.spec_from_file_location('simple_only',sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
print(json.dumps([n for n in ('guardtel.mean_policy','guardtel.value_score','guardtel.reliability_score') if n in sys.modules]))
"""
        result=subprocess.run([sys.executable,'-B','-S','-c',code,str(ROOT/'scripts/run_simple_evidence.py')],check=True,capture_output=True,text=True)
        self.assertEqual(json.loads(result.stdout),[])

    def test_payload_validation_rejects_hidden_labels_and_wrong_sampling_budget(self):
        m=runner();q=query();features=features_from_batches([[row()]]*5,[q],1);state=evidence.build([row()])
        with tempfile.TemporaryDirectory() as temp,patch.object(m,'DIRECTORY',Path(temp)):
            (m.DIRECTORY/'queries.json').write_text('{}')
            payload=dict(role='simple',features=features,decisions=simple.freeze([q],features,state),
                batch_sha256=['0'*64]*5,inference_seeds=list(simple.SEEDS),rows_per_seed=1,reference_rows=1,
                workload_sha256=m.digest(m.DIRECTORY/'queries.json'),raw_oracle_reads_denied=True,learned_inputs_used=False,resource={})
            study=dict(rows_per_seed=1,reference_rows=1)
            m.validate_payload('simple',payload,[q],study,state)
            with self.assertRaises(ValueError):m.validate_payload('simple',dict(payload,labels=[]),[q],study,state)
            bad=copy.deepcopy(payload);bad['features'][0]['sample_rows']=10
            with self.assertRaises(ValueError):m.validate_payload('simple',bad,[q],study,state)
            bad=copy.deepcopy(payload);bad['batch_sha256'][0]='not a hash'
            with self.assertRaises(ValueError):m.validate_payload('simple',bad,[q],study,state)

    def test_private_copy_preserves_bytes_and_refuses_overwrite(self):
        m=runner()
        with tempfile.TemporaryDirectory() as temp:
            source=Path(temp)/'source';dest=Path(temp)/'dest';source.write_bytes(b'invented\x00retained')
            m.copy_private(source,dest)
            self.assertEqual(source.read_bytes(),dest.read_bytes())
            self.assertEqual(dest.stat().st_mode&0o777,0o600)
            with self.assertRaises(FileExistsError):m.copy_private(source,dest)

    def test_storage_does_not_charge_simple_or_summary_only_for_auxiliaries(self):
        m=runner()
        with tempfile.TemporaryDirectory() as temp,patch.object(m,'ROOT',Path(temp)),patch.object(m,'OUT',Path(temp)/'out'):
            m.OUT.mkdir()
            for name,size in [('tree_model.json',100),('evidence.bin',200),('learned_parameters.json',30)]:
                (m.OUT/name).write_bytes(b'x'*size)
            (m.ROOT/'simple.py').write_bytes(b'x'*10);(m.ROOT/'learned.py').write_bytes(b'x'*40)
            (m.ROOT/'aux.csv').write_bytes(b'x'*500)
            s=dict(simple_source_files=['simple.py'],learned_source_files=['learned.py'],total_cap_bytes=10000,auxiliary_outputs=[dict(path='aux.csv')])
            result=m.storage(s)
            self.assertEqual(result['simple_summary_fallback']['retained_bytes'],310)
            self.assertEqual(result['learned_summary_fallback']['retained_bytes'],870)
            self.assertEqual(result['summary_only']['components']['model_bytes'],0)
            self.assertEqual(result['summary_only']['components']['auxiliary_bytes'],0)


class Lifecycle(unittest.TestCase):
    def _run_toy(self,mismatch=False):
        from guardtel import tree_generator
        from guardtel.saved_zero_consensus import counts_from_rows
        from guardtel.value_features import collect_value_features
        from guardtel.offline_oracle import labels
        m=runner();rows=[row(),row(17,53)];stage=[]
        qs=[query(predicates=[dict(column='IN_PKTS',operator='ge',value=i)],id=f'invented_{i}') for i in range(360)]
        parameters=json.loads((ROOT/'configs/evaluation/generator_challenge_v1/parameters.json').read_text())
        with tempfile.TemporaryDirectory() as temp,ExitStack() as stack:
            root=Path(temp);d=root/'config';d.mkdir();out=root/'out';source=root/'source';source.mkdir()
            model=tree_generator.fit(rows);(source/'tree.json').write_text(json.dumps(model))
            evidence.save(evidence.build(rows),source/'evidence.bin');(source/'params.json').write_text(json.dumps(parameters))
            artifacts={name:dict(path=str((source/old).relative_to(root)),sha256=m.digest(source/old)) for name,old in [('tree_model.json','tree.json'),('evidence.bin','evidence.bin'),('learned_parameters.json','params.json')]}
            study=dict(scope='invented',runtime={},frozen_inputs={},artifacts=artifacts,reference_rows=2,
                reference_sha256='invented_reference',rows_per_seed=2,worker_timeout_seconds=1,historical_calibration={})
            (d/'study.json').write_text(json.dumps(study));(d/'queries.json').write_text(json.dumps(dict(queries=qs)))
            for name,value in dict(ROOT=root,DIRECTORY=d,OUT=out,ATTEMPT=root/'attempt.json',PUBLIC=root/'public',REPORT=root/'report.md').items():
                stack.enter_context(patch.object(m,name,value))
            stack.enter_context(patch.object(m,'verify_inputs'));stack.enter_context(patch.object(m,'validate_workload'))
            stack.enter_context(patch.object(m,'storage',return_value={name:dict(retained_bytes=1) for name in (*simple.ARMS,*m.CONTROL_NAMES.values())}))
            stack.enter_context(patch.object(m.subprocess,'check_output',side_effect=[b'','invented_revision\n']))
            def child(command,**kwargs):
                self.assertTrue((out/'artifact_seal.json').exists());self.assertFalse((out/'simple_evidence_truth.json').exists())
                role=command[command.index('--worker')+1];stage.append(role)
                features=features_from_batches([rows]*5,qs,2);state=evidence.load(out/'evidence.bin')
                payload=dict(role=role,features=features,batch_sha256=['0'*64]*5,inference_seeds=list(simple.SEEDS),
                    rows_per_seed=2,reference_rows=2,workload_sha256=m.digest(d/'queries.json'),
                    raw_oracle_reads_denied=True,learned_inputs_used=role=='learned',resource={})
                if role=='simple':payload['decisions']=simple.freeze(qs,features,state)
                else:
                    auxiliary_rows={s:rows for s in ('43','44')}
                    auxiliary=[dict(query_id=q['id'],support_by_training_seed={s:counts_from_rows(rs,[q])[q['id']] for s,rs in auxiliary_rows.items()}) for q in qs]
                    values=collect_value_features([rows]*5,qs,auxiliary_rows,2)
                    payload.update(auxiliary=auxiliary,value_features=values,decisions=m.learned_freeze(qs,features,auxiliary,values,parameters,state))
                    if mismatch:payload['batch_sha256'][0]='1'*64
                m.write(out/(role+'_predictions.json'),payload)
            stack.enter_context(patch.object(m.subprocess,'run',side_effect=child))
            def reference(path):
                self.assertTrue((out/'decision_seal.json').exists());stage.append('reference')
                return rows,'invented_reference'
            ref=stack.enter_context(patch('guardtel.offline_oracle.read_reference',side_effect=reference))
            def oracle(records,questions):stage.append('oracle');return labels(records,questions)
            label=stack.enter_context(patch('guardtel.offline_oracle.labels',side_effect=oracle))
            if mismatch:
                with self.assertRaises(ValueError):m.run()
                ref.assert_not_called();label.assert_not_called();self.assertTrue(m.ATTEMPT.exists())
            else:
                m.run();self.assertEqual(stage,['simple','learned','reference','oracle'])
                self.assertTrue((out/'completed.json').exists());self.assertEqual(out.stat().st_mode&0o777,0o700)
                self.assertTrue(all(p.stat().st_mode&0o777==0o600 for p in out.iterdir()))
                self.assertEqual(label.call_count,1)
                for name,item in artifacts.items():self.assertEqual(m.digest(out/name),item['sha256'])
            with self.assertRaises(FileExistsError):m.run()

    def test_complete_lifecycle_seals_before_reference_and_copies_fixed_state(self):self._run_toy()
    def test_mismatched_samples_stop_before_oracle_and_preserve_attempt(self):self._run_toy(mismatch=True)
    def test_orphan_attempt_refuses_before_inputs_or_sampling(self):
        m=runner()
        with tempfile.TemporaryDirectory() as temp:
            attempt=Path(temp)/'attempt.json';attempt.write_text('{}')
            with patch.object(m,'ATTEMPT',attempt),patch.object(m,'read') as read:
                with self.assertRaises(FileExistsError):m.run()
                read.assert_not_called()


if __name__=='__main__':unittest.main()
