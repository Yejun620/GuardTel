"""Fresh public definitions, exact criteria and manual inputs; no seeded draws."""
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel import point_comparison as m
from guardtel.query_spec import canonical


def controller():
    s=importlib.util.spec_from_file_location('fresh_points',ROOT/'scripts/run_point_comparison.py');v=importlib.util.module_from_spec(s);s.loader.exec_module(v);return v


def entry(a,p,mid=None):
    def d(value):return dict(accepted=value is not None,answer=m.fixed.rational(value))
    return dict(policies=dict(adaptive=d(a),projected=d(p),midpoint=d(mid)))


class FreshDesign(unittest.TestCase):
    def test_definitions_seeds_and_archives_are_distinct_from_completed_prototype(self):
        cases=m.catalogue();new=[q for c in cases for q in m.queries(c)]
        old=json.loads((ROOT/'configs/evaluation/sum_mean_prototype_v1/catalogue.json').read_text())['queries']
        self.assertEqual(len(cases),92);self.assertEqual(len(new),186)
        self.assertFalse({canonical(q['query']) for q in new}&{canonical(q['query']) for q in old})
        self.assertFalse(set(m.SEEDS)&set(m.fixed.SEEDS))
        for a,b in zip(cases[:84:2],cases[1:84:2]):
            x=m.fixed.exact_vectors(m.records(a));y=m.fixed.exact_vectors(m.records(b));self.assertEqual(x,y)
            self.assertGreater(x[0][132*17+m.fixed.PORTS.index(22)],0)
            cell=47*17+m.fixed.PORTS.index(80);self.assertEqual(x[0][cell],a['support'])
            for j,cap in enumerate(m.fixed.CAPS,1):self.assertEqual(x[j][cell],int(a['support']*Fraction(a['theta'])*cap))

    def test_complete_retained_wrapping_preserves_rules_on_manual_state(self):
        vectors=[[0]*m.fixed.CELLS for _ in range(3)];cell=47*17+m.fixed.PORTS.index(80)
        vectors[0][cell]=m.fixed.N;vectors[1][cell]=m.fixed.N*m.fixed.CAPS[0];vectors[2][cell]=m.fixed.N*m.fixed.CAPS[1]
        prepared=m.fixed.region(vectors,m.fixed.N,m.fixed.CAPS,(0,0,0))
        for q in m.queries(m.catalogue()[0])[:2]:
            d=m.decisions(prepared,q['query'],q['target']);self.assertEqual(d['adaptive']['accepted'],d['projected']['accepted'])
            self.assertEqual(d['midpoint']['answer'],d['projected']['answer'])


class ExactCriteria(unittest.TestCase):
    def test_twenty_percent_boundary_is_exact_and_requires_added_cases(self):
        e={'q':entry(150,140)};r=m.practical_check(e,{'q':Fraction(100)},['q']);self.assertTrue(r['practical_criterion_passed'])
        self.assertEqual(m.fixed.fraction(r['mae_reduction_fraction']),Fraction(1,5))
        e['q']=entry(150,Fraction(140001,1000));self.assertFalse(m.practical_check(e,{'q':Fraction(100)},['q'])['at_least_twenty_percent_mae_reduction'])
        e['q']=entry(150,100,100);self.assertFalse(m.practical_check(e,{'q':Fraction(100)},['q'])['practical_criterion_passed'])

    def test_extra_subset_cannot_be_hidden_by_large_matched_improvements(self):
        e={'a':entry(150,100,100),'b':entry(110,120)};r=m.practical_check(e,{'a':Fraction(100),'b':Fraction(100)},list(e))
        self.assertTrue(r['at_least_twenty_percent_mae_reduction']);self.assertFalse(r['additional_subset_not_worse']);self.assertFalse(r['practical_criterion_passed'])

    def test_changed_acceptance_midpoint_or_undefined_truth_cannot_pass(self):
        for e in ({'q':entry(100,None)},{'q':entry(120,110,100)}):
            with self.assertRaises(ValueError):m.practical_check(e,{'q':Fraction(100)},['q'])
        r=m.practical_check({'q':entry(1,0)},{'q':None},['q']);self.assertFalse(r['reliability_condition_passed']);self.assertEqual(r['matched_answer_count'],0)


class Boundaries(unittest.TestCase):
    def test_spent_attempt_stops_before_sampling(self):
        c=controller()
        with tempfile.TemporaryDirectory() as tmp:
            attempt=Path(tmp)/'attempt';attempt.write_text('{}')
            with patch.object(c,'ATTEMPT',attempt),patch.object(c,'OUT',Path(tmp)/'out'),patch.object(m,'simulate',side_effect=AssertionError('No draws')):
                with self.assertRaises(FileExistsError):c.execute('0'*40)

    def test_tampered_payload_stops_before_labels(self):
        c=controller()
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);c.write(out/'decision_seal.json',dict(stage='ten_fresh_batches_sealed_before_labels',sources={},files={'missing.json':'wrong'}))
            with patch.object(c,'OUT',out),patch.object(m,'records',side_effect=AssertionError('No truths')):
                with self.assertRaises(FileNotFoundError):c.labels_once({})
            self.assertFalse((out/'labels_started.json').exists())

    def test_fresh_worker_has_three_policies_and_no_case_inputs(self):
        c=controller()
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);v=[[0]*m.fixed.CELLS for _ in range(3)];v[0][0]=m.fixed.N
            c.write(out/'input.json',dict(axis='full',states=[dict(id='manual',vectors=v,queries=m.queries(m.catalogue()[0]))]))
            c.write(out/'manifest.json',dict(scope='fresh_invented_point_comparison_v1',sources={p:c.digest(ROOT/p) for p in c.SOURCES},input_sha256=c.digest(out/'input.json')))
            p=subprocess.run([sys.executable,'-B','-S',str(ROOT/'src/guardtel/point_comparison_worker.py'),'--bundle',str(out)],capture_output=True,text=True)
            self.assertEqual(p.returncode,0,p.stderr);payload=json.loads((out/'predictions.json').read_text())
            self.assertFalse(payload['reference_labels_read']);self.assertEqual(len(payload['decisions']),4)
            self.assertTrue(all(set(d['policies'])==set(m.POLICIES) for d in payload['decisions']))


if __name__=='__main__':unittest.main()
