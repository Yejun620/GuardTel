"""Policy scores (contract §7). Higher score = riskier = abstain first. Serving-safe."""
import math

SIMPLE_BASELINES = ('support_only', 'variance_only', 'disagreement_seed', 'disagreement_all')


def score(policy, signal):
    if policy == 'support_only':
        return -math.log10(1 + signal['support'])
    if policy == 'variance_only':
        return signal['s_var']
    if policy == 'disagreement_seed':
        return signal['d_seed']
    if policy == 'disagreement_all':
        return signal['d_all']
    if policy == 'answer_all':
        return 0.0
    raise ValueError('Unknown policy: ' + policy)


def finite(x, cap=1e300):
    """Rank-preserving replacement of +inf for numeric routines."""
    return cap if x == math.inf else x
