"""Expanded catalog and same-input summary-only baselines; no raw/oracle reads."""
import argparse,hashlib,itertools,json,shutil
from pathlib import Path
import numpy as np
from research.four_field import FIELDS
from research.marginals import build_marginals,answer_marginals,route
from research.hybrid import serialize_summary,metadata_bytes,select_summaries,predict_hybrid

class NoNoise:
    def laplace(self,loc,scale,size):return np.zeros(size)


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args()
    cb=Path('research/hybrid_v2_config.json').read_bytes();cfg=json.loads(cb)
    if cfg['split']!='development':raise ValueError('Development selection only')
    out=Path(a.out);out.mkdir(parents=True,exist_ok=False);(out/'config.json').write_bytes(cb)
    wd=Path(cfg['workload']);qb=(wd/'queries.json').read_bytes();wm=json.loads((wd/'manifest.json').read_text())
    assert hashlib.sha256(qb).hexdigest()==wm['queries_sha256']
    allq=json.loads(qb);queries=[q for q in allq if q['split']=='development']
    previous=Path(cfg['reuse_models']);pb=(previous/'selection.json').read_bytes()
    assert hashlib.sha256(pb).hexdigest()==(previous/'selection.sha256').read_text().strip()
    pr=json.loads(pb);assert pr['query_ids']==[q['id'] for q in queries]
    families=[list(c) for n in cfg['candidate_dimensions'] for c in itertools.combinations(FIELDS,n)]
    runs=[]
    for seed in cfg['seeds']:
        src=Path(cfg['input_runs'])/f'log-{seed}';meta=json.loads((src/'metadata.json').read_text())
        with np.load(src/'private_table.npz') as z:table=z['table']
        with np.load(src/'release.npz') as z:edges={'bytes':z['byte_edges'],'packets':z['packet_edges']}
        candidates=build_marginals(table,edges,families,NoNoise(),cap=meta['continuous_caps'][0])
        for m in candidates.values():
            m['counts']*=meta['archive_rows_public']/len(table);m['sums']*=meta['archive_rows_public']/len(table)
        blobs={k:serialize_summary(v) for k,v in candidates.items()}
        for width in cfg['hidden_widths']+[0]:
            refwidth=width or cfg['summary_only_reference_width']
            old=next(r for r in pr['runs'] if r['feasible'] and r['seed']==seed and r['width']==refwidth and r['strategy']=='generator_only')
            ga=old['predictions'];model=previous/f'seed{seed}-width{refwidth}'/'model.pt'
            oldmeta=json.loads((Path(old['bundle'])/'metadata.json').read_text())
            base=dict(oldmeta,byte_edges=edges['bytes'].tolist(),packet_edges=edges['packets'].tolist())
            base.pop('summaries',None)
            if width==0:
                base.pop('model',None);base.pop('model_class',None)
                base['serving_mode']='summary_only';base['discrepancy_reference_width']=refwidth
            else:base['serving_mode']='hybrid'
            for cap in cfg['byte_caps']:
                for strategy in (cfg['strategies'] if width else ['uniform','discrepancy']):
                    selected,scores=select_summaries(candidates,blobs,edges,queries,ga,base,model.stat().st_size if width else 0,cap,strategy,seed)
                    rr=dict(seed=seed,width=width,cap=cap,strategy=strategy,feasible=selected is not None)
                    if selected is not None:
                        bundle=out/f'seed{seed}-width{width}-{strategy}-{cap}';bundle.mkdir()
                        if width:shutil.copyfile(model,bundle/'model.pt')
                        (bundle/'metadata.json').write_bytes(metadata_bytes(base,selected,candidates))
                        for k in selected:(bundle/(k+'.npz')).write_bytes(blobs[k])
                        size=sum(f.stat().st_size for f in bundle.iterdir());assert size<=cap
                        loaded={}
                        bm=json.loads((bundle/'metadata.json').read_text())
                        for k,d in bm['summaries'].items():
                            with np.load(bundle/d['file']) as z:loaded[k]=dict(fields=d['fields'],counts=z['counts'],sums=z['sums'])
                        if width:answers,routes=predict_hybrid(selected,loaded,edges,queries,ga)
                        else:
                            records=[answer_marginals(loaded,edges,q) for q in queries]
                            answers=[r['value'] for r in records];routes=[r['summary'] or 'unsupported' for r in records]
                        # Schema-only coverage: no oracle or predictions evaluated for held-out splits.
                        coverage={s:dict(total=sum(q['split']==s for q in allq),summary_covered=sum(q['split']==s and route(loaded,edges,q) is not None for q in allq),generator_fallback_available=bool(width)) for s in cfg['coverage_only_splits']}
                        rr.update(bytes=size,selected=selected,predictions=answers,routes=routes,coverage=coverage,bundle=str(bundle),scores=scores)
                    runs.append(rr)
    report=dict(config_hash=hashlib.sha256(cb).hexdigest(),workload_hash=wm['queries_sha256'],prior_selection_hash=hashlib.sha256(pb).hexdigest(),query_ids=pr['query_ids'],runs=runs)
    blob=(json.dumps(report,indent=2)+'\n').encode();(out/'selection.json').write_bytes(blob);(out/'selection.sha256').write_text(hashlib.sha256(blob).hexdigest()+'\n')
    print('configs',len(runs),'feasible',sum(r['feasible'] for r in runs))

if __name__=='__main__':main()
