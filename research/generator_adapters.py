"""Categorical VAE / hybrid adapters from one private full-grid release.

No telemetry loader or oracle interface. Upstream Encoder/Decoder architecture,
explicit categorical CE+KL adaptation; NumPy decoder-only serving. This is not
a reproduction of published PrvTel's preprocessing/correlation-loss mechanism.
"""
import copy
import hashlib
import io
import itertools
import json
from pathlib import Path

import numpy as np
from research import count_adapters as counts

UPSTREAM = '87750339670b63a9568036fdc607df623b47bf71'
DEFAULTS = dict(hidden=16, latent=4, epochs=20, training_rows=2048,
                batch_size=256, learning_rate=0.0005, beta=0.01,
                seed=7, serving_draws=1024, serving_seed=1707)


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def source_digest(source):
    info = dict(fields=list(source['domain']), domain=source['domain'], public_n=source['public_n'],
                encoding=source['encoding'], ledger=source['private_input']['ledger'],
                measurement_sha256=source['private_input']['measurement_sha256'])
    return hashlib.sha256(canonical(info) + np.asarray(source['tables'][0], dtype='<f8').tobytes()).hexdigest()


def common_input(measured, *, encoding):
    """Exactly one full-grid measurement; flat/gen/hybrid all postprocess it."""
    expected = {'protocol': len(encoding['protocol_labels']), 'port': len(encoding['port_labels']),
                'bytes': len(encoding['byte_edges']) - 1, 'packets': len(encoding['packet_edges']) - 1}
    if list(measured['domain']) != encoding['fields'] or measured['domain'] != expected:
        raise ValueError('Public encoding does not match the four-field category domain')
    ledger = measured['ledger']
    if ledger.get('sensitivity_per_table') != 2 or len(ledger['epsilon_parts']) != 1:
        raise ValueError('Common input requires one replacement-sensitive full-grid release')
    if not np.isfinite(ledger['epsilon_total']) or ledger['epsilon_total'] <= 0 or not np.isclose(sum(ledger['epsilon_parts']), ledger['epsilon_total']):
        raise ValueError('Invalid source privacy ledger')
    state = counts.fit_flat(measured)
    state['domain'] = copy.deepcopy(state['domain'])
    state['cliques'] = copy.deepcopy(state['cliques'])
    state['encoding'] = copy.deepcopy(encoding)
    measurement = dict(fields=list(measured['domain']), domain=measured['domain'], public_n=measured['public_n'],
                       cliques=measured['cliques'], stddev=measured['stddev'], ledger=ledger)
    measurement_hash = hashlib.sha256(canonical(measurement) + np.asarray(measured['values'][0], dtype='<f8').tobytes()).hexdigest()
    state['private_input'] = dict(mechanism='one-full-grid-Laplace-then-public-N-simplex',
                                  measurement_sha256=measurement_hash,
                                  ledger=copy.deepcopy(ledger), downstream_epsilon=0.,
                                  scope='seeded offline research, not certified end-to-end DP')
    state['private_input']['release_sha256'] = source_digest(state)
    return state


def validate_source(source):
    if source.get('method') != 'flat' or source['cliques'] != [list(source['domain'])]:
        raise ValueError('Requires common_input full-grid state, not rows or arbitrary marginals')
    table = np.asarray(source['tables'][0])
    if table.shape != tuple(source['domain'].values()) or not np.isfinite(table).all() or np.min(table) < 0 or not np.isclose(table.sum(), source['public_n']):
        raise ValueError('Invalid corrected private input')
    if source_digest(source) != source['private_input']['release_sha256']:
        raise ValueError('Common private source changed')


def fit_pgm_shared(measured, source, *, iterations=1000):
    """Control arm: MBI sees the SAME original noisy full-grid measurement."""
    validate_source(source)
    rebuilt = common_input(measured, encoding=source['encoding'])
    if rebuilt['private_input'] != source['private_input']:
        raise ValueError('PGM measurement differs from common input')
    state = counts.fit_pgm(measured, iterations=iterations)
    state['private_input'] = copy.deepcopy(source['private_input'])
    state['encoding'] = copy.deepcopy(source['encoding'])
    return state


