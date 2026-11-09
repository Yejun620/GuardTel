"""Versioned zero-support ablation and offline comparison on invented data."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts'))
from guardtel import calibration_workload as workload
from guardtel.gate_features import SAMPLE_ROWS, SEEDS
from guardtel.gating import decide
from guardtel.zero_support_gate import (
    BASE_KEY, BASE_POLICY, apply_zero_support_policy, decide_zero_support, make_parameters,
)

spec = importlib.util.spec_from_file_location('zero_support_script', ROOT / 'scripts/evaluate_zero_support_gate.py')
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)


def feature(identifier='q', estimate=0, support=0, se=0):
    return dict(query_id=identifier, estimate=estimate, defined=estimate is not None,
                support_min=support // 5, support_total=support, relative_se=se,
                replicates=5, sample_rows=5 * SAMPLE_ROWS)


def payload_and_parameters():
    query = workload.load()['calibration'][0]
    manifest = json.loads((workload.DIRECTORY / 'manifest.json').read_text())
    parameters = dict(version=1, model_artifact_version='invented_checkpoint', backend='fresh',
                      reference_rows=20000, workload_manifest_sha256=workload.digest(workload.DIRECTORY / 'manifest.json'),
                      policies={BASE_KEY: copy.deepcopy(BASE_POLICY)})
    payload = dict(role='calibration', backend='fresh', fresh_vae_inference=True,
                   model_artifact_version='invented_checkpoint', inference_seeds=list(SEEDS),
                   rows_per_seed=SAMPLE_ROWS, reference_rows=20000,
                   features=[feature(query['id'])], scope='Invented features only',
                   workload_sha256=manifest['sha256']['calibration.json'],
                   feature_read_guard=True, final_queries_evaluated=False)
    return payload, parameters


class ZeroSupportTests(unittest.TestCase):
    def test_zero_support_abstention_and_prior_undefined_reason(self):
        self.assertTrue(decide(feature(), BASE_POLICY)['answer'])
        self.assertEqual(decide_zero_support(feature(), BASE_POLICY),
                         dict(answer=False, reason='zero_synthetic_support'))
        missing = feature(estimate=None, se=None)
        self.assertEqual(decide_zero_support(missing, BASE_POLICY), decide(missing, BASE_POLICY))

    def test_nonzero_support_and_zero_measure_are_not_dropped(self):
        # This also admits a zero individual-batch support; only total zero is new.
        for estimate in (0, 10):
            row = feature(estimate=estimate, support=2, se=.01)
            self.assertEqual(row['support_min'], 0)
            self.assertTrue(decide_zero_support(row, BASE_POLICY)['answer'])

    def test_existing_uncertainty_abstentions_and_thresholds_preserved(self):
        row = feature(estimate=100, support=500, se=.1)
        self.assertEqual(decide_zero_support(row, BASE_POLICY), decide(row, BASE_POLICY))
        for policy in (dict(BASE_POLICY, max_relative_se=.05), dict(BASE_POLICY, min_support=1)):
            with self.assertRaises(ValueError):
                decide_zero_support(feature(), policy)

    def test_adapter_versions_and_null_estimates_without_mutating_inputs(self):
        payload, baseline = payload_and_parameters()
        original = copy.deepcopy((payload, baseline))
        params = make_parameters(baseline)
        decision = apply_zero_support_policy(payload, params)[0]
        self.assertFalse(decision['answer']); self.assertIsNone(decision['estimate'])
        self.assertEqual(decision['reason'], 'zero_synthetic_support')
        self.assertEqual((payload, baseline), original)
        params['base_parameters']['policies'][BASE_KEY]['max_relative_se'] = .05
        self.assertEqual(baseline['policies'][BASE_KEY], BASE_POLICY)
        with self.assertRaises(ValueError):
            apply_zero_support_policy(payload, params)
        for change in (dict(version=1), dict(version=True), dict(rule='other'), dict(truth=0)):
            params = make_parameters(baseline); params.update(change)
            with self.assertRaises(ValueError):
                apply_zero_support_policy(payload, params)

    def test_serving_adapter_rejects_truth_and_model_or_budget_drift(self):
        payload, base = payload_and_parameters(); params = make_parameters(base)
        for key, value in [('truth', 0), ('truth_support', 0)]:
            contaminated = copy.deepcopy(payload); contaminated['features'][0][key] = value
            with self.assertRaises(ValueError):
                apply_zero_support_policy(contaminated, params)
        for key, value in [('model_artifact_version', 'other'), ('rows_per_seed', 1),
                           ('role', 'final'), ('final_queries_evaluated', True)]:
            changed = copy.deepcopy(payload); changed[key] = value
            with self.assertRaises(ValueError):
                apply_zero_support_policy(changed, params)

    def test_retained_estimate_exactly_preserved(self):
        payload, base = payload_and_parameters()
        payload['features'][0] = feature(payload['features'][0]['query_id'], estimate=17.25, support=50, se=.02)
        decision = apply_zero_support_policy(payload, make_parameters(base))[0]
        self.assertTrue(decision['answer'])
        self.assertEqual(decision['estimate'], 17.25)

    def test_comparison_counts_cost_and_errors_without_refitting(self):
        queries = []; features = []; labels = []
        for i, truth, estimate, support, se, fn in [
            ('miss', 10, 0, 0, 0, 'count'), ('correct_empty', 0, 0, 0, 0, 'count'),
            ('good', 10, 10, 50, .01, 'sum'), ('wrong', 10, 100, 50, .01, 'sum'),
            ('abstain', 10, 10, 50, .2, 'count'), ('undefined', None, None, 0, None, 'mean'),
        ]:
            queries.append(dict(id=i, aggregate=dict(function=fn, column=None if fn == 'count' else 'IN_BYTES'), predicates=[]))
            features.append(feature(i, estimate, support, se))
            labels.append(dict(query_id=i, truth=truth, truth_defined=truth is not None,
                               truth_support=0 if i in ('correct_empty', 'undefined') else 10))
        with patch('guardtel.calibration.fit', side_effect=AssertionError('No fitting')):
            summary = script.compare(queries, features, labels, BASE_POLICY, 20000)
        self.assertEqual(summary['baseline']['answered'], 4)
        self.assertEqual(summary['zero_support_v2']['answered'], 2)
        self.assertEqual(summary['baseline']['serious_answered'], 2)
        self.assertEqual(summary['zero_support_v2']['serious_answered'], 1)
        removed = summary['removed_answers']
        self.assertEqual((removed['total'], removed['serious'], removed['within_tolerance'], removed['exact_correct_zeros']), (2, 1, 1, 1))
        self.assertFalse(summary['reaches_original_50_percent_calibration_target'])
        self.assertNotIn('query_id', json.dumps(summary))
        self.assertNotIn('truth_support', json.dumps(summary))
        self.assertIn('exact correct zeros', script.render(summary))

    def test_no_answers_risk_undefined_and_all_query_denominator_preserved(self):
        q = dict(id='empty', aggregate=dict(function='count', column=None), predicates=[])
        label = dict(query_id='empty', truth=0, truth_defined=True, truth_support=0)
        summary = script.compare([q], [feature('empty')], [label], BASE_POLICY, 20000)
        self.assertEqual(summary['zero_support_v2']['coverage'], 0)
        self.assertEqual(summary['zero_support_v2']['total_queries'], 1)
        self.assertIsNone(summary['zero_support_v2']['serious_error_rate'])
        self.assertIsNone(summary['changes']['serious_error_rate_percentage_points'])
        self.assertIn('undefined', script.render(summary))

    def test_existing_output_refused_before_labels_or_hashes_are_read(self):
        with patch.object(Path, 'exists', return_value=True), \
                patch.object(script, 'load_calibration_inputs', side_effect=AssertionError('Labels read')) as load, \
                patch.object(script, 'digest', side_effect=AssertionError('Input hash read')) as hash_input:
            with self.assertRaises(FileExistsError):
                script.export(ROOT / 'runs/baseline', ROOT / 'runs/oracle',
                              ROOT / 'runs/already_exists', ROOT / 'docs/results/already_exists',
                              ROOT / 'docs/already_exists.md')
            load.assert_not_called(); hash_input.assert_not_called()


if __name__ == '__main__':
    unittest.main()
