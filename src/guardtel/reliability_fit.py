"""Offline fixed-design fitting, separate from synthetic-only scoring."""
import math
import statistics

from .calibration import index_inputs
from .reliability_score import FEATURES, FUNCTIONS, VERSION, sigmoid, vector, validate_model
from .saved_zero_consensus import index_auxiliary


def fit_logistic(vectors, labels, config):
    if not vectors or len(vectors) != len(labels) or any(y not in (0, 1) for y in labels):
        raise ValueError('Nonempty aligned binary training inputs required')
    n = len(vectors)
    center = [statistics.mean(v[j] for v in vectors) for j in range(len(FEATURES))]
    scale = [statistics.pstdev(v[j] for v in vectors) or 1.0 for j in range(len(FEATURES))]
    x = [[(v[j] - center[j]) / scale[j] for j in range(len(FEATURES))] for v in vectors]
    weights = [0.0] * len(FEATURES)
    intercept = 0.0

    def gradient():
        residuals = [sigmoid(intercept + sum(w * v for w, v in zip(weights, row))) - y
                     for row, y in zip(x, labels)]
        return (sum(residuals) / n,
                [sum(r * row[j] for r, row in zip(residuals, x)) / n
                 + config['l2_penalty'] * weights[j] for j in range(len(FEATURES))])

    for _ in range(config['gradient_steps']):
        gi, gw = gradient()
        intercept -= config['learning_rate'] * gi
        weights = [w - config['learning_rate'] * g for w, g in zip(weights, gw)]
    gi, gw = gradient()
    loss = statistics.mean(max(z, 0) - y * z + math.log1p(math.exp(-abs(z)))
                           for row, y in zip(x, labels)
                           for z in [intercept + sum(w * v for w, v in zip(weights, row))])
    return (dict(center=center, scale=scale, weights=weights, intercept=intercept),
            dict(training_queries=n, serious_labels=sum(labels),
                 objective=loss + config['l2_penalty'] * sum(w*w for w in weights)/2,
                 gradient_l2=math.sqrt(gi*gi + sum(g*g for g in gw))))


def fit_models(queries, features, auxiliary, labels, config, *, role):
    if role != 'calibration':
        raise ValueError('Only calibration labels may fit a reliability score')
    f, truth = index_inputs(queries, features, labels)
    aux = index_auxiliary(auxiliary, f)
    rows = [(q['aggregate']['function'], vector(q, f[q['id']], aux[q['id']]),
             int(not truth[q['id']]['truth_defined'] or
                 abs(f[q['id']]['estimate'] - truth[q['id']]['truth']) /
                 max(abs(truth[q['id']]['truth']), 1) > .5))
            for q in queries if f[q['id']]['defined']]
    models, diagnostics = {}, {}
    for mode in ('per_aggregate', 'pooled'):
        fitted, detail = {}, {}
        for key in FUNCTIONS if mode == 'per_aggregate' else ('pooled',):
            selected = [(x, y) for fn, x, y in rows if key == 'pooled' or fn == key]
            fitted[key], detail[key] = fit_logistic([r[0] for r in selected], [r[1] for r in selected], config)
        models[mode] = validate_model(dict(version=VERSION, features=list(FEATURES), mode=mode, models=fitted))
        diagnostics[mode] = detail
    return models, diagnostics
