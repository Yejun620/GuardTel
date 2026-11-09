"""Calibrate to defined MEAN answers, leaving real rejection headroom."""
import copy
import math

from .calibration import index_inputs,metrics
from .query_spec import canonical
from .reliability_score import vector as base_vector,score as base_score
from .value_score import vector as value_vector,features_for,validate_model,VERSION
from .value_fit import grouped_folds,fit_component
from .value_protocol import indexed

ORDER=('baseline','disagreement','concentration','combined')


def cutoff_from_defined(scores,fraction=.5):
    if fraction!=.5:raise ValueError('The defined-answer fraction is frozen at50%')
    if len(scores)<2 or any(type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=1 for x in scores):
        raise ValueError('At least two finite defined-answer scores required')
    values=sorted(scores);quota=math.ceil(len(values)*fraction)
    if not 0<quota<len(values):raise ValueError('MEAN calibration requires acceptance and rejection headroom')
    boundary=values[quota];accepted=sum(x<boundary for x in values)
    return dict(value=boundary,comparison='strict_less',denominator='defined_estimates',fraction=fraction,
                defined_estimates=len(values),requested_quota=quota,calibration_accepted=accepted,
                calibration_rejected=len(values)-accepted,boundary_tie_group=sum(x==boundary for x in values),
                quota_shortfall_due_to_ties=quota-accepted,score_ranking_informative=len(set(values))>1)


def select(queries,features,auxiliary,value_features,labels,config,baseline_rule,old_oof,*,role='calibration'):
    if role!='calibration':raise ValueError('Only calibration labels may select MEAN features')
    f,t=index_inputs(queries,features,labels);_,a,v=indexed(queries,features,auxiliary,value_features)
    folds=grouped_folds(queries,5)
    if old_oof['fold_assignment']!=folds:raise ValueError('Existing value-feature folds differ')
    means=[q for q in queries if q['aggregate']['function']=='mean'];eligible=[q for q in means if f[q['id']]['defined']]
    if len(eligible)<2:raise ValueError('Insufficient defined MEAN calibration examples')
    quota=math.ceil(len(eligible)*.5)
    if quota>=len(eligible):raise ValueError('No MEAN rejection headroom')
    scores={mode:{} for mode in ORDER};baseline_diagnostics={}
    for fold in range(5):
        train=sorted((q for q in eligible if folds[q['id']]!=fold),key=canonical)
        xs=[base_vector(q,f[q['id']],a[q['id']]) for q in train]
        ys=[int(not t[q['id']]['truth_defined'] or abs(f[q['id']]['estimate']-t[q['id']]['truth'])/max(abs(t[q['id']]['truth']),1)>.5) for q in train]
        fitted,diagnostic=fit_component(xs,ys,config);baseline_diagnostics[str(fold)]=diagnostic
        model=copy.deepcopy(baseline_rule['model']);model['models']['mean']=fitted
        for q in means:
            if folds[q['id']]==fold:scores['baseline'][q['id']]=base_score(q,f[q['id']],a[q['id']],model)
    for mode in ORDER[1:]:
        existing=old_oof['modes'][mode]['scores']
        if set(existing)!=set(f):raise ValueError('Incomplete old out-of-fold score identities')
        scores[mode]={q['id']:existing[q['id']] for q in means}
    results={};details={}
    for mode in ORDER:
        for q in means:
            value=scores[mode][q['id']]
            if f[q['id']]['defined']!=(value is not None):raise ValueError('OOF score definedness drift')
            if value is not None and (type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=1):
                raise ValueError('Finite bounded OOF scores required')
        ordered=sorted(eligible,key=lambda q:(scores[mode][q['id']],canonical(q)))
        accepted=[q['id'] for q in ordered[:quota]];ids={q['id'] for q in means}
        m=metrics(means,[f[i] for i in ids],[t[i] for i in ids],accepted,20000)
        boundary=[q for q in eligible if scores[mode][q['id']]==scores[mode][ordered[quota-1]['id']]]
        results[mode]=dict(metrics=m,defined_estimates=len(eligible),accepted_defined=quota,
                          rejected_defined=len(eligible)-quota,defined_coverage=quota/len(eligible),
                          boundary_tie_group=len(boundary),boundary_selected=sum(q['id'] in accepted for q in boundary))
        details[mode]=dict(scores=scores[mode],answer_set=accepted)
    selected=min(ORDER,key=lambda mode:(results[mode]['metrics']['serious_answered'],ORDER.index(mode)))
    return (dict(selected_basis=selected,mode_order=list(ORDER),selection_role='calibration',
                 selection_criterion='minimum_mean_oof_serious_count_at_half_defined_then_simplest',
                 quota=quota,defined_means=len(eligible),all_mean_queries=len(means),oof=results),
            dict(modes=details,baseline_fold_diagnostics=baseline_diagnostics))


def fit_selected(queries,features,auxiliary,value_features,labels,config,baseline_rule,basis,*,role='calibration'):
    if role!='calibration':raise ValueError('Only calibration labels may fit the MEAN redesign')
    if basis not in ORDER:raise ValueError('Unknown MEAN feature basis')
    f,t=index_inputs(queries,features,labels);_,a,v=indexed(queries,features,auxiliary,value_features)
    means=sorted((q for q in queries if q['aggregate']['function']=='mean' and f[q['id']]['defined']),key=canonical)
    if basis=='baseline':
        model=copy.deepcopy(baseline_rule['model']);diagnostic={'source':'Unchanged original full-calibration MEAN component'}
    else:
        xs=[value_vector(q,f[q['id']],a[q['id']],v[q['id']],basis) for q in means]
        ys=[int(not t[q['id']]['truth_defined'] or abs(f[q['id']]['estimate']-t[q['id']]['truth'])/max(abs(t[q['id']]['truth']),1)>.5) for q in means]
        fitted,diagnostic=fit_component(xs,ys,config)
        extra=len(features_for(basis))-len(baseline_rule['model']['features'])
        parts={fn:dict(center=list(old['center'])+[0.0]*extra,scale=list(old['scale'])+[1.0]*extra,
                       weights=list(old['weights'])+[0.0]*extra,intercept=old['intercept'])
               for fn,old in baseline_rule['model']['models'].items()}
        parts['mean']=fitted;model=validate_model(dict(version=VERSION,features=list(features_for(basis)),mode=basis,models=parts))
    candidate=dict(basis=basis,model=model)
    from .mean_policy import risk
    scores=[risk(q,f[q['id']],a[q['id']],v[q['id']],candidate) for q in means]
    candidate['cutoff']=cutoff_from_defined(scores)
    control=dict(basis='baseline',model=copy.deepcopy(baseline_rule['model']))
    control['cutoff']=cutoff_from_defined([base_score(q,f[q['id']],a[q['id']],control['model']) for q in means])
    return candidate,control,diagnostic
