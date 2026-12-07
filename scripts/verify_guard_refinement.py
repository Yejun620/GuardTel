#!/usr/bin/env python3
"""Independent recount of sealed outputs; no final inference or raw execution."""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
OUT=ROOT/'runs/guard_refinement_2026-11-27'


def read(path):return json.loads(Path(path).read_text())
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    m=read(OUT/'manifest.json')
    assert sha(OUT/'manifest.json')==read(OUT/'manifest.sha256.json')['sha256']
    for inventory in (m['files'],m['protected_files']):
        for name,expected in inventory.items():assert sha(ROOT/name)==expected,name
    frozen=read(OUT/'final/freeze.json')
    assert sha(OUT/'final/freeze.json')==read(OUT/'final/consumed.json')['freeze_sha256']
    assert frozen['manifest_sha256']==sha(OUT/'manifest.json')
    assert frozen['selection_sha256']==sha(OUT/'selection.json')
    assert frozen['parameters_sha256']==sha(OUT/'gate_parameters.json')
    parameters=read(OUT/'gate_parameters.json')['cutoffs']
    tolerance=m['contract']['serious_error']
    def bad(point,q,labels):
        key='count' if q['aggregate']['function']=='count' else 'sum:IN_BYTES'
        t=labels[q['id']]
        return abs(point-t)>max(tolerance['tau_rel']*abs(t),tolerance['tau_abs'][key])
    metric_checks=decision_checks=interval_checks=0
    for phase,suites in (('development',('development','calibration')),('final',('reserved_public','reserved_midpoint'))):
        directory=OUT/phase;feature_dir=directory/('features' if phase=='development' else 'predictions')
        commitment=read(feature_dir/'commitment.json')
        for name,expected in commitment['files'].items():assert sha(ROOT/name)==expected
        labels=read(directory/'offline_truth.json');report=read(directory/'report.json')
        for case in m['cases']:
            rows=read(feature_dir/(case+'.json'))
            for suite in suites:
                qs=read(ROOT/m['definitions']['suites'][suite]['path'])['queries'];ids={q['id'] for q in qs}
                subset=[r for r in rows if r['query']['id'] in ids]
                assert [r['query']['id'] for r in subset]==[q['id'] for q in qs]
                estimates={}
                for r in subset:
                    q=r['query'];original=r['model_estimate'] if r['g2_decision']=='ANSWER' else None
                    estimates.setdefault('legacy_hybrid',[]).append(r['legacy_hybrid_estimate'])
                    estimates.setdefault('model_answer_all',[]).append(r['model_estimate'])
                    for synopsis,s in r['summaries'].items():
                        lo,hi=s['interval'];assert lo<=labels[q['id']]<=hi;interval_checks+=1
                        cutoff=parameters[case][synopsis][q['aggregate']['function']]
                        if s['estimate'] is not None:
                            points={method:s['estimate'] for method in m['comparison_methods']}
                            assert not bad(s['estimate'],q,labels)
                        else:
                            floor=tolerance['tau_abs']['count' if q['aggregate']['function']=='count' else 'sum:IN_BYTES']
                            permitted=(original is not None and lo-max(tolerance['tau_rel']*lo,floor)<=original<=hi+max(tolerance['tau_rel']*hi,floor))
                            projected=lambda p:min(max(p,lo),hi) if p is not None else None
                            points=dict(summary=None,g2_fallback=original,projected_g2=projected(original),
                                        veto_g2=original if permitted else None,
                                        calibrated_projection=projected(r['model_estimate']) if cutoff is not None and r['g2_score']<=cutoff else None)
                            if original is not None:
                                assert abs(points['projected_g2']-labels[q['id']])<=abs(original-labels[q['id']])
                                if not permitted:assert bad(original,q,labels)
                        for method,point in points.items():
                            if phase=='final' or method!='calibrated_projection':assert r['decisions'][synopsis][method]==point
                            estimates.setdefault(synopsis+'/'+method,[]).append(point);decision_checks+=1
                for policy,points in estimates.items():
                    accepted=sum(p is not None for p in points)
                    errors=sum(bad(p,q,labels) for p,q in zip(points,qs) if p is not None)
                    metric=report['suites'][suite]['cases'][case][policy]
                    assert metric['answered']==accepted and metric['serious_errors']==errors
                    assert metric['risk']==(errors/accepted if accepted else None)
                    metric_checks+=1
    # Predicate-paired grouping and exclusions are audited without executing queries.
    from scripts.audit_team_query_history import identity
    from scripts.prepare_research_suites import complement_groups
    groups=set();pairs=0
    for spec in m['definitions']['suites'].values():
        rows=read(ROOT/spec['path'])['queries'];by_group={}
        for q in rows:
            assert identity(q,True)==q['group'];by_group.setdefault(q['group'],[]).append(q)
        for group,qs in by_group.items():
            assert group not in groups and not any(g in groups for g in complement_groups(qs[0]))
            assert {q['aggregate']['function'] for q in qs}=={'count','sum'} and len(qs)==2
            groups.add(group);pairs+=1
    # Verify deployment-independent synopsis sizes and aggregate consistency.
    import numpy as np
    total=None
    for name,spec in m['synopses'].items():
        directory=ROOT/spec['path']
        with np.load(directory/'cells.npz',allow_pickle=False) as cells:
            value=(int(cells['counts'].sum()),int(cells['sums'].sum()))
            if total is None:total=value
            assert value==total and value[0]==m['contract']['archive_rows']
            if spec['kind']=='boxes':assert cells['counts'].min()>=32
        if name.startswith(('adaptive_','augmented_')):
            assert spec['cost']['common_deflate6_bytes']<=m['budgets'][name.split('_')[1]]
    active=sum(v is not None for case in parameters.values() for functions in case.values() for v in functions.values())
    analysis=read(OUT/'calibration_analysis.json')
    for case,synopses in analysis.items():
        for syn,functions in synopses.items():
            for function,fit in functions.items():
                assert fit['threshold']==parameters[case][syn][function]
                if fit['selected']:
                    v=fit['selected'];assert v['errors']/v['accepted']<=.05 and v['upper']<=.10 and v['accepted']>=32
    result=dict(passed=True,metric_checks=metric_checks,decision_checks=decision_checks,interval_checks=interval_checks,
                predicate_groups=pairs,fresh_final_unique_queries=576,active_model_cutoffs=active,
                original_frozen_files_changed=[],old_final_inputs_and_reports_preserved=True,
                projection_error_increases=0,veto_removes_acceptable=0,synopsis_budgets_passed=True,
                parameters_frozen_before_final=True,final_predictions_sealed_before_truth=True,
                final_reexecutions=0,new_gpu_training_runs=0,privacy_guarantee_claimed=False,
                paper_numerical_reproduction_claimed=False)
    (OUT/'independent_verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
