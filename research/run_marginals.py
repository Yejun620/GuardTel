"""Compare new lower-dimensional mechanisms and postprocessed full-grid releases."""
import argparse,hashlib,json,time
from pathlib import Path
import numpy as np
import pandas as pd
from research.four_field import FIELDS,edges_for,answer_rows
from research.marginals import build_marginals,project_marginals,answer_marginals


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',required=True);a=p.parse_args()
    cb=Path('research/marginal_config.json').read_bytes();cfg=json.loads(cb)
    if cfg['split']!='development':raise ValueError('Development scoring only')
    out=Path(a.out);out.mkdir(parents=True,exist_ok=False);(out/'config.json').write_bytes(cb)
    wd=Path(cfg['workload']);qb=(wd/'queries.json').read_bytes();manifest=json.loads((wd/'manifest.json').read_text())
    assert hashlib.sha256(qb).hexdigest()==manifest['queries_sha256']
    qs=[q for q in json.loads(qb) if q['split']=='development']
    data=pd.read_csv(cfg['source'])[FIELDS].to_numpy(float);edges=edges_for('log',cfg,qs)
    truth=np.array([answer_rows(data,q,len(data)) for q in qs]);results=[]
    for name,families in cfg['bundles'].items():
        for seed in cfg['seeds']:
            for source in ('direct','projected'):
                start=time.perf_counter()
                if source=='direct':mm=build_marginals(data,edges,families,np.random.default_rng(seed),cfg['epsilon_total'],cfg['byte_cap'])
                else:
                    with np.load(Path(cfg['upstream_releases'])/f'log-{seed}'/'release.npz') as z:
                        assert np.array_equal(z['byte_edges'],edges['bytes']) and np.array_equal(z['packet_edges'],edges['packets'])
                        mm=project_marginals(z,families)
                folder=out/f'{name}-{source}-{seed}';folder.mkdir()
                arrays={key+'__'+kind:m[kind] for key,m in mm.items() for kind in ('counts','sums')}
                arrays.update({f+'_edges':e for f,e in edges.items()})
                np.savez_compressed(folder/'marginals.npz',**arrays)
                meta=dict(families=families,fields=FIELDS,protocol_labels=['TCP','UDP','ICMP','OTHER'],port_labels=[0,22,53,80,443,'OTHER'],
                    epsilon_total=cfg['epsilon_total'],per_vector_epsilon=cfg['epsilon_total']/(2*len(families)) if source=='direct' else None,
                    budget_source='fresh budgeted release per experimental alternative' if source=='direct' else 'postprocessing one existing full-grid release; zero additional epsilon',
                    source=source,byte_cap=cfg['byte_cap'],packet_cap=cfg['packet_cap'],archive_rows_public=len(data),routing=cfg['routing'],privacy=cfg['privacy'])
                (folder/'metadata.json').write_text(json.dumps(meta,indent=2))
                with np.load(folder/'marginals.npz') as z:
                    loaded={'+'.join(f):dict(fields=f,counts=z['+'.join(f)+'__counts'],sums=z['+'.join(f)+'__sums']) for f in families}
                    loaded_edges={f:z[f+'_edges'] for f in ('bytes','packets')}
                answers=[answer_marginals(loaded,loaded_edges,q) for q in qs]
                assert all(x['value'] is not None for x in answers)
                pred=np.array([x['value'] for x in answers]);metrics={}
                for agg in ('count','sum_bytes'):
                    ix=np.array([q['aggregate']==agg for q in qs]);err=abs(pred-truth)[ix]
                    metrics[agg]=dict(mae=float(err.mean()),median=float(np.median(err)),p95=float(np.quantile(err,.95)))
                size=sum(f.stat().st_size for f in folder.iterdir())
                rr=dict(bundle=name,source=source,seed=seed,bytes=size,seconds=time.perf_counter()-start,metrics=metrics,answers=answers,
                    fits_caps={str(c):size<=c for c in cfg['storage_caps']})
                results.append(rr);print(name,source,seed,size,metrics,flush=True)
    report=dict(config_hash=hashlib.sha256(cb).hexdigest(),workload_hash=manifest['queries_sha256'],source_hash=hashlib.sha256(Path(cfg['source']).read_bytes()).hexdigest(),query_ids=[q['id'] for q in qs],oracle=truth.tolist(),runs=results)
    (out/'results.json').write_text(json.dumps(report,indent=2))

if __name__=='__main__':main()
