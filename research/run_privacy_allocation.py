"""Timeboxed, frozen public-workload privacy allocation experiment."""
import argparse,hashlib,itertools,json,time,zipfile
from pathlib import Path
import numpy as np
from research.four_field import FIELDS,edges_for,answer_rows,answer_cells
from research.consistency_experiment import signed_release,correct
from research.marginals import answer_marginals


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def data_block(cfg,role):
    import pandas as pd
    with zipfile.ZipFile(cfg['zip_path']) as z:
        with z.open(cfg['windows'][role]) as f:df=pd.read_csv(f,nrows=cfg['start_row']+cfg['public_n'],low_memory=False).iloc[cfg['start_row']:].copy()
    assert len(df)==cfg['public_n'];df.columns=df.columns.str.strip()
    protocol=df['Proto'].astype(str).str.strip().map({'TCP':0,'UDP':1,'ICMP':2}).fillna(3).to_numpy(int)
    port=pd.to_numeric(df['Dst Pt']).map({v:i for i,v in enumerate([0,22,53,80,443])}).fillna(5).to_numpy(int)
    def amount(v):
        s=str(v).strip();return float(s[:-1])*1e6 if s.endswith('M') else float(s)
    b=df['Bytes'].map(amount).to_numpy(float);p=pd.to_numeric(df['Packets']).to_numpy(float)
    assert np.isfinite(b).all() and np.isfinite(p).all()
    assert np.allclose(b,np.rint(b),rtol=0,atol=1e-6) and np.allclose(p,np.rint(p),rtol=0,atol=1e-6)
    b=np.rint(b);p=np.rint(p)
    rows=np.column_stack([protocol,port,b.clip(0,cfg['byte_cap']),p.clip(0,cfg['packet_cap'])])
    dates=pd.to_datetime(df['Date first seen']);return rows,dict(member=cfg['windows'][role],start_row=cfg['start_row'],rows=len(rows),timestamp_min=str(dates.min()),timestamp_max=str(dates.max()),prepared_hash=hashlib.sha256(rows.astype('<f8').tobytes()).hexdigest())


def freeze(out):
    cfg=json.loads(Path('research/privacy_allocation_config.json').read_text());out.mkdir(parents=True,exist_ok=False)
    qpath=Path(cfg['workload'])/'queries.json';manifest=json.loads((qpath.parent/'manifest.json').read_text());assert sha(qpath)==manifest['queries_sha256']
    plan=dict(config=cfg,query_hash=sha(qpath),archive_hash=sha(cfg['zip_path']),code_hashes={p:sha(p) for p in ['research/run_privacy_allocation.py','research/privacy_allocation.py','research/consistency.py','research/consistency_experiment.py','research/four_field.py','research/marginals.py']},
        roles=['development','validation','test'],policies=['uniform','frequency','cell_weighted','full_grid'],
        primary='equal mean stabilized relative COUNT/SUM errors; floors1 and1048576',
        selection='validation mean across allseeds; tie maximum retainedbytes thenpolicyname; never reselect ontest',
        scope='record-index-disjoint next50k archives; reusedpublictemplates; not timestamp-independent data',privacy='separate epsilon2 mechanism perpolicy; publicweights; seeded offline comparisons, not DP deployment')
    (out/'plan.json').write_text(json.dumps(plan,indent=2));(out/'plan.sha256').write_text(sha(out/'plan.json')+'\n');print('Frozen',sha(out/'plan.json'))


def load(out):
    assert sha(out/'plan.json')==(out/'plan.sha256').read_text().strip();plan=json.loads((out/'plan.json').read_text())
    for p,h in plan['code_hashes'].items():assert sha(p)==h
    cfg=plan['config'];qp=Path(cfg['workload'])/'queries.json';assert sha(qp)==plan['query_hash']
    return plan,cfg,json.loads(qp.read_text())


