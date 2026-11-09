"""Pure synthetic-only decisions for a MEAN-specific calibration redesign."""
import math

from .reliability_score import score as original_score,decide_score as original_decide
from .value_score import score as value_score
from .value_protocol import indexed
from .saved_zero_consensus import decide_consensus
from .query_spec import canonical


def risk(query,primary,auxiliary,value_feature,candidate):
    if candidate['basis']=='baseline':return original_score(query,primary,auxiliary,candidate['model'])
    if candidate['basis'] not in ('disagreement','concentration','combined'):raise ValueError('Unknown MEAN feature basis')
    return value_score(query,primary,auxiliary,value_feature,candidate['model'])


def decide(query,primary,auxiliary,value_feature,candidate,baseline_rule):
    if query['aggregate']['function']!='mean':
        return original_decide(query,primary,auxiliary,baseline_rule['model'],baseline_rule['thresholds'])
    cutoff=candidate['cutoff']
    if (cutoff['comparison']!='strict_less' or type(cutoff['value']) not in (int,float)
            or not math.isfinite(cutoff['value']) or not 0<=cutoff['value']<=1):
        raise ValueError('Strict bounded MEAN score cutoff required')
    value=risk(query,primary,auxiliary,value_feature,candidate)
    if value is None:return dict(answer=False,estimate=None,score=None,reason='undefined_estimate')
    accepted=value<cutoff['value']
    return dict(answer=accepted,estimate=primary['estimate'] if accepted else None,score=value,
                reason='accepted' if accepted else 'mean_defined_fraction')


def freeze(queries,features,auxiliary,value_features,candidate,control,baseline_rule):
    f,a,v=indexed(queries,features,auxiliary,value_features)
    if any(q['aggregate']['function']!='mean' for q in queries):raise ValueError('MEAN-only comparison required')
    fixed={name:[] for name in ('answer_all','consensus','legacy_score','coverage_control','candidate')}
    scores={name:{} for name in ('coverage_control','candidate')}
    for q in queries:
        i=q['id']
        if f[i]['defined']:fixed['answer_all'].append(i)
        if decide_consensus(f[i],a[i])['answer']:fixed['consensus'].append(i)
        if original_decide(q,f[i],a[i],baseline_rule['model'],baseline_rule['thresholds'])['answer']:fixed['legacy_score'].append(i)
        for name,choice in (('coverage_control',control),('candidate',candidate)):
            scores[name][i]=risk(q,f[i],a[i],v[i],choice)
            if decide(q,f[i],a[i],v[i],choice,baseline_rule)['answer']:fixed[name].append(i)
    eligible=[q for q in queries if f[q['id']]['defined']]
    quota=math.ceil(len(eligible)*.5) if len(eligible)>1 else 0
    sets={};ties={}
    for name in scores:
        ordered=sorted(eligible,key=lambda q:(scores[name][q['id']],canonical(q)))
        sets[name]=[q['id'] for q in ordered[:quota]]
        group=[q for q in eligible if quota and scores[name][q['id']]==scores[name][ordered[quota-1]['id']]]
        ties[name]=dict(boundary_group=len(group),boundary_selected=sum(q in ordered[:quota] for q in group))
    return dict(fixed_sets={k:sorted(ids) for k,ids in fixed.items()},scores=scores,
                matched=dict(defined_estimates=len(eligible),quota=quota,answer_sets=sets,boundary_ties=ties,
                             ranking_comparison_informative=0<quota<len(eligible) and all(
                                 len({values[q['id']] for q in eligible})>1 for values in scores.values())))
