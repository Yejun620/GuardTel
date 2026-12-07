"""One-shot and frozen-metric controls using only synthetic examples."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts.run_team_reserved_final import digest, exclusive_json, measure, policy_estimate, verify_pins


class ReservedFinalControls(unittest.TestCase):
    def test_once_marker_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'consumed.json'
            exclusive_json(path, {'first': True})
            with self.assertRaises(FileExistsError):
                exclusive_json(path, {'first': False})
            self.assertEqual(json.loads(path.read_text()), {'first': True})

    def test_changed_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / 'input'
            path.write_text('original')
            pins = {'input': digest(path)}
            with patch('scripts.run_team_reserved_final.ROOT', root):
                verify_pins(pins)
                path.write_text('modified')
                with self.assertRaises(ValueError):
                    verify_pins(pins)

    def test_abstention_has_undefined_risk(self):
        row = dict(query=dict(id='x', aggregate=dict(function='count', column=None)),
                   model_estimate=100, summary_estimate=None, estimate=None,
                   g2_decision='ABSTAIN', decision='ABSTAIN')
        contract = dict(archive_rows=1000, serious_error=dict(tau_rel=.5, tau_abs={'count': 10}))
        result = measure([row], {'x': {'truth': 0}}, contract, 10000)
        self.assertEqual(result['g2']['coverage'], 0)
        self.assertIsNone(result['g2']['serious_rate_among_answers'])
        self.assertEqual(result['answer_all']['serious_errors'], 1)

    def test_metric_boundary_and_answer_denominators(self):
        rows = [dict(query=dict(id=name, aggregate=dict(function='count', column=None)),
                     model_estimate=value, summary_estimate=None, estimate=value,
                     g2_decision='ANSWER', decision='ANSWER') for name, value in [('a', 150), ('b', 151)]]
        contract = dict(archive_rows=1000, serious_error=dict(tau_rel=.5, tau_abs={'count': 10}))
        result = measure(rows, {'a': {'truth': 100}, 'b': {'truth': 100}}, contract, 10000)
        self.assertEqual(result['hybrid']['serious_errors'], 1)
        self.assertEqual(result['hybrid']['serious_rate_among_answers'], .5)
        self.assertEqual(result['hybrid']['acceptable_answer_rate'], .5)
        self.assertAlmostEqual(result['hybrid']['answered_only_normalized_absolute_error']['count']['mean'], .0505)

    def test_unknown_policy_is_rejected(self):
        with self.assertRaises(ValueError):
            policy_estimate({}, 'typo')


if __name__ == '__main__':
    unittest.main()
