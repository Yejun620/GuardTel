"""Fresh-window consistency experiment with separated construction and oracle phases."""
import argparse,hashlib,json,time,zipfile
from pathlib import Path
import numpy as np
from research.four_field import FIELDS,edges_for,answer_cells,answer_rows
from research.consistency import postprocess_release,project_simplex,feasibility


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load_rows(cfg,role):
    import pandas as pd
    member=cfg['windows'][role]
    with zipfile.ZipFile(cfg['zip_path']) as z:
        with z.open(member) as stream:df=pd.read_csv(stream,nrows=cfg['public_n'],low_memory=False)
    if len(df)!=cfg['public_n']:raise ValueError('Archive must have the configured public fixed size')
    df.columns=df.columns.str.strip()
    proto=df['Proto'].astype(str).str.strip().map({'TCP':0,'UDP':1,'ICMP':2}).fillna(3).to_numpy(int)
    port=pd.to_numeric(df['Dst Pt']).map({v:i for i,v in enumerate([0,22,53,80,443])}).fillna(5).to_numpy(int)
    def amount(x):
        text=str(x).strip()
        return float(text[:-1])*1e6 if text.endswith('M') else float(text)
    values=df['Bytes'].map(amount).to_numpy(float)
    packets=pd.to_numeric(df['Packets']).to_numpy(float)
    if not np.isfinite(values).all() or not np.isfinite(packets).all():raise ValueError('Invalid source numeric values')
    if np.any(values!=np.rint(values)) or np.any(packets!=np.rint(packets)):raise ValueError('Require integer telemetry units')
    rows=np.column_stack([proto,port,values.clip(0,cfg['byte_cap']),packets.clip(0,cfg['packet_cap'])])
    dates=pd.to_datetime(df['Date first seen'],errors='raise')
    return rows,dict(member=member,rows=len(rows),first_timestamp=str(dates.min()),last_timestamp=str(dates.max()),prepared_sha256=hashlib.sha256(rows.astype('<f8').tobytes()).hexdigest())


def signed_release(rows,edges,cfg,seed):
    shape=(4,6,len(edges['bytes'])-1,len(edges['packets'])-1)
    indices=[rows[:,0].astype(int),rows[:,1].astype(int)]
    for i,f in enumerate(('bytes','packets'),2):indices.append(np.searchsorted(edges[f],rows[:,i],side='right')-1)
    flat=np.ravel_multi_index(indices,shape);cells=int(np.prod(shape));rng=np.random.default_rng(seed)
    counts=np.bincount(flat,minlength=cells).astype(float)+rng.laplace(0,2/cfg['eps_count'],cells)
    sums=np.bincount(flat,weights=rows[:,2],minlength=cells)+rng.laplace(0,2*cfg['byte_cap']/cfg['eps_sum'],cells)
    return dict(counts=counts.reshape(shape),sums=sums.reshape(shape),byte_edges=edges['bytes'],packet_edges=edges['packets'])


def correct(signed,cfg,method):
    if method in ('sequential','joint'):
        return postprocess_release(signed,cfg['public_n'],method=method,count_noise_scale=2/cfg['eps_count'],sum_noise_scale=2*cfg['byte_cap']/cfg['eps_sum'])
    c=np.maximum(0,signed['counts']) if method=='baseline_clamp' else project_simplex(signed['counts'],cfg['public_n'])
    s=np.clip(signed['sums'],0,cfg['byte_cap']*c);release=dict(signed,counts=c,sums=s)
    return release,feasibility(release,cfg['public_n'])


