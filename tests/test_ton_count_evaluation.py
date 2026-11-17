"""Public definitions, exact metrics and invented-only evaluation lifecycle."""
import copy
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import ton_count_evaluation as e
from guardtel import count_comparison as c
from guardtel.query_spec import canonical


def controller():
    spec=importlib.util.spec_from_file_location('ton_eval_controller',ROOT/'scripts/run_ton_count_evaluation.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def exclusions():
    study=json.loads((ROOT/'configs/evaluation/simple_evidence_v1/study.json').read_text())
    return [q for p in (*study['excluded_catalogues'],'configs/evaluation/simple_evidence_v1/queries.json')
            for q in json.loads((ROOT/p).read_text())['queries']]


def minimal_seal(path,module):
    records=[dict(slice='aligned',subgroup='invented',query=dict(id='invented',aggregate=dict(function='count',column=None),predicates=[]))]
    module.write(path/'queries.json',dict(records=records))
    names=['queries.json']
    for role in e.ROLES:
        (path/role).mkdir();module.write(path/role/'predictions.json',[]);names.append(role+'/predictions.json')
    module.write(path/'decision_seal.json',dict(stage='all_six_methods_sealed_before_reference',oracle_opened=False,
        roles=list(e.ROLES),files={name:module.digest(path/name) for name in names},source_hashes={}))


class PublicCatalogue(unittest.TestCase):
    def test_180_fresh_definitions_are_public_repeatable_balanced_and_never_old(self):
        old=exclusions();records=e.public_workload(old)
        self.assertEqual(records,e.public_workload(old));self.assertEqual(len(records),180)
        keys={canonical(r['query']) for r in records}
        self.assertEqual(len(keys),180);self.assertFalse(keys&{canonical(q) for q in old})
        self.assertEqual([sum(r['slice']==s for r in records) for s in e.SLICES],[60,60,60])
        e.validate_workload(records,old)

    def test_incomplete_exclusions_or_changed_query_are_refused(self):
        with self.assertRaises(ValueError):e.public_workload([])
        old=exclusions();records=e.public_workload(old);records[0]['query']['predicates'][0]['value']=255
        with self.assertRaises(ValueError):e.validate_workload(records,old)


class ExactMetrics(unittest.TestCase):
    def test_serious_error_boundary_zero_and_fractional_outputs(self):
        truths=(0,1,100,100)
        points=(Fraction(1,2),Fraction(3,2),Fraction(150),Fraction(151))
        records=[dict(slice='aligned',subgroup='invented',query=dict(id=str(i),aggregate=dict(function='count',column=None),predicates=[])) for i in range(4)]
        payload=dict(decisions=[dict(query_id=str(i),accepted=True,answer=c.rational(p),interval=[t,t]) for i,(t,p) in enumerate(zip(truths,points))])
        result=e.metrics(records,{r:payload for r in e.ROLES},{str(i):t for i,t in enumerate(truths)},
            {r:dict(caps_passed=True) for r in e.ROLES})
        self.assertEqual(result['generator_only']['serious'],1)
        self.assertEqual(result['generator_only']['within_tolerance'],3)
        self.assertEqual(result['generator_only']['strata']['truth_zero']['serious'],0)
        self.assertEqual(result['generator_only']['truth_interval_misses'],0)

    def test_empty_answers_are_not_a_success_and_bad_truth_batch_is_refused(self):
        records=[dict(slice='aligned',subgroup='invented',query={'id':'x'})]
        payload=dict(decisions=[dict(query_id='x',accepted=False,answer=None,interval=None)])
        data=e.metrics(records,{r:payload for r in e.ROLES},{'x':0},{r:dict(caps_passed=True) for r in e.ROLES})
        self.assertFalse(data['summary_only']['descriptive_five_percent_target_met'])
        self.assertIsNone(data['summary_only']['serious_rate'])
        with self.assertRaises(ValueError):e.metrics(records,{r:payload for r in e.ROLES},{'x':True},{})

    def test_predeclared_gain_threshold_uses_strong_summary_and_caps(self):
        base={r:dict(descriptive_five_percent_target_met=True,costs=dict(caps_passed=True),within_tolerance=100,answered=100,serious=0) for r in e.ROLES}
        base['summary_full_adaptive']['within_tolerance']=110;base['summary_full_adaptive']['answered']=110
        base['learned_summary']['within_tolerance']=118;base['learned_summary']['answered']=118
        self.assertFalse(e.assess(base)['primary_hybrid_success'])
        base['learned_summary']['within_tolerance']=119;base['learned_summary']['answered']=119
        self.assertTrue(e.assess(base)['hybrid_primary_gain']['learned_summary'])
        base['learned_summary']['costs']['caps_passed']=False
        self.assertFalse(e.assess(base)['primary_hybrid_success'])


class OracleBoundary(unittest.TestCase):
    def test_labels_only_after_six_sealed_methods_and_one_durable_marker(self):
        module=controller()
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);minimal_seal(out,module)
            def loader():
                self.assertTrue((out/'oracle_started.json').exists());return {'invented':5}
            self.assertEqual(module.oracle_once(out,loader),{'invented':5})
            with self.assertRaises(FileExistsError):module.oracle_once(out,loader)

    def test_tamper_or_missing_method_refuses_before_loader(self):
        module=controller()
        for mode in ('tamper','missing_role'):
            with tempfile.TemporaryDirectory() as tmp:
                out=Path(tmp);minimal_seal(out,module)
                if mode=='tamper':(out/'generator_only/predictions.json').write_text('changed')
                else:
                    p=out/'decision_seal.json';value=json.loads(p.read_text());value['roles'].pop();p.write_text(json.dumps(value))
                with self.assertRaises(ValueError):module.oracle_once(out,lambda:self.fail('Reference opened before seal check'))
                self.assertFalse((out/'oracle_started.json').exists())

    def test_failed_loader_or_invalid_labels_stays_spent(self):
        module=controller()
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);minimal_seal(out,module)
            with self.assertRaises(ValueError):module.oracle_once(out,lambda:{})
            with self.assertRaises(FileExistsError):module.oracle_once(out,lambda:{'invented':1})

    def test_existing_attempt_or_wrong_git_commit_refuses_before_freeze_or_raw_access(self):
        module=controller()
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'out';attempt=Path(tmp)/'attempt.json';attempt.write_text('{}')
            with patch.object(module,'OUT',out),patch.object(module,'ATTEMPT',attempt):
                with self.assertRaises(FileExistsError):module.execute('x'*40)


