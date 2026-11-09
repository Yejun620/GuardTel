"""Pure synthetic-feature scoring; no label, file, fitting or generator access."""
import math

from .gate_features import validate_feature
from .query_spec import validate_query
from .saved_zero_consensus import validate_auxiliary

VERSION = 'synthetic_reliability_score_v1'
FUNCTIONS = ('count', 'sum', 'mean')
FEATURES = (
    'log_primary_total', 'log_primary_min', 'log_relative_se', 'se_missing',
    'primary_zero', 'log_aux_min', 'log_aux_max', 'log_support_range',
    'zero_disagreement', 'arity',
)


def vector(query, primary, auxiliary):
    validate_query(query)
    validate_feature(primary)
    validate_auxiliary(auxiliary)
    if query['id'] != primary['query_id'] or query['id'] != auxiliary['query_id']:
        raise ValueError('Query and synthetic feature identities differ')
    total = primary['support_total']
    aux = list(auxiliary['support_by_training_seed'].values())
    logs = [math.log1p(total * 20000 / primary['sample_rows'])]
    logs.extend(math.log1p(n) for n in aux)
    se = primary['relative_se']
    return [math.log1p(total), math.log1p(primary['support_min']),
            math.log1p(se) if se is not None else 0.0, float(se is None),
            float(total == 0), math.log1p(min(aux)), math.log1p(max(aux)),
            max(logs) - min(logs), float(total == 0 and max(aux) > 0),
            float(len(query['predicates']))]


def sigmoid(value):
    if value >= 0:
        return 1 / (1 + math.exp(-value))
    exp = math.exp(value)
    return exp / (1 + exp)


def validate_model(model):
    if (set(model) != {'version', 'features', 'mode', 'models'}
            or model['version'] != VERSION or model['features'] != list(FEATURES)
            or model['mode'] not in ('pooled', 'per_aggregate')):
        raise ValueError('Wrong reliability model schema')
    expected = {'pooled'} if model['mode'] == 'pooled' else set(FUNCTIONS)
    if set(model['models']) != expected:
        raise ValueError('Missing reliability aggregate model')
    for fitted in model['models'].values():
        if set(fitted) != {'center', 'scale', 'weights', 'intercept'}:
            raise ValueError('Unexpected model fields; labels forbidden')
        for key in ('center', 'scale', 'weights'):
            if not isinstance(fitted[key], list) or len(fitted[key]) != len(FEATURES):
                raise ValueError('Wrong parameter dimension')
        numbers = [fitted['intercept'], *fitted['center'], *fitted['scale'], *fitted['weights']]
        if any(type(n) not in (int, float) or not math.isfinite(n) for n in numbers):
            raise ValueError('Nonfinite reliability model')
        if any(n <= 0 for n in fitted['scale']):
            raise ValueError('Nonpositive feature scale')
    return model


def score(query, primary, auxiliary, model):
    validate_model(model)
    values = vector(query, primary, auxiliary)
    if not primary['defined']:
        return None
    key = 'pooled' if model['mode'] == 'pooled' else query['aggregate']['function']
    fitted = model['models'][key]
    linear = fitted['intercept'] + sum(
        w * (value - center) / scale for value, center, scale, w in
        zip(values, fitted['center'], fitted['scale'], fitted['weights']))
    return sigmoid(linear)


def decide_score(query, primary, auxiliary, model, thresholds):
    if set(thresholds) != set(FUNCTIONS) or any(
            type(t) not in (int, float) or not math.isfinite(t) or not 0 <= t <= 1
            for t in thresholds.values()):
        raise ValueError('Three bounded aggregate thresholds required')
    risk = score(query, primary, auxiliary, model)
    if risk is None:
        return dict(answer=False, reason='undefined_estimate', score=None, estimate=None)
    accepted = risk <= thresholds[query['aggregate']['function']]
    return dict(answer=accepted, reason='accepted' if accepted else 'reliability_score',
                score=risk, estimate=primary['estimate'] if accepted else None)
