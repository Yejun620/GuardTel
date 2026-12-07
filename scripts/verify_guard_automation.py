#!/usr/bin/env python3
"""Independent stored-result checks; never executes queries or retrains models."""
from fractions import Fraction
import math
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.guard_automation_common import OUT,FLAGS,read,write,sha,verify


def error(point,truth,fn,c):
    return abs(Fraction(str(point))-Fraction(str(truth)))>max(
        Fraction(str(c['serious_error']['tau_rel']))*abs(Fraction(str(truth))),
        Fraction(str(c['serious_error']['tau_abs']['count' if fn=='count' else 'sum:IN_BYTES'])))


def independent_points(rows,c,policy,case):
    result={key:[] for key in ('summary','legacy_hybrid','projected_g2','g2','interval_width','postrepair_logit')}
    for r in rows:
        q=r['query'];fn=q['aggregate']['function'];lo,hi=r['summary']['interval'];p=r['model_estimate']
        projected=min(max(p,lo),hi);summary=r['summary']['estimate']
        values=dict(summary=summary,legacy_hybrid=r['legacy_hybrid_estimate'],
            projected_g2=summary if summary is not None else projected if r['g2_decision']=='ANSWER' else None)
        floor=c['serious_error']['tau_abs']['count' if fn=='count' else 'sum:IN_BYTES']
        tolerance=floor+c['serious_error']['tau_rel']*abs(projected)
        x=[r['g2_score'],math.log1p(r['signals']['support']),math.log1p(r['signals']['seed_disagreement']),
           math.log1p((hi-lo)/max(1,floor)),math.log1p(abs(p-projected)/max(1,tolerance)),
           (projected-lo)/max(1,hi-lo),math.log1p(lo/max(1,floor)),math.log1p(hi/max(1,floor)),len(q['predicates']),
           int(any(a['column']=='IN_BYTES' for a in q['predicates']))]
        for method in ('g2','interval_width','postrepair_logit'):
            cutoff=policy['cutoffs'][case][method][fn]
            if method=='g2':score=r['g2_score']
            elif method=='interval_width':score=x[3]
            else:
                model=policy.get('models',{}).get(fn)
                if model is None:score=None
                elif model.get('constant') is not None:score=model['constant']
                else:
                    v=sum((a-b)/s*w for a,b,s,w in zip(x,model['mean'],model['scale'],model['coef']))+model['intercept']
                    score=1/(1+math.exp(-max(-40,min(40,v))))
            values[method]=summary if summary is not None else projected if cutoff is not None and score<=cutoff else None
        for method,p in values.items():result[method].append(p)
    return result


def verify_case(rows,c,policy,case,metrics,labels):
    checked=0
    for method,points in independent_points(rows,c,policy,case).items():
        if method not in metrics:continue
        answered=[(p,r['query']) for p,r in zip(points,rows) if p is not None]
        errors=sum(error(p,labels[q['id']],q['aggregate']['function'],c) for p,q in answered)
        expected=metrics[method]
        assert expected['queries']==len(rows)
        assert expected['answered']==len(answered) and expected['serious_errors']==errors
        assert expected['acceptable_answers']==len(answered)-errors
        assert expected['coverage']==len(answered)/len(rows)
        assert expected['risk']==(errors/len(answered) if answered else None)
        additions=[(p,r['query']) for p,r in zip(points,rows) if r['summary']['estimate'] is None and p is not None]
        extra_errors=sum(error(p,labels[q['id']],q['aggregate']['function'],c) for p,q in additions)
        assert expected['model_additions']['answered']==len(additions)
        assert expected['model_additions']['serious_errors']==extra_errors
        checked+=1
    return checked


def main():
    import copy
    design=read(OUT/'design.json');verify(design['protected_files'])
    files={};groups={};clusters=set();ids=set();identities=set()
    for name,spec in read(OUT/'stage1/report.json')['suites'].items():
        assert sha(ROOT/spec['path'])==spec['sha256'];rows=read(ROOT/spec['path'])['queries'];groups[name]=rows
        here={q['cluster'] for q in rows};assert not clusters&here;clusters.update(here)
        for q in rows:
            assert q['id'] not in ids;ids.add(q['id']);identities.add(q['group'])
            assert int(q['cluster'][:12],16)%4==list(('tuning','calibration','conditional_validation','mixed_validation')).index(name)
        assert len(rows)==2*len(here)
        if name!='mixed_validation':
            for fn in ('count','sum'):
                assert sum(q['calibration_eligible'] for q in rows if q['aggregate']['function']==fn)==256
    assert len(ids)==3400 and len(identities)==1700
    c=read(ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json');labels=read(OUT/'stage2/labels.json')
    checks=0
    for stage in (2,3):
        policy=read(OUT/f'stage{stage}/policy.json');report=read(OUT/f'stage{stage}/report.json')
        for case,spec in read(OUT/'stage2/commitment.json')['features'].items():
            assert sha(ROOT/spec['path'])==spec['sha256'];rows=read(ROOT/spec['path'])
            for part in groups:
                selected=[r for r in rows if r['query']['partition']==part]
                checks+=verify_case(selected,c,policy,case,report['suites'][part][case],labels)
                for r in selected:
                    if r['query']['calibration_eligible']:assert r['summary']['estimate'] is None
        files[f'stage{stage}/report.json']=sha(OUT/f'stage{stage}/report.json')
    policy=read(OUT/'stage3/policy.json');report=read(OUT/'stage4/report.json');specs=read(OUT/'stage4/inputs.json')['cases']
    transferred=copy.deepcopy(policy);transferred['cutoffs']={case:policy['transfer_cutoffs'] for case in specs}
    for case,v in specs.items():
        ccase=read(ROOT/v['runtime']/'serving_index.json')['contract'];rows=read(OUT/f'stage4/features/{case}.json')
        regime=case.rsplit('_seed',1)[0];target=read(OUT/f'stage4/{regime}_labels.json')
        for part in ('conditional_validation','mixed_validation'):
            selected=[r for r in rows if r['query']['partition']==part]
            checks+=verify_case(selected,ccase,transferred,case,report['suites'][regime][part][case],target)
    report=read(OUT/'stage5/report.json');rngpolicy=copy.deepcopy(policy)
    for case in report['cases']:rngpolicy['cutoffs'][case]=policy['cutoffs']['backoff_seed'+case.split('seed')[-1]]
    for offset in design['randomness_offsets']:
        commitment=read(OUT/f'stage5/rng_{offset}/evaluation/commitment.json')
        for case,spec in commitment['features'].items():
            assert sha(ROOT/spec['path'])==spec['sha256'];rows=read(ROOT/spec['path'])
            for part in ('tuning','mixed_validation'):
                selected=[r for r in rows if r['query']['partition']==part]
                checks+=verify_case(selected,c,rngpolicy,case,report['suites'][part][case],labels)
    verify(read(OUT/'controller_manifest.json')['files'])
    verify(design['protected_files'])
    result=dict(passed=True,unique_queries=len(ids),query_groups=len(identities),metrics_independently_checked=checks,
        split_clusters_disjoint=True,conditional_eligible_per_aggregate=256,stored_results_only=True,**FLAGS)
    write(OUT/'independent_verification.json',result);print(result)


if __name__=='__main__':main()
