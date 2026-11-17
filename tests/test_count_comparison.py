"""Invented-record checks for star state, four-arm budgets and worker lifecycle."""
import copy
from fractions import Fraction
import importlib.util
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import count_comparison as c
from guardtel.gate_features import features_from_batches
from guardtel.query_spec import answer


def driver():
    spec=importlib.util.spec_from_file_location('count_compare_driver',ROOT/'scripts/run_count_comparison_smoke.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def row(protocol=6,src=50000,dst=80,number=100):
    return dict(zip(c.FIELDS,(src,dst,protocol,number,number,1,1,number)))


class StarAndSummary(unittest.TestCase):
    def test_full_public_shape_and_tight_replace_one_bounds(self):
        universe=[row(p,s,d,n) for p,s,d,n in itertools.product((6,17),(80,8081),(80,443),(0,100))]
        maximum=[0,0]
        for a,b in itertools.product(universe,repeat=2):
            x=c.full_histograms([a]);y=c.full_histograms([b])
            for i,(first,second) in enumerate(zip(x,y)):
                maximum[i]=max(maximum[i],sum(abs(u-v) for u,v in zip(first,second)))
        self.assertEqual((c.STAR_CELLS,c.CELLS),(34560,4352));self.assertEqual(maximum,[14,2])
        star,summary=c.full_histograms([row()]*2)
        self.assertEqual(sum(star),14);self.assertEqual(sum(summary),2)

    def test_fixed_public_decode_no_raw_fitted_means_or_support_keys(self):
        star,_=c.full_histograms([row()]*20)
        model=c.Release('star',1,20,star)
        samples=c.sample_star(model,123,100)
        self.assertEqual(samples,c.sample_star(model,123,100))
        c.validate_rows(samples)
        self.assertTrue(all(r['IN_BYTES']==95 for r in samples))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'model.bin';c.save_release(path,model)
            self.assertEqual(c.load_release(path),model)
            with self.assertRaises(FileExistsError):c.save_release(path,model)
            with path.open('ab') as stream:stream.write(b'truncated')
            with self.assertRaises(ValueError):c.load_release(path)

    def test_zero_conditional_rows_use_public_uniform_fallback(self):
        model=c.Release('star',2,20,tuple([-1]*c.STAR_CELLS))
        samples=c.sample_star(model,1,100)
        c.validate_rows(samples)
        self.assertGreater(len({r['PROTOCOL'] for r in samples}),1)
        self.assertTrue(all(r[name]<=cap for r in samples for name,cap in zip(c.FIELDS,c.CAPS)))

    def test_exact_projection_and_count_only_radius(self):
        self.assertEqual(c.exact_projection((-2,2,5),5),(0,1,4))
        self.assertEqual(c.summary_radius(2),18);self.assertEqual(c.summary_radius(1),36)
        with self.assertRaises(ValueError):c.summary_radius(.5)

    def test_partial_membership_uses_public_domains_not_observed_support(self):
        q=dict(id='p',aggregate=dict(function='count',column=None),predicates=[dict(column='L4_DST_PORT',operator='eq',value=8081)])
        states,weights=c.membership(q)
        self.assertEqual(states[6*17+16],1);self.assertEqual(weights[6*17+16],Fraction(1,65520))
        q['predicates'][0]['column']='IN_BYTES'
        with self.assertRaises(ValueError):c.membership(q)

    def test_interval_adaptive_is_a_required_same_state_diagnostic(self):
        # Midpoint misses a possible certificate; adaptive baseline exposes it.
        interval=(100,290);point=c.adaptive_interval_point(interval)
        self.assertIsNotNone(point);self.assertTrue(c.certifies_rational_count(point,interval))
        self.assertFalse(c.certifies_rational_count(Fraction(195),interval))
        for lower,upper in itertools.product(range(0,20),repeat=2):
            if lower>upper:continue
            adaptive=c.adaptive_interval_point((lower,upper))
            for candidate in (Fraction(0),Fraction(1,2),Fraction(1),Fraction(5),Fraction(10),Fraction(20)):
                if c.certifies_rational_count(candidate,(lower,upper)):
                    self.assertIsNotNone(adaptive)
            if adaptive is not None:self.assertTrue(c.certifies_rational_count(adaptive,(lower,upper)))
        self.assertIsNone(c.adaptive_interval_point((0,100)))
        self.assertEqual(c.adaptive_interval_point((0,0)),0)

    def test_hybrid_uses_only_provided_synthetic_features_and_no_truth_input(self):
        module=driver();q=module.software_queries()[1]
        _,h=c.full_histograms([row()]*20000)
        summary=c.prepare_summary(c.Release('summary',1,20000,h))
        feature=features_from_batches([[row()]*10,[row()]*10],[q],20000)[0]
        d=c.hybrid_decision(q,feature,summary,20000)
        self.assertTrue(d['accepted']);self.assertEqual(d['reason'],'summary_fallback')


class BudgetsAndLifecycle(unittest.TestCase):
    def test_shared_measurements_are_charged_once_and_failures_not_refunded(self):
        module=driver();plan=json.loads(module.PLAN.read_text())
        c.validate_plan(plan);ledger=c.MeasurementLedger(plan['measurements'],6)
        for identifier in plan['measurements']:ledger.charge(identifier)
        self.assertEqual(sum(ledger.spent.values()),6)
        with self.assertRaises(ValueError):ledger.charge('generator_hybrid')
        ledger=c.MeasurementLedger(plan['measurements'],1)
        with self.assertRaises(ValueError):ledger.charge('generator_full')
        bad=copy.deepcopy(plan);bad['measurements']['generator_hybrid']['sensitivity']=2
        with self.assertRaises(ValueError):c.validate_plan(bad)
        bad=copy.deepcopy(plan);bad['real_cohort_access_allowed']=True
        with self.assertRaises(ValueError):c.validate_plan(bad)
        bad=copy.deepcopy(plan);bad['public_prior']['auxiliary']['43']['path']='runs/target_cohort.csv'
        with self.assertRaises(ValueError):c.validate_plan(bad)

    def test_caps_fail_before_noise_and_sampler_failure_spends_attempt(self):
        module=driver();plan=json.loads(module.PLAN.read_text())
        with tempfile.TemporaryDirectory() as tmp:
            bad=copy.deepcopy(plan);bad['retained_cap_bytes']=1
            with patch.object(module,'invented_rows',side_effect=AssertionError('No ingest before cap check')):
                with self.assertRaises(ValueError):module.build(Path(tmp)/'cap',bad,lambda *_:None)
            bad=copy.deepcopy(plan);bad['known_staged_disk_cap_bytes']=1
            with patch.object(module,'invented_rows',side_effect=AssertionError('No ingest before disk check')):
                with self.assertRaises(ValueError):module.build(Path(tmp)/'disk_cap',bad,lambda *_:None)
            def failed_backend(*_):raise RuntimeError('invented failure')
            out=Path(tmp)/'failure'
            with self.assertRaises(RuntimeError):module.build(out,plan,failed_backend)
            self.assertTrue((out/'measurements/spent_generator_full.json').exists())
            with self.assertRaises(FileExistsError):module.build(out,plan,failed_backend)

    def test_worker_file_guard_blocks_project_raw_and_spawning(self):
        script=ROOT/'src/guardtel/count_comparison_worker.py'
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp);forbidden=path/'raw.csv';forbidden.write_text('invented')
            code="import importlib.util, pathlib; s=importlib.util.spec_from_file_location('w',"+repr(str(script))+"); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); m.guard("+repr(str(path))+",[],"+repr(str(path/'result.json'))+"); pathlib.Path("+repr(str(forbidden))+").read_text()"
            result=subprocess.run([sys.executable,'-B','-S','-c',code],capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0);self.assertIn('PermissionError',result.stderr)

    def test_invented_full_runner_seals_all_roles_and_refuses_tamper_or_repeat_labels(self):
        module=driver();plan=json.loads(module.PLAN.read_text())
        plan['rows_per_seed']=16;plan['sampling_seeds']=[1,2]
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'run'
            # Identity backend ONLY for invented tests; no claim of privacy.
            result=module.run(out,plan,lambda values,spec:values)
            self.assertEqual(result['nominal_composed_epsilon'],6)
            self.assertFalse(result['real_cohort_accessed'])
            self.assertTrue(all(c['cap_passed'] for c in result['costs'].values()))
            self.assertTrue(result['identical_hybrid_samples'])
            def labels():
                self.assertTrue((out/'decision_seal.json').exists())
                return {q['id']:int(answer(module.invented_rows(),q,20000)['estimate']) for q in module.software_queries()}
            module.score_invented_once(out,labels)
            with self.assertRaises(FileExistsError):module.score_invented_once(out,labels)
            with (out/'simple_summary/decisions.json').open('a') as stream:stream.write('tampered')
            with self.assertRaises(ValueError):module.verify_seal(out)


if __name__=='__main__':unittest.main()
