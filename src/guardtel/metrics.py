"""Labels, selective risk, risk-coverage curves, AUROC and bootstraps (contract §5, §9, §10).

Truth values arrive as arguments from the offline evaluator; this module never
reads files. Selective risk uses exact fractional inclusion for ties at the cutoff.
"""
import math

import numpy as np

from .contract import tau_abs


def serious(estimate, truth, query, contract, tau_rel=None):
    """True/False, or None when the estimate is undefined (forced abstention)."""
    if estimate is None:
        return None
    if truth is None:  # MEAN over an empty true set, answered anyway
        return True
    tau_rel = contract['serious_error']['tau_rel'] if tau_rel is None else tau_rel
    return abs(estimate - truth) > max(tau_rel * abs(truth), tau_abs(contract, query['aggregate']))


def answer_count(n, coverage):
    return int(math.floor(coverage * n + 0.5))


def _ordered_groups(scores, labels):
    """Groups of equal score in ascending order: list of (size, serious_count)."""
    order = np.argsort(scores, kind='mergesort')
    s, y = np.asarray(scores, float)[order], np.asarray(labels, float)[order]
    groups, start = [], 0
    for i in range(1, len(s) + 1):
        if i == len(s) or s[i] != s[start]:
            groups.append((i - start, float(y[start:i].sum())))
            start = i
    return groups


def risk_at(scores, labels, answerable, k):
    """Expected serious count and risk when the k lowest-score answerable queries are answered."""
    scores, labels, answerable = map(np.asarray, (scores, labels, answerable))
    a = answerable.astype(bool)
    n_ans = int(a.sum())
    k_eff = min(k, n_ans)
    if k_eff == 0:
        return {'answered': 0, 'expected_serious': 0.0, 'risk': None, 'feasible': k <= n_ans}
    remaining, total = k_eff, 0.0
    for size, bad in _ordered_groups(scores[a], labels[a].astype(float)):
        take = min(size, remaining)
        total += bad * take / size
        remaining -= take
        if remaining == 0:
            break
    return {'answered': k_eff, 'expected_serious': total, 'risk': total / k_eff, 'feasible': k <= n_ans}


def selective_risk(scores, labels, answerable, coverage):
    n = len(scores)
    out = risk_at(scores, labels, answerable, answer_count(n, coverage))
    out['coverage'] = out['answered'] / n
    return out


def risk_coverage_curve(scores, labels, answerable):
    """Coverages and risks for k = 1..n_answerable (vectorised with tie averaging)."""
    scores, labels, answerable = map(np.asarray, (scores, labels, answerable))
    a = answerable.astype(bool)
    n = len(scores)
    groups = _ordered_groups(scores[a], labels[a].astype(float))
    cum = []
    done, bad_done = 0, 0.0
    for size, bad in groups:
        for j in range(1, size + 1):
            cum.append(bad_done + bad * j / size)
        done += size
        bad_done += bad
    k = np.arange(1, len(cum) + 1)
    return k / n, np.array(cum) / k


def aurc(scores, labels, answerable):
    """Mean selective risk over k = 1..n_answerable (area normalised over [0, c_max])."""
    _, risk = risk_coverage_curve(scores, labels, answerable)
    return float(risk.mean()) if len(risk) else None


def auroc(scores, labels):
    """P(score of a serious query > score of a non-serious one); ties count 1/2."""
    scores, labels = np.asarray(scores, float), np.asarray(labels, bool)
    pos, neg = scores[labels], scores[~labels]
    if len(pos) == 0 or len(neg) == 0:
        return None
    from scipy.stats import rankdata
    ranks = rankdata(np.concatenate([pos, neg]))
    return float((ranks[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def bootstrap_indices(n, resamples, seed, strata=None, clusters=None):
    """Yield index arrays: stratified by `strata`, or resampling whole `clusters`."""
    rng = np.random.default_rng(seed)
    if clusters is not None:
        clusters = np.asarray(clusters)
        ids = np.unique(clusters)
        members = {c: np.flatnonzero(clusters == c) for c in ids}
        for _ in range(resamples):
            pick = rng.choice(ids, size=len(ids), replace=True)
            yield np.concatenate([members[c] for c in pick])
        return
    strata = np.zeros(n, dtype=int) if strata is None else np.asarray(strata)
    groups = [np.flatnonzero(strata == s) for s in np.unique(strata)]
    for _ in range(resamples):
        yield np.concatenate([rng.choice(g, size=len(g), replace=True) for g in groups])


def percentile_ci(values, level=0.95):
    values = np.asarray([v for v in values if v is not None and not np.isnan(v)])
    if not len(values):
        return None
    lo = (1 - level) / 2
    return [float(np.quantile(values, lo)), float(np.quantile(values, 1 - lo))]
