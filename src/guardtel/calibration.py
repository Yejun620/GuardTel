"""Offline fitting/reporting: labels never enter the serving feature or gate API."""
import math
import statistics

from .gate_features import validate_feature
from .gating import POLICIES,decide,ranking
from .query_spec import validate_query

TARGETS=(.25,.5,.75,.9,1.0)
SUPPORT=(0,1,2,5,10,20,50,100)
UNCERTAINTY=(0,.02,.05,.1,.2,.5,1,2,None)


def index_inputs(queries,features,labels):
    if not queries:raise ValueError('Nonempty query workload required')
    for q in queries:validate_query(q)
    ids={q['id'] for q in queries}
    if len(ids)!=len(queries):raise ValueError('Duplicate query ids')
    f={row['query_id']:validate_feature(row) for row in features};t={row['query_id']:row for row in labels}
    if len(f)!=len(features) or len(t)!=len(labels) or set(f)!=ids or set(t)!=ids:raise ValueError('Missing/duplicate query feature or truth')
    for row in labels:
        if set(row)!={'query_id','truth','truth_defined','truth_support'} or type(row['truth_defined']) is not bool:
            raise ValueError('Malformed offline label')
        if type(row['truth_support']) is not int or row['truth_support']<0 or row['truth_defined']!=(row['truth'] is not None):raise ValueError('Invalid truth support/definedness')
        if row['truth'] is not None and (type(row['truth']) not in (int,float) or not math.isfinite(row['truth']) or row['truth']<0):raise ValueError('Invalid offline truth')
    return f,t


def metrics(queries,features,labels,answered,reference_rows):
    f,t=index_inputs(queries,features,labels);ids=set(answered)
    if not ids<=set(f) or any(not f[i]['defined'] for i in ids):raise ValueError('Cannot answer unknown/undefined estimate')
    errors={fn:[] for fn in ('count','sum','mean')};relative=[];stabilized=[];serious=0;undefined_answered=0;strata={}
    for q in queries:
        i=q['id'];truth=t[i];support=truth['truth_support'];bin_name='0' if support==0 else '1-9' if support<10 else '10-99' if support<100 else '100+'
        for group in (f'arity{len(q["predicates"])}',f'support_{bin_name}',q['aggregate']['function']):
            s=strata.setdefault(group,dict(total=0,answered=0,serious=0));s['total']+=1
            if i in ids:s['answered']+=1
        if i not in ids:continue
        if not truth['truth_defined']:
            undefined_answered+=1;bad=True
        else:
            error=abs(f[i]['estimate']-truth['truth']);errors[q['aggregate']['function']].append(error)
            value=error/max(abs(truth['truth']),1);stabilized.append(value);bad=value>.5
            if truth['truth']!=0:relative.append(error/abs(truth['truth']))
        if bad:
            serious+=1
            for group in (f'arity{len(q["predicates"])}',f'support_{bin_name}',q['aggregate']['function']):strata[group]['serious']+=1
    return dict(total_queries=len(queries),answered=len(ids),coverage=len(ids)/len(queries),
                serious_answered=serious,serious_error_rate=serious/len(ids) if ids else None,
                mean_stabilized_relative_error=statistics.mean(stabilized) if stabilized else None,
                mean_relative_error_nonzero_truth=statistics.mean(relative) if relative else None,
                mae_by_aggregate={fn:statistics.mean(v) if v else None for fn,v in errors.items()},
                normalized_count_mae=statistics.mean(errors['count'])/reference_rows if errors['count'] else None,
                undefined_truth_queries=sum(not t[i]['truth_defined'] for i in t),
                undefined_estimate_queries=sum(not f[i]['defined'] for i in f),
                answered_undefined_truth=undefined_answered,strata=strata)


def policies(name):
    for support in SUPPORT if name in ('support_only','combined') else (0,):
        for uncertainty in UNCERTAINTY if name in ('variance_only','combined') else (None,):
            yield dict(name=name,min_support=support,max_relative_se=uncertainty)


def fit(queries,features,labels,reference_rows):
    f,_=index_inputs(queries,features,labels);selected={};grid=[]
    for name in POLICIES:
        candidates=[]
        for order,p in enumerate(policies(name)):
            ids=[i for i,row in f.items() if decide(row,p)['answer']]
            m=metrics(queries,features,labels,ids,reference_rows)
            grid.append(dict(policy=p,metrics=m));candidates.append((p,m,order))
        for target in TARGETS:
            feasible=[(p,m,o) for p,m,o in candidates if m['answered'] and m['coverage']>=target]
            best=min(feasible,key=lambda x:(x[1]['serious_error_rate'],abs(x[1]['coverage']-target),
                     x[1]['mean_stabilized_relative_error'] if x[1]['mean_stabilized_relative_error'] is not None else math.inf,x[2])) if feasible else None
            selected[f'{name};target={target}']=dict(policy=best[0],calibration_metrics=best[1]) if best else None
    return dict(selected=selected,calibration_grid=grid,selection_role='calibration',serious_error_threshold=.5)


def validate(queries,features,labels,fitted,reference_rows):
    f,_=index_inputs(queries,features,labels);fixed={}
    for key,choice in fitted['selected'].items():
        if choice:
            p=choice['policy'];ids=[i for i,row in f.items() if decide(row,p)['answer']]
            fixed[key]=dict(policy=p,metrics=metrics(queries,features,labels,ids,reference_rows))
        else:fixed[key]=None
    profile=fitted['selected']['combined;target=0.5'];combined=profile['policy'] if profile else None
    eligible=[i for i,row in f.items() if row['defined']];matched=[]
    for target in TARGETS:
        requested=math.ceil(target*len(queries));count=min(requested,len(eligible))
        for name in ('support_only','variance_only','combined'):
            ordered=sorted(eligible,key=lambda i:(ranking(f[i],name,combined),i))
            matched.append(dict(name=name,target_coverage=target,quota_limited=count<requested,
                           metrics=metrics(queries,features,labels,ordered[:count],reference_rows)))
    return dict(fixed_policies=fixed,matched_coverage=matched,
                answer_all=metrics(queries,features,labels,eligible,reference_rows),
                selection_role='calibration',validation_reselection=False,
                ranking_combined_policy=combined,quota_scope='Batch quota comparison, not deployable per-query thresholds')
