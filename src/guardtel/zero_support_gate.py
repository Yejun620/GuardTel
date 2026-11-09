"""Versioned serving ablation: add zero-support abstention to the fixed v1 gate."""
from copy import deepcopy

from .gate_policy import apply_saved_policy
from .gating import decide

RULE = 'zero_synthetic_support_abstention_v2'
BASE_KEY = 'combined;target=0.5'
BASE_POLICY = dict(name='combined', min_support=0, max_relative_se=.02)


def decide_zero_support(feature, policy):
    """Use synthetic features only; preserve every pre-existing abstention."""
    if policy != BASE_POLICY:
        raise ValueError('This ablation requires the unchanged recorded v1 policy')
    decision = decide(feature, policy)
    if decision['answer'] and feature['support_total'] == 0:
        return dict(answer=False, reason='zero_synthetic_support')
    return decision


def make_parameters(base_parameters):
    if base_parameters['policies'].get(BASE_KEY) != BASE_POLICY:
        raise ValueError('Recorded base policy changed or is unavailable')
    return dict(version=2, rule=RULE, base_policy_key=BASE_KEY,
                base_parameters=deepcopy(base_parameters))


def apply_zero_support_policy(payload, parameters):
    """Validate the original feature/model contract; never admit oracle fields."""
    if (set(parameters) != {'version', 'rule', 'base_policy_key', 'base_parameters'}
            or type(parameters['version']) is not int or parameters['version'] != 2
            or parameters['rule'] != RULE or parameters['base_policy_key'] != BASE_KEY):
        raise ValueError('Invalid zero-support gate version/schema')
    base = parameters['base_parameters']
    if base['policies'].get(BASE_KEY) != BASE_POLICY:
        raise ValueError('Recorded base policy changed or is unavailable')
    baseline = apply_saved_policy(payload, base, name='combined', target=.5)
    output = []
    for feature, original in zip(payload['features'], baseline):
        decision = decide_zero_support(feature, base['policies'][BASE_KEY])
        output.append(dict(query_id=original['query_id'], answer=decision['answer'],
                           reason=decision['reason'],
                           estimate=original['estimate'] if decision['answer'] else None))
    return output
