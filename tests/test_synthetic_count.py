"""Invented records only: noisy COUNT intervals, abstention and seal boundaries."""
import copy
import importlib.util
import itertools
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from guardtel import synthetic_count as count


def query(*predicates, name='q'):
    return dict(id=name, aggregate=dict(function='count', column=None),
                predicates=[dict(column=c, operator=o, value=v) for c,o,v in predicates])


def row(protocol=6, port=80, src=12345):
    return dict(PROTOCOL=protocol, L4_DST_PORT=port, L4_SRC_PORT=src)


def controller():
    spec = importlib.util.spec_from_file_location('synthetic_count_driver', ROOT/'scripts/run_synthetic_count.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class CountMechanics(unittest.TestCase):
    def test_full_support_and_replace_one_l1_sensitivity(self):
        universe = [row(p,d,s) for p,d,s in itertools.product((6,17),(80,8081),(0,12345))]
        maximum = 0
        for a,b in itertools.product(universe, repeat=2):
            first = count.fabricated_histogram([a,row()])
            second = count.fabricated_histogram([b,row()])
            self.assertEqual(len(first),4352)
            self.assertEqual(sum(first),2)
            maximum = max(maximum,sum(abs(x-y) for x,y in zip(first,second)))
        self.assertEqual(maximum,2)

    def test_public_domains_and_record_validation_no_row_dropping(self):
        for invalid in (row(protocol=256),row(src=-1),row(port=True),dict(PROTOCOL=6)):
            with self.assertRaises(ValueError):count.fabricated_histogram([invalid])
        for invalid in (query(('IN_BYTES','eq',1)),query(('PROTOCOL','eq',6.0))):
            with self.assertRaises(ValueError):count.membership(invalid)
        invalid=query();invalid['aggregate']['function']='sum'
        with self.assertRaises(ValueError):count.membership(invalid)

    def test_domain_membership_and_partial_other_are_exact(self):
        for op,v in itertools.product(('eq','ne','lt','le','gt','ge'),(-1,0,1,80,8081,65535,65536)):
            p=dict(column='L4_DST_PORT',operator=op,value=v)
            expected=sum(count.OPS[op](x,v) for x in range(65536) if x not in count.PORTS)
            states,weights=count.membership(query(('PROTOCOL','eq',6),('L4_DST_PORT',op,v)))
            i=6*17+16
            self.assertAlmostEqual(weights[i],expected/(65536-len(count.PORTS)))
            self.assertEqual(states[i],2 if expected==65536-len(count.PORTS) else 0 if expected==0 else 1)
        states,_=count.membership(query(('L4_SRC_PORT','lt',0)))
        self.assertEqual(set(states),{0})

    def test_float_simulation_is_repeatable_full_support_and_explicitly_nonprivate(self):
        h=count.fabricated_histogram([row()]*100)
        a=count.simulate_fabricated_release(h,100,1,.05/3,99)
        b=count.simulate_fabricated_release(h,100,1,.05/3,99)
        self.assertEqual(a,b)
        retained=a.retained_dict()
        self.assertEqual(set(retained),{'scope','schema_version','public_rows','count_epsilon','count_beta','noisy_counts'})
        self.assertIn('not_dp_certified',retained['scope'])
        self.assertEqual(len(retained['noisy_counts']),4352)
        self.assertTrue(any(v<0 for v in a.noisy_counts))
        with self.assertRaises(ValueError):count.simulate_fabricated_release(h,101,1,.05/3,99)

    def test_simplex_projection_known_solution_and_total(self):
        p=count.project_simplex((-2,2,5),5)
        self.assertEqual(p,(0,1,4))
        self.assertEqual(count.project_simplex((0,0,0),3),(1,1,1))
        with self.assertRaises(ValueError):count.project_simplex((math.inf,0),5)

    def test_projected_point_must_not_recenter_the_raw_noise_envelope(self):
        rows=[row()]*20000;h=count.fabricated_histogram(rows)
        radius=count.laplace_envelope(2,1,4352,.05/3)['simultaneous_radius']
        noisy=tuple(x-radius if x else radius for x in h)
        prepared=count.prepare(count.SyntheticCountSynopsis(noisy,20000,1,.05/3))
        i=6*17+count.PORTS.index(80)
        self.assertGreater(20000-prepared['projected'][i],radius)
        # A radius centered on the projected cell would miss the true count.
        d=count.decide(prepared,query(('PROTOCOL','eq',6),('L4_DST_PORT','eq',80)))
        self.assertLessEqual(d['lower'],20000);self.assertGreaterEqual(d['upper'],20000)

    def test_bounds_and_certificates_cover_invented_truths_on_bounded_noise(self):
        fixtures=([row()]*100+[row(port=8081)]*20+[row(protocol=17,port=53)]*10,
                  [row(port=9999)]*100)
        queries=[q['query'] for q in count.public_queries()]
        for rows in fixtures:
            h=count.fabricated_histogram(rows)
            radius=count.laplace_envelope(2,1,4352,.05/3)['simultaneous_radius']
            for mode in (-1,0,1):
                noisy=tuple(x+mode*radius*(1 if i%2 else -1) for i,x in enumerate(h))
                prepared=count.prepare(count.SyntheticCountSynopsis(noisy,len(rows),1,.05/3))
                self.assertTrue(prepared['consistent'])
                for q in queries:
                    truth=count.fabricated_truth(rows,q);d=count.decide(prepared,q)
                    self.assertLessEqual(d['lower'],truth);self.assertGreaterEqual(d['upper'],truth)
                    if d['accepted']['all_truth_certificate']:
                        self.assertLessEqual(abs(d['point']-truth)/max(truth,1),.5)

    def test_unretained_source_values_cannot_be_recovered_from_same_synopsis(self):
        a=[row(src=12345)]*100;b=[row(src=54321)]*100
        self.assertEqual(count.fabricated_histogram(a),count.fabricated_histogram(b))
        h=count.fabricated_histogram(a)
        state=count.prepare(count.SyntheticCountSynopsis(tuple(map(float,h)),100,1,.05/3))
        q=query(('PROTOCOL','eq',6),('L4_SRC_PORT','eq',12345))
        d=count.decide(state,q)
        self.assertEqual((count.fabricated_truth(a,q),count.fabricated_truth(b,q)),(100,0))
        self.assertEqual(d['lower'],0);self.assertEqual(d['upper'],100)
        self.assertFalse(d['accepted']['all_truth_certificate'])
        self.assertTrue(d['accepted']['compatibility_veto_diagnostic'])

    def test_noise_region_failure_abstains_except_public_domain_answers(self):
        synopsis=count.SyntheticCountSynopsis(tuple([-100000.0]*4352),100,1,.05/3)
        state=count.prepare(synopsis)
        self.assertFalse(state['consistent'])
        d=count.decide(state,query(('PROTOCOL','eq',6)))
        self.assertEqual(d['reason'],'noise_region_infeasible')
        self.assertFalse(any(d['accepted'].values()))
        self.assertTrue(all(count.decide(state,query())['accepted'].values()))
        self.assertTrue(all(count.decide(state,query(('PROTOCOL','eq',256)))['accepted'].values()))

    def test_serving_never_calls_fabricated_oracle(self):
        h=count.fabricated_histogram([row()]*100)
        with patch.object(count,'fabricated_truth',side_effect=AssertionError('Oracle at serving')):
            state=count.prepare(count.simulate_fabricated_release(h,100,1,.05/3,3))
            self.assertIsNotNone(count.decide(state,query())['point'])


class SyntheticLifecycle(unittest.TestCase):
    def test_sealed_before_any_truth_and_existing_outputs_preserved(self):
        module=controller();plan=json.loads(module.PLAN.read_text())
        plan['fixtures']=['concentrated'];plan['simulation_seeds']=[16001]
        oracle=count.fabricated_truth
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'fresh'
            def sealed_oracle(rows,q):
                self.assertTrue((out/'seal.json').exists())
                seal=json.loads((out/'seal.json').read_text())
                self.assertEqual(module.digest((out/'decisions.json').read_bytes()),seal['decisions_sha256'])
                return oracle(rows,q)
            with patch.object(count,'fabricated_truth',side_effect=sealed_oracle) as spy:
                result=module.run(plan,out)
            self.assertEqual(spy.call_count,14)
            self.assertEqual(result['bounded_event_interval_misses'],0)
            self.assertEqual(result['bounded_event_certified_serious_errors'],0)
            old=(out/'summary.json').read_bytes()
            with self.assertRaises(FileExistsError):module.run(plan,out)
            self.assertEqual((out/'summary.json').read_bytes(),old)

    def test_tampered_seal_refuses_oracle_and_plan_rejects_real_access(self):
        module=controller();plan=json.loads(module.PLAN.read_text())
        for key,value in (('real_data_access_allowed',True),('serious_error_tolerance',.9)):
            bad=copy.deepcopy(plan);bad[key]=value
            with self.assertRaises(ValueError):module.validate_plan(bad)
        bad=copy.deepcopy(plan)
        bad['axes']['future_hybrid_count_allocation']['simulated_count_epsilon']=2
        with self.assertRaises(ValueError):module.validate_plan(bad)
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp);(out/'decisions.json').write_text('[]\n')
            with patch.object(count,'fabricated_truth',side_effect=AssertionError('Oracle opened')):
                with self.assertRaises(ValueError):module.evaluate_after_seal(out,'wrong',{},[],[])


if __name__ == '__main__':
    unittest.main()
