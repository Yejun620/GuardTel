"""Pinned Private-PGM synthetic integration check, isolated from scored runs.

Requires the separate requirements-pgm-lock.txt environment and a clean clone
of the pinned upstream. Never imports a telemetry runner or reads real records.
"""
import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
import subprocess
import sys
import time


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(upstream, out):
    root = Path(__file__).resolve().parents[2]
    config_path = Path(__file__).with_name('pgm_feasibility_config.json')
    cfg = json.loads(config_path.read_text())
    upstream = upstream.resolve()
    commit = subprocess.check_output(['git', '-C', str(upstream), 'rev-parse', 'HEAD'], text=True).strip()
    if commit != cfg['upstream_commit']:
        raise RuntimeError('Upstream commit mismatch')
    if subprocess.check_output(['git', '-C', str(upstream), 'status', '--porcelain']):
        raise RuntimeError('Upstream checkout must be clean')
    if version('mbi') != cfg['distribution_version']:
        raise RuntimeError('Wrong mbi version; install the separate pinned environment')
    # Verify the installed module is the source we inspected, not just a matching version.
    import jax
    jax.config.update('jax_enable_x64', True)
    jax.config.update('jax_enable_compilation_cache', False)
    jax.config.update('jax_platforms', 'cpu')
    import mbi
    import numpy as np
    from mbi import Domain, estimation, marginal_loss
    installed = Path(mbi.__file__).parent
    for source in (upstream / 'src/mbi').rglob('*.py'):
        if sha(source) != sha(installed / source.relative_to(upstream / 'src/mbi')):
            raise RuntimeError(f'Installed source differs: {source.name}')
    if out.resolve().is_relative_to(root) and not out.resolve().is_relative_to(root / 'research/runs'):
        raise ValueError('Output must be outside checkout or under ignored research/runs')
    out.mkdir(parents=True, exist_ok=False)
    start = time.perf_counter()
    domain = Domain(list(cfg['domain']), list(cfg['domain'].values()))
    # Invented compatible marginals, not telemetry or existing workload answers.
    ab = np.array([[18., 6.], [6., 18.]])
    bc = np.array([[15., 9.], [9., 15.]])
    expected = ab[:, :, None] * bc[None, :, :] / ab.sum(0)[None, :, None]
    cliques = [tuple(c) for c in cfg['measurements']]

    def estimate(vectors, stddevs):
        measurements = [marginal_loss.LinearMeasurement(y.ravel(), c, stddev=s)
                        for y, c, s in zip(vectors, cliques, stddevs, strict=True)]
        return estimation.UniversalAcceleratedMethod().estimate(
            domain, measurements, known_total=cfg['public_n'],
            iters=cfg['iterations'], tol=None)

    exact_model = estimate([ab, bc], [1., 1.])
    exact = np.asarray(exact_model.project(('A', 'B', 'C')).datavector()).reshape(2, 2, 2)
    np.testing.assert_allclose(exact, expected, atol=cfg['absolute_tolerance'], rtol=0)
    weights = np.asarray(cfg['epsilon_weights'])
    if not (np.all(weights > 0) and np.isclose(weights.sum(), 1)):
        raise ValueError('Invalid composition weights')
    epsilons = cfg['epsilon_total'] * weights
    scales = 2 / epsilons  # replace-one histogram vector sensitivity is 2 per table
    stddevs = np.sqrt(2) * scales
    rng = np.random.default_rng(cfg['seed'])
    noisy = [x + rng.laplace(0, scale, x.shape) for x, scale in zip((ab, bc), scales)]
    model = estimate(noisy, stddevs)
    arrays = [np.asarray(model.project(c).datavector()).reshape(2, 2) for c in cliques]
    for array in arrays:
        assert np.isfinite(array).all() and np.min(array) >= -1e-9
        np.testing.assert_allclose(array.sum(), cfg['public_n'], atol=1e-8)
    np.testing.assert_allclose(arrays[0].sum(0), arrays[1].sum(1), atol=1e-8)
    def objective(vectors):
        return float(sum(np.sum(((a - y) / s) ** 2)
                         for a, y, s in zip(vectors, noisy, stddevs, strict=True)))
    uniform = [np.full((2, 2), cfg['public_n'] / 4) for _ in cliques]
    assert objective(arrays) <= objective(uniform) + 1e-7
    # Library checkpoint is version-bound and contains a pickle tree descriptor.
    # Reload only this locally generated file; not a proposed untrusted serving format.
    checkpoint = out / 'model.npz'
    mbi.save(model, checkpoint)
    metadata = dict(domain=cfg['domain'], public_n=cfg['public_n'],
                    upstream_commit=commit, mbi_version=version('mbi'),
                    format='mbi version-bound local checkpoint; trusted files only',
                    scope=cfg['scope'])
    (out / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
    loaded = mbi.load(checkpoint)
    # Use a fresh subprocess so reload cannot depend on the in-memory measurements.
    reload_code = '''
import jax
jax.config.update('jax_enable_x64', True)
jax.config.update('jax_enable_compilation_cache', False)
import mbi, json, numpy as np, sys
m = mbi.load(sys.argv[1])
print(json.dumps(np.asarray(m.project(('A','C')).datavector()).tolist()))
'''
    recovered = json.loads(subprocess.check_output([sys.executable, '-c', reload_code, str(checkpoint)], text=True))
    ac = np.asarray(model.project(('A', 'C')).datavector())
    np.testing.assert_allclose(recovered, ac, atol=1e-9)
    np.testing.assert_allclose(loaded.project(('A', 'C')).datavector(), ac, atol=1e-9)
    result = dict(scope=cfg['scope'], config_sha256=sha(config_path),
                  implementation_sha256=sha(__file__), upstream_commit=commit,
                  python=sys.version, platform=platform.platform(), jax_backend=jax.default_backend(),
                  versions={name: version(name) for name in ('mbi', 'jax', 'jaxlib', 'numpy', 'scipy')},
                  exact_max_absolute_error=float(np.max(abs(exact - expected))),
                  noisy_weighted_squared_loss=objective(arrays),
                  uniform_weighted_squared_loss=objective(uniform),
                  ideal_epsilon_ledger=epsilons.tolist(), laplace_scales=scales.tolist(),
                  noise_standard_deviations=stddevs.tolist(),
                  synthetic_state_sha256=hashlib.sha256(ac.astype('<f8').tobytes()).hexdigest(),
                  local_checkpoint_bytes=checkpoint.stat().st_size,
                  local_checkpoint_plus_metadata_bytes=checkpoint.stat().st_size + (out / 'metadata.json').stat().st_size,
                  independent_process_reload_passed=True, scored_final_evaluations_run=False,
                  seconds_including_compilation_and_reload=time.perf_counter() - start)
    (out / 'smoke_result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upstream', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True, help='New temporary or ignored directory')
    args = parser.parse_args()
    run(args.upstream, args.out)
