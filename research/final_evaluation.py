"""Frozen final comparison; validation choices never reselected on final results."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def objective(queries,truth,pred,n):
    if any(v is None for v in pred):return None
    t=np.asarray(truth);v=np.asarray(pred);scores=[]
    for agg,floor in [('count',1),('sum_bytes',1048576)]:
        ix=np.array([q['aggregate']==agg for q in queries])
        scores.append(float(np.mean(abs(v[ix]-t[ix])/np.maximum(abs(t[ix]),floor))))
    return sum(scores)/2


def freeze(out):
    out.mkdir(parents=True,exist_ok=False)
    origin=Path('research/runs/validation-v1')
    assert digest(origin/'plan.json')==(origin/'plan.sha256').read_text().strip()
    old=json.loads((origin/'plan.json').read_text())
    evaluation=json.loads((origin/'evaluation.json').read_text())
    assert evaluation['plan_hash']==digest(origin/'plan.json')
    assert evaluation['prediction_hash']==digest(origin/'predictions.json')
    plan=dict(old,version=1,split='final_test',validation_choices=evaluation['winners'],
        validation_plan_hash=digest(origin/'plan.json'),validation_evaluation_hash=digest(origin/'evaluation.json'),
        source_hash=json.loads((origin/'offline_oracle.json').read_text())['source_hash'],
        code_hash=digest(__file__),final_policy='report frozen validation choices and all comparators; never reselect on final truth')
    plan['dependency_hashes']={str(p):digest(p) for p in sorted(Path('research').glob('*.py'))}
    plan['dependency_hashes']['research/requirements-lock.txt']=digest('research/requirements-lock.txt')
    plan['freeze_date']='2026-11-04'
    plan['scope']='retention-allocation CIDDS experiment; separate from GuardTel Answer/Abstain final suite'
    plan['primary_metric']='equal aggregate stabilized-relative MAE; full-coverage objective only; unsupported never zero'
    plan['secondary_metrics']='COUNT/SUM MAE,p95,coverage,zero/rare/common support,per-aggregate sampling SD,common-supported errors'
    plan['comparison_restriction']='different supported subsets are not comparable; selected method stays fixed across all seeds'
    for row in plan['rows']:
        root=Path(row['bundle'])
        assert set(row['file_hashes'])=={p.name for p in root.iterdir()}
        for name,h in row['file_hashes'].items():assert digest(root/name)==h
        assert sum(p.stat().st_size for p in root.iterdir())==row['bytes']<=row['cap']
    (out/'plan.json').write_text(json.dumps(plan,indent=2)+'\n')
    (out/'plan.sha256').write_text(digest(out/'plan.json')+'\n')
    print('Final plan frozen; no final predictions or truths computed:',digest(out/'plan.json'))


def load(out):
    assert digest(out/'plan.json')==(out/'plan.sha256').read_text().strip()
    plan=json.loads((out/'plan.json').read_text());assert digest(__file__)==plan['code_hash']
    assert digest(plan['workload'])==plan['workload_hash']
    qs=[q for q in json.loads(Path(plan['workload']).read_text()) if q['split']=='final_test']
    assert len(qs)==1088
    for path,h in plan['dependency_hashes'].items():assert digest(path)==h
    return plan,qs


def predict(out):
    from research.serve_hybrid import serve
    plan,qs=load(out);records=[]
    if (out/'predictions.json').exists():raise FileExistsError('Refuse prediction overwrite')
    for row in plan['rows']:
        bundle=Path(row['bundle'])
        for name,h in row['file_hashes'].items():assert digest(bundle/name)==h
        for draw in plan['serving_seeds']:
            answers,routes=serve(bundle,qs,draw,plan['sample_rows'])
            records.append(dict(seed=row['seed'],width=row['width'],cap=row['cap'],strategy=row['strategy'],bytes=row['bytes'],draw=draw,answers=answers,routes=routes))
        print('predicted',row['cap'],row['width'],row['strategy'],row['seed'],flush=True)
    (out/'predictions.json').write_text(json.dumps(records,indent=2));(out/'predictions.sha256').write_text(digest(out/'predictions.json')+'\n')


def score(out):
    import pandas as pd
    from research.four_field import FIELDS,answer_rows
    plan,qs=load(out)
    assert digest(out/'predictions.json')==(out/'predictions.sha256').read_text().strip()
    if (out/'evaluation.json').exists():raise FileExistsError('Refuse evaluation overwrite')
    records=json.loads((out/'predictions.json').read_text())
    assert digest(plan['source'])==plan['source_hash']
    raw=pd.read_csv(plan['source'])[FIELDS].to_numpy(float);n=len(raw)
    truth=[answer_rows(raw,q,n) for q in qs]
    support=[answer_rows(raw,dict(q,aggregate='count'),n) for q in qs]
    (out/'offline_oracle.json').write_text(json.dumps(dict(query_ids=[q['id'] for q in qs],truth=truth,support=support,source_hash=digest(plan['source'])),indent=2))
    summaries=[]
    for cap in (32768,65536):
        for width,strategy in [(16,'generator_only'),(16,'uniform'),(16,'discrepancy'),(0,'uniform'),(0,'discrepancy')]:
            group=[r for r in records if (r['cap'],r['width'],r['strategy'])==(cap,width,strategy)]
            assert len(group)==9
            scores=[objective(qs,truth,r['answers'],n) for r in group];eligible=all(s is not None for s in scores)
            metrics={}
            for agg in ('count','sum_bytes'):
                metrics[agg]={}
                for label,subset in [('all',np.ones(len(qs),bool)),('zero',np.array(support)==0),('rare',(np.array(support)>0)&(np.array(support)<=50)),('common',np.array(support)>50)]:
                    errors=[];covered=0;total=0
                    for r in group:
                        for i,q in enumerate(qs):
                            if q['aggregate']!=agg or not subset[i]:continue
                            total+=1
                            if r['answers'][i] is not None:covered+=1;errors.append(abs(r['answers'][i]-truth[i]))
                    metrics[agg][label]=dict(covered=covered,total=total,mae=float(np.mean(errors)) if errors else None,p95=float(np.quantile(errors,.95)) if errors else None)
            common=np.ones(len(qs),bool)
            for other in records:
                if other['cap']==cap:common &= np.array([v is not None for v in other['answers']])
            common_metrics={}
            for agg in ('count','sum_bytes'):
                mask=common & np.array([q['aggregate']==agg for q in qs])
                errors=[abs(r['answers'][i]-truth[i]) for r in group for i in np.flatnonzero(mask)]
                common_metrics[agg]=dict(query_ids=[q['id'] for q,m in zip(qs,mask) if m],mae=float(np.mean(errors)) if errors else None)
            sampling=[]
            for seed in plan['model_seeds']:
                draws=[r for r in group if r['seed']==seed]
                arr=np.array([[np.nan if a is None else a for a in r['answers']] for r in draws])
                valid=np.isfinite(arr).all(0);sampling.append(dict(seed=seed,by_aggregate={agg:float(np.std(arr[:,valid & np.array([q['aggregate']==agg for q in qs])],axis=0,ddof=1).mean()) for agg in ('count','sum_bytes')}))
            item=dict(id=f'width{width}-{strategy}',cap=cap,eligible=eligible,objective=float(np.mean(scores)) if eligible else None,max_bytes=max(r['bytes'] for r in group),metrics=metrics,sampling=sampling,common_supported=common_metrics)
            summaries.append(item);print(cap,item['id'],'eligible',eligible,'score',item['objective'],'MAE',[metrics[a]['all']['mae'] for a in ('count','sum_bytes')],flush=True)
    choices=plan['validation_choices']
    (out/'evaluation.json').write_text(json.dumps(dict(plan_hash=digest(out/'plan.json'),prediction_hash=digest(out/'predictions.json'),summaries=summaries,validation_choices=choices,final_queries_scored=True),indent=2))
    print('Previously selected configurations (unchanged):',choices)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['freeze','predict','score']);p.add_argument('--out',required=True);a=p.parse_args()
    globals()[a.phase](Path(a.out))
