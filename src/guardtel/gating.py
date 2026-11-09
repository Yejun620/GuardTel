"""Serving decisions depend solely on validated synthetic features and a policy."""
from .gate_features import validate_feature

POLICIES=('answer_all','support_only','variance_only','combined')


def decide(feature,policy):
    validate_feature(feature)
    if set(policy)!={'name','min_support','max_relative_se'} or policy['name'] not in POLICIES:
        raise ValueError('Invalid gate policy schema')
    support=policy['min_support'];uncertainty=policy['max_relative_se']
    if type(support) is not int or support<0:raise ValueError('Invalid support threshold')
    if uncertainty is not None:
        import math
        if type(uncertainty) not in (int,float) or not math.isfinite(uncertainty) or uncertainty<0:raise ValueError('Invalid uncertainty threshold')
    if not feature['defined']:return dict(answer=False,reason='undefined_estimate')
    name=policy['name']
    if name in ('support_only','combined') and feature['support_min']<support:
        return dict(answer=False,reason='synthetic_support')
    if name in ('variance_only','combined'):
        if feature['relative_se'] is None:return dict(answer=False,reason='undefined_sampling_uncertainty')
        if uncertainty is not None and feature['relative_se']>uncertainty:return dict(answer=False,reason='sampling_uncertainty')
    return dict(answer=True,reason='accepted')


def ranking(feature,name,combined_policy=None):
    validate_feature(feature)
    if name=='support_only':return -feature['support_min']
    se=feature['relative_se']
    if name=='variance_only':return float('inf') if se is None else se
    if name!='combined':raise ValueError('Only feature-based quota rankings are supported')
    if se is None:return float('inf')
    if combined_policy is None:return max(1/(feature['support_min']+1),se)
    tolerance=combined_policy['max_relative_se']
    return max(combined_policy['min_support']/max(feature['support_min'],1),
               se/max(tolerance,1e-12) if tolerance is not None else 0)
