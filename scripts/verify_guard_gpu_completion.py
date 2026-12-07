#!/usr/bin/env python3
"""Independent stored GPU-pilot/repetition checks; no generation or raw reads."""
from fractions import Fraction
import argparse
from pathlib import Path
import math
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.guard_automation_common import OUT,FLAGS,read,write,sha,verify,item
from scripts.verify_guard_automation import verify_case,error


def main(available_only=False):
    if available_only:
        overall=dict(gpu_regimes_repeated=[],recovery_manifest=item(OUT/'resume_2026-11-28/manifest.json'))
    else:
        overall=read(OUT/'report.json');assert overall['state']=='completed'
        for spec in overall['stages'].values():assert sha(ROOT/spec['path'])==spec['sha256']
    verify(read(OUT/'controller_manifest.json')['files'])
    recovery=read(ROOT/overall['recovery_manifest']['path']);verify(recovery['files'])
    verify(read(OUT/'design.json')['protected_files'])
    assert sha(ROOT/overall['recovery_manifest']['path'])==overall['recovery_manifest']['sha256']
    base=read(OUT/'stage3/policy.json');contract=read(ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json')
    labels=read(OUT/'stage2/labels.json');total=read(OUT/'stage2/archive_stats.json')['total_bytes']
    design=read(OUT/'design.json');cases=[(9,42),(10,42)]
    for regime in overall['gpu_regimes_repeated']:cases.extend((regime,s) for s in (43,44))
    metric_count=0;raw_count=0;pilots={};generation_checks={}
    for stage,seed in cases:
        d=OUT/f'stage{stage}/seed{seed}';report=read(d/'evaluation/report.json')
        features=read(d/'evaluation/commitment.json')['features'];policy=dict(base,cutoffs={arm:base['transfer_cutoffs'] for arm in features})
        for arm,spec in features.items():
            assert sha(ROOT/spec['path'])==spec['sha256'];rows=read(ROOT/spec['path'])
            for part,stored in report['suites'].items():
                selected=[r for r in rows if r['query']['partition']==part]
                metric_count+=verify_case(selected,contract,policy,arm,stored[arm],labels)
                raw=report['raw_model'][arm][part]
                mistakes=sum(error(r['model_estimate'],labels[r['query']['id']],r['query']['aggregate']['function'],contract) for r in selected)
                sums=[r for r in selected if r['query']['aggregate']['function']=='sum']
                nae=sum(abs(r['model_estimate']-labels[r['query']['id']])/total for r in sums)/len(sums)
                assert math.isclose(nae,raw['sum_nae'],abs_tol=1e-12,rel_tol=1e-12)
                assert mistakes==raw['serious_errors'] and len(selected)-mistakes==raw['acceptable_answers']
                assert len(selected)==raw['queries'];raw_count+=1
        if stage==10:
            replay=read(d/'replay_verification.json')
            assert len(replay['checks'])==20 and not replay['bitwise_replay_claimed']
            assert all(v.get('max_budget_ratio',0)<=1 for draw in replay['checks'] for v in draw['columns'].values())
            assert replay['unaffected_fields_from_retained_bank']
            generation_checks[f'{stage}/{seed}']=dict(draws=20,max_roundoff_ratio=max(v.get('max_budget_ratio',0) for draw in replay['checks'] for v in draw['columns'].values()))
        for path in (d/'head_config.json',d/'head_weights.pt'):
            name=path.name;assert sha(path)==read(d/'manifest.json')['files'][name]['sha256']
        if seed==42:
            control,candidate=('continued_nll','sum_aware') if stage==9 else ('independent','joint')
            a,b=report['raw_model'][control]['tuning'],report['raw_model'][candidate]['tuning']
            improvement=(a['sum_nae']-b['sum_nae'])/a['sum_nae'] if a['sum_nae'] else 0
            passed=improvement>=design['gpu11_pilot_pass']['sum_error_reduction_min'] and b['serious_errors']<=a['serious_errors'] and b['acceptable_answers']>=a['acceptable_answers']
            expected=read(OUT/f'stage{stage}/report.json')['pilot']['verdict']
            assert passed==expected['passed'] and math.isclose(improvement,expected['sum_error_reduction'],abs_tol=1e-12)
            pilots[str(stage)]=dict(repeat_qualified=passed,sum_error_reduction=improvement)
    assert sorted(int(k) for k,v in pilots.items() if v['repeat_qualified'])==sorted(read(OUT/'stage11/decision.json')['regimes'])
    if not available_only:assert sorted(int(k) for k,v in pilots.items() if v['repeat_qualified'])==sorted(overall['gpu_regimes_repeated'])
    record=dict(passed=True,independent_policy_metrics=metric_count,independent_raw_metrics=raw_count,pilots=pilots,
        replay=generation_checks,stored_results_only=True,completion_pending=available_only,
        report=item(OUT/'stage10/report.json' if available_only else OUT/'report.json'),**FLAGS)
    target=OUT/('gpu_pilot_verification_2026-11-28.json' if available_only else 'gpu_independent_verification_2026-11-28.json')
    write(target,record,True);print(record)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--available-only',action='store_true');p.add_argument('--wait',action='store_true');a=p.parse_args()
    if a.wait:
        while not (OUT/'report.json').exists():
            state=read(OUT/'state.json')
            if state['state']=='failed':raise RuntimeError('Upstream completion failed: '+state.get('error','unknown'))
            time.sleep(15)
    main(a.available_only)
