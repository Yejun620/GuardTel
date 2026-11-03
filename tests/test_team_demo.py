"""No third-party packages, GPU, raw records or final-query access required."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.team_demo import CsvReplayGenerator, execute_query


class TeamDemo(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(PROTOCOL=6, IN_BYTES=100), dict(PROTOCOL=17, IN_BYTES=200)]
        self.query = dict(id='udp', aggregate=dict(function='count', column=None),
                          predicates=[dict(column='PROTOCOL', operator='eq', value=17)])

    def test_count_sum_scale_and_mean_does_not(self):
        self.assertEqual(execute_query(self.rows, self.query, 20)['estimate'], 10)
        q = copy.deepcopy(self.query)
        q['aggregate'] = dict(function='sum', column='IN_BYTES')
        self.assertEqual(execute_query(self.rows, q, 20)['estimate'], 2000)
        q['aggregate']['function'] = 'mean'
        self.assertEqual(execute_query(self.rows, q, 20)['estimate'], 200)

    def test_empty_mean_is_undefined_and_count_is_zero(self):
        q = copy.deepcopy(self.query)
        q['predicates'][0]['value'] = 99
        self.assertEqual(execute_query(self.rows, q, 20)['estimate'], 0)
        q['aggregate'] = dict(function='mean', column='IN_BYTES')
        result = execute_query(self.rows, q, 20)
        self.assertFalse(result['defined'])
        self.assertIsNone(result['estimate'])

    def test_unknown_fields_and_operators_are_rejected(self):
        q = copy.deepcopy(self.query)
        q['predicates'][0]['column'] = 'UNKNOWN'
        with self.assertRaises(ValueError):
            execute_query(self.rows, q, 20)
        q['predicates'][0].update(column='PROTOCOL', operator='execute')
        with self.assertRaises(ValueError):
            execute_query(self.rows, q, 20)

    def test_replay_is_seeded_and_independent_of_mutated_results(self):
        g = CsvReplayGenerator(ROOT / 'examples/nonprivate_demo')
        sample = g.sample(42, 16)
        self.assertEqual(sample, g.sample(42, 16))
        sample[0]['IN_BYTES'] = -1
        self.assertTrue(all(r['IN_BYTES'] >= 0 for r in g.sample(42, 16)))
        with self.assertRaises(ValueError):
            g.sample(42, 0)

    def test_cli_runs_from_another_directory_without_site_packages(self):
        with tempfile.TemporaryDirectory() as directory:
            run = subprocess.run([sys.executable, '-B', '-S', str(ROOT / 'scripts/team_demo.py')],
                                 cwd=directory, check=True, capture_output=True, text=True)
        result = json.loads(run.stdout)
        self.assertEqual(result['backend'], 'csv_replay')
        self.assertEqual(len(result['results']), 8)
        self.assertFalse(result['fresh_vae_inference'])
        self.assertFalse(result['privacy_guarantee_claimed'])


if __name__ == '__main__':
    unittest.main()