def freeze(out):
    cfg_path=Path('research/consistency_config.json');cfg=json.loads(cfg_path.read_text())
    out.mkdir(parents=True,exist_ok=False)
    qb=Path(cfg['workload'])/'queries.json';wm=json.loads((Path(cfg['workload'])/'manifest.json').read_text())
    assert sha(qb)==wm['queries_sha256']
    plan=dict(config=cfg,config_hash=sha(cfg_path),query_hash=sha(qb),archive_hash=sha(cfg['zip_path']),
        dependency_hashes={p:sha(p) for p in ['research/consistency_experiment.py','research/consistency.py','research/four_field.py','research/marginals.py','research/representations.py','research/requirements-lock.txt']},
        roles=['development','validation','test'],query_policy='all 1456 existing public templates per fresh archive; archive replication, not unseen query identities',
        primary_objective='0.5 mean COUNT stabilized relative error + 0.5 mean SUM stabilized relative error; floors1 and1048576',
        selection='choose one method on validation, averaged over all5 seeds; tie by maximum serialized bytes then method name; never reselect on test',
        privacy='paired same signed Laplace release per window/seed; methods postprocess only; fixed public N replacement; seeded offline study, not certified DP')
    (out/'plan.json').write_text(json.dumps(plan,indent=2)+'\n');(out/'plan.sha256').write_text(sha(out/'plan.json')+'\n')
    print('Frozen fresh-window plan',sha(out/'plan.json'))


def load(out):
    assert sha(out/'plan.json')==(out/'plan.sha256').read_text().strip()
    p=json.loads((out/'plan.json').read_text());cfg=p['config'];qpath=Path(cfg['workload'])/'queries.json'
    assert sha(qpath)==p['query_hash']
    for path,h in p['dependency_hashes'].items():assert sha(path)==h,path
    qs=json.loads(qpath.read_text());assert len(qs)==1456
    return p,cfg,qs


def construct(out):
    from research.marginals import project_marginals,answer_marginals
    p,cfg,qs=load(out)
    assert sha(cfg['zip_path'])==p['archive_hash']
    destination=out/'construction.json'
    if destination.exists():raise FileExistsError('Construction already complete')
    edges=edges_for('log',cfg,[q for q in qs if q['split']=='development']);records=[];provenance={}
    for role in p['roles']:
        data,provenance[role]=load_rows(cfg,role)
        for seed in cfg['seeds']:
            signed=signed_release(data,edges,cfg,seed)
            folder=out/role/str(seed);folder.mkdir(parents=True,exist_ok=False)
            np.savez_compressed(folder/'signed.npz',**signed)
            signed_hash=sha(folder/'signed.npz')
            for method in cfg['methods']:
                start=time.perf_counter();release,diag=correct(signed,cfg,method)
                seconds=time.perf_counter()-start
                if method!='baseline_clamp':assert abs(release['counts'].sum()-cfg['public_n'])<1e-6
                if method in ('sequential','joint'):
                    assert diag['max_lower_sum_violation']<=1e-5 and diag['max_upper_sum_violation']<=1e-5
                target=folder/method;target.mkdir();np.savez_compressed(target/'release.npz',**release)
                meta=dict(fields=FIELDS,protocol_labels=['TCP','UDP','ICMP','OTHER'],port_labels=[0,22,53,80,443,'OTHER'],public_n=cfg['public_n'],byte_cap=cfg['byte_cap'],packet_cap=cfg['packet_cap'],eps_count=cfg['eps_count'],eps_sum=cfg['eps_sum'],method=method,source_signed_hash=signed_hash,privacy=p['privacy'],serving='one 4D release; combine disjoint whole cells; unsupported partial cells; derive all marginals from joint')
                (target/'metadata.json').write_text(json.dumps(meta,indent=2))
                with np.load(target/'release.npz') as z:stored={k:z[k] for k in z.files}
                predictions=[answer_cells(stored,q) for q in qs];assert all(v is not None and np.isfinite(v) for v in predictions)
                # Independently exercise marginal derivation on public supported templates.
                mm=project_marginals(stored,[['protocol','port','bytes'],['protocol','port','packets'],['protocol','bytes','packets'],['port','bytes','packets']])
                for i in range(0,len(qs),71):np.testing.assert_allclose(answer_marginals(mm,edges,qs[i])['value'],predictions[i],rtol=1e-10,atol=1e-6)
                records.append(dict(role=role,seed=seed,method=method,projection_seconds=seconds,diagnostics=diag,retained_bytes=sum(f.stat().st_size for f in target.iterdir()),release_hash=sha(target/'release.npz'),signed_hash=signed_hash,predictions=predictions))
            print('constructed',role,seed,flush=True)
        del data
    report=dict(plan_hash=sha(out/'plan.json'),provenance=provenance,query_ids=[q['id'] for q in qs],records=records)
    destination.write_text(json.dumps(report,indent=2));(out/'construction.sha256').write_text(sha(destination)+'\n')


