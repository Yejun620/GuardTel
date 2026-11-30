"""Verbatim selected functions from Bilol saved_zero_consensus.py.

Original I/O and calibration-only dependencies are excluded. The inherited
43/44 keys are canonical auxiliary slots; the adapter records actual peer IDs.
"""
from .gate_features import validate_feature
from .gating import decide
BASE_POLICY=dict(name='combined',min_support=0,max_relative_se=.02)
SEEDS=('43','44')

def validate_auxiliary(feature):
    if set(feature) != {'query_id', 'support_by_training_seed'}:
        raise ValueError('Unexpected auxiliary feature fields; oracle inputs forbidden')
    if not isinstance(feature['query_id'], str) or not feature['query_id']:
        raise ValueError('Missing auxiliary query identity')
    support = feature['support_by_training_seed']
    if (not isinstance(support, dict) or set(support) != set(SEEDS)
            or any(type(v) is not int or not 0 <= v <= 20000 for v in support.values())):
        raise ValueError('Two bounded saved-output support counts required')
    return feature


def decide_consensus(primary, auxiliary):
    validate_feature(primary); validate_auxiliary(auxiliary)
    if primary['query_id'] != auxiliary['query_id']:
        raise ValueError('Primary and auxiliary query identities differ')
    baseline = decide(primary, BASE_POLICY)
    if (baseline['answer'] and primary['support_total'] == 0
            and any(auxiliary['support_by_training_seed'].values())):
        return dict(answer=False, reason='saved_output_support_disagreement')
    return baseline