class WorkerIntegration(unittest.TestCase):
    def test_all_six_workers_validate_on_invented_target_without_reference(self):
        module=controller()
        spec=importlib.util.spec_from_file_location('infrastructure',ROOT/'scripts/run_count_comparison_smoke.py')
        infra=importlib.util.module_from_spec(spec);spec.loader.exec_module(infra)
        method=json.loads(infra.PLAN.read_text());records=e.public_workload(exclusions())[:3]
        star,summary=c.full_histograms(infra.invented_rows());sources=module.component_sources()
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);candidates=root/'candidates';candidates.mkdir();measurements={}
            for name,m in method['measurements'].items():
                p=candidates/(name+'.bin');c.save_release(p,c.Release(m['kind'],m['epsilon'],20000,star if m['kind']=='star' else summary))
                measurements[name]=dict(sha256=module.digest(p))
            study=dict(scope='frozen_public_benchmark_ton_COUNT_v1',measurements=measurements,
                runtime_disk=dict(executable_bytes=0,stdlib_disk_bytes=0,constructor_dependency_bytes=0))
            out=root/'run';bundles,costs=module.prepare(out,study,records,method,sources,candidates=candidates)
            module.write(out/'private_binding.json',dict(invented=True))
            payloads=module.run_workers(out,bundles,2)
            module.validate_workers(out,bundles,records,method,payloads,sources)
            module.verify_decisions(out)
            self.assertFalse((out/'oracle_started.json').exists())
            self.assertEqual(set(payloads),set(e.ROLES));self.assertTrue(all(v['caps_passed'] for v in costs.values()))


if __name__=='__main__':unittest.main()
