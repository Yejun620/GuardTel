"""GuardTel combined gate (contract §8).

fit_* run offline on calibration labels; apply/decide run in serving and use only
a feature vector and a JSON-serialisable parameter dict (no scikit-learn, no oracle).
Score convention: higher = riskier; ANSWER iff answerable and score <= t*.
"""
import math

from .features import FEATURE_NAMES

I_SUPPORT = FEATURE_NAMES.index('log_support')
I_D = {'d_seed': FEATURE_NAMES.index('log_d_seed'), 'd_all': FEATURE_NAMES.index('log_d_all')}


def fit_g1(X, y, C):
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    X, y = np.asarray(X, float), np.asarray(y, int)
    mean, sd = X.mean(axis=0), X.std(axis=0)
    sd[sd == 0] = 1.0
    model = LogisticRegression(C=C, penalty='l2', solver='lbfgs', max_iter=10000)
    model.fit((X - mean) / sd, y)
    return {'family': 'G1', 'C': C, 'feature_names': FEATURE_NAMES, 'mean': mean.tolist(), 'sd': sd.tolist(),
            'coef': model.coef_[0].tolist(), 'intercept': float(model.intercept_[0])}


def fit_g2(disagreement, lam):
    return {'family': 'G2', 'disagreement': disagreement, 'lambda': lam, 'feature_names': FEATURE_NAMES}


def apply(params, x):
    """Risk score for one feature vector."""
    if params['family'] == 'G1':
        z = params['intercept'] + sum(c * (v - m) / s for c, v, m, s in
                                      zip(params['coef'], x, params['mean'], params['sd']))
        return z  # log-odds of a serious error
    if params['family'] == 'G2':
        return -x[I_SUPPORT] + params['lambda'] * x[I_D[params['disagreement']]]
    raise ValueError('Unknown gate family')


def probability(params, x):
    if params['family'] != 'G1':
        return None
    z = apply(params, x)
    return 1 / (1 + math.exp(-z)) if z > -700 else 0.0


def decide(params, threshold, signal):
    """Serving decision with a reason string for the log/dashboard."""
    if not signal['answerable']:
        return {'decision': 'ABSTAIN', 'score': math.inf,
                'reason': 'no synthetic rows qualify; the mean is undefined'}
    s = apply(params, signal['features'])
    if s <= threshold:
        return {'decision': 'ANSWER', 'score': s, 'reason': 'risk score below the frozen threshold'}
    return {'decision': 'ABSTAIN', 'score': s, 'reason': 'risk score above the frozen threshold'}
