"""Synthetic-value extensions of the old score; no fitting, records or file access."""
import math

from .gate_features import validate_feature
from .query_spec import validate_query
from .reliability_score import FEATURES as BASE_FEATURES, FUNCTIONS, sigmoid, vector as base_vector
from .saved_zero_consensus import validate_auxiliary
from .value_features import validate_value_feature

VERSION = 'synthetic_value_reliability_v1'
MODES = ('disagreement', 'concentration', 'combined')
DISAGREEMENT = ('log_estimate_range', 'primary_aux_log_gap_max', 'aux_undefined_fraction')
CONCENTRATION = ('log_effective_contributors', 'maximum_share', 'concentration_missing')


def features_for(mode):
    if mode not in MODES:
        raise ValueError('Unknown value-feature mode')
    return (BASE_FEATURES
            + (DISAGREEMENT if mode in ('disagreement', 'combined') else ())
            + (CONCENTRATION if mode in ('concentration', 'combined') else ()))


def vector(query, primary, auxiliary, value_feature, mode):
    validate_query(query); validate_feature(primary); validate_auxiliary(auxiliary)
    validate_value_feature(value_feature)
    if len({query['id'], primary['query_id'], auxiliary['query_id'], value_feature['query_id']}) != 1:
        raise ValueError('Query and synthetic-value identities differ')
    values = base_vector(query, primary, auxiliary)
    features_for(mode)
    function = query['aggregate']['function']
    concentration = value_feature['primary_concentration']
    estimates = value_feature['auxiliary_estimates_by_training_seed']
    if concentration['applicable'] != (function != 'count'):
        raise ValueError('Value concentration applicability differs from aggregate')
    if function != 'count':
        positive = primary['defined'] and primary['estimate'] > 0
        if concentration['positive_total'] != positive:
            raise ValueError('Primary estimate and contribution-total flags differ')
        if positive and concentration['effective_contributors'] > primary['support_total'] + 1e-8:
            raise ValueError('Effective contributors exceed primary synthetic support')
    for seed, estimate in estimates.items():
        if function == 'mean':
            if (estimate is None) != (auxiliary['support_by_training_seed'][seed] == 0):
                raise ValueError('Auxiliary MEAN definedness differs from synthetic support')
        elif estimate is None:
            raise ValueError('COUNT/SUM auxiliary estimates must be defined')
    if function == 'count':
        disagreement = [0.0] * len(DISAGREEMENT)
        contributed = [0.0] * len(CONCENTRATION)
    else:
        present = [math.log1p(value) for value in (primary['estimate'], *estimates.values()) if value is not None]
        primary_log = math.log1p(primary['estimate']) if primary['defined'] else None
        gaps = [abs(math.log1p(value) - primary_log) for value in estimates.values()
                if value is not None and primary_log is not None]
        disagreement = [max(present)-min(present) if present else 0.0,
                        max(gaps) if gaps else 0.0,
                        sum(value is None for value in estimates.values()) / 2]
        contributed = [math.log1p(concentration['effective_contributors']) if concentration['positive_total'] else 0.0,
                       concentration['maximum_share'] if concentration['positive_total'] else 0.0,
                       float(not concentration['positive_total'])]
    if mode in ('disagreement', 'combined'):
        values.extend(disagreement)
    if mode in ('concentration', 'combined'):
        values.extend(contributed)
    return values


def validate_model(model):
    if (not isinstance(model, dict) or set(model) != {'version', 'features', 'mode', 'models'}
            or model['version'] != VERSION or model['mode'] not in MODES
            or model['features'] != list(features_for(model['mode'])) or set(model['models']) != set(FUNCTIONS)):
        raise ValueError('Wrong synthetic-value model schema')
    size = len(model['features'])
    for fitted in model['models'].values():
        if not isinstance(fitted, dict) or set(fitted) != {'center', 'scale', 'weights', 'intercept'}:
            raise ValueError('Unexpected model parameters; labels forbidden')
        for key in ('center', 'scale', 'weights'):
            if not isinstance(fitted[key], list) or len(fitted[key]) != size:
                raise ValueError('Wrong value-score parameter dimension')
        numbers = [fitted['intercept'], *fitted['center'], *fitted['scale'], *fitted['weights']]
        if any(type(value) not in (int, float) or not math.isfinite(value) for value in numbers):
            raise ValueError('Nonfinite value-score parameters')
        if any(value <= 0 for value in fitted['scale']):
            raise ValueError('Nonpositive value-score scale')
    return model


def score(query, primary, auxiliary, value_feature, model):
    validate_model(model)
    values = vector(query, primary, auxiliary, value_feature, model['mode'])
    if not primary['defined']:
        return None
    fitted = model['models'][query['aggregate']['function']]
    linear = fitted['intercept'] + sum(
        weight * (value - center) / scale
        for value, center, scale, weight in zip(values, fitted['center'], fitted['scale'], fitted['weights']))
    return sigmoid(linear)


def decide_score(query, primary, auxiliary, value_feature, model, thresholds):
    if (not isinstance(thresholds, dict) or set(thresholds) != set(FUNCTIONS)
            or any(type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1
                   for value in thresholds.values())):
        raise ValueError('Three finite bounded aggregate thresholds required')
    risk = score(query, primary, auxiliary, value_feature, model)
    if risk is None:
        return dict(answer=False, reason='undefined_estimate', score=None, estimate=None)
    accepted = risk <= thresholds[query['aggregate']['function']]
    return dict(answer=accepted, reason='accepted' if accepted else 'value_reliability_score',
                score=risk, estimate=primary['estimate'] if accepted else None)