def evaluate(out,role):
    p,cfg,qs=load(out)
    assert sha(out/'construction.json')==(out/'construction.sha256').read_text().strip()
    report=json.loads((out/'construction.json').read_text());assert report['plan_hash']==sha(out/'plan.json')
    resultpath=out/f'{role}_evaluation.json'
    if resultpath.exists():raise FileExistsError('Refuse evaluation overwrite')
    selection=None
    if role=='test':
        assert sha(out/'validation_evaluation.json')==(out/'validation_evaluation.sha256').read_text().strip()
        selection=json.loads((out/'validation_evaluation.json').read_text())['selected_method']
    data,provenance=load_rows(cfg,role);assert provenance==report['provenance'][role]
    truth=np.array([answer_rows(data,q,cfg['public_n']) for q in qs]);support=np.array([answer_rows(data,dict(q,aggregate='count'),cfg['public_n']) for q in qs])
    (out/f'{role}_offline_oracle.json').write_text(json.dumps(dict(query_ids=report['query_ids'],truth=truth.tolist(),support=support.tolist()),indent=2))
    summaries=[]
    for method in cfg['methods']:
        rr=[r for r in report['records'] if r['role']==role and r['method']==method];assert len(rr)==len(cfg['seeds'])
        errors=abs(np.array([r['predictions'] for r in rr])-truth);metrics={};objectiveparts=[]
        for agg,floor in [('count',1),('sum_bytes',1048576)]:
            ix=np.array([q['aggregate']==agg for q in qs]);objectiveparts.append(float((errors[:,ix]/np.maximum(abs(truth[ix]),floor)).mean()))
            metrics[agg]={}
            for label,stratum in [('all',np.ones(len(qs),bool)),('zero',support==0),('rare',(support>0)&(support<=50)),('common',support>50)]:
                e=errors[:,ix&stratum];metrics[agg][label]=dict(queries=int((ix&stratum).sum()),mae=float(e.mean()) if e.size else None,p95=float(np.quantile(e,.95)) if e.size else None)
        summary=dict(method=method,objective=sum(objectiveparts)/2,metrics=metrics,min_bytes=min(r['retained_bytes'] for r in rr),max_bytes=max(r['retained_bytes'] for r in rr),mean_projection_seconds=float(np.mean([r['projection_seconds'] for r in rr])),seed_objectives=[float(np.mean([np.mean(errors[i,np.array([q['aggregate']==agg for q in qs])]/np.maximum(abs(truth[np.array([q['aggregate']==agg for q in qs])]),floor)) for agg,floor in [('count',1),('sum_bytes',1048576)]])) for i in range(len(rr))])
        summaries.append(summary);print(role,method,'objective',summary['objective'],'MAE',[metrics[a]['all']['mae'] for a in ('count','sum_bytes')],flush=True)
    if role=='validation':selection=min(summaries,key=lambda x:(x['objective'],x['max_bytes'],x['method']))['method']
    result=dict(role=role,selected_method=selection,summaries=summaries,plan_hash=sha(out/'plan.json'),construction_hash=sha(out/'construction.json'),test_retuned=False)
    resultpath.write_text(json.dumps(result,indent=2));(out/f'{role}_evaluation.sha256').write_text(sha(resultpath)+'\n')
    print('Frozen validation choice:',selection)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['freeze','construct','development','validation','test']);p.add_argument('--out',required=True);a=p.parse_args();out=Path(a.out)
    if a.phase=='freeze':freeze(out)
    elif a.phase=='construct':construct(out)
    else:evaluate(out,a.phase)
