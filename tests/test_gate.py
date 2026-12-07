"""P3-1/P3-5: gate apply matches the fitted model; final-suite guard refuses unless frozen hashes match."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.final_guard import ReleaseError, load_final_suite, verify_release  # noqa: E402

try:
    import numpy as np
    import sklearn  # noqa: F401
    from guardtel import gate as G
    HAVE = True
except ImportError:
    HAVE = False


@unittest.skipUnless(HAVE, 'numpy/scikit-learn not installed')
class Gate(unittest.TestCase):
    def test_g1_apply_matches_sklearn_and_survives_json(self):
        from sklearn.linear_model import LogisticRegression
        rng = np.random.default_rng(0)
        X = rng.normal(size=(200, 12)) * rng.uniform(0.5, 3, size=12)
        y = (X[:, 4] - X[:, 8] + rng.normal(size=200) > 0).astype(int)
        params = json.loads(json.dumps(G.fit_g1(X, y, 1.0)))
        mean, sd = X.mean(0), X.std(0)
        ref = LogisticRegression(C=1.0, max_iter=10000).fit((X - mean) / sd, y)
        expected = ref.decision_function((X - mean) / sd)
        got = np.array([G.apply(params, x) for x in X.tolist()])
        np.testing.assert_allclose(got, expected, rtol=1e-12, atol=1e-12)

    def test_g2_formula_and_decision(self):
        p = G.fit_g2('d_seed', 4)
        x = [0.0] * 12
        x[G.I_SUPPORT], x[G.I_D['d_seed']], x[G.I_D['d_all']] = 2.0, 0.5, 9.0
        self.assertAlmostEqual(G.apply(p, x), -2.0 + 4 * 0.5)
        self.assertEqual(G.decide(p, 0.0, {'answerable': True, 'features': x})['decision'], 'ANSWER')
        self.assertEqual(G.decide(p, -1.0, {'answerable': True, 'features': x})['decision'], 'ABSTAIN')
        self.assertEqual(G.decide(p, 99, {'answerable': False, 'features': x})['decision'], 'ABSTAIN')


class FinalGuard(unittest.TestCase):
    def fixture(self, root, frozen=True):
        files = {'configs/evaluation/contract_v1.json': '{}', 'configs/release/gate_v1.json': '{}',
                 'configs/evaluation/query_split_v1/final_queries.json': json.dumps({'queries': [{'id': 'f'}]})}
        digests = {}
        for rel, text in files.items():
            p = Path(root) / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)
            digests[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
        manifest = Path(root) / 'release.json'
        manifest.write_text(json.dumps({'frozen': frozen, 'files': digests}))
        contract = {'suites': {'final': {'path': 'configs/evaluation/query_split_v1/final_queries.json',
                                         'sha256': digests['configs/evaluation/query_split_v1/final_queries.json']}}}
        return manifest, contract

    def test_accepts_valid_release(self):
        with tempfile.TemporaryDirectory() as d:
            manifest, contract = self.fixture(d)
            _, queries = load_final_suite(manifest, root=d, contract=contract)
            self.assertEqual(queries, [{'id': 'f'}])

    def test_refuses_missing_unfrozen_or_tampered(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ReleaseError):
                verify_release(Path(d) / 'none.json', root=d)
            manifest, contract = self.fixture(d, frozen=False)
            with self.assertRaises(ReleaseError):
                load_final_suite(manifest, root=d, contract=contract)
            manifest, contract = self.fixture(d)
            (Path(d) / 'configs/release/gate_v1.json').write_text('{"changed": 1}')
            with self.assertRaises(ReleaseError):
                load_final_suite(manifest, root=d, contract=contract)

    def test_refuses_release_without_final_pin(self):
        with tempfile.TemporaryDirectory() as d:
            manifest, contract = self.fixture(d)
            contract['suites']['final']['sha256'] = '0' * 64
            with self.assertRaises(ReleaseError):
                load_final_suite(manifest, root=d, contract=contract)

    def test_p5_final_refuses_without_release(self):
        import subprocess
        run = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/p5_final_eval.py'), '--suite', 'final'],
                             capture_output=True, text=True)
        self.assertNotEqual(run.returncode, 0)
        self.assertNotIn('final_queries.json', run.stdout)


if __name__ == '__main__':
    unittest.main()
