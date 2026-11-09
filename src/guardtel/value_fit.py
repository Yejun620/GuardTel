"""Offline calibration-only fitting and grouped selection for value features."""
import math
import statistics

from .calibration import index_inputs,metrics
from .query_spec import canonical
from .reliability_score import FUNCTIONS,sigmoid,decide_score as baseline_decide
from .saved_zero_consensus import index_auxiliary
from .value_features import index_value_features
from .value_score import features_for,vector,validate_model,score,VERSION

MODES=('disagreement','concentration','combined')


def grouped_folds(queries,n_folds=5):
    if type(n_folds) is not int or n_folds<2:raise ValueError('At least two family folds required')
    ids={q['id'] for q in queries}
    if len(ids)!=len(queries):raise ValueError('Duplicate calibration identity')
    families=sorted({tuple(sorted(p['column'] for p in q['predicates'])) for q in queries})
    if len(families)<n_folds:raise ValueError('Insufficient distinct predicate families')
    assignment={fields:index%n_folds for index,fields in enumerate(families)}
    return {q['id']:assignment[tuple(sorted(p['column'] for p in q['predicates']))] for q in queries}


def fit_component(vectors,labels,config):
    if not vectors or len(vectors)!=len(labels) or any(type(y) is not int or y not in (0,1) for y in labels):
        raise ValueError('Nonempty aligned binary fit inputs required')
    dimension=len(vectors[0]);n=len(vectors)
    if not dimension or any(len(x)!=dimension or any(not math.isfinite(v) for v in x) for x in vectors):
        raise ValueError('Finite equal-dimensional fit vectors required')
    if (config['l2_penalty']!=.1 or config['gradient_steps']!=2000 or config['learning_rate']!=.2):
        raise ValueError('Use the frozen optimizer without hyperparameter search')
    center=[statistics.mean(v[j] for v in vectors) for j in range(dimension)]
    scale=[statistics.pstdev(v[j] for v in vectors) or 1.0 for j in range(dimension)]
    x=[[(v[j]-center[j])/scale[j] for j in range(dimension)] for v in vectors]
    weights=[0.0]*dimension;intercept=0.0
    def gradient():
        residual=[sigmoid(intercept+sum(w*v for w,v in zip(weights,row)))-y for row,y in zip(x,labels)]
        return sum(residual)/n,[sum(r*row[j] for r,row in zip(residual,x))/n+config['l2_penalty']*weights[j] for j in range(dimension)]
    for _ in range(config['gradient_steps']):
        gi,gw=gradient();intercept-=config['learning_rate']*gi
        weights=[w-config['learning_rate']*g for w,g in zip(weights,gw)]
    gi,gw=gradient()
    loss=statistics.mean(max(z,0)-y*z+math.log1p(math.exp(-abs(z)))
                         for row,y in zip(x,labels) for z in [intercept+sum(w*v for w,v in zip(weights,row))])
    return (dict(center=center,scale=scale,weights=weights,intercept=intercept),
            dict(training_queries=n,serious_labels=sum(labels),
                 objective=loss+config['l2_penalty']*sum(w*w for w in weights)/2,
                 gradient_l2=math.sqrt(gi*gi+sum(g*g for g in gw))))


def fit_mode(queries,features,auxiliary,value_features,labels,config,*,mode,role='calibration'):
    if role!='calibration':raise ValueError('Only calibration labels may fit value reliability')
    if mode not in MODES:raise ValueError('Unknown value-feature mode')
    f,truth=index_inputs(queries,features,labels);aux=index_auxiliary(auxiliary,f);values=index_value_features(value_features,f)
    fitted={};diagnostics={}
    for fn in FUNCTIONS:
        selected=sorted((q for q in queries if q['aggregate']['function']==fn and f[q['id']]['defined']),key=canonical)
        vectors=[vector(q,f[q['id']],aux[q['id']],values[q['id']],mode) for q in selected]
        y=[int(not truth[q['id']]['truth_defined'] or abs(f[q['id']]['estimate']-truth[q['id']]['truth'])/max(abs(truth[q['id']]['truth']),1)>.5) for q in selected]
        fitted[fn],diagnostics[fn]=fit_component(vectors,y,config)
    model=validate_model(dict(version=VERSION,features=list(features_for(mode)),mode=mode,models=fitted))
    return model,diagnostics


def select_mode(queries,features,auxiliary,value_features,labels,config,baseline_rule,*,role='calibration'):
    if role!='calibration':raise ValueError('Only calibration labels may select a feature mode')
    f,truth=index_inputs(queries,features,labels);aux=index_auxiliary(auxiliary,f);values=index_value_features(value_features,f)
    folds=grouped_folds(queries,config['cv_folds'])
    quotas={fn:sum(q['aggregate']['function']==fn and baseline_decide(q,f[q['id']],aux[q['id']],baseline_rule['model'],baseline_rule['thresholds'])['answer'] for q in queries) for fn in FUNCTIONS}
    result={};details={}
    for mode in MODES:
        scores={};fit_details={}
        for fold in range(config['cv_folds']):
            train=[q for q in queries if folds[q['id']]!=fold];test=[q for q in queries if folds[q['id']]==fold]
            ids={q['id'] for q in train}
            model,diagnostic=fit_mode(train,[f[i] for i in ids],[aux[i] for i in ids],[values[i] for i in ids],
                                      [truth[i] for i in ids],config,mode=mode,role='calibration')
            fit_details[str(fold)]=diagnostic
            scores.update({q['id']:score(q,f[q['id']],aux[q['id']],values[q['id']],model) for q in test})
        accepted=[]
        for fn in FUNCTIONS:
            group=[q for q in queries if q['aggregate']['function']==fn and f[q['id']]['defined']]
            ordered=sorted(group,key=lambda q:(scores[q['id']],canonical(q)))
            accepted.extend(q['id'] for q in ordered[:quotas[fn]])
        result[mode]=metrics(queries,features,labels,accepted,20000)
        details[mode]=dict(scores=scores,answer_set=sorted(accepted),fold_fits=fit_details)
    selected=min(MODES,key=lambda mode:(result[mode]['serious_answered'],MODES.index(mode)))
    fold_summary={str(fold):dict(queries=sum(v==fold for v in folds.values()),
                   families=len({tuple(sorted(p['column'] for p in q['predicates'])) for q in queries if folds[q['id']]==fold}),
                   defined_by_aggregate={fn:sum(q['aggregate']['function']==fn and f[q['id']]['defined'] and folds[q['id']]==fold for q in queries) for fn in FUNCTIONS}) for fold in range(config['cv_folds'])}
    return (dict(selected_mode=selected,oof_metrics_by_mode=result,quotas=quotas,fold_summary=fold_summary,
                 selection_role='calibration',selection_rule='minimum_oof_serious_count_then_fixed_mode_order',mode_order=list(MODES)),
            dict(fold_assignment=folds,modes=details))
