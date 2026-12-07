"""Explicit claim scopes must validate real evidence and reject empty scopes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PresentationClaims(unittest.TestCase):
    def test_explicit_scope_does_not_require_unselected_historical_reports(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            source = folder / 'source.json'
            source.write_text(json.dumps({'coverage': .8}))
            claims = folder / 'claims.json'
            claims.write_text(json.dumps({'claims': [
                {'id': 'historical.x', 'file': str(folder / 'unavailable.json'), 'path': 'x', 'value': 1},
                {'id': 'current.coverage', 'file': str(source), 'path': 'coverage', 'value': .8}]}))
            run = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/v6_claims_check.py'),
                                  '--claims', str(claims), '--id-prefix', 'current.'], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertEqual(json.loads(run.stdout)['claims'], 1)
            all_claims = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/v6_claims_check.py'),
                                        '--claims', str(claims)], capture_output=True, text=True)
            self.assertNotEqual(all_claims.returncode, 0)

    def test_empty_scope_fails_instead_of_reporting_a_vacuous_pass(self):
        run = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/v6_claims_check.py'),
                              '--id-prefix', 'nonexistent-scope.'], capture_output=True, text=True)
        self.assertEqual(run.returncode, 1)
        self.assertFalse(json.loads(run.stdout)['passed'])


if __name__ == '__main__':
    unittest.main()
