"""Prospective public COUNT catalogue and exact metrics for a one-shot study.

No model fitting, record readers, noise mechanisms or source-dependent query
selection. This module is new; construction and previous studies stay fixed.
"""
from fractions import Fraction
import hashlib
import itertools
import json
import random

from . import count_comparison as comparison
from .query_spec import canonical
from .gate_features import validate_feature
from .saved_zero_consensus import validate_auxiliary

ROLES=(*comparison.ARMS,'summary_full_adaptive')
SLICES=('aligned','partial_other','unretained_src')
SEED=2026111704
PROTOCOLS=(1,6,17,47,58,132)
OTHER_PORTS=(1,7,19,23,81,137,138,139,161,389,465,587,993,995,3306,5432,8081,8443,9999,27017)
RANGES=(16,64,128,256,512,2048,8192,16384,32768)
SOURCE_PORTS=(0,20,22,53,80,443,1024,3389,8080,12345,40000,49152,50000,65535)


def public_workload(excluded):
    used={canonical(q) for q in excluded};rng=random.Random(SEED);result=[]
    if len(used)!=2264:raise ValueError('Expected the complete 2,264-definition exclusion set')
    def pool(column,operators,values,protocol_operator=None):
        queries=[]
        for protocol,po,op,value in itertools.product(PROTOCOLS,(protocol_operator,) if protocol_operator else ('eq','ne'),operators,values):
            q=dict(id='candidate',aggregate=dict(function='count',column=None),predicates=[
                dict(column='PROTOCOL',operator=po,value=protocol),dict(column=column,operator=op,value=value)])
            if canonical(q) not in used:queries.append(q)
        return queries
    groups=[('aligned','protocol_eq',pool('L4_DST_PORT',('eq','ne'),comparison.PORTS,'eq'),30),
            ('aligned','protocol_ne',pool('L4_DST_PORT',('eq','ne'),comparison.PORTS,'ne'),30),
            ('partial_other','other_equality',pool('L4_DST_PORT',('eq','ne'),OTHER_PORTS),30),
            ('partial_other','other_range',pool('L4_DST_PORT',('lt','ge'),RANGES),30),
            ('unretained_src','source_equality',pool('L4_SRC_PORT',('eq','ne'),SOURCE_PORTS),30),
            ('unretained_src','source_range',pool('L4_SRC_PORT',('lt','ge'),RANGES),30)]
    for section,subgroup,candidates,n in groups:
        candidates=sorted(candidates,key=canonical);rng.shuffle(candidates);picked=0
        for q in candidates:
            key=canonical(q)
            if key in used:continue
            used.add(key);picked+=1
            q=dict(q,id=f'ton_count_{section}_{sum(r["slice"]==section for r in result)+1:03}')
            result.append(dict(slice=section,subgroup=subgroup,query=q))
            if picked==n:break
        if picked!=n:raise ValueError('Insufficient unused public definitions for '+subgroup)
    return result


def validate_workload(records,excluded):
    if records!=public_workload(excluded):raise ValueError('Frozen workload differs from public construction')
    if len(records)!=180 or len({canonical(r['query']) for r in records})!=180:
        raise ValueError('Complete unique 180-query workload required')
    for r in records:comparison.validate_count_query(r['query'])


def as_fraction(value):
    if not isinstance(value,dict) or set(value)!={'numerator','denominator'} or any(type(v) is not int for v in value.values()) or value['denominator']<=0:
        raise ValueError('Explicit exact rational answer required')
    answer=Fraction(value['numerator'],value['denominator'])
    if answer<0:raise ValueError('Nonnegative COUNT required')
    return answer


