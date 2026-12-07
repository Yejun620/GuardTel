"""Offline grouped OOF training and one-shot calibration of frozen cutoffs."""
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from scripts.fit_refinement_gate import upper_bound


def train(x,y):
    x=np.asarray(x);y=np.asarray(y)
    mean=x.mean(axis=0);scale=x.std(axis=0);scale[scale<1e-10]=1
    if len(np.unique(y))<2:
        return dict(mean=mean.tolist(),scale=scale.tolist(),coef=[0.]*x.shape[1],intercept=0,
                    constant=float((y.sum()+1)/(len(y)+2)))
    estimator=LogisticRegression(C=1.,class_weight='balanced',max_iter=1000,random_state=20261127)
    estimator.fit((x-mean)/scale,y)
    return dict(mean=mean.tolist(),scale=scale.tolist(),coef=estimator.coef_[0].tolist(),
                intercept=float(estimator.intercept_[0]),constant=None)


def probabilities(x,model):
    x=np.asarray(x)
    if model['constant'] is not None:return np.full(len(x),model['constant'])
    v=((x-model['mean'])/model['scale'])@np.asarray(model['coef'])+model['intercept']
    return 1/(1+np.exp(-np.clip(v,-40,40)))


def grouped_oof(x,y,groups):
    x=np.asarray(x);y=np.asarray(y);groups=np.asarray(groups)
    prediction=np.empty(len(y));splits=min(5,len(np.unique(groups)))
    if splits<2:raise ValueError('Independent tuning clusters required')
    for train_ids,test_ids in GroupKFold(splits).split(x,y,groups):
        prediction[test_ids]=probabilities(x[test_ids],train(x[train_ids],y[train_ids]))
    return train(x,y),prediction


def choose_cutoff(scores,errors,minimum=32,target=.05):
    scores=np.asarray(scores);errors=np.asarray(errors,dtype=bool)
    if len(scores)!=len(errors) or not len(scores):return dict(threshold=None,tuning_accepted=0)
    candidates=sorted(set(float(v) for v in np.quantile(scores,np.arange(.05,1.001,.05),method='inverted_cdf')))
    valid=[]
    for cutoff in candidates:
        mask=scores<=cutoff;n=int(mask.sum());k=int(errors[mask].sum())
        if n>=minimum and k/n<=target:valid.append((n,-cutoff,k))
    if not valid:return dict(threshold=None,tuning_accepted=0)
    n,negative,k=max(valid)
    return dict(threshold=-negative,tuning_accepted=n,tuning_errors=k)


def check_fixed(cutoff,scores,errors,family_size=54):
    if cutoff is None:return dict(threshold=None,accepted=0,errors=0,upper=1.,passed=False,reason='No tuning-qualified candidate')
    values=[e for s,e in zip(scores,errors) if s<=cutoff];n,k=len(values),sum(values)
    bound=upper_bound(k,n,.05/family_size)
    passed=bool(n>=32 and k/n<=.05 and bound<=.10)
    return dict(threshold=cutoff if passed else None,candidate=cutoff,accepted=n,errors=k,upper=bound,passed=passed,
                reason='Passed' if passed else 'Insufficient calibration support or error evidence')
