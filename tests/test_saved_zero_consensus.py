"""Saved-output probe semantics and leakage boundaries, invented records only."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'scripts'))
from guardtel.calibration_workload import digest
from guardtel.query_spec import FIELDS
from guardtel.saved_zero_consensus import (
    collect_saved_support, counts_from_rows, decide_consensus, index_auxiliary,
    validate_auxiliary, validate_payload,
)

spec = importlib.util.spec_from_file_location('consensus_script', ROOT / 'scripts/evaluate_saved_zero_consensus.py')
script = importlib.util.module_from_spec(spec); spec.loader.exec_module(script)


def primary(identifier='q', estimate=0, support=0, se=0):
    return dict(query_id=identifier, estimate=estimate, defined=estimate is not None,
                support_min=support // 5, support_total=support, relative_se=se,
                replicates=5, sample_rows=20480)


def auxiliary(identifier='q', a=0, b=0):
    return dict(query_id=identifier, support_by_training_seed={'43': a, '44': b})


def query(identifier='q', fn='count'):
    return dict(id=identifier, aggregate=dict(function=fn, column=None if fn == 'count' else 'IN_BYTES'),
                predicates=[dict(column='PROTOCOL', operator='eq', value=6)])


def invented_payload():
    config = json.loads((ROOT / script.CONFIG).read_text())
    payload = dict(role='calibration', backend='saved_synthetic_outputs', fresh_vae_inference=False,
                   feature_read_guard=True, final_queries_evaluated=False, config_sha256='config',
                   workload_sha256='workload', auxiliary_outputs=copy.deepcopy(config['outputs']),
                   features=[auxiliary()], extra_synthetic_records=40000, extra_csv_bytes=100,
                   extraction_seconds=.1)
    return config, payload


class SavedConsensusTests(unittest.TestCase):
    def test_consensus_retains_zero_and_disagreement_abstains(self):
        self.assertTrue(decide_consensus(primary(), auxiliary())['answer'])
        for votes in ((0, 1), (1, 0), (1, 1)):
            decision = decide_consensus(primary(), auxiliary(a=votes[0], b=votes[1]))
            self.assertEqual(decision, dict(answer=False, reason='saved_output_support_disagreement'))

    def test_positive_support_and_existing_abstentions_are_preserved(self):
        self.assertTrue(decide_consensus(primary(estimate=0, support=1), auxiliary(a=10))['answer'])
        self.assertTrue(decide_consensus(primary(estimate=100, support=50), auxiliary())['answer'])
        self.assertEqual(decide_consensus(primary(estimate=None, se=None), auxiliary())['reason'], 'undefined_estimate')
        self.assertEqual(decide_consensus(primary(estimate=100, support=50, se=.1), auxiliary())['reason'], 'sampling_uncertainty')

    def test_support_feature_schema_bounds_identity_and_truth_rejection(self):
        for value in (-1, 20001, True, None, .5):
            with self.assertRaises(ValueError): validate_auxiliary(auxiliary(a=value))
        bad = auxiliary(); bad['truth_support'] = 0
        with self.assertRaises(ValueError): decide_consensus(primary(), bad)
        bad = primary(); bad['truth'] = 0
        with self.assertRaises(ValueError): decide_consensus(bad, auxiliary())
        with self.assertRaises(ValueError): decide_consensus(primary(), auxiliary('other'))
        with self.assertRaises(ValueError): index_auxiliary([auxiliary(), auxiliary()], ['q'])
        with self.assertRaises(ValueError): index_auxiliary([auxiliary()], ['other'])

    def test_support_counts_independent_of_aggregate_values(self):
        rows = []
        for protocol, value in [(6, 0), (6, 100), (17, 1000)]:
            row = {key: 0 for key in FIELDS}; row.update(PROTOCOL=protocol, IN_BYTES=value); rows.append(row)
        queries = [query(fn, fn) for fn in ('count', 'sum', 'mean')]
        self.assertEqual(counts_from_rows(rows, queries), dict(count=2, sum=2, mean=2))
        with self.assertRaises(ValueError): counts_from_rows(rows, [query(), query()])

    def test_payload_rejects_wrong_sources_role_budget_and_oracle_fields(self):
        config, payload = invented_payload()
        self.assertEqual(set(validate_payload(payload, config, 'config', 'workload', ['q'])), {'q'})
        for key, value in [('role', 'validation'), ('fresh_vae_inference', True),
                           ('extra_synthetic_records', 20000), ('extraction_seconds', float('nan')),
                           ('workload_sha256', 'other'), ('config_sha256', 'other'), ('truth', 0)]:
            bad = copy.deepcopy(payload); bad[key] = value
            with self.assertRaises(ValueError): validate_payload(bad, config, 'config', 'workload', ['q'])
        bad = copy.deepcopy(payload); bad['auxiliary_outputs'][0]['training_seed'] = 42
        with self.assertRaises(ValueError): validate_payload(bad, config, 'config', 'workload', ['q'])

    def test_comparison_partitions_errors_and_does_not_use_labels_to_decide(self):
        qs = [query(i) for i in ('shared_miss', 'correct_zero', 'caught_miss', 'caught_correct', 'positive')]
        fs = [primary(i, estimate=10, support=50) if i == 'positive' else primary(i) for i in [q['id'] for q in qs]]
        aux = [auxiliary(q['id'], a=1 if q['id'].startswith('caught') else 0) for q in qs]
        labels = [dict(query_id=q['id'], truth=10 if 'miss' in q['id'] or q['id'] == 'positive' else 0,
                       truth_defined=True, truth_support=10 if 'miss' in q['id'] or q['id'] == 'positive' else 0) for q in qs]
        with patch('guardtel.calibration.fit', side_effect=AssertionError('No fitting')):
            summary, decisions = script.compare(qs, fs, labels, aux, 20000)
        self.assertEqual(summary['candidate']['answered'], 3)
        self.assertEqual(summary['candidate']['serious_answered'], 1)
        parts = summary['primary_zero_partition']
        self.assertEqual(parts['total']['queries'], 4)
        for key in ('auxiliary_consensus', 'auxiliary_disagreement'):
            self.assertEqual(parts[key], dict(queries=2, serious=1, within_tolerance=1, exact_correct_zeros=1))
        changed_labels = [dict(row, truth=0, truth_support=0) for row in labels]
        _, changed_decisions = script.compare(qs, fs, changed_labels, aux, 20000)
        self.assertEqual(decisions, changed_decisions)
        self.assertNotIn('query_id', json.dumps(summary))
        self.assertNotIn('truth_support', json.dumps(summary))

    def test_no_answer_risk_is_undefined(self):
        label = dict(query_id='q', truth=0, truth_defined=True, truth_support=0)
        s, _ = script.compare([query()], [primary()], [label], [auxiliary(a=1)], 20000)
        self.assertEqual(s['candidate']['coverage'], 0)
        self.assertIsNone(s['candidate']['serious_error_rate'])
        self.assertFalse(s['observed_joint_criterion_met'])

    def test_loader_verifies_csv_identity_without_reading_bundle_truth_or_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            config = json.loads((ROOT / script.CONFIG).read_text())
            csv = ','.join(FIELDS) + '\n' + (','.join(['0'] * 8) + '\n') * 20000
            for source in config['outputs']:
                path = directory / source['file']; path.write_text(csv); source['sha256'] = digest(path)
            (directory / 'manifest.json').write_text('poisoned offline manifest: do not parse')
            (directory / 'development_truth.json').write_text('offline labels: do not open')
            config_path = directory / 'probe_config.json'; config_path.write_text(json.dumps(config))
            code = '''import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from guardtel.saved_zero_consensus import collect_saved_support
from guardtel.feature_boundary import protect_feature_process
root=Path(sys.argv[2]); config=json.loads((root/'probe_config.json').read_text())
protect_feature_process(root)
query=dict(id='q',aggregate=dict(function='count',column=None),predicates=[])
assert collect_saved_support(root,[query],config)[0]['support_by_training_seed']=={'43':20000,'44':20000}
try:open(root/'development_truth.json')
except PermissionError:pass
else:raise AssertionError('Offline labels were readable')
print('synthetic only')
'''
            done = subprocess.run([sys.executable, '-B', '-S', '-c', code, str(ROOT / 'src'), str(directory)], capture_output=True, text=True)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertIn('synthetic only', done.stdout)
            (directory / config['outputs'][0]['file']).write_text('changed')
            with self.assertRaisesRegex(ValueError, 'drift'): collect_saved_support(directory, [query()], config)

    def test_existing_output_is_refused_before_any_baseline_or_labels_read(self):
        with patch.object(Path, 'exists', return_value=True), \
                patch.object(script, 'verify_seal', side_effect=AssertionError('Baseline read')) as verify:
            with self.assertRaises(FileExistsError):
                script.export(ROOT / 'runs/base', ROOT / 'runs/oracle', ROOT / 'runs/v2',
                              ROOT / 'runs/existing', ROOT / 'docs/results/existing', ROOT / 'docs/existing.md')
            verify.assert_not_called()


if __name__ == '__main__': unittest.main()