def validate_payload(payload,role,records,method,model=None,summary=None,rule=None):
    if (payload['role']!=role or payload['offline_oracle_accessed'] is not False
            or payload['real_cohort_accessed'] is not False or len(payload['decisions'])!=len(records)):
        raise ValueError('Wrong retained-only worker payload')
    ids=[r['query']['id'] for r in records]
    if [d['query_id'] for d in payload['decisions']]!=ids:raise ValueError('Incomplete/reordered decisions')
    features={f['query_id']:validate_feature(f) for f in payload['features']}
    auxiliary={a['query_id']:validate_auxiliary(a) for a in payload['auxiliary']}
    if role in ('generator_only','simple_summary','learned_summary'):
        if set(features)!=set(ids) or len(features)!=len(payload['features']):raise ValueError('Complete synthetic feature batch required')
        if any(f['replicates']!=5 or f['sample_rows']!=5*4096 for f in features.values()):raise ValueError('Frozen synthetic sample budget changed')
        if len(payload['batch_sha256'])!=5:raise ValueError('Five batch identities required')
    elif features or payload['batch_sha256']:raise ValueError('Summary role consumed generator features')
    if role=='learned_summary':
        if set(auxiliary)!=set(ids) or len(auxiliary)!=len(payload['auxiliary']):raise ValueError('Complete fixed public-prior features required')
    elif auxiliary:raise ValueError('Unnecessary learned prior features in role')
    prepared=comparison.prepare_summary(summary) if summary is not None else None
    for r,actual in zip(records,payload['decisions']):
        q=r['query']
        if role=='generator_only':expected=comparison.generator_decision(q,features[q['id']],method['public_rows'])
        elif role in ('summary_only','summary_hybrid_adaptive','summary_full_adaptive'):
            expected=comparison.summary_decision(q,prepared,adaptive=role!='summary_only')
        else:expected=comparison.hybrid_decision(q,features[q['id']],prepared,method['public_rows'],
            learned_rule=rule if role=='learned_summary' else None,auxiliary=auxiliary.get(q['id']))
        if actual!=expected:raise ValueError('Worker decision differs from the frozen rule')
        if actual['accepted']:as_fraction(actual['answer'])


def metrics(records,payloads,labels,costs):
    ids=[r['query']['id'] for r in records]
    if set(labels)!=set(ids) or any(type(v) is not int or not 0<=v<=20000 for v in labels.values()):
        raise ValueError('Complete unique exact COUNT reference batch required')
    result={}
    for role in ROLES:
        decisions=payloads[role]['decisions'];strata={};absolute=[];relative=[];serious=0;misses=0;interval_count=0
        answered=sum(d['accepted'] for d in decisions)
        for r,d in zip(records,decisions):
            q=r['query'];truth=labels[q['id']]
            groups=('slice_'+r['slice'],'subgroup_'+r['subgroup'],'truth_zero' if truth==0 else 'truth_nonzero',
                    'support_0' if not truth else 'support_1_9' if truth<10 else 'support_10_99' if truth<100 else 'support_100_plus')
            for group in groups:strata.setdefault(group,dict(total=0,answered=0,serious=0))['total']+=1
            if d['interval'] is not None:
                interval_count+=1;misses+=not d['interval'][0]<=truth<=d['interval'][1]
            if not d['accepted']:continue
            error=abs(as_fraction(d['answer'])-truth);rel=error/max(truth,1);bad=rel>Fraction(1,2)
            absolute.append(error);relative.append(rel);serious+=bad
            for group in groups:strata[group]['answered']+=1;strata[group]['serious']+=bad
        result[role]=dict(total=len(records),answered=answered,coverage=answered/len(records),
            within_tolerance=answered-serious,serious=serious,serious_rate=serious/answered if answered else None,
            answered_mae=float(sum(absolute)/answered) if answered else None,
            answered_mean_stabilized_relative_error=float(sum(relative)/answered) if answered else None,
            answered_max_abs_error=float(max(absolute)) if answered else None,
            intervals_available=interval_count,truth_interval_misses=misses,
            descriptive_five_percent_target_met=bool(answered and 20*serious<=answered),strata=strata,costs=costs[role])
    return result


def assess(result):
    eligible={role:bool(m['descriptive_five_percent_target_met'] and m['costs']['caps_passed']) for role,m in result.items()}
    summaries=[r for r in ('summary_only','summary_full_adaptive') if eligible[r]]
    best=max(summaries,key=lambda r:(result[r]['within_tolerance'],result[r]['answered'],-result[r]['serious'],r)) if summaries else None
    threshold=9
    primary={r:bool(eligible[r] and best is not None and result[r]['within_tolerance']>=result[best]['within_tolerance']+threshold)
             for r in ('simple_summary','learned_summary')}
    learned=bool(eligible['learned_summary'] and eligible['simple_summary'] and
        result['learned_summary']['within_tolerance']>=result['simple_summary']['within_tolerance']+threshold)
    return dict(eligible_at_descriptive_target=eligible,best_predeclared_full_budget_summary=best,
        required_additional_within_tolerance_answers=threshold,hybrid_primary_gain=primary,
        primary_hybrid_success=any(primary.values()),learned_additional_value=learned,
        reliability_tradeoff_vs_generator=bool(not eligible['generator_only'] and any(eligible[r] for r in primary)),
        scope='Descriptive frozen engineering criteria, not statistical significance or a future error guarantee')
