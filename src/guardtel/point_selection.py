"""Exact projection of an interval midpoint onto certified answers.

Pure geometry only: no records, generators, noise, thresholds fitted from
outcomes, file readers or changes to any existing policy. This is standard
one-dimensional constrained postprocessing, not a novel mechanism.
"""
from fractions import Fraction

HALF = Fraction(1, 2)


def exact_nonnegative(value):
    if type(value) not in (int, Fraction) or value < 0:
        raise ValueError('Nonnegative int or Fraction required; no bool/float')
    return Fraction(value)


def select_point(interval, domain_upper, *, truth_defined_guaranteed):
    """Select an exact answer, conditional on a valid outer truth interval.

    Callers must establish definedness (for MEAN: a positive minimum feasible
    count) and a valid interval contained in the public domain. This function
    cannot establish those facts or turn a heuristic interval into a guarantee.
    """
    if type(truth_defined_guaranteed) is not bool:
        raise ValueError('Explicit boolean definedness guarantee required')
    maximum = exact_nonnegative(domain_upper)
    def abstain(reason, bounds=None):
        return dict(accepted=False, answer=None, interval=bounds, allowable=None, reason=reason)
    if interval is None:
        return abstain('no_feasible_region')
    if not isinstance(interval, (tuple, list)) or len(interval) != 2:
        raise ValueError('Two exact truth endpoints required')
    lower, upper = map(exact_nonnegative, interval)
    bounds = (lower, upper)
    if lower > upper:
        return abstain('inconsistent_interval', bounds)
    if upper > maximum:
        return abstain('interval_outside_public_domain', bounds)
    if not truth_defined_guaranteed:
        return abstain('undefined_or_uncertain_truth', bounds)
    a = max(Fraction(0), upper-HALF*max(upper, 1))
    b = min(maximum, lower+HALF*max(lower, 1))
    if a > b:
        return abstain('no_certified_answer', bounds)
    midpoint = (lower+upper)*HALF
    answer = min(max(midpoint, a), b)
    return dict(accepted=True, answer=answer, interval=bounds, allowable=(a, b),
                reason='midpoint_preserved' if answer == midpoint else 'midpoint_projected')


def worst_absolute_error(answer, interval):
    """Native-unit worst error over a closed nonnegative truth interval."""
    answer = exact_nonnegative(answer)
    if not isinstance(interval, (tuple, list)) or len(interval) != 2:
        raise ValueError('Two exact truth endpoints required')
    lower, upper = map(exact_nonnegative, interval)
    if lower > upper:
        raise ValueError('Ordered truth interval required')
    return max(abs(answer-lower), abs(answer-upper))