def construct(out):
    from research.privacy_allocation import public_weights,release_marginals
    plan,cfg,qs=load(out);assert sha(cfg['zip_path'])==plan['archive_hash']
    edges=edges_for('log',cfg,[q for q in qs if q['split']=='development']);families=[list(c) for c in itertools.combinations(FIELDS,3)]
    weights={policy:public_weights(qs,edges,families,policy) for policy in plan['policies'] if policy!='full_grid'}
    records=[];provenance={}
    for role in plan['roles']:
        data,provenance[role]=data_block(cfg,role)
        for seed in cfg['seeds']:
            for policy in plan['policies']:
                start=time.perf_counter();folder=out/role/str(seed)/policy;folder.mkdir(parents=True,exist_ok=False)
                if policy=='full_grid':
                    release,diag=correct(signed_release(data,edges,dict(cfg,eps_count=1,eps_sum=1),seed),dict(cfg,eps_count=1,eps_sum=1),'sequential')
                    np.savez_compressed(folder/'release.npz',**release)
                    predictions=[answer_cells(release,q) for q in qs]
                    diag=dict(diag,epsilon_total=2)
                else:
                    mm,diag=release_marginals(data,edges,families,weights[policy],eps_total=2,seed=seed,byte_cap=cfg['byte_cap'],public_n=cfg['public_n'])
                    arrays={k+'__'+t:v[t] for k,v in mm.items() for t in ('counts','sums')};arrays.update({f+'_edges':e for f,e in edges.items()});np.savez_compressed(folder/'release.npz',**arrays)
                    predictions=[answer_marginals(mm,edges,q)['value'] for q in qs]
                assert all(v is not None and np.isfinite(v) for v in predictions)
                meta=dict(fields=FIELDS,protocol_labels=['TCP','UDP','ICMP','OTHER'],port_labels=[0,22,53,80,443,'OTHER'],public_n=cfg['public_n'],byte_cap=cfg['byte_cap'],packet_cap=cfg['packet_cap'],policy=policy,weights=weights.get(policy),families=families if policy!='full_grid' else [FIELDS],epsilon_total=2,privacy=plan['privacy'],routing='one covering table minimum cells lexical; no overlapping addition')
                (folder/'metadata.json').write_text(json.dumps(meta,indent=2))
                records.append(dict(role=role,seed=seed,policy=policy,diagnostics=diag,predictions=predictions,retained_bytes=sum(p.stat().st_size for p in folder.iterdir()),construction_seconds=time.perf_counter()-start,release_hash=sha(folder/'release.npz')))
            print('built',role,seed,flush=True)
    (out/'construction.json').write_text(json.dumps(dict(plan_hash=sha(out/'plan.json'),weights=weights,provenance=provenance,records=records),indent=2));(out/'construction.sha256').write_text(sha(out/'construction.json')+'\n')


def evaluate(out,role):
    plan,cfg,qs=load(out);assert sha(out/'construction.json')==(out/'construction.sha256').read_text().strip()
    if (out/f'{role}_evaluation.json').exists():raise FileExistsError('Refuse overwrite')
    cr=json.loads((out/'construction.json').read_text());selection=None
    if role=='test':
        assert sha(out/'validation_evaluation.json')==(out/'validation_evaluation.sha256').read_text().strip()
        selection=json.loads((out/'validation_evaluation.json').read_text())['selected_policy']
    data,provenance=data_block(cfg,role);assert provenance==cr['provenance'][role]
    truth=np.array([answer_rows(data,q,cfg['public_n']) for q in qs]);support=np.array([answer_rows(data,dict(q,aggregate='count'),cfg['public_n']) for q in qs])
    (out/f'{role}_offline_oracle.json').write_text(json.dumps(dict(truth=truth.tolist(),support=support.tolist(),query_ids=[q['id'] for q in qs])))
    summaries=[]
    for policy in plan['policies']:
        rows=[r for r in cr['records'] if r['role']==role and r['policy']==policy];assert len(rows)==len(cfg['seeds'])
        err=abs(np.array([r['predictions'] for r in rows])-truth);metrics={};scores=[]
        for agg,floor in [('count',1),('sum_bytes',1048576)]:
            ix=np.array([q['aggregate']==agg for q in qs]);scores.append(float((err[:,ix]/np.maximum(abs(truth[ix]),floor)).mean()));metrics[agg]={}
            for label,mask in [('all',np.ones(len(qs),bool)),('zero',support==0),('rare',(support>0)&(support<=50)),('common',support>50)]:
                e=err[:,ix&mask];metrics[agg][label]=dict(queries=int((ix&mask).sum()),mae=float(e.mean()) if e.size else None,median=float(np.median(e)) if e.size else None,p95=float(np.quantile(e,.95)) if e.size else None)
        summary=dict(policy=policy,objective=sum(scores)/2,metrics=metrics,min_bytes=min(r['retained_bytes'] for r in rows),max_bytes=max(r['retained_bytes'] for r in rows));summaries.append(summary)
        print(role,policy,'objective',summary['objective'],'MAE',[metrics[a]['all']['mae'] for a in ('count','sum_bytes')],flush=True)
    if role=='validation':selection=min(summaries,key=lambda s:(s['objective'],s['max_bytes'],s['policy']))['policy']
    result=dict(role=role,selected_policy=selection,summaries=summaries,plan_hash=sha(out/'plan.json'),construction_hash=sha(out/'construction.json'),test_retuned=False)
    (out/f'{role}_evaluation.json').write_text(json.dumps(result,indent=2));(out/f'{role}_evaluation.sha256').write_text(sha(out/f'{role}_evaluation.json')+'\n');print('Choice',selection)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['freeze','construct','development','validation','test']);p.add_argument('--out',required=True);a=p.parse_args();out=Path(a.out)
    if a.phase=='freeze':freeze(out)
    elif a.phase=='construct':construct(out)
    else:evaluate(out,a.phase)
