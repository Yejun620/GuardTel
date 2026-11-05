"""Run frozen representation comparisons; raw/oracle outputs stay offline."""
import argparse, hashlib, json, time
from pathlib import Path
import numpy as np
import pandas as pd
from research.representations import release, answer, public_edges, encode_bytes


def main():
    p=argparse.ArgumentParser();p.add_argument('--config',default='research/representation_config.json');p.add_argument('--out',required=True)
    args=p.parse_args(); config_bytes=Path(args.config).read_bytes(); cfg=json.loads(config_bytes)
    out=Path(args.out);out.mkdir(parents=True,exist_ok=False)
    (out/'config.json').write_bytes(config_bytes)
    source=Path(cfg['source_run'])/'offline/source.csv'; df=pd.read_csv(source)
    proto=df.protocol.to_numpy(int); port=df.port.to_numpy(int); vals=df.bytes.to_numpy(float)
    group=proto*6+port; n=len(df)
    truth=np.column_stack([np.bincount(group,minlength=24),np.bincount(group,weights=vals,minlength=24)])
    controls={}
    for kind in ('uniform','log'):
        e=public_edges(kind,cfg['byte_cap'],cfg['bin_count'],cfg['log_unit_bins'])
        bi,_=encode_bytes(vals,e)
        controls[kind]=np.column_stack([truth[:,0],np.bincount(group,weights=((e[:-1]+e[1:]-1)/2)[bi],minlength=24)]).tolist()
    results=[]
    for method in cfg['methods']:
        for seed in cfg['seeds']:
            start=time.perf_counter()
            count_seed,sum_seed=np.random.SeedSequence(seed).spawn(2)
            arrays=release(proto,port,vals,method,np.random.default_rng(count_seed),cfg,np.random.default_rng(sum_seed))
            folder=out/method/str(seed);folder.mkdir(parents=True)
            np.savez_compressed(folder/'release.npz',**arrays)
            meta=dict(method=method,byte_cap=cfg['byte_cap'],archive_rows_public=n,
                protocol_codes=cfg['protocol_codes'],port_codes=cfg['port_codes'],
                protocol_labels=['TCP','UDP','ICMP','OTHER'],port_labels=[0,22,53,80,443,'OTHER'],
                epsilon_total=cfg['epsilon_total'],adjacency=cfg['adjacency'],
                count_epsilon=1 if method.endswith('sums') else 2,sum_epsilon=1 if method.endswith('sums') else 0,
                sensitivity_count=2,sensitivity_group_sum=2*cfg['byte_cap'],
                privacy_status='seeded offline experiment; no production privacy claim',
                supported_queries='protocol and/or port-category filters; no byte-range SUM support',
                postprocessing='clip noisy counts and sums nonnegative; bound group sums by cap times noisy group count')
            (folder/'metadata.json').write_text(json.dumps(meta,indent=2))
            size=sum(f.stat().st_size for f in folder.iterdir())
            # Serving reads only the serialized release; no source rows are needed.
            with np.load(folder/'release.npz') as z: saved={k:z[k] for k in z.files}
            t=time.perf_counter(); pred=answer(saved); latency=(time.perf_counter()-t)*1000
            err=abs(pred-truth); rel=err/np.maximum(truth,cfg['relative_error_floors'])
            metrics={}
            for label,mask in [('all',np.ones(24,bool)),('nonzero',truth[:,0]>0),('zero',truth[:,0]==0),('rare',(truth[:,0]>0)&(truth[:,0]<=50))]:
                metrics[label]=dict(groups=int(mask.sum()),mean_absolute=err[mask].mean(0).tolist(),
                    median_absolute=np.median(err[mask],axis=0).tolist(),p95_absolute=np.quantile(err[mask],.95,axis=0).tolist(),
                    mean_stabilized_relative=rel[mask].mean(0).tolist())
            results.append(dict(method=method,seed=seed,retained_bytes=size,
                fits_caps={str(c):size<=c for c in cfg['storage_caps_bytes']},
                construction_and_io_seconds=time.perf_counter()-start,query_batch_ms=latency,metrics=metrics,predictions=pred.tolist()))
    report=dict(config_sha256=hashlib.sha256(config_bytes).hexdigest(),source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                oracle=truth.tolist(),binning_only=controls,runs=results)
    (out/'results.json').write_text(json.dumps(report,indent=2))
    for method in cfg['methods']:
        rr=[r for r in results if r['method']==method]
        print(method,'bytes',[min(r['retained_bytes'] for r in rr),max(r['retained_bytes'] for r in rr)],
              'nonzero MAE count,sum averaged over seeds',np.mean([r['metrics']['nonzero']['mean_absolute'] for r in rr],axis=0))
    for kind,pred in controls.items():
        print('binning only',kind,'nonzero sum MAE',np.mean(abs(np.array(pred)-truth)[truth[:,0]>0,1]))

if __name__=='__main__':main()
