"""Whitelisted gate features and simple-baseline signals (contract §6-§8). Serving-safe.

Inputs: the query, the pooled estimate, reference estimates, the model vocabulary
and contract constants. No raw rows, truths or final-suite information.
"""
import math

import numpy as np

from .contract import tau_abs

FEATURE_NAMES = ['complexity', 'agg_count', 'agg_sum', 'agg_mean', 'log_support', 'min_log_atom_support',
                 'dependence_ratio', 'log_s_var', 'log_d_seed', 'log_d_all', 'oov', 'top1_share']
INF = math.inf


def tolerance(estimate, query, contract):
    return max(contract['serious_error']['tau_rel'] * abs(estimate), tau_abs(contract, query['aggregate']))


def sampling_variation(est, query, contract):
    if not est['answerable']:
        return INF
    per_pool = est['per_pool'][~np.isnan(est['per_pool'])]
    if len(per_pool) < 2:
        return INF
    return float(np.std(per_pool, ddof=1)) / tolerance(est['estimate'], query, contract)


def disagreement(est, refs, names, query, contract):
    if not est['answerable']:
        return INF
    worst = 0.0
    for name in names:
        value = refs[name]
        if value is None:
            return INF
        worst = max(worst, abs(value - est['estimate']) / tolerance(est['estimate'], query, contract))
    return worst


def out_of_vocabulary(query, vocab):
    # An eq atom on a value the generator can never emit forces a zero/empty answer.
    # (A ne atom on such a value is always true and carries no extra risk.)
    for p in query['predicates']:
        kind = 'PROTOCOL' if p['column'] == 'PROTOCOL' else 'PORT' if p['column'].endswith('_PORT') else None
        if kind and p['operator'] == 'eq' and p['value'] not in vocab[kind]:
            return 1.0
    return 0.0


def top_share(est, query):
    values = est['qualifying_values']
    if query['aggregate']['function'] == 'count' or values is None or len(values) == 0:
        return 0.0
    total = float(values.sum())
    if total <= 0:
        return 0.0
    k = max(1, math.ceil(0.01 * len(values)))
    return float(np.sort(values)[-k:].sum()) / total


def signals(query, est, refs, vocab, contract, archive_rows):
    """Raw signals and the 12-column feature vector (10 contract features; aggregate is one-hot)."""
    e = contract['estimation']
    cap = contract['gate']['infinite_cap']
    s_var = sampling_variation(est, query, contract)
    d_seed = disagreement(est, refs, e['seed_references'], query, contract)
    d_all = disagreement(est, refs, e['reference_outputs'], query, contract)
    support, atoms = est['support'], est['atom_support']
    independent = archive_rows * math.prod(a / archive_rows for a in atoms)
    function = query['aggregate']['function']
    capped = lambda x: math.log1p(min(x, cap))  # noqa: E731
    features = {
        'complexity': float(len(query['predicates'])),
        'agg_count': float(function == 'count'), 'agg_sum': float(function == 'sum'),
        'agg_mean': float(function == 'mean'),
        'log_support': math.log10(1 + support),
        'min_log_atom_support': min((math.log10(1 + a) for a in atoms), default=math.log10(1 + support)),
        'dependence_ratio': math.log((support + 1) / (independent + 1)),
        'log_s_var': capped(s_var), 'log_d_seed': capped(d_seed), 'log_d_all': capped(d_all),
        'oov': out_of_vocabulary(query, vocab), 'top1_share': top_share(est, query)}
    return {'support': support, 's_var': s_var, 'd_seed': d_seed, 'd_all': d_all,
            'answerable': est['answerable'], 'features': [features[n] for n in FEATURE_NAMES]}
