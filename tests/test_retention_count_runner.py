"""Runner lifecycle, integrity, eligibility and process limits; synthetic only."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from research import count_runner as runner


def tiny_config():
    c = runner.read(runner.ROOT / 'research/count_runner_config.json')
    c.update(mode='synthetic', seeds=[7, 17], epsilons=[2.], caps=[1, 16384],
             arms=['flat'], hidden_widths=[4], hybrid_policies=['uniform'],
             synthetic_n=12, pgm_iterations=20, job_timeout_seconds=30, phase_timeout_seconds=120)
    c['generator'].update(epochs=1, training_rows=16, serving_draws=8, latent=2)
    return c


@unittest.skipUnless(all(importlib.util.find_spec(p) for p in ('torch', 'mbi', 'pandas', 'opacus')), 'Combined comparison environment required')
class CountRunnerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name).resolve() / 'run'

    def prepared(self, frozen=True):
        runner.prepare(tiny_config(), self.out)
        if frozen:
            runner.freeze(self.out)

    def test_bounded_grid_validation_and_no_overwrite(self):
        c = runner.read(runner.ROOT / 'research/count_runner_config.json')
        self.assertEqual(len(runner.candidates(c)), 44)
        self.assertEqual(len({s['id'] for s in runner.candidates(c)}), 44)
        for key, value in [('caps', [1, 1]), ('seeds', []), ('epsilons', [0]), ('job_timeout_seconds', 0), ('public_n', 100000)]:
            bad = copy.deepcopy(c)
            bad[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                runner.validate_config(bad)
        self.prepared(False)
        with self.assertRaises(FileExistsError):
            runner.prepare(tiny_config(), self.out)

    def test_unfrozen_and_premature_final_are_blocked_before_rows(self):
        c = tiny_config()
        c['mode'] = 'real'
        runner.prepare(c, self.out)
        candidate = runner.candidates(c)[0]['id']
        with (patch.object(runner.source, 'load_development', side_effect=AssertionError('data opened')) as loader,
              patch.object(runner.source, 'inspect_archive', side_effect=AssertionError('archive opened')) as inspector):
            for role in runner.ROLES:
                with self.subTest(role=role), self.assertRaises(FileNotFoundError):
                    runner.load_records(self.out, role, candidate, 7)
            loader.assert_not_called()
            inspector.assert_not_called()

    def test_frozen_plan_drift_and_worker_intent_rejected(self):
        self.prepared()
        candidate = runner.candidates(tiny_config())[0]['id']
        with self.assertRaises(FileNotFoundError):
            runner.load_records(self.out, 'development', candidate, 7)
        p = runner.read(self.out / 'plan.json')
        p['scope'] = 'changed'
        (self.out / 'plan.json').write_text(json.dumps(p))
        with self.assertRaisesRegex(ValueError, 'drift'):
            runner.guard(self.out, 'development')

    def test_selection_requires_all_seeds_full_coverage_and_actual_cap(self):
        p = dict(config=tiny_config(), candidates=runner.candidates(tiny_config()))
        candidate = p['candidates'][0]['id']
        def row(seed, **extra):
            return dict(candidate=candidate, seed=seed, status='ok', public_schema_full_coverage=True,
                        retained_bytes=100, public_n=12, metrics=dict(covered=2, total=2, count_mae=3.), **extra)
        report = dict(records=[row(7), row(17)])
        choices = runner.selection_choices(p, report)
        self.assertIsNone(choices['epsilon=2.0;cap=1'])
        self.assertEqual(choices['epsilon=2.0;cap=16384']['candidate'], candidate)
        for mutate in (lambda r:r['records'].pop(),
                       lambda r:r['records'][0].update(status='timeout'),
                       lambda r:r['records'][0].update(public_schema_full_coverage=False),
                       lambda r:r['records'][0]['metrics'].update(covered=1),
                       lambda r:r['records'][0].update(retained_bytes=20000)):
            bad = copy.deepcopy(report)
            mutate(bad)
            self.assertTrue(all(v is None for v in runner.selection_choices(p, bad).values()))

    def test_hard_process_timeout(self):
        code, output, timed_out = runner.bounded_process([sys.executable, '-c', 'import time;time.sleep(20)'], .05)
        self.assertTrue(timed_out)
        self.assertNotEqual(code, 0)

    def test_failed_phase_attempt_cannot_be_retried(self):
        self.prepared()
        with patch.object(runner, 'bounded_process', return_value=(-9, 'fixture timeout', True)):
            report = runner.run_phase(self.out, 'development')
        self.assertTrue(report['complete_grid'])
        self.assertTrue(all(r['status'] == 'timeout' for r in report['records']))
        with self.assertRaises(FileExistsError):
            runner.run_phase(self.out, 'development')
        self.assertTrue(all(v is None for v in runner.selection_choices(runner.plan_at(self.out), report).values()))

    def test_phase_wall_budget_blocks_incomplete_grid(self):
        c = tiny_config()
        c['phase_timeout_seconds'] = 1e-12
        runner.prepare(c, self.out)
        runner.freeze(self.out)
        with patch.object(runner, 'bounded_process') as process:
            report = runner.run_phase(self.out, 'development')
            process.assert_not_called()
        self.assertFalse(report['complete_grid'])
        with self.assertRaisesRegex(ValueError, 'complete'):
            runner.verify_phase(self.out, 'development')

    def test_synthetic_lifecycle_seals_selection_and_final_is_once(self):
        self.prepared()
        candidate = runner.candidates(tiny_config())[0]['id']
        with self.assertRaises(FileNotFoundError):
            runner.load_records(self.out, 'final', candidate, 7)
        runner.run_phase(self.out, 'development')
        runner.run_phase(self.out, 'validation')
        chosen = runner.select(self.out)
        self.assertIsNotNone(chosen['epsilon=2.0;cap=16384'])
        with self.assertRaises(FileExistsError):
            runner.select(self.out)
        final = runner.run_phase(self.out, 'final')
        self.assertEqual(final['selected_choices'], chosen)
        self.assertFalse(final['final_reselection'])
        self.assertTrue(final['selected_final_eligible']['epsilon=2.0;cap=16384'])
        self.assertTrue(all(r['status'] == 'ok' for r in final['records']))
        with self.assertRaises(FileExistsError):
            runner.run_phase(self.out, 'final')
        with self.assertRaises(FileExistsError):
            runner.load_records(self.out, 'final', candidate, 7)
        (self.out / 'selection.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'seal'):
            runner.verify_selection(self.out)

    def test_real_final_claim_is_shared_across_run_names_without_data_access(self):
        runner.prepare(tiny_config(), self.out)
        p = runner.plan_at(self.out, frozen=False)
        p['config']['mode'] = 'real'
        claim = Path(self.temp.name) / 'claims/block.json'
        with patch.object(runner, 'final_claim_path', return_value=claim), patch.object(runner.source, 'inspect_archive', side_effect=AssertionError('No real data permitted')):
            runner.reserve_final_claim(p, self.out)
            altered = copy.deepcopy(p)
            altered['run_id'] = 'different-run'
            altered['config']['seeds'] = [999]
            with self.assertRaises(FileExistsError):
                runner.reserve_final_claim(altered, self.out)
        self.assertEqual(runner.read(claim)['run_id'], p['run_id'])

    def test_mutated_phase_artifact_or_report_blocks_selection(self):
        self.prepared()
        # Lightweight fixture verifies integrity logic without another data workflow.
        jobs = self.out / 'jobs/development'
        jobs.mkdir(parents=True)
        (jobs / 'file').write_text('original')
        runner.write_new(self.out / 'development.attempt.json', dict(fixture=True))
        report = dict(plan_sha256=runner.digest(self.out/'plan.json'),
                      attempt_sha256=runner.digest(self.out/'development.attempt.json'),
                      complete_grid=True, job_hashes=runner.tree_hashes(jobs))
        runner.write_new(self.out / 'development.json', report)
        runner.write_new(self.out / 'development_seal.json', dict(report_sha256=runner.digest(self.out/'development.json')))
        runner.verify_phase(self.out, 'development')
        (jobs / 'file').write_text('changed')
        with self.assertRaisesRegex(ValueError, 'artifacts changed'):
            runner.verify_phase(self.out, 'development')
        (jobs / 'file').write_text('original')
        (self.out / 'development.json').write_text('{}')
        with self.assertRaisesRegex(ValueError, 'report seal'):
            runner.verify_phase(self.out, 'development')


if __name__ == '__main__':
    unittest.main()
