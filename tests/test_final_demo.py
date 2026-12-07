"""Live retained-only presentation workflow and detached launcher regression."""
import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts.serve_final_demo import strict_text

spec = importlib.util.spec_from_file_location('final_launcher', ROOT / 'scripts/start_final_demo.py')
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)
BUNDLE = ROOT / 'artifacts/serving/final_demo_v1'


class RequestTests(unittest.TestCase):
    def test_remote_browser_instructions_use_the_server_endpoint(self):
        import shlex
        command = launcher.remote_tunnel_command(8880, '198.51.100.2 40000 192.0.2.10 2222', 'demo-user')
        args = shlex.split(command)
        self.assertEqual(args[-1], 'demo-user@192.0.2.10')
        self.assertIn('127.0.0.1:8880:127.0.0.1:8880', args)
        self.assertEqual(args[args.index('-p') + 1], '2222')
        self.assertIsNone(launcher.remote_tunnel_command(8880, ''))
        self.assertIsNone(launcher.remote_tunnel_command(8880, 'invalid metadata'))

    def test_duplicate_keys_and_non_string_query_rejected(self):
        for text in ('{"text":"count","text":"sum IN_BYTES"}', '{"text":12}', '[]', '{"text":""}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                strict_text(text.encode())
        self.assertEqual(strict_text(b'{"text":"count where PROTOCOL = 6"}'), 'count where PROTOCOL = 6')

    def test_stop_does_not_touch_unmatched_pid(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / 'state.json'
            state.write_text(json.dumps(dict(pid=123, workspace_id=launcher.WORKSPACE_ID)))
            with patch.object(launcher, 'status', return_value={'pid': 456}), patch.object(launcher.os, 'kill') as kill:
                with self.assertRaises(ValueError):
                    launcher.stop_instance(8880, state)
                kill.assert_not_called()


@unittest.skipUnless((BUNDLE / 'manifest.json').exists(), 'portable demo bundle not exported')
class RetainedWorkerTests(unittest.TestCase):
    def test_all_routes_and_unsupported_query_recovery(self):
        questions = json.loads((BUNDLE / 'questions.json').read_text())['questions']
        requests = [dict(text=q['text']) for q in questions]
        requests += [dict(text='mean FLOW_DURATION_MILLISECONDS'), dict(text='count')]
        run = subprocess.run([sys.executable, '-B', '-m', 'app.final_demo_service'], cwd=ROOT,
                             input=''.join(json.dumps(q)+'\n' for q in requests),
                             text=True, capture_output=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)
        rows = [json.loads(line) for line in run.stdout.splitlines()]
        self.assertTrue(rows[0]['ready']); self.assertEqual(rows[0]['forbidden_attempts'], [])
        for question, result in zip(questions, rows[1:]):
            self.assertEqual(result['record']['decision'], question['expected_decision'])
            self.assertFalse(result['scored'])
            if result['record']['decision'] == 'ABSTAIN':
                self.assertIsNone(result['record']['estimate'])
        self.assertFalse(rows[-2]['ok']); self.assertIn('COUNT', rows[-2]['error'])
        self.assertTrue(rows[-1]['ok'])

    def test_boundary_blocks_raw_evaluator_and_oracle_reads(self):
        code = '''
from app.final_demo_service import install_boundary, ROOT
attempts=install_boundary()
for path in ['data/no_file', 'runs/team_final_2026-11-22/report.json', 'docs/results/no_file', 'anything_truth.json']:
    try:
        open(ROOT/path)
    except PermissionError:
        pass
    else:
        raise AssertionError('Offline read was not blocked')
assert len(attempts)==4
'''
        run = subprocess.run([sys.executable, '-B', '-c', code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)


@unittest.skipUnless((BUNDLE / 'manifest.json').exists(), 'portable demo bundle not exported')
class LiveDemoTests(unittest.TestCase):
    def test_detached_live_query_reuse_restart_and_stop(self):
        try:
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
        except OSError as error:
            self.skipTest('Local sockets unavailable: ' + str(error))

        def launch(*args):
            return subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/start_final_demo.py'),
                                   '--port', str(port), '--runtime', sys.executable, '--no-open', *args],
                                  cwd=ROOT, capture_output=True, text=True, timeout=45)

        url = f'http://127.0.0.1:{port}'
        try:
            first = launch()
            self.assertEqual(first.returncode, 0, first.stderr)
            status = launcher.status(port)
            self.assertTrue(status['available']); first_pid = status['pid']
            with urllib.request.urlopen(url) as response:
                self.assertIn(b'queryForm', response.read())
            with urllib.request.urlopen(url + '/api/questions') as response:
                questions = json.load(response)['questions']
            for question in questions[:3]:
                request = urllib.request.Request(url + '/api/query',
                    data=json.dumps(dict(text=question['text'])).encode(), headers={'Content-Type': 'application/json'})
                with urllib.request.urlopen(request) as response:
                    result = json.load(response)
                self.assertEqual(result['record']['decision'], question['expected_decision'])
            with urllib.request.urlopen(url + '/api/evidence') as response:
                evidence = json.load(response)
            self.assertEqual(evidence['final']['unique_queries'], 144)
            self.assertAlmostEqual(evidence['final']['metrics']['hybrid']['coverage'], .8078703703703703)
            bad = urllib.request.Request(url + '/api/query', data=b'{"text":"count"}',
                     headers={'Content-Type': 'application/json', 'Origin': 'http://untrusted.invalid'})
            with self.assertRaises(urllib.error.HTTPError) as rejected:
                urllib.request.urlopen(bad)
            self.assertEqual(rejected.exception.code, 403)
            with self.assertRaises(urllib.error.HTTPError):
                urllib.request.urlopen(url + '/data/processed.csv')
            self.assertEqual(launch().returncode, 0)
            self.assertEqual(launcher.status(port)['pid'], first_pid)
            restarted = launch('--restart')
            self.assertEqual(restarted.returncode, 0, restarted.stderr)
            self.assertNotEqual(launcher.status(port)['pid'], first_pid)
            self.assertTrue(launcher.status(port)['available'])
            self.assertEqual(launch('--stop').returncode, 0)
            self.assertIsNone(launcher.status(port))
        finally:
            launch('--stop')


if __name__ == '__main__':
    unittest.main()
