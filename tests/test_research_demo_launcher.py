"""Exercise actual detached startup/reuse/restart/stop with no model or evaluator."""
import importlib.util
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/start_research_demo.py'
spec = importlib.util.spec_from_file_location('demo_launcher', SCRIPT)
launcher = importlib.util.module_from_spec(spec)
spec.loader.exec_module(launcher)


class LauncherTests(unittest.TestCase):
    def test_detached_server_survives_parent_reuses_restarts_and_stops(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            port = sock.getsockname()[1]
        def command(*args):
            return subprocess.run([sys.executable, '-B', str(SCRIPT), '--port', str(port),
                '--no-open', *args], cwd=ROOT, capture_output=True, text=True, timeout=30)
        try:
            first = command('--offline')
            self.assertEqual(first.returncode, 0, first.stderr)
            one = launcher.status(port)
            self.assertIsNotNone(one)
            self.assertFalse(one['available'])
            self.assertEqual(one['workspace_id'], launcher.WORKSPACE_ID)
            again = command('--offline')
            self.assertEqual(again.returncode, 0, again.stderr)
            self.assertEqual(launcher.status(port)['pid'], one['pid'])
            restarted = command('--restart', '--offline')
            self.assertEqual(restarted.returncode, 0, restarted.stderr)
            self.assertNotEqual(launcher.status(port)['pid'], one['pid'])
            stopped = command('--stop')
            self.assertEqual(stopped.returncode, 0, stopped.stderr)
            self.assertIsNone(launcher.status(port))
        finally:
            command('--stop')

    def test_stop_never_kills_a_pid_that_does_not_match_owned_state(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory) / 'state.json'
            state.write_text(json.dumps({'pid': 1234, 'workspace_id': launcher.WORKSPACE_ID}))
            with patch.object(launcher, 'status', return_value={'pid': 5678}), patch.object(launcher.os, 'kill') as kill:
                with self.assertRaises(ValueError):
                    launcher.stop_instance(8870, state)
                kill.assert_not_called()


if __name__ == '__main__':
    unittest.main()
