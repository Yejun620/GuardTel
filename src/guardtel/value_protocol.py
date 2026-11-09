"""Label-free thresholds, frozen answer sets and feature payload checks."""
import math
import copy

from .gate_features import validate_feature
from .query_spec import canonical
from .reliability_score import FUNCTIONS,decide_score as baseline_decide
from .saved_zero_consensus import index_auxiliary,decide_consensus
from .value_features import index_value_features
from .value_score import score,decide_score


def preserve_count_component(model,thresholds,baseline_rule):
    """New information targets SUM/MEAN; keep COUNT scores and decisions exact."""
    model=copy.deepcopy(model);thresholds=dict(thresholds)
    old=baseline_rule['model']['models']['count'];extra=len(model['features'])-len(old['weights'])
    if extra<0:raise ValueError('Value model cannot remove baseline features')
    model['models']['count']=dict(center=list(old['center'])+[0.0]*extra,
                                  scale=list(old['scale'])+[1.0]*extra,
                                  weights=list(old['weights'])+[0.0]*extra,intercept=old['intercept'])
    thresholds['count']=baseline_rule['thresholds']['count']
    return model,thresholds


def indexed(queries,features,auxiliary,value_features):
    f={row['query_id']:validate_feature(row) for row in features};ids={q['id'] for q in queries}
    if len(ids)!=len(queries) or len(f)!=len(features) or set(f)!=ids:raise ValueError('Incomplete or duplicate value-study features')
    return f,index_auxiliary(auxiliary,ids),index_value_features(value_features,ids)


def thresholds_from_calibration(queries,features,auxiliary,value_features,model,target=.5):
    if target!=.5:raise ValueError('Use the prespecified50% calibration threshold target')
    f,aux,values=indexed(queries,features,auxiliary,value_features);thresholds={}
    for fn in FUNCTIONS:
        group=[q for q in queries if q['aggregate']['function']==fn]
        scores=sorted(score(q,f[q['id']],aux[q['id']],values[q['id']],model) for q in group if f[q['id']]['defined'])
        if not scores:raise ValueError('Each aggregate needs defined calibration estimates')
        quota=min(math.ceil(target*len(group)),len(scores));thresholds[fn]=scores[quota-1]
    return thresholds


def freeze_decisions(queries,features,auxiliary,value_features,baseline_rule,model,thresholds):
    f,aux,values=indexed(queries,features,auxiliary,value_features)
    sets={name:[] for name in ('answer_all','consensus','baseline','candidate')};scores={}
    for query in queries:
        i=query['id'];scores[i]=score(query,f[i],aux[i],values[i],model)
        if f[i]['defined']:sets['answer_all'].append(i)
        if decide_consensus(f[i],aux[i])['answer']:sets['consensus'].append(i)
        if baseline_decide(query,f[i],aux[i],baseline_rule['model'],baseline_rule['thresholds'])['answer']:sets['baseline'].append(i)
        if decide_score(query,f[i],aux[i],values[i],model,thresholds)['answer']:sets['candidate'].append(i)
    matched=[];quotas={};ties={};baseline=set(sets['baseline'])
    for fn in FUNCTIONS:
        group=[q for q in queries if q['aggregate']['function']==fn and f[q['id']]['defined']]
        quota=sum(q['id'] in baseline for q in group);quotas[fn]=quota
        ordered=sorted(group,key=lambda q:(scores[q['id']],canonical(q)))
        matched.extend(q['id'] for q in ordered[:quota])
        boundary=[q for q in group if quota and scores[q['id']]==scores[ordered[quota-1]['id']]]
        ties[fn]=dict(boundary_group=len(boundary),boundary_selected=sum(q in ordered[:quota] for q in boundary))
    return dict(scores=scores,fixed_sets={name:sorted(ids) for name,ids in sets.items()},
                matched=dict(quotas=quotas,answer_sets=dict(baseline=sorted(baseline),candidate=sorted(matched)),ties=ties))


def verify_count_preserved(frozen,queries):
    count_ids={q['id'] for q in queries if q['aggregate']['function']=='count'}
    for sets in (frozen['fixed_sets'],frozen['matched']['answer_sets']):
        if set(sets['candidate'])&count_ids!=set(sets['baseline'])&count_ids:
            raise ValueError('COUNT decisions must remain identical to the baseline')


def validate_payload(payload,queries,study,workload_sha,baseline_rule,model=None,thresholds=None):
    expected={'role','reference_rows','inference_seeds','rows_per_seed','workload_sha256','model_artifact_version',
              'fresh_primary_inference','auxiliary_backend','raw_truth_reads_denied','features','auxiliary','value_features'}
    role=payload.get('role')
    if role=='fresh_development':expected.add('frozen')
    if (set(payload)!=expected or role not in ('calibration','fresh_development')
            or payload['reference_rows']!=20000 or payload['rows_per_seed']!=4096
            or payload['workload_sha256']!=workload_sha or payload['model_artifact_version']!='native_nonprivate_seed42_v1'
            or payload['fresh_primary_inference'] is not True or payload['raw_truth_reads_denied'] is not True
            or payload['auxiliary_backend']!='saved_synthetic_outputs'):
        raise ValueError('Wrong value-feature payload scope or budget')
    seeds=[104729,130363,155921,181081,206369] if role=='calibration' else study['inference_seeds']
    if payload['inference_seeds']!=seeds or any(f['sample_rows']!=20480 or f['replicates']!=5 for f in payload['features']):
        raise ValueError('Wrong frozen value-feature sampling budget')
    indexed(queries,payload['features'],payload['auxiliary'],payload['value_features'])
    if role=='fresh_development':
        if model is None or thresholds is None:raise ValueError('Fresh decisions require a frozen candidate')
        expected=freeze_decisions(queries,payload['features'],payload['auxiliary'],payload['value_features'],baseline_rule,model,thresholds)
        if payload['frozen']!=expected:raise ValueError('New value-score decisions drifted')
        verify_count_preserved(expected,queries)
    return payload
