"""Manual-input and schedule checks. Never imports or invokes OpenDP."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel import integer_utility as m
from guardtel.query_spec import canonical


def controller():
    s=importlib.util.spec_from_file_location('integer_utility_controller',ROOT/'scripts/run_integer_utility.py');v=importlib.util.module_from_spec(s);s.loader.exec_module(v);return v


def plan():return json.loads((ROOT/'configs/evaluation/integer_utility_v1/plan.json').read_text())


class PublicDesign(unittest.TestCase):
    def test_fresh_complete_cases_shapes_and_exact_invocation_schedule(self):
        p=m.validate_plan(plan());cases=m.catalogue();states=m.groups(cases)
        specs=m.native.specifications(json.loads((ROOT/p['review_parameter_plan']).read_text()));schedule=m.schedule(states,specs)
        self.assertEqual((len(cases),len(states),len(schedule)),(92,41,1230));self.assertEqual([e['ordinal'] for e in schedule],list(range(1,1231)))
        self.assertEqual(len({(e['replicate'],e['axis'],e['state_id'],e['component']) for e in schedule}),1230)
        new={canonical(q['query']) for c in cases for q in m.queries(c)}
        for filename in p['previous_definition_catalogues']:
            old=json.loads((ROOT/filename).read_text())['queries'];self.assertFalse(new&{canonical(q['query']) for q in old})
        for a,b in zip(cases[:84:2],cases[1:84:2]):
            x=m.native.native_vectors(m.records(a),20000);y=m.native.native_vectors(m.records(b),20000);self.assertEqual(x,y)
            self.assertGreater(x[0][17*17+m.native.PORTS.index(123)],0)
        self.assertEqual(sum(len(m.queries(c)) for c in cases),186)

    def test_plan_refuses_seeding_fallback_wrong_counts_and_weaker_criteria(self):
        p=plan()
        for key,value in [('noise_seed_allowed',True),('fallback_float_sampler_allowed',True),('real_records_allowed',True),('private_release_approved',True),('planned_vector_invocations',1229),('per_archive_replication_collection_epsilon','2')]:
            q=copy.deepcopy(p);q[key]=value
            with self.assertRaises(ValueError):m.validate_plan(q)
        q=copy.deepcopy(p);q['criteria']['minimum_matched_mae_reduction']='0'
        with self.assertRaises(ValueError):m.validate_plan(q)


class PrecallBoundary(unittest.TestCase):
    def test_manual_fake_call_is_recorded_once_and_cannot_be_replaced(self):
        c=controller()
        class ManualBackend:
            calls=0
            def draw(self,values,entry):self.calls+=1;return list(values)
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);(out/'spent').mkdir();(out/'draws').mkdir();backend=ManualBackend();entry=dict(ordinal=1)
            values=[0]*4352;v,path=c.invoke_once(out,entry,values,backend);self.assertEqual(v,values)
            self.assertTrue((out/'spent/draw_0001.json').exists());self.assertTrue((out/path).exists())
            with self.assertRaises(FileExistsError):c.invoke_once(out,entry,values,backend)
            self.assertEqual(backend.calls,1)

    def test_failed_manual_call_stays_spent_before_any_replacement(self):
        c=controller()
        class Failure:
            calls=0
            def draw(self,values,entry):self.calls+=1;raise RuntimeError('manual failure')
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);(out/'spent').mkdir();(out/'draws').mkdir();backend=Failure()
            with self.assertRaises(RuntimeError):c.invoke_once(out,dict(ordinal=1),[0]*4352,backend)
            with self.assertRaises(FileExistsError):c.invoke_once(out,dict(ordinal=1),[0]*4352,backend)
            self.assertEqual(backend.calls,1);self.assertFalse((out/'draws/draw_0001.json').exists())

    def test_spent_trial_refuses_before_environment_or_backend(self):
        c=controller()
        with tempfile.TemporaryDirectory() as tmp:
            a=Path(tmp)/'attempt';a.write_text('{}')
            with patch.object(c,'ATTEMPT',a),patch.object(c,'OUT',Path(tmp)/'out'),patch.object(c,'IntegerBackend',side_effect=AssertionError('No actual backend')):
                with self.assertRaises(FileExistsError):c.execute('0'*40)

    def test_tampered_decisions_refuse_before_invented_reference(self):
        c=controller()
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);c.write(out/'decision_seal.json',dict(stage='all_integer_draws_and_ten_prediction_batches_sealed_before_labels',sources={},files={'missing':'wrong'}))
            with patch.object(c,'OUT',out),patch.object(m,'records',side_effect=AssertionError('No query truths')):
                with self.assertRaises(FileNotFoundError):c.labels_once({})
            self.assertFalse((out/'labels_started.json').exists())

    def test_fresh_worker_uses_only_manual_native_inputs_and_three_controls(self):
        c=controller()
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);vectors=[[0]*4352 for _ in range(3)];vectors[0][0]=20000
            c.write(out/'input.json',dict(axis='full',states=[dict(id='manual',vectors=vectors,queries=m.queries(m.catalogue()[0]))]))
            c.write(out/'manifest.json',dict(scope=plan()['scope'],sources={p:c.digest(ROOT/p) for p in c.SOURCES},input_sha256=c.digest(out/'input.json')))
            result=subprocess.run([sys.executable,'-B','-S',str(ROOT/'src/guardtel/integer_utility_worker.py'),'--bundle',str(out)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr);payload=json.loads((out/'predictions.json').read_text())
            self.assertFalse(payload['third_party_sampler_imported']);self.assertFalse(payload['reference_labels_read']);self.assertEqual(len(payload['decisions']),4)
            self.assertTrue(all(set(d['policies'])==set(m.POLICIES) for d in payload['decisions']))

    def test_preparation_runs_with_backend_and_query_truth_tripwires(self):
        c=controller()
        with tempfile.TemporaryDirectory() as tmp:
            config=Path(tmp);c.write(config/'plan.json',plan())
            with patch.object(c,'CONFIG',config),patch.object(c,'environment',return_value=dict(manual_environment_fixture=True)),\
                    patch.object(c,'IntegerBackend',side_effect=AssertionError('No sampler construction')),\
                    patch.object(m.controls.fixed,'invented_truth',side_effect=AssertionError('No query scores')):
                c.prepare()
            result=json.loads((config/'preparation.json').read_text())
            self.assertEqual(result['actual_vector_invocations'],0);self.assertEqual(result['query_scores_computed'],0)
            self.assertEqual(len(json.loads((config/'schedule.json').read_text())['invocations']),1230)


if __name__=='__main__':unittest.main()
