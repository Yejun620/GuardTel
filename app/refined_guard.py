"""Interval repair and rejection for retained-only COUNT/SUM decisions.

Projection cannot increase absolute error if truth lies inside the supplied
outer interval. It does not certify every projected answer as within tolerance.
"""
from fractions import Fraction
import math


METHODS = ('summary', 'g2_fallback', 'projected_g2', 'veto_g2', 'calibrated_projection')


def project(point, interval):
    if point is None:
        return None
    lower, upper = interval
    if lower < 0 or upper < lower or not math.isfinite(point):
        raise ValueError('Finite point and ordered nonnegative interval required')
    return min(max(point, lower), upper)


def veto(point, interval, relative, absolute):
    """Reject only points unacceptable for every truth in the outer interval."""
    if point is None:
        return None
    lower, upper = interval
    if lower < 0 or upper < lower or not math.isfinite(point):
        raise ValueError('Invalid interval or point')
    rel, floor = Fraction(str(relative)), Fraction(str(absolute))
    if not 0 <= rel < 1 or floor < 0:
        raise ValueError('Invalid error tolerance')
    lo = lower-max(rel*lower, floor)
    hi = upper+max(rel*upper, floor)
    return point if lo <= Fraction(str(point)) <= hi else None


def decisions(feature, summary, contract, cutoff=None):
    if summary['estimate'] is not None:
        return {name:summary['estimate'] for name in METHODS}
    query = feature['query']
    function = query['aggregate']['function']
    key = 'count' if function=='count' else 'sum:IN_BYTES'
    original = feature['model_estimate'] if feature['g2_decision']=='ANSWER' else None
    candidate = feature['model_estimate'] if cutoff is not None and feature['g2_score']<=cutoff else None
    return dict(summary=None, g2_fallback=original,
                projected_g2=project(original,summary['interval']),
                veto_g2=veto(original,summary['interval'],contract['serious_error']['tau_rel'],
                             contract['serious_error']['tau_abs'][key]),
                calibrated_projection=project(candidate,summary['interval']))


def record(feature, summary, contract, cutoff, method, versions):
    if method not in METHODS:
        raise ValueError('Unknown refinement method')
    point = decisions(feature,summary,contract,cutoff)[method]
    certified = summary['estimate'] is not None
    source = ('joint_summary' if certified else 'interval_repaired_generated_samples'
              if method in ('projected_g2','calibrated_projection') else 'generated_samples') if point is not None else None
    return dict(schema_version='guardtel-refinement-v1', query=feature['query'], estimate=point,
                decision=('SUMMARY' if certified else 'ANSWER') if point is not None else 'ABSTAIN',
                source=source, method=method, versions=versions, experimental=True,
                uncertainty=dict(interval=list(summary['interval']) if certified else None,
                                 exact=bool(summary['exact']) if certified else None,
                                 within_tolerance_for_all_interval_values=certified),
                evidence=dict(summary_interval=list(summary['interval']), g2_score=feature['g2_score'],
                              gate_threshold=cutoff if method=='calibrated_projection' else feature['g2_threshold']),
                reason='summary_interval_passed' if certified else 'model_policy_accepted' if point is not None else 'policy_abstained',
                privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False)
