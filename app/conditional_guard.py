"""Serving-safe scores for repaired estimates; JSON coefficients only."""
import math
import numpy as np
from app.refined_guard import project

METHODS=('g2','interval_width','postrepair_logit')


def features(row,contract):
    q=row['query'];fn=q['aggregate']['function'];floor=contract['serious_error']['tau_abs']['count' if fn=='count' else 'sum:IN_BYTES']
    lo,hi=row['summary']['interval'];p=project(row['model_estimate'],[lo,hi]);raw=row['model_estimate']
    signal=row.get('signals',{});tol=floor+contract['serious_error']['tau_rel']*abs(p)
    return np.asarray([row['g2_score'],math.log1p(signal.get('support',0)),math.log1p(signal.get('seed_disagreement',0)),
        math.log1p((hi-lo)/max(1,floor)),math.log1p(abs(raw-p)/max(1,tol)),
        (p-lo)/max(1,hi-lo),math.log1p(lo/max(1,floor)),math.log1p(hi/max(1,floor)),
        len(q.get('predicates',[])),int(any(a['column']=='IN_BYTES' for a in q.get('predicates',[])))],dtype=float)


def score(row,contract,method,model=None):
    if method=='g2':return float(row['g2_score'])
    x=features(row,contract)
    if method=='interval_width':return float(x[3])
    if method!='postrepair_logit' or model is None:raise ValueError('Unknown score or missing risk model')
    if model.get('constant') is not None:return model['constant']
    z=(x-np.asarray(model['mean']))/np.asarray(model['scale'])
    v=float(z@np.asarray(model['coef'])+model['intercept'])
    return 1/(1+math.exp(-min(40,max(-40,v))))


def answer(row,contract,method,cutoff,model=None):
    if row['summary']['estimate'] is not None:return row['summary']['estimate']
    if cutoff is None:return None
    return project(row['model_estimate'],row['summary']['interval']) if score(row,contract,method,model)<=cutoff else None
