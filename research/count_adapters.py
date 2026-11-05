"""Count-only prototype adapters. No telemetry loading or evaluation entry point.

measure() accesses rows once; routing and MBI fit consume only those measurements.
Explicit JSON/NPZ serving archives contain no pickle or original measurements for
PGM. Serialization is schema-versioned and tested against the pinned MBI runtime.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from research.consistency import project_simplex


def validate_domain(domain):
    if not domain or any(not isinstance(k, str) or type(v) is not int or v < 1 for k, v in domain.items()):
        raise ValueError('Require named positive integer category domains')


def histograms(rows, domain, cliques):
    validate_domain(domain)
    rows = np.asarray(rows)
    fields = list(domain)
    if rows.ndim != 2 or rows.shape[1] != len(fields) or not np.issubdtype(rows.dtype, np.integer):
        raise ValueError('Require integer encoded rows')
    if any(np.any(rows[:, i] < 0) or np.any(rows[:, i] >= domain[f]) for i, f in enumerate(fields)):
        raise ValueError('Encoded category outside public domain')
    if not cliques or len({tuple(c) for c in cliques}) != len(cliques):
        raise ValueError('Require unique nonempty measurement cliques')
    result = []
    for clique in cliques:
        if not clique or len(set(clique)) != len(clique) or not set(clique) <= set(fields):
            raise ValueError('Invalid clique')
        shape = tuple(domain[f] for f in clique)
        coordinates = tuple(rows[:, fields.index(f)] for f in clique)
        flat = np.ravel_multi_index(coordinates, shape)
        result.append(np.bincount(flat, minlength=int(np.prod(shape))).reshape(shape).astype(float))
    return result


def measure(rows, domain, cliques, *, public_n, epsilon, seed, weights=None):
    if type(public_n) is not int or public_n < 1 or len(rows) != public_n:
        raise ValueError('Rows must match a positive explicitly public N')
    if not np.isfinite(epsilon) or epsilon <= 0:
        raise ValueError('Require positive finite epsilon')
    tables = histograms(rows, domain, cliques)
    w = np.ones(len(cliques)) / len(cliques) if weights is None else np.asarray(weights, float)
    if w.shape != (len(cliques),) or not np.isfinite(w).all() or np.any(w <= 0) or not np.isclose(w.sum(), 1, atol=1e-12, rtol=0):
        raise ValueError('Public weights must be positive and sum to one')
    eps = epsilon * w
    scales = 2 / eps
    if not np.isfinite(scales).all():
        raise ValueError('Noise scales overflow')
    rng = np.random.default_rng(seed)
    return dict(domain=dict(domain), public_n=public_n, cliques=[list(c) for c in cliques],
                values=[x + rng.laplace(0, b, x.shape) for x, b in zip(tables, scales, strict=True)],
                stddev=(np.sqrt(2) * scales).tolist(),
                ledger=dict(epsilon_total=float(epsilon), epsilon_parts=eps.tolist(),
                            sensitivity_per_table=2, laplace_scales=scales.tolist(),
                            adjacency='replace-one; public fixed N',
                            status='seeded offline ideal-Laplace accounting only'))


def fit_route(measured):
    return dict(method='marginal_route', domain=measured['domain'], public_n=measured['public_n'],
                cliques=measured['cliques'],
                tables=[project_simplex(x, measured['public_n']) for x in measured['values']])


def fit_flat(measured):
    if measured['cliques'] != [list(measured['domain'])]:
        raise ValueError('Flat arm requires exactly one full-domain measurement')
    result = fit_route(measured)
    result['method'] = 'flat'
    return result


def pgm_runtime():
    from importlib.metadata import distribution, version
    if version('mbi') != '2.0.0':
        raise RuntimeError('Requires the separate pinned MBI environment')
    source = json.loads(distribution('mbi').read_text('direct_url.json') or '{}')
    if source.get('vcs_info', {}).get('commit_id') != '501b613142644e68eb2f80193dc034ea2d84045c':
        raise RuntimeError('Adapters require the direct Git-pin lock install')
    import jax
    jax.config.update('jax_enable_x64', True)
    jax.config.update('jax_enable_compilation_cache', False)
    jax.config.update('jax_platforms', 'cpu')
    import mbi
    return mbi


def fit_pgm(measured, *, iterations=1000):
    if type(iterations) is not int or iterations < 1:
        raise ValueError('Positive fixed iteration limit required')
    validate_domain(measured['domain'])
    if set().union(*(set(c) for c in measured['cliques'])) != set(measured['domain']):
        raise ValueError('PGM prototype requires measurements covering all public fields')
    for x, c, s in zip(measured['values'], measured['cliques'], measured['stddev'], strict=True):
        if np.asarray(x).shape != tuple(measured['domain'][f] for f in c) or not np.isfinite(x).all() or not np.isfinite(s) or s <= 0:
            raise ValueError('Invalid noisy measurement or standard deviation')
    mbi = pgm_runtime()
    measurements = [mbi.LinearMeasurement(np.asarray(x).ravel(), tuple(c), stddev=s)
                    for x, c, s in zip(measured['values'], measured['cliques'], measured['stddev'], strict=True)]
    model = mbi.estimation.UniversalAcceleratedMethod().estimate(
        mbi.Domain(list(measured['domain']), list(measured['domain'].values())),
        measurements, known_total=measured['public_n'], iters=iterations, tol=None)
    return dict(method='pgm', domain=measured['domain'], public_n=measured['public_n'], model=model)


def answer(state, conditions):
    """COUNT for a conjunction of category membership sets; None if unsupported."""
    domain = state['domain']
    if not set(conditions) <= set(domain):
        raise ValueError('Unknown query field')
    choices = {}
    for f, codes in conditions.items():
        codes = list(codes)
        if any(type(i) is not int or not 0 <= i < domain[f] for i in codes):
            raise ValueError('Invalid category code')
        choices[f] = sorted(set(codes))
    if not choices:
        return float(state['public_n'])
    if any(not c for c in choices.values()):
        return 0.
    if state['method'] in {'generator', 'hybrid'}:
        from research.generator_adapters import answer_validated
        return answer_validated(state, choices)
    if state['method'] == 'pgm':
        fields = [f for f in domain if f in choices]
        values = np.asarray(state['model'].project(tuple(fields)).datavector()).reshape(tuple(domain[f] for f in fields))
    else:
        candidates = [i for i, c in enumerate(state['cliques']) if set(choices) <= set(c)]
        if not candidates:
            return None
        i = min(candidates, key=lambda j: (int(np.prod([domain[f] for f in state['cliques'][j]])), tuple(state['cliques'][j])))
        fields = state['cliques'][i]
        values = state['tables'][i]
    return float(values[np.ix_(*(choices.get(f, list(range(domain[f]))) for f in fields))].sum())


def save(state, out, *, encoding):
    """Write only explicit numerical factors and complete public decoding metadata."""
    if state['method'] in {'generator', 'hybrid'}:
        from research.generator_adapters import save as save_generator
        return save_generator(state, out, encoding=encoding)
    if 'private_input' in state and state.get('encoding') != encoding:
        raise ValueError('Common-input encoding cannot be substituted at save time')
    out = Path(out)
    validate_domain(state['domain'])
    meta = dict(format_version=1, method=state['method'], domain=state['domain'],
                public_n=state['public_n'], encoding=encoding)
    if 'private_input' in state:
        meta['private_input'] = state['private_input']
    arrays = {}
    if state['method'] == 'pgm':
        model = state['model']
        if model.constraints:
            raise ValueError('Constraint models are outside archive format v1')
        meta.update(mbi_version='2.0.0', upstream_commit='501b613142644e68eb2f80193dc034ea2d84045c')
        for label, vector in [('potential', model.potentials), ('cache', model.marginals)]:
            meta[label + '_cliques'] = [list(c) for c in vector.cliques]
            for i, clique in enumerate(vector.cliques):
                arrays[f'{label}_{i}'] = np.asarray(vector.tables[clique].datavector()).reshape(tuple(state['domain'][f] for f in clique))
    elif state['method'] in {'flat', 'marginal_route'}:
        meta['cliques'] = state['cliques']
        arrays = {f'count_{i}': np.asarray(x) for i, x in enumerate(state['tables'])}
    else:
        raise ValueError('Unknown adapter method')
    if any(not np.isfinite(x).all() for x in arrays.values()):
        raise ValueError('Nonfinite factors are outside archive format v1')
    out.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(out / 'state.npz', **arrays)
    meta['state_sha256'] = hashlib.sha256((out / 'state.npz').read_bytes()).hexdigest()
    (out / 'metadata.json').write_text(json.dumps(meta, indent=2) + '\n')
    return sum(p.stat().st_size for p in out.iterdir())


def load(out):
    """No pickle or executable tree descriptors; pinned runtime for PGM inference."""
    out = Path(out)
    if {p.name for p in out.iterdir()} != {'metadata.json', 'state.npz'}:
        raise ValueError('Unexpected serving files')
    meta = json.loads((out / 'metadata.json').read_text())
    if meta.get('method') in {'generator', 'hybrid'}:
        from research.generator_adapters import load as load_generator
        return load_generator(out)
    if meta['format_version'] != 1:
        raise ValueError('Unsupported archive version')
    validate_domain(meta['domain'])
    if not np.isfinite(meta['public_n']) or meta['public_n'] <= 0:
        raise ValueError('Invalid public N')
    if hashlib.sha256((out / 'state.npz').read_bytes()).hexdigest() != meta['state_sha256']:
        raise ValueError('Serving state checksum mismatch')
    state = dict(method=meta['method'], domain=meta['domain'], public_n=meta['public_n'], encoding=meta['encoding'])
    if 'private_input' in meta:
        state['private_input'] = meta['private_input']
    with np.load(out / 'state.npz', allow_pickle=False) as z:
        arrays = {k: z[k] for k in z.files}
    def tables(label, cliques):
        result = []
        if len({tuple(c) for c in cliques}) != len(cliques):
            raise ValueError('Duplicate cliques')
        for i, c in enumerate(cliques):
            if not c or len(set(c)) != len(c) or not set(c) <= set(meta['domain']):
                raise ValueError('Invalid stored clique')
            a = arrays.pop(f'{label}_{i}')
            if a.shape != tuple(meta['domain'][f] for f in c) or a.dtype.kind != 'f' or not np.isfinite(a).all():
                raise ValueError('Invalid factor array')
            if label != 'potential' and (np.min(a) < -1e-8 or not np.isclose(a.sum(), meta['public_n'], atol=1e-7, rtol=0)):
                raise ValueError('Infeasible count factor')
            result.append(a)
        return result
    if meta['method'] == 'pgm':
        if meta['mbi_version'] != '2.0.0' or meta['upstream_commit'] != '501b613142644e68eb2f80193dc034ea2d84045c':
            raise ValueError('Unexpected PGM provenance')
        mbi = pgm_runtime()
        domain = mbi.Domain(list(meta['domain']), list(meta['domain'].values()))
        vectors = []
        for label in ('potential', 'cache'):
            cliques = [tuple(c) for c in meta[label + '_cliques']]
            values = tables(label, cliques)
            vectors.append(mbi.CliqueVector(domain, cliques, {c: mbi.Factor(domain.project(c), a) for c, a in zip(cliques, values, strict=True)}))
        state['model'] = mbi.MarkovRandomField(potentials=vectors[0], marginals=vectors[1], total=meta['public_n'])
    elif meta['method'] in {'flat', 'marginal_route'}:
        state['cliques'] = meta['cliques']
        state['tables'] = tables('count', meta['cliques'])
        if meta['method'] == 'flat' and meta['cliques'] != [list(meta['domain'])]:
            raise ValueError('Flat archive is not full-domain')
    else:
        raise ValueError('Unknown stored method')
    if arrays:
        raise ValueError('Unexpected factor arrays')
    return state
