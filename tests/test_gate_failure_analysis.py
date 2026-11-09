"""Offline diagnostic behavior, using invented queries and labels only."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.calibration_workload import digest
from guardtel.failure_analysis import diagnose, ideal_miss_probability, uncertainty_bin

spec = importlib.util.spec_from_file_location('failure_script', ROOT / 'scripts/analyze_gate_failures.py')
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)
POLICY = dict(name='combined', min_support=0, max_relative_se=.02)


def case(identifier, truth, estimate, support, *, fn='count', synthetic=0, se=0):
    query = dict(id=identifier, aggregate=dict(function=fn, column=None if fn == 'count' else 'IN_BYTES'), predicates=[])
    feature = dict(query_id=identifier, estimate=estimate, defined=estimate is not None,
                   support_min=synthetic // 5, support_total=synthetic,
                   relative_se=se, replicates=5, sample_rows=20480)
    label = dict(query_id=identifier, truth=truth, truth_defined=truth is not None, truth_support=support)
    return query, feature, label


def analyze(cases):
    queries, features, labels = map(list, zip(*cases))
    return diagnose(queries, features, labels, POLICY, 20000)


class FailureAnalysisTests(unittest.TestCase):
    def test_zero_se_accepts_correct_zero_and_missed_nonzero_without_refitting(self):
        with patch('guardtel.calibration.fit', side_effect=AssertionError('No refitting')):
            summary, rows = analyze([case('empty', 0, 0, 0), case('miss', 10, 0, 10)])
        self.assertEqual(summary['overall']['accepted'], 2)
        self.assertEqual(summary['overall']['serious_accepted'], 1)
        self.assertEqual([r['mechanism'] for r in rows], ['correct_zero', 'missed_nonzero_group'])
        self.assertEqual(summary['policy'], POLICY)
        self.assertFalse(summary['thresholds_changed'])

    def test_undefined_means_and_spurious_defined_means(self):
        summary, rows = analyze([
            case('miss', 50, None, 2, fn='mean', se=None),
            case('empty', None, None, 0, fn='mean', se=None),
            case('spurious', None, 10, 0, fn='mean', synthetic=50),
        ])
        self.assertEqual(summary['overall']['defined'], 1)
        self.assertEqual(summary['overall']['serious_accepted'], 1)
        self.assertEqual(summary['missed_nonempty_reference']['total'], 1)
        self.assertFalse(rows[0]['serious'])  # undefined point reduces coverage, not answered risk
        self.assertEqual(rows[2]['mechanism'], 'defined_estimate_undefined_truth')

    def test_false_positives_directions_and_strict_error_boundary(self):
        summary, rows = analyze([
            case('fp', 0, .5, 0, fn='sum', synthetic=5),
            case('under', 10, 5, 10, synthetic=5),
            case('over', 10, 16, 10, synthetic=5),
            case('zero_measure', 5, 0, 10, fn='sum', synthetic=5),
        ])
        self.assertEqual([r['mechanism'] for r in rows], [
            'zero_truth_positive_estimate', 'underprediction', 'overprediction', 'underprediction'])
        self.assertEqual(summary['overall']['serious_accepted'], 2)
        for dimension in summary['groups'].values():
            for key in ('total', 'defined', 'accepted', 'serious_defined', 'serious_accepted'):
                self.assertEqual(sum(r[key] for r in dimension.values()), summary['overall'][key])

    def test_high_uncertainty_error_does_not_count_as_accepted_error(self):
        summary, _ = analyze([case('bad', 10, 100, 10, synthetic=50, se=.5)])
        self.assertEqual(summary['overall']['serious_defined'], 1)
        self.assertEqual(summary['overall']['serious_accepted'], 0)
        self.assertIsNone(summary['overall']['serious_rate_accepted'])

    def test_probability_assumptions_and_bin_edges(self):
        self.assertAlmostEqual(ideal_miss_probability(1, 20000, 20480), .35914625, places=7)
        self.assertEqual(ideal_miss_probability(0, 20, 10), 1)
        self.assertEqual(ideal_miss_probability(20, 20, 10), 0)
        self.assertAlmostEqual(ideal_miss_probability(2, 20, 10), .9**10)
        for args in [(21, 20, 10), (-1, 20, 10), (0, 0, 10), (True, 20, 10)]:
            with self.assertRaises(ValueError):
                ideal_miss_probability(*args)
        self.assertEqual([uncertainty_bin(x) for x in (None, 0, .02, .1, .5, .51)],
                         ['unavailable', '0', '(0,0.02]', '(0.02,0.1]', '(0.1,0.5]', '>0.5'])

    def test_public_aggregate_contains_no_per_query_values(self):
        summary, private = analyze([case('private_unique_query', 32, 0, 32)])
        public = json.dumps(summary)
        self.assertNotIn('private_unique_query', public)
        self.assertNotIn('truth_support', public)
        self.assertEqual(private[0]['truth_support'], 32)

    def test_report_handles_no_missed_groups_and_no_accepted_answers(self):
        summary, _ = analyze([case('high_variance', 10, 10, 10, synthetic=100, se=.5)])
        report = script.render(summary)
        self.assertIn('0/0 (undefined)', report)
        self.assertIn('no such queries', report)

    def test_loader_hashes_validation_but_never_parses_its_values(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); run = root / 'run'; oracle = root / 'oracle'
            query_path = root / 'configs/evaluation/calibration_v1/calibration.json'
            for d in (run, oracle, query_path.parent):
                d.mkdir(parents=True, exist_ok=True)

            def write(path, data):
                path.write_text(json.dumps(data))

            write(query_path, dict(role='calibration', queries=[]))
            write(oracle / 'calibration_truth.json', dict(role='calibration', reference_rows=20000,
                  reference_sha256='reference', workload_sha256=digest(query_path), labels=[]))
            write(oracle / 'manifest.json', dict(final_queries_evaluated=False, privacy_guarantee_claimed=False,
                  workload_manifest_sha256='workload', reference_sha256='reference',
                  sha256=dict(calibration=digest(oracle / 'calibration_truth.json'))))
            write(run / 'plan.json', dict(mode='development_only', final_queries_evaluated=False,
                  privacy_guarantee_claimed=False, reference_rows=20000, code_hashes={},
                  workload_manifest_sha256='workload', oracle_manifest_sha256=digest(oracle / 'manifest.json')))
            write(run / 'calibration_features.json', dict(role='calibration', reference_rows=20000,
                  workload_sha256=digest(query_path), final_queries_evaluated=False))
            write(run / 'fitted.json', dict(selection_role='calibration', serious_error_threshold=.5))
            (run / 'validation_report.json').write_text('not parseable as JSON')
            write(run / 'seal.json', dict(sha256={p.name: digest(p) for p in run.iterdir()}))
            parsed = []
            original = script.read_json

            def read(path):
                self.assertNotIn('validation', Path(path).name)
                parsed.append(Path(path).name)
                return original(path)

            with patch.object(script, 'read_json', side_effect=read):
                script.load_calibration_inputs(run, oracle, root)
            self.assertIn('calibration_truth.json', parsed)
            (run / 'validation_report.json').write_text('changed sealed bytes')
            with self.assertRaisesRegex(ValueError, 'Sealed run drift'):
                script.load_calibration_inputs(run, oracle, root)


if __name__ == '__main__':
    unittest.main()
