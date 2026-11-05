"""No-replay boundaries and a synthetic recovered lifecycle, never real data."""
import copy
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from research import count_recovery as recovery
from research import count_runner as runner


class RecoveryBoundaryTests(unittest.TestCase):
    def test_known_torch_warnings_do_not_hide_unknown_worker_errors(self):
        log=('W1105 13:32:41.142000 23785 /tmp/env/torch/distributed/elastic/multiprocessing/redirects.py:35] NOTE: Redirects are currently not supported in MacOs.\n'
             '/tmp/env/torch/nn/modules/linear.py:124: UserWarning: Initializing zero-element tensors is a no-op\n'
             '  init.kaiming_uniform_(self.weight, a=math.sqrt(5))\n')
        self.assertTrue(recovery.benign_worker_log(log))
        self.assertFalse(recovery.benign_worker_log(log+'Traceback: worker failed\n'))

    def test_partial_and_unknown_original_jobs_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp);folder=base/'jobs/final/candidate/7';folder.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError,'Partially started'):
                recovery.inventory(base,[['candidate',7]])
            (folder/'worker.log').write_text('unexplained failure')
            with self.assertRaisesRegex(ValueError,'Ambiguous'):
                recovery.inventory(base,[['candidate',7]])
            with self.assertRaisesRegex(ValueError,'Unexpected'):
                recovery.inventory(base,[['other',7]])

    def test_terminal_failure_preserved_and_only_absent_job_scheduled(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp);folder=base/'jobs/final/candidate/7';folder.mkdir(parents=True)
            (folder/'worker.log').write_text(recovery.CAP_ERROR)
            terminal,missing=recovery.inventory(base,[['candidate',7],['candidate',17]])
            self.assertEqual(terminal,[dict(candidate='candidate',seed=7,status='failed')])
            self.assertEqual(missing,[['candidate',17]])

    def test_guard_rejects_replay_before_source_access(self):
        with patch.object(recovery,'verify',return_value=({},dict(remaining_jobs=[['new',7]]))), \
             patch.object(runner.source,'inspect_archive',side_effect=AssertionError('Source accessed')) as source:
            with self.assertRaisesRegex(ValueError,'previously started'):
                recovery.recovery_guard(Path('/nonexistent'), 'final', worker=True,candidate_id='old',seed=7)
            with self.assertRaisesRegex(ValueError,'final workers only'):
                recovery.recovery_guard(Path('/nonexistent'), 'validation', worker=True,candidate_id='new',seed=7)
            source.assert_not_called()

    def test_complete_grid_and_shared_fingerprint_checks(self):
        p=dict(config=dict(mode='synthetic',seeds=[7]),candidates=[dict(id='a',axis='same',epsilon=1),dict(id='b',axis='same',epsilon=1)])
        rows=[dict(candidate=c,seed=7,status='ok',role='final',metrics=dict(total=len(runner.queries_for('final')),covered=1),measurement_sha256='same',encoded_sha256='same') for c in ('a','b')]
        recovery.validate_records(p,rows)
        with self.assertRaisesRegex(ValueError,'incomplete or duplicated'):
            recovery.validate_records(p,rows[:1])
        bad=copy.deepcopy(rows);bad[1]['measurement_sha256']='different'
        with self.assertRaisesRegex(ValueError,'fingerprint mismatch'):
            recovery.validate_records(p,bad)

    def test_synthetic_recovery_reuses_one_and_executes_only_two(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp)/'base';out=Path(temp)/'recovery'
            c=runner.read(runner.ROOT/'research/count_runner_config.json')
            c.update(mode='synthetic',seeds=[7,17,27],epsilons=[2.],caps=[16384],arms=['flat'],
                     hidden_widths=[4],hybrid_policies=['uniform'],synthetic_n=12,
                     pgm_iterations=20,job_timeout_seconds=30,phase_timeout_seconds=120)
            runner.prepare(c,base);runner.freeze(base)
            for role in ('development','validation'):
                runner.run_phase(base,role)
            runner.select(base)
            p=runner.plan_at(base);jobs=[[s['id'],seed] for s in p['candidates'] for seed in c['seeds']]
            runner.write_new(base/'final.attempt.json',dict(controller_pid=os.getpid(),plan_sha256=runner.digest(base/'plan.json'),jobs=jobs))
            runner.worker(base,'final',jobs[0][0],jobs[0][1])
            (base/'jobs/final'/jobs[0][0]/str(jobs[0][1])/'worker.log').write_text('')
            intent=runner.read(base/'final.attempt.json');intent['controller_pid']=999999999
            (base/'final.attempt.json').write_bytes(runner.gen.canonical(intent))
            original=runner.tree_hashes(base)
            a=recovery.prepare(base,out)
            self.assertEqual(len(a['terminal']),1);self.assertEqual(len(a['remaining_jobs']),2)
            report=recovery.run(out)
            self.assertEqual(report['reused_jobs'],1);self.assertEqual(report['new_jobs'],2)
            self.assertTrue(report['complete_grid']);self.assertFalse(report['final_reselection'])
            self.assertTrue(all(r['status']=='ok' for r in report['records']))
            self.assertIsNone(report['records'][0]['seconds_process_total'])
            self.assertEqual(original,runner.tree_hashes(base))
            recovery.verify_report(out)
            with self.assertRaises(FileExistsError):recovery.run(out)
            result=out/'jobs/final'/jobs[1][0]/str(jobs[1][1])/'result.json'
            result.write_text('{}')
            with self.assertRaisesRegex(ValueError,'artifacts changed'):recovery.verify_report(out)


if __name__=='__main__':
    unittest.main()