def fit_generator(source, **options):
    validate_source(source)
    cfg = dict(DEFAULTS)
    if set(options) - set(cfg):
        raise ValueError('Unknown training/serving setting')
    cfg.update(options)
    for k in ('hidden', 'latent', 'epochs', 'training_rows', 'batch_size', 'serving_draws'):
        if type(cfg[k]) is not int or cfg[k] < 1:
            raise ValueError('Positive integer training/serving settings required')
    if any(type(cfg[k]) is not int or cfg[k] < 0 for k in ('seed', 'serving_seed')):
        raise ValueError('Nonnegative integer seeds required')
    if not np.isfinite(cfg['learning_rate']) or cfg['learning_rate'] <= 0 or not np.isfinite(cfg['beta']) or cfg['beta'] < 0:
        raise ValueError('Invalid learning rate or beta')
    import subprocess
    from research.upstream import activate_upstream
    upstream = activate_upstream()
    if subprocess.check_output(['git', '-C', str(upstream), 'rev-parse', 'HEAD'], text=True).strip() != UPSTREAM:
        raise RuntimeError('Unexpected upstream architecture revision')
    if subprocess.check_output(['git', '-C', str(upstream), 'status', '--porcelain']):
        raise RuntimeError('Upstream architecture checkout must be clean')
    import torch
    from prvtel.models.VAE_corr import Encoder, Decoder
    categories = list(source['domain'].values())
    rng = np.random.default_rng(cfg['seed'])
    p = source['tables'][0].ravel().astype(float)
    indices = rng.choice(len(p), cfg['training_rows'], p=p / p.sum())
    sampled = np.array(np.unravel_index(indices, tuple(categories))).T
    previous_threads = torch.get_num_threads()
    try:
        torch.set_num_threads(1)
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(cfg['seed'])
            encoder = Encoder(sum(categories), cfg['latent'], cfg['hidden'])
            decoder = Decoder(cfg['latent'], 0, num_categories=categories, hidden_dim=cfg['hidden'])
            optimizer = torch.optim.Adam(list(encoder.parameters()) + list(decoder.parameters()), lr=cfg['learning_rate'])
            x = torch.tensor(np.column_stack([np.eye(n)[sampled[:, i]] for i, n in enumerate(categories)]), dtype=torch.float32)
            targets = torch.tensor(sampled, dtype=torch.long)
            losses = []
            for _ in range(cfg['epochs']):
                total = 0.
                for ids in torch.randperm(len(x)).split(cfg['batch_size']):
                    optimizer.zero_grad()
                    mu, logsd = encoder(x[ids])
                    logits = decoder(mu + torch.randn_like(mu) * logsd.exp())[0]
                    chunks = torch.split(logits, categories, dim=1)
                    ce = sum(torch.nn.functional.cross_entropy(chunk, targets[ids, i]) for i, chunk in enumerate(chunks))
                    kl = .5 * torch.mean(torch.sum(mu.square() + (2 * logsd).exp() - 1 - 2 * logsd, dim=1))
                    loss = ce + cfg['beta'] * kl
                    if not torch.isfinite(loss):
                        raise ValueError('Nonfinite categorical VAE training')
                    loss.backward()
                    optimizer.step()
                    total += float(loss.detach()) * len(ids)
                losses.append(total / len(x))
            # Exclude the unused continuous head and encoder/optimizer/training rows.
            weights = {k: v.detach().cpu().numpy().copy() for k, v in decoder.state_dict().items()
                       if k.startswith(('base_net.', 'categorical_net.'))}
    finally:
        torch.set_num_threads(previous_threads)
    state = dict(method='generator', domain=copy.deepcopy(source['domain']), public_n=source['public_n'],
                 encoding=copy.deepcopy(source['encoding']), private_input=copy.deepcopy(source['private_input']),
                 architecture='upstream-categorical-decoder-v1', upstream_commit=UPSTREAM,
                 config=cfg, weights=weights, summaries=[],
                 training_report=dict(losses=losses, scope='private-input samples only; no raw/oracle queries'))
    return state


def probabilities(state):
    cfg, weights = state['config'], state['weights']
    x = np.random.default_rng(cfg['serving_seed']).normal(size=(cfg['serving_draws'], cfg['latent'])).astype(np.float32)
    for prefix, layers in [('base_net', [0, 2, 4, 6, 8]), ('categorical_net', [0, 2, 4])]:
        for layer in layers:
            x = x @ weights[f'{prefix}.{layer}.weight'].T + weights[f'{prefix}.{layer}.bias']
            if prefix == 'base_net' or layer != 4:
                x = np.tanh(x)
    result, offset = {}, 0
    for f, n in state['domain'].items():
        logits = x[:, offset:offset + n].astype(float)
        values = np.exp(logits - logits.max(1, keepdims=True))
        result[f] = values / values.sum(1, keepdims=True)
        offset += n
    return result


