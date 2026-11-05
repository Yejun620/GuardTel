"""Synthetic-only retention smoke. Never reads runs, CIDDS, or scored answers."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from research.consistency import feasibility, postprocess_release
from research.four_field import answer_cells
from research.hierarchical_baseline import release_hierarchical

PATTERNS = [
    'test_retention*.py', 'test_bn_expectation.py', 'test_representations.py',
    'test_four_field.py', 'test_workload.py', 'test_team_demo.py',
    'test_saved_evaluation.py', 'test_model_install.py',
]


def check_protocols():
    root = Path('research')
    checked = 0
    plans = sorted((root / 'protocols').glob('*/plan.json'))
    if {p.parent.name for p in plans} != {
        'consistency-v1', 'final-v1', 'hierarchical-v1', 'privacy-allocation-v2'
    }:
        raise RuntimeError('Expected all four frozen public plans')
    for plan_path in plans:
        sha = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
        if sha(plan_path) != plan_path.with_suffix('.sha256').read_text().strip():
            raise RuntimeError(f'Plan digest mismatch: {plan_path}')
        plan = json.loads(plan_path.read_text())
        if 'config_hash' in plan and sha(root / 'consistency_config.json') != plan['config_hash']:
            raise RuntimeError('Consistency config drift')
        for key in ('dependency_hashes', 'code_hashes'):
            for path, expected in plan.get(key, {}).items():
                if sha(path) != expected:
                    raise RuntimeError(f'Frozen implementation drift: {path}')
                checked += 1
        if 'code_hash' in plan and sha(root / 'final_evaluation.py') != plan['code_hash']:
            raise RuntimeError('Final runner drift')
        query_path = plan.get('workload')
        if isinstance(plan.get('config'), dict):
            query_path = str(Path(plan['config']['workload']) / 'queries.json')
        expected = plan.get('query_hash', plan.get('workload_hash'))
        if expected and sha(query_path) != expected:
            raise RuntimeError('Public query definition drift')
    return checked


def synthetic_smoke():
    rows = np.array([[0, 1, 5, 1], [0, 1, 12, 3], [1, 2, 17, 4]], float)
    edges = {'bytes': np.array([0, 10, 21]), 'packets': np.array([0, 2, 6])}
    release, diagnostics = release_hierarchical(rows, edges, 7, 3, byte_cap=20)
    repeated, _ = release_hierarchical(rows, edges, 7, 3, byte_cap=20)
    for key in release:
        np.testing.assert_array_equal(release[key], repeated[key])
    assert diagnostics['epsilon_total'] == 2
    # Exercise the sequential correction without any experimental source rows.
    signed = dict(release, counts=release['counts'] - 0.25,
                  sums=release['sums'] - 7)
    corrected, _ = postprocess_release(signed, 3, method='sequential')
    for value in (release, corrected):
        d = feasibility(value, 3)
        assert abs(value['counts'].sum() - 3) < 1e-9
        assert np.min(value['counts']) >= 0
        assert d['max_lower_sum_violation'] < 1e-9
        assert d['max_upper_sum_violation'] < 1e-9
    # Retained-only serialization/reload, with no persistent output directory.
    with tempfile.TemporaryDirectory(prefix='retention-smoke-') as directory:
        path = Path(directory) / 'release.npz'
        np.savez_compressed(path, **release)
        with np.load(path, allow_pickle=False) as saved:
            loaded = {key: saved[key] for key in saved.files}
        q = {'aggregate': 'count', 'predicates': []}
        assert abs(answer_cells(loaded, q) - 3) < 1e-9
        for key in release:
            np.testing.assert_array_equal(release[key], loaded[key])
    # Hash numeric state rather than ZIP bytes (ZIP metadata may vary).
    state = b''.join(release[k].astype('<f8').tobytes() for k in sorted(release))
    return hashlib.sha256(state).hexdigest()


def runtime_imports():
    from research.upstream import activate_upstream
    activate_upstream()
    from prvtel.models.VAE import VAE
    from prvtel.models.VAE_corr import VAE as CorrelationVAE
    from research.privbayes_backend import load_backend
    _, _, _, provenance = load_backend()
    assert VAE and CorrelationVAE and provenance['package_version'] == '0.1.13'
    # Import runners only: do not execute construction, scoring or training.
    import importlib
    for name in ('pilot', 'reproduce', 'train_four_field', 'serve_hybrid',
                 'run_hierarchical', 'run_privacy_allocation', 'final_evaluation'):
        importlib.import_module('research.' + name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tests', action='store_true', help='Run selected synthetic/fixture regressions')
    parser.add_argument('--runtime-imports', action='store_true', help='Also require full lock and submodule')
    args = parser.parse_args()
    checked = check_protocols()
    state = synthetic_smoke()
    if args.runtime_imports:
        runtime_imports()
    if args.tests:
        suite = unittest.TestSuite(unittest.defaultTestLoader.discover('tests', pattern=p)
                                   for p in PATTERNS)
        if not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful():
            raise SystemExit(1)
    print(json.dumps({'synthetic_state_sha256': state, 'frozen_dependency_checks': checked,
                      'runtime_imports': args.runtime_imports, 'scored_evaluations_run': False}, indent=2))


if __name__ == '__main__':
    main()
