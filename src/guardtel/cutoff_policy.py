"""Same score model, two cutoffs: synthetic-only policy comparison."""
import copy
import math

from .mean_policy import risk,decide
from .value_protocol import indexed
from .query_spec import canonical
from .saved_zero_consensus import decide_consensus


def freeze(queries,features,auxiliary,values,old_rule,new_rule):
    if old_rule['basis']!=new_rule['basis'] or old_rule['model']!=new_rule['model']:
        raise ValueError('Cutoff transfer must not change model coefficients or features')
    f,a,v=indexed(queries,features,auxiliary,values)
    if any(q['aggregate']['function']!='mean' for q in queries):raise ValueError('MEAN-only cutoff study')
    sets={n:[] for n in ('answer_all','consensus','old_cutoff','new_cutoff')};scores={}
    for q in queries:
        i=q['id'];scores[i]=risk(q,f[i],a[i],v[i],old_rule)
        if f[i]['defined']:sets['answer_all'].append(i)
        if decide_consensus(f[i],a[i])['answer']:sets['consensus'].append(i)
        for name,rule in (('old_cutoff',old_rule),('new_cutoff',new_rule)):
            if decide(q,f[i],a[i],v[i],rule,None)['answer']:sets[name].append(i)
    eligible=[q for q in queries if f[q['id']]['defined']];quota=math.ceil(len(eligible)*.5) if len(eligible)>1 else 0
    ranked=sorted(eligible,key=lambda q:(scores[q['id']],canonical(q)))
    return dict(scores=scores,defined_estimates=len(eligible),fixed_sets={n:sorted(ids) for n,ids in sets.items()},
                identical_ranking_control=dict(quota=quota,old_score_top_ids=[q['id'] for q in ranked[:quota]],
                                               new_score_top_ids=[q['id'] for q in ranked[:quota]]))


def new_rule_from_scores(old_rule,scores):
    from .mean_calibration import cutoff_from_defined
    new=copy.deepcopy(old_rule);new['cutoff']=cutoff_from_defined([s for s in scores.values() if s is not None])
    return new
