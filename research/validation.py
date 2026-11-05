"""Three-phase frozen validation: plan, retained-only predictions, offline score."""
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
    source=Path('research/runs/hybrid-v2');r=json.loads((source/'selection.json').read_text())
    assert digest(source/'selection.json')==(source/'selection.sha256').read_text().strip()
    rows=[x for x in r['runs'] if x['feasible'] and x['width'] in (0,16) and x['cap'] in (32768,65536)]
    for row in rows:
        bundle=Path(row['bundle']);row['file_hashes']={f.name:digest(f) for f in bundle.iterdir()}
    plan=dict(version=1,selection_hash=digest(source/'selection.json'),workload='research/workloads/v1/queries.json',
        workload_hash=r['workload_hash'],split='validation',rows=rows,model_seeds=[7,17,27],serving_seeds=[7001,7002,7003],sample_rows=100000,
        source='research/runs/privbayes-corr-7/offline/source.csv',
        objective='equal mean of COUNT and SUM stabilized relative MAEs; denominator floors 1 and 1048576',
        eligibility='full validation coverage on every model and serving seed; no omitted unsupported query',
        tie_break='objective, maximum retained bytes, lexical method ID',
        strata='zero count=0; rare=1..50; common>50',final_policy='no final answers computed; no refit after validation selection',
        code_hash=digest(__file__))
    # Do not carry development answers/rank traces into the validation plan.
    for row in rows:
        for k in ('predictions','scores','routes','coverage'):row.pop(k,None)
    (out/'plan.json').write_text(json.dumps(plan,indent=2)+'\n');(out/'plan.sha256').write_text(digest(out/'plan.json')+'\n')
    print('Frozen plan:',len(rows),'bundles;',len(rows)*3,'prediction passes')


def load(out):
    assert digest(out/'plan.json')==(out/'plan.sha256').read_text().strip()
    plan=json.loads((out/'plan.json').read_text());assert digest(__file__)==plan['code_hash']
    assert digest(plan['workload'])==plan['workload_hash']
    qs=[q for q in json.loads(Path(plan['workload']).read_text()) if q['split']=='validation']
    assert len(qs)==276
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
            sampling=[]
            for seed in plan['model_seeds']:
                draws=[r for r in group if r['seed']==seed]
                arr=np.array([[np.nan if a is None else a for a in r['answers']] for r in draws])
                valid=np.isfinite(arr).all(0);sampling.append(dict(seed=seed,covered_queries=int(valid.sum()),mean_per_query_sample_sd=float(np.std(arr[:,valid],axis=0,ddof=1).mean())))
            item=dict(id=f'width{width}-{strategy}',cap=cap,eligible=eligible,objective=float(np.mean(scores)) if eligible else None,max_bytes=max(r['bytes'] for r in group),metrics=metrics,sampling=sampling)
            summaries.append(item);print(cap,item['id'],'eligible',eligible,'score',item['objective'],'MAE',[metrics[a]['all']['mae'] for a in ('count','sum_bytes')],flush=True)
    winners={}
    for cap in (32768,65536):
        eligible=[x for x in summaries if x['cap']==cap and x['eligible']]
        winners[str(cap)]=min(eligible,key=lambda x:(x['objective'],x['max_bytes'],x['id']))['id'] if eligible else None
    (out/'evaluation.json').write_text(json.dumps(dict(plan_hash=digest(out/'plan.json'),prediction_hash=digest(out/'predictions.json'),summaries=summaries,winners=winners,final_queries_scored=False),indent=2))
    print('Validation choices:',winners)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['freeze','predict','score']);p.add_argument('--out',required=True);a=p.parse_args()
    globals()[a.phase](Path(a.out))
