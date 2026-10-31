"""Offline saved-output checks; only Python's standard library is needed."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.saved_evaluation import evaluate_bundle


class SavedOutputEvaluation(unittest.TestCase):
    def test_cli_reproduces_both_historical_groups_without_site_packages(self):
        with tempfile.TemporaryDirectory() as current:
            run = subprocess.run([sys.executable, '-B', '-S', str(ROOT / 'scripts/evaluate_saved_outputs.py')],
                                 cwd=current, check=True, capture_output=True, text=True)
        result = json.loads(run.stdout)
        self.assertEqual(len(result['runs']), 6)
        self.assertEqual(len(result['groups']), 2)
        means = sorted(group['mean_error'] for group in result['groups'].values())
        self.assertAlmostEqual(means[0], 0.328798412551497, places=12)
        self.assertAlmostEqual(means[1], 0.3472062663818524, places=12)
        self.assertTrue(result['offline_truth_used'])
        for field in ['fresh_vae_inference', 'new_training_performed',
                      'final_queries_evaluated', 'privacy_guarantee_claimed']:
            self.assertFalse(result[field])

    def fixture(self, directory):
        root = Path(directory)
        csv = root / 'example.csv'
        csv.write_text('PROTOCOL,IN_BYTES\n6,100\n17,200\n')
        truth = dict(reference_rows=20, primary_score_queries=['tcp'], answers=dict(tcp=10))
        truth_path = root / 'development_truth.json'
        truth_path.write_text(json.dumps(truth))
        manifest = dict(mode='saved_output_evaluation', reference_rows=20,
                        columns=['PROTOCOL', 'IN_BYTES'], truth_file=truth_path.name,
                        truth_sha256=hashlib.sha256(truth_path.read_bytes()).hexdigest(),
                        runs=[dict(id='example', group='fixture', seed=42, epochs=2, rows=2,
                                   file=csv.name, sha256=hashlib.sha256(csv.read_bytes()).hexdigest())])
        (root / 'manifest.json').write_text(json.dumps(manifest))
        workload = root / 'development.json'
        workload.write_text(json.dumps(dict(primary_score_queries=['tcp'], queries=[
            dict(id='tcp', aggregate=dict(function='count', column=None),
                 predicates=[dict(column='PROTOCOL', operator='eq', value=6)])])))
        return root, workload

    def test_artifact_and_truth_drift_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root, workload = self.fixture(directory)
            self.assertEqual(evaluate_bundle(root, workload)['groups']['fixture']['mean_error'], 0)
            path = root / 'example.csv'
            original = path.read_bytes()
            path.write_bytes(original + b'6,50\n')
            with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                evaluate_bundle(root, workload)
            path.write_bytes(original)
            (root / 'development_truth.json').write_text('{}')
            with self.assertRaisesRegex(ValueError, 'truth checksum mismatch'):
                evaluate_bundle(root, workload)

    def test_manifest_cannot_claim_incorrect_row_count(self):
        with tempfile.TemporaryDirectory() as directory:
            root, workload = self.fixture(directory)
            path = root / 'manifest.json'
            manifest = json.loads(path.read_text())
            manifest['runs'][0]['rows'] = 3
            path.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError, 'row count mismatch'):
                evaluate_bundle(root, workload)


if __name__ == '__main__':
    unittest.main()
