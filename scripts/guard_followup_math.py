"""Offline ranking diagnostics with inclusive ties and clustered resampling."""
import numpy as np
from scipy.stats import hypergeom


def auc(scores,errors,weights=None):
    scores=np.asarray(scores,dtype=float);errors=np.asarray(errors,dtype=bool)
    weights=np.ones(len(scores)) if weights is None else np.asarray(weights,dtype=float)
    if not len(scores):return None
    order=np.argsort(scores,kind='stable');s=scores[order];e=errors[order];w=weights[order]
    first=np.r_[0,np.flatnonzero(s[1:]!=s[:-1])+1]
    positive=np.add.reduceat(w*e,first);negative=np.add.reduceat(w*(~e),first)
    p,n=positive.sum(),negative.sum()
    if not p or not n:return None
    return float(np.sum(positive*(np.cumsum(negative)-negative+.5*negative))/(p*n))


def auc_interval(scores,errors,groups,seed=2026112801,repeats=500):
    unique,inverse=np.unique(groups,return_inverse=True);rng=np.random.default_rng(seed);values=[]
    for _ in range(repeats):
        weights=rng.multinomial(len(unique),np.full(len(unique),1/len(unique)))[inverse]
        value=auc(scores,errors,weights)
        if value is not None:values.append(value)
    return dict(auc=auc(scores,errors),bootstrap_95=[float(v) for v in np.quantile(values,[.025,.975])] if values else None,
                bootstrap_repeats=repeats,defined_replicates=len(values),query_clusters=len(unique))


def risk_curve(scores,errors):
    scores=np.asarray(scores,dtype=float);errors=np.asarray(errors,dtype=bool);n=len(scores)
    if not n:return []
    order=np.argsort(scores,kind='stable');s=scores[order];e=errors[order]
    ends=np.r_[np.flatnonzero(s[1:]!=s[:-1])+1,n];bad=np.cumsum(e);good=n-int(errors.sum())
    return [dict(threshold=float(s[k-1]),accepted=int(k),coverage=k/n,serious_errors=int(bad[k-1]),
        risk=float(bad[k-1]/k),acceptable_answers=int(k-bad[k-1]),
        random_expected_risk=float(errors.mean()),
        random_95_risk=[float(v/k) for v in hypergeom.ppf([.025,.975],n,int(errors.sum()),int(k))],
        hindsight_minimum_risk=max(0,int(k)-good)/int(k)) for k in ends]


def curve_at_budgets(curve,budgets=(.10,.25,.50,1.)):
    return {str(b):next((row for row in curve if row['coverage']>=b),curve[-1] if curve else None) for b in budgets}
