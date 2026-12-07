#!/usr/bin/env python3
"""Independent checks for ranking, tolerance decisions, and tail inventories."""
from collections import Counter
from fractions import Fraction
import math
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.guard_automation_common import FLAGS,read,write,sha,item,verify
OUT=ROOT/'runs/guard_followup_2026-11-28'
PREVIOUS=ROOT/'runs/guard_automation_2026-11-27'


def error(p,t,rel,floor):
    return abs(Fraction(str(p))-Fraction(str(t)))>max(Fraction(str(rel))*abs(Fraction(str(t))),Fraction(str(floor)))


def main():
    import numpy as np
    import pandas as pd
    from sklearn.metrics import roc_auc_score
    from app.conditional_guard import score
    m=read(OUT/'manifest.json');verify(m['files']);verify(m['protected_files'])
    c=m['contract'];truth=read(PREVIOUS/'stage2/labels.json');policy=read(PREVIOUS/'stage3/policy.json')
    one=read(OUT/'stage1/report.json');auc_count=0;curve_count=0
    for case,spec in m['cases'].items():
        records=read(ROOT/spec['features']['path'])
        for part in m['parts']:
            allrows=[r for r in records if r['query']['partition']==part]
            gaps=[r for r in allrows if r['summary']['estimate'] is None];good=0
            report=one['cases'][case][part]
            assert report['summary_answered']==len(allrows)-len(gaps)
            for fn in ('count','sum'):
                selected=[r for r in gaps if r['query']['aggregate']['function']==fn]
                floor=c['serious_error']['tau_abs']['count' if fn=='count' else 'sum:IN_BYTES']
                errors=[error(min(max(r['model_estimate'],r['summary']['interval'][0]),r['summary']['interval'][1]),truth[r['query']['id']],.5,floor) for r in selected]
                detail=report['aggregates'][fn];good+=len(errors)-sum(errors)
                assert detail['projected_acceptable']==len(errors)-sum(errors)
                for method,value in detail['scores'].items():
                    scores=np.array([-math.log1p(r['signals']['support']) if method=='support' else score(r,c,method,policy['models'][fn]) for r in selected])
                    expected=float(roc_auc_score(errors,scores)) if len(set(errors))==2 else None
                    assert expected is None and value['auc'] is None or expected is not None and math.isclose(expected,value['auc'],abs_tol=1e-12)
                    auc_count+=1
                    for row in value['curve']:
                        mask=scores<=row['threshold'];n=int(mask.sum());k=int(np.array(errors)[mask].sum())
                        assert n==row['accepted'] and k==row['serious_errors'] and row['risk']==k/n
                        assert row['hindsight_minimum_risk']==max(0,n-(len(errors)-sum(errors)))/n
                        curve_count+=1
            assert report['hindsight_acceptable_additions']==good
            assert report['hindsight_zero_error_combined_coverage']==(report['summary_answered']+good)/len(allrows)
    two=read(OUT/'stage2/report.json');pred=read(OUT/'stage2/predictions.json')['rows'];decisions=0
    for grid,variants in pred.items():
        for rel,rows in variants.items():
            for part in m['parts']:
                subset=[r for r in rows if r['query']['partition']==part];answered=0
                for r in subset:
                    lo,hi=r['interval'];fn=r['query']['aggregate']['function'];p=r['estimate']
                    floor=c['serious_error']['tau_abs']['count' if fn=='count' else 'sum:IN_BYTES'];f=Fraction(str(floor));a=Fraction(rel)
                    first=math.ceil(max(Fraction(lo),Fraction(hi)-max(a*hi,f)))
                    last=math.floor(min(Fraction(hi),Fraction(lo)+max(a*lo,f)))
                    assert (p is None)==(first>last)
                    if p is not None:
                        answered+=1
                        assert not error(p,lo,rel,floor) and not error(p,hi,rel,floor)
                        assert not error(p,truth[r['query']['id']],rel,floor)
                    decisions+=1
                stored=two['policies'][grid][rel][part];assert stored['answered']==answered and stored['serious_errors']==0
    three=read(OUT/'stage3/report.json');frame=pd.read_csv(ROOT/c['archive_path'],usecols=['PROTOCOL','L4_DST_PORT','IN_BYTES'])
    known=Counter(zip(frame.PROTOCOL,frame.L4_DST_PORT));ps=set(frame.PROTOCOL);ds=set(frame.L4_DST_PORT);inventories=0
    for case,spec in m['cases'].items():
        index=read(ROOT/spec['runtime']/'serving_index.json')
        with np.load(ROOT/index['pools']['path'],allow_pickle=False) as bank:
            byte=bank['IN_BYTES'].astype(np.int64);protocol=bank['PROTOCOL'];port=bank['L4_DST_PORT']
        r=three['cases'][case];p=r['profile'];n=len(byte);total=int(byte.sum())
        assert p['rows']==n and p['total_bytes']==total and math.isclose(p['mean'],total/n,rel_tol=1e-12)
        for f,detail in p['tail_mass'].items():
            k=math.ceil(n*float(f));actual=int(np.partition(byte,n-k)[-k:].sum())
            assert math.isclose(actual/total,detail['byte_fraction'],rel_tol=1e-12)
        bins=Counter();masses=Counter()
        for proto,dst,value in zip(protocol,port,byte):
            pair=(int(proto),int(dst))
            name='unsupported_marginal' if pair[0] not in ps or pair[1] not in ds else 'unseen_pair' if pair not in known else 'rare_pair' if known[pair]<=20 else 'common_pair'
            bins[name]+=1;masses[name]+=int(value)
        for name,value in r['strata'].items():
            assert value['rows']==bins[name] and math.isclose(value['byte_mass_fraction'],masses[name]/total,abs_tol=1e-12)
        d=r['bias_decomposition'];assert math.isclose(d['context_composition']+d['conditional_byte_excess'],d['total_mean_bias'],abs_tol=1e-9)
        inventories+=1
    browser=read(OUT/'stage4/report.json');assert browser['state']=='completed' and not browser['javascript_page_errors']
    fix=read(OUT/'stage4/error_fix/report.json');assert fix['state']=='completed' and all(v['passed'] for v in fix['checks'])
    for p in (OUT/'report.json',OUT/'stage4/error_fix/manifest.json'):
        assert p.exists()
    verify(m['files']);verify(m['protected_files'])
    result=dict(passed=True,ranking_auc_checks=auc_count,risk_curve_points=curve_count,
        independent_tolerance_decisions=decisions,tail_inventories=inventories,browser_checks=len(browser['checks']),ui_fix_checks=len(fix['checks']),
        verifier=item(Path(__file__)),no_model_generation_or_training=True,**FLAGS)
    write(OUT/'independent_verification.json',result,True);print(result)


if __name__=='__main__':main()