def answer_validated(state, choices):
    """Called after the common adapter checks category choices and empty queries."""
    if state['method'] == 'hybrid':
        candidates = [s for s in state['summaries'] if set(choices) <= set(s['fields'])]
        if candidates:
            s = min(candidates, key=lambda s: (s['counts'].size, tuple(s['fields'])))
            return float(s['counts'][np.ix_(*(choices.get(f, list(range(state['domain'][f]))) for f in s['fields']))].sum())
    probs = probabilities(state)
    joint = np.ones(state['config']['serving_draws'])
    for f, allowed in choices.items():
        joint *= probs[f][:, allowed].sum(1)
    return float(state['public_n'] * joint.mean())


def archive(state):
    """Exact complete serving bytes, also used during cap-aware selection."""
    meta = {k: state[k] for k in ('method', 'domain', 'public_n', 'encoding', 'private_input',
                                 'architecture', 'upstream_commit', 'config')}
    meta.update(format_version=2, field_order=list(state['domain']), routing='single smallest covering summary; otherwise categorical decoder probability mixture',
                serving='fixed-seed latent Monte Carlo; conditional categorical probabilities integrated, no generated-row cache',
                summaries=[dict(fields=s['fields']) for s in state['summaries']])
    if state['method'] == 'hybrid':
        meta['selection_policy'] = state['selection_policy']
    arrays = dict(state['weights'])
    arrays.update({f'summary_{i}': s['counts'] for i, s in enumerate(state['summaries'])})
    if any(a.dtype.kind != 'f' or not np.isfinite(a).all() for a in arrays.values()):
        raise ValueError('Only finite float serving arrays supported')
    buffer = io.BytesIO()
    np.savez_compressed(buffer, **arrays)
    data = buffer.getvalue()
    meta['state_sha256'] = hashlib.sha256(data).hexdigest()
    return canonical(meta), data


def fit_hybrid(source, generator, development_queries, *, byte_cap, strategy='discrepancy', seed=7):
    """Truth-free summary selection from the SAME release; exact serialized cap."""
    validate_source(source)
    if generator['method'] != 'generator' or generator['private_input'] != source['private_input'] or generator['domain'] != source['domain'] or generator['public_n'] != source['public_n'] or generator['encoding'] != source['encoding']:
        raise ValueError('Generator and hybrid evidence must share one identical private input')
    if type(byte_cap) is not int or byte_cap < 1 or strategy not in ('uniform', 'discrepancy'):
        raise ValueError('Invalid byte cap or public selection policy')
    from research.ton_workload import compile_query, FAMILIES
    if not development_queries or any(q.get('split') != 'development' for q in development_queries):
        raise ValueError('Selection requires explicitly development-only query definitions')
    allowed = {frozenset(f) for f in FAMILIES['development']}
    if any(frozenset(p['field'] for p in q['predicates']) not in allowed for q in development_queries):
        raise ValueError('Selection query family is not in the recorded development partition')
    compiled = [compile_query(q, source['encoding']) for q in development_queries]
    if any(q['status'] != 'supported' for q in compiled):
        raise ValueError('Selection queries must compile exactly')
    choices = [q['conditions'] for q in compiled]
    estimates = [counts.answer(generator, q) for q in choices]
    fields = list(source['domain'])
    candidates = []
    for n in range(1, min(3, len(fields)) + 1):
        if n == len(fields):
            continue
        for clique in itertools.combinations(fields, n):
            axes = tuple(i for i, f in enumerate(fields) if f not in clique)
            candidates.append(dict(fields=list(clique), counts=source['tables'][0].sum(axis=axes)))
    state = dict(generator, method='hybrid', summaries=[], selection_policy=dict(strategy=strategy, seed=seed, byte_cap=byte_cap,
                 workload_sha256=hashlib.sha256(canonical(development_queries)).hexdigest(),
                 inputs='development definitions; private source projections; generator estimates; zero raw/oracle access'))
    def size(s):
        return sum(map(len, archive(s)))
    if size(state) > byte_cap:
        raise ValueError('Generator plus hybrid metadata exceeds retention cap')
    scores = []
    for candidate in candidates:
        gain = 0.
        for query, estimate in zip(choices, estimates, strict=True):
            if set(query) <= set(candidate['fields']):
                ref = candidate['counts'][np.ix_(*(query.get(f, list(range(source['domain'][f]))) for f in candidate['fields']))].sum()
                gain += abs(ref - estimate) / source['public_n']
        extra = max(1, size(dict(state, summaries=[candidate])) - size(state))
        scores.append(gain / extra)
    if strategy == 'uniform':
        order = np.random.default_rng(seed).permutation(len(candidates)).tolist()
    else:
        order = sorted(range(len(candidates)), key=lambda i: (-scores[i], tuple(candidates[i]['fields'])))
    for i in order:
        trial = dict(state, summaries=state['summaries'] + [candidates[i]])
        if size(trial) <= byte_cap:
            state = trial
    state['selection_report'] = dict(candidate_scores=scores, selected=[s['fields'] for s in state['summaries']], retained_bytes=size(state))
    return state


