"""Offline scoring of validated policy records against truths (contract v2 §6). OFFLINE ONLY.

Truths arrive as an argument ({query_id: {"truth": float, "true_support": int}}); this
module opens no files. Two views are reported and kept apart:
  - deployed: the frozen per-query decisions as recorded (realized coverage and risk);
  - matched:  candidates ranked by recorded risk, answered lowest-risk first at fixed
              coverages (analysis of the ranking, not a deployable policy by itself).
"""
import math

import numpy as np

from . import metrics as M
from .schema import validate_records


def support_bin(support, contract):
    for low, high in contract['support_bins']:
        if support >= low and (high is None or support <= high):
            return f'{low}-{high}' if high is not None else f'{low}+'
    raise ValueError(support)


def _finite(x, cap=1e300):
    return cap if x == math.inf else -cap if x == -math.inf else x


def _tally(rows, key):
    out = {}
    for r in rows:
        t = out.setdefault(r[key], {'n': 0, 'answered': 0, 'serious_answered': 0})
        t['n'] += 1
        if r['decision'] == 'ANSWER':
            t['answered'] += 1
            t['serious_answered'] += int(bool(r['serious']))
    return dict(sorted(out.items()))


def evaluate(queries, records, truths, contract, threshold=None, smoothing_scale=1.0):
    by_id = {q['id']: q for q in queries}
    validate_records(records, contract, list(by_id))
    rows = []
    for r in sorted(records, key=lambda r: r['query_id']):
        q, t = by_id[r['query_id']], truths[r['query_id']]
        c = r['candidate']
        estimate = None if c is None else c['estimate']
        rows.append({
            'id': q['id'], 'aggregate': q['aggregate']['function'], 'complexity': len(q['predicates']),
            'decision': r['decision'], 'candidate_source': None if c is None else c['source'],
            'estimate': estimate, 'risk': None if c is None else c['risk'],
            'truth': t['truth'], 'true_support': t['true_support'],
            'support_bin': support_bin(t['true_support'], contract),
            'q_error': None if c is None else M.q_error(
                estimate, t['truth'], M.smoothing(contract, q['aggregate']) * smoothing_scale),
            'serious': M.serious(estimate, t['truth'], q, contract, threshold, smoothing_scale),
            'normalized_error': M.normalized_error(estimate, t['truth'], q, contract),
            'false_zero': M.false_zero(estimate, t['true_support']),
            'latency_ms': r['latency_ms']})
    n = len(rows)
    answered = [x for x in rows if x['decision'] == 'ANSWER']
    candidates = [x for x in rows if x['candidate_source'] is not None]
    serious_answered = sum(bool(x['serious']) for x in answered)
    answerable = np.array([x['candidate_source'] is not None for x in rows])
    scores = np.array([_finite(x['risk']) if x['risk'] is not None else 0.0 for x in rows], float)
    labels = np.array([bool(x['serious']) for x in rows], float)
    cov = contract['coverage']
    shares = lambda xs: {s: round(sum(x['candidate_source'] == s for x in xs) / len(xs), 6)  # noqa: E731
                         for s in sorted({x['candidate_source'] for x in xs})} if xs else {}
    latency = np.array([x['latency_ms'] for x in rows], float)
    summary = {
        'n': n,
        'deployed': {
            'answered': len(answered), 'coverage': len(answered) / n if n else None,
            'serious': serious_answered, 'risk': serious_answered / len(answered) if answered else None,
            'meaningful': bool(n) and len(answered) / n >= cov['minimum_meaningful_coverage'],
            'false_zero_answered': sum(x['false_zero'] for x in answered),
            'source_shares': shares(answered)},
        'answer_all_candidates': {
            'coverage': len(candidates) / n if n else None,
            'risk': (sum(bool(x['serious']) for x in candidates) / len(candidates)) if candidates else None,
            'source_shares': shares(candidates)},
        'unsupported_rate': (n - len(candidates)) / n if n else None,
        'matched': {str(c): M.selective_risk(scores, labels, answerable, c) for c in cov['report']},
        'coverage_at_risk': {str(r): M.coverage_at_risk(scores, labels, answerable, r)
                             for r in cov['risk_targets']},
        'by_support_bin': _tally(rows, 'support_bin'),
        'by_aggregate': _tally(rows, 'aggregate'),
        'by_complexity': _tally(rows, 'complexity'),
        'latency_ms': {'p50': float(np.percentile(latency, 50)), 'p95': float(np.percentile(latency, 95))}
        if n else None,
        'serious_error': {'threshold': threshold or contract['serious_error']['threshold'],
                          'smoothing_scale': smoothing_scale},
        'privacy_guarantee_claimed': False}
    return {'per_query': rows, 'summary': summary}
