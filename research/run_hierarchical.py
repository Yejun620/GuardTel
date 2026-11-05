"""New-block literature-grounded strategy comparison and nonprivate reference."""
import argparse,json,time
from pathlib import Path
import numpy as np
from research.run_privacy_allocation import data_block,sha
from research.consistency_experiment import signed_release,correct
from research.four_field import FIELDS,edges_for,answer_cells,answer_rows


def freeze(out):
    cfg=json.loads(Path('research/hierarchical_config.json').read_text());out.mkdir(parents=True,exist_ok=False)
    qpath=Path(cfg['workload'])/'queries.json';assert sha(qpath)==json.loads((qpath.parent/'manifest.json').read_text())['queries_sha256']
    paths=['research/run_hierarchical.py','research/hierarchical_baseline.py','research/run_privacy_allocation.py','research/consistency_experiment.py','research/consistency.py','research/four_field.py','research/representations.py']
    plan=dict(config=cfg,archive_hash=sha(cfg['zip_path']),workload_hash=sha(qpath),code_hashes={p:sha(p) for p in paths},roles=['development','validation','test'],source_scope='next unscored record indices; reused templates, not independent network',selection='private methods only, validation mean objective over5seeds; tie maximum complete bytes then name',privacy='two private mechanisms each ideal epsilon2; seeded experimental alternatives not jointly private; exact reduced table explicitly nonprivate')
    (out/'plan.json').write_text(json.dumps(plan,indent=2));(out/'plan.sha256').write_text(sha(out/'plan.json')+'\n');print('Frozen',sha(out/'plan.json'))


def load(out):
    assert sha(out/'plan.json')==(out/'plan.sha256').read_text().strip();plan=json.loads((out/'plan.json').read_text())
    for path,h in plan['code_hashes'].items():assert sha(path)==h,path
    cfg=plan['config'];qpath=Path(cfg['workload'])/'queries.json';assert sha(qpath)==plan['workload_hash']
    return plan,cfg,json.loads(qpath.read_text())


def construct(out):
    from research.hierarchical_baseline import release_hierarchical
    plan,cfg,qs=load(out);assert sha(cfg['zip_path'])==plan['archive_hash']
    edges=edges_for('log',cfg,[q for q in qs if q['split']=='development']);records=[];sources={}
    for role in plan['roles']:
        rows,sources[role]=data_block(cfg,role)
        folder=out/role/'exact_reduced_nonprivate';folder.mkdir(parents=True,exist_ok=False)
        np.savez_compressed(folder/'table.npz',table=rows)
        meta=dict(fields=FIELDS,protocol_labels=['TCP','UDP','ICMP','OTHER'],port_labels=[0,22,53,80,443,'OTHER'],byte_cap=cfg['byte_cap'],packet_cap=cfg['packet_cap'],public_n=cfg['public_n'],mode='NONPRIVATE exact reduced clipped/grouped table; not full original raw telemetry')
        (folder/'metadata.json').write_text(json.dumps(meta,indent=2));records.append(dict(role=role,method='exact_reduced_nonprivate',seed=None,retained_bytes=sum(p.stat().st_size for p in folder.iterdir()),diagnostics={'privacy':'none'},predictions=None))
        for seed in cfg['seeds']:
            for method in ('flat_consistent','hierarchical'):
                start=time.perf_counter()
                if method=='flat_consistent':release,diag=correct(signed_release(rows,edges,cfg,seed),cfg,'sequential')
                else:release,diag=release_hierarchical(rows,edges,seed,cfg['public_n'],eps_count=cfg['eps_count'],eps_sum=cfg['eps_sum'],byte_cap=cfg['byte_cap'],branching=cfg['branching'])
                build_seconds=time.perf_counter()-start;folder=out/role/str(seed)/method;folder.mkdir(parents=True,exist_ok=False)
                np.savez_compressed(folder/'release.npz',**release)
                metadata=dict(meta,mode=method,eps_count=1,eps_sum=1,branching=cfg['branching'] if method=='hierarchical' else None,privacy=plan['privacy'],description='retain leaf counts/sums and public bin edges; construction tree measurements are discarded')
                (folder/'metadata.json').write_text(json.dumps(metadata,indent=2))
                with np.load(folder/'release.npz') as z:saved={k:z[k] for k in z.files}
                predictions=[answer_cells(saved,q) for q in qs];assert all(v is not None and np.isfinite(v) for v in predictions)
                records.append(dict(role=role,seed=seed,method=method,retained_bytes=sum(p.stat().st_size for p in folder.iterdir()),build_seconds=build_seconds,diagnostics=diag,predictions=predictions,release_hash=sha(folder/'release.npz')))
            print('built',role,seed,flush=True)
    (out/'construction.json').write_text(json.dumps(dict(plan_hash=sha(out/'plan.json'),sources=sources,records=records),indent=2));(out/'construction.sha256').write_text(sha(out/'construction.json')+'\n')


def evaluate(out,role):
    plan,cfg,qs=load(out);assert sha(out/'construction.json')==(out/'construction.sha256').read_text().strip()
    dest=out/f'{role}_evaluation.json'
    if dest.exists():raise FileExistsError('Refuse overwrite')
    construction=json.loads((out/'construction.json').read_text());selected=None
    if role=='test':
        assert sha(out/'validation_evaluation.json')==(out/'validation_evaluation.sha256').read_text().strip()
        selected=json.loads((out/'validation_evaluation.json').read_text())['selected_private_method']
    rows,source=data_block(cfg,role);assert source==construction['sources'][role]
    truth=np.array([answer_rows(rows,q,cfg['public_n']) for q in qs])
    (out/f'{role}_offline_oracle.json').write_text(json.dumps(dict(query_ids=[q['id'] for q in qs],truth=truth.tolist())))
    summaries=[]
    for method in cfg['methods']:
        rr=[r for r in construction['records'] if r['role']==role and r['method']==method]
        if method=='exact_reduced_nonprivate':
            with np.load(out/role/method/'table.npz') as z:table=z['table']
            estimates=np.array([[answer_rows(table,q,cfg['public_n']) for q in qs]])
        else:estimates=np.array([r['predictions'] for r in rr])
        errors=abs(estimates-truth);metrics={};objectives=[]
        for agg,floor in [('count',1),('sum_bytes',1048576)]:
            mask=np.array([q['aggregate']==agg for q in qs]);e=errors[:,mask];metrics[agg]=dict(mae=float(e.mean()),median=float(np.median(e)),p95=float(np.quantile(e,.95)),seed_mae=e.mean(1).tolist());objectives.append(float((e/np.maximum(abs(truth[mask]),floor)).mean()))
        summary=dict(method=method,objective=sum(objectives)/2,metrics=metrics,min_bytes=min(r['retained_bytes'] for r in rr),max_bytes=max(r['retained_bytes'] for r in rr));summaries.append(summary);print(role,method,summary,flush=True)
    if role=='validation':selected=min([s for s in summaries if s['method']!='exact_reduced_nonprivate'],key=lambda s:(s['objective'],s['max_bytes'],s['method']))['method']
    dest.write_text(json.dumps(dict(role=role,selected_private_method=selected,summaries=summaries,plan_hash=sha(out/'plan.json'),construction_hash=sha(out/'construction.json'),test_retuned=False),indent=2));(out/f'{role}_evaluation.sha256').write_text(sha(dest)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['freeze','construct','development','validation','test']);p.add_argument('--out',required=True);a=p.parse_args();out=Path(a.out)
    if a.phase=='freeze':freeze(out)
    elif a.phase=='construct':construct(out)
    else:evaluate(out,a.phase)