def save(state, out, *, encoding):
    if encoding != state['encoding']:
        raise ValueError('Cannot substitute encoding at save time')
    meta, data = archive(state)
    if state['method'] == 'hybrid' and len(meta) + len(data) > state['selection_policy']['byte_cap']:
        raise ValueError('Hybrid exceeds declared cap')
    out = Path(out)
    out.mkdir(parents=True, exist_ok=False)
    (out / 'state.npz').write_bytes(data)
    (out / 'metadata.json').write_bytes(meta)
    return len(meta) + len(data)


def load(out):
    out = Path(out)
    if {p.name for p in out.iterdir()} != {'metadata.json', 'state.npz'}:
        raise ValueError('Unexpected serving files')
    meta = json.loads((out / 'metadata.json').read_text())
    if meta['format_version'] != 2 or meta['method'] not in ('generator', 'hybrid') or meta['architecture'] != 'upstream-categorical-decoder-v1' or meta['upstream_commit'] != UPSTREAM:
        raise ValueError('Unknown categorical serving architecture')
    counts.validate_domain(meta['domain'])
    if len(meta['field_order']) != len(meta['domain']) or set(meta['field_order']) != set(meta['domain']):
        raise ValueError('Invalid decoder field order')
    meta['domain'] = {f: meta['domain'][f] for f in meta['field_order']}
    if not np.isfinite(meta['public_n']) or meta['public_n'] <= 0:
        raise ValueError('Invalid public N')
    if any(type(meta['config'][k]) is not int or meta['config'][k] < 1 for k in ('hidden', 'latent', 'serving_draws')):
        raise ValueError('Invalid decoder/serving configuration')
    if hashlib.sha256((out / 'state.npz').read_bytes()).hexdigest() != meta['state_sha256']:
        raise ValueError('Serving state checksum mismatch')
    with np.load(out / 'state.npz', allow_pickle=False) as z:
        arrays = {k: z[k] for k in z.files}
    state = dict(meta, summaries=[])
    expected = {}
    h, latent, output = meta['config']['hidden'], meta['config']['latent'], sum(meta['domain'].values())
    for prefix, pairs in [('base_net', [(latent, h)] + [(h, h)] * 4), ('categorical_net', [(h, h), (h, h), (h, output)])]:
        for i, (a, b) in enumerate(pairs):
            expected[f'{prefix}.{2*i}.weight'] = (b, a)
            expected[f'{prefix}.{2*i}.bias'] = (b,)
    weights = {}
    for k, shape in expected.items():
        a = arrays.pop(k)
        if a.shape != shape or a.dtype != np.float32 or not np.isfinite(a).all():
            raise ValueError('Invalid decoder weight')
        weights[k] = a
    for i, summary in enumerate(meta['summaries']):
        fields = summary['fields']
        if not fields or len(set(fields)) != len(fields) or not set(fields) <= set(meta['domain']):
            raise ValueError('Invalid retained summary fields')
        a = arrays.pop(f'summary_{i}')
        if a.shape != tuple(meta['domain'][f] for f in fields) or not np.isfinite(a).all() or np.min(a) < -1e-9 or not np.isclose(a.sum(), meta['public_n']):
            raise ValueError('Invalid retained summary')
        state['summaries'].append(dict(fields=fields, counts=a))
    if arrays or (meta['method'] == 'generator' and state['summaries']):
        raise ValueError('Unexpected retained arrays')
    state['weights'] = weights
    if meta['method'] == 'hybrid' and sum(p.stat().st_size for p in out.iterdir()) > meta['selection_policy']['byte_cap']:
        raise ValueError('Stored hybrid exceeds declared cap')
    return state
