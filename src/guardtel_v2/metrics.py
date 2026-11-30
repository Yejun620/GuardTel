"""v2 labels and selective metrics (contract v2 §4, §6). Pure functions; never reads files.

Serious error: q-error = max((e+s)/(y+s), (y+s)/(e+s)) > threshold, with per-aggregate
smoothing s. Matched-coverage risk reuses the v1 tie-aware routines unchanged.
"""
import math

import numpy as np

from guardtel.metrics import answer_count, risk_at, risk_coverage_curve, selective_risk  # noqa: F401

from .contract import smoothing


def _check(value, name):
    if value is None or not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise ValueError(f'{name} must be a finite number, got {value!r}')
    if value < 0:
        raise ValueError(f'{name} must be non-negative (source adapters clip), got {value!r}')


def q_error(estimate, truth, s):
    _check(estimate, 'estimate')
    _check(truth, 'truth')
    if not s > 0:
        raise ValueError('smoothing must be positive')
    a, b = estimate + s, truth + s
    return max(a / b, b / a)


def serious(estimate, truth, query, contract, threshold=None, smoothing_scale=1.0):
    """True/False, or None when there is no estimate (abstention or unsupported)."""
    if estimate is None:
        return None
    threshold = contract['serious_error']['threshold'] if threshold is None else threshold
    s = smoothing(contract, query['aggregate']) * smoothing_scale
    return q_error(estimate, truth, s) > threshold


def normalized_error(estimate, truth, query, contract):
    """|e - y| / (y + s); s keeps zero truths finite."""
    if estimate is None:
        return None
    _check(estimate, 'estimate')
    _check(truth, 'truth')
    return abs(estimate - truth) / (truth + smoothing(contract, query['aggregate']))


def false_zero(estimate, true_support):
    """The answer claims no qualifying flows although some exist."""
    return estimate is not None and estimate == 0 and true_support > 0


def coverage_at_risk(scores, labels, answerable, risk_target):
    """Largest coverage k/n whose selective risk (lowest-score-first, ties averaged) is <= risk_target."""
    coverage, risk = risk_coverage_curve(scores, labels, answerable)
    ok = np.flatnonzero(risk <= risk_target + 1e-12)
    return float(coverage[ok].max()) if len(ok) else 0.0
