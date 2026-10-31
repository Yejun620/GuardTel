"""One fresh CPU preprocessing trial; raw diagnostics stay outside training."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
sys.dont_write_bytecode=True
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
ROOT=Path(__file__).resolve().parents[1]


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def diagnostics(raw,data):
    tests={'tcp':lambda d:d.PROTOCOL.eq(6),'udp':lambda d:d.PROTOCOL.eq(17),
           'udp_destination_53':lambda d:d.PROTOCOL.eq(17)&d.L4_DST_PORT.eq(53),
           'udp_in_bytes_under_1024':lambda d:d.PROTOCOL.eq(17)&d.IN_BYTES.lt(1024)}
    rows=[]
    for name,test in tests.items():
        truth=int(test(raw).sum());estimate=float(test(data).sum())*len(raw)/len(data)
        rows.append(dict(query=name,true=truth,estimate=estimate,absolute_error=abs(estimate-truth),
                         relative_error=abs(estimate-truth)/truth if truth else None))
    truth=float(raw.IN_BYTES.sum());estimate=float(data.IN_BYTES.sum())*len(raw)/len(data)
    rows.append(dict(query='sum_in_bytes',true=truth,estimate=estimate,absolute_error=abs(estimate-truth),
                     relative_error=abs(estimate-truth)/truth if truth else None))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--schema',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--engine',choices=['v1','v2'],required=True)
    args=p.parse_args();out=args.out.resolve()
    if out.exists() or not out.is_relative_to(ROOT/'runs'):raise RuntimeError('Use a new local runs directory.')
    schema=json.loads(args.schema.read_text());out.mkdir(parents=True)
    private=out/'private';private.mkdir();prep=out/'preprocess';prep.mkdir()
    import numpy as np
    import pandas as pd
    from threadpoolctl import threadpool_limits
    from prvtel_privbayes_runtime import load_runtime
    source=ROOT/'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'
    raw=pd.read_csv(source).sample(n=schema['rows'],random_state=42).sort_index().reset_index(drop=True)
    raw.to_csv(private/'reference.csv',index=False)
    (private/'input_provenance.json').write_text(json.dumps(dict(source=str(source),sha256=digest(source),rows=len(raw),selection='fixed seed42 positions; no raw-dependent filtering'),indent=2)+'\n')
    if args.engine=='v1':
        from public_schema_privbayes import run_variant,MECHANISM
        clipped=None
    else:
        from public_schema_privbayes_v2 import run_variant,MECHANISM,encode,decode,edges
        # Upper clipping bias is measured separately against the original raw sum.
        cap=edges(schema,'IN_BYTES')[-1]-1
        clipped_sum=float(np.minimum(np.maximum(raw.IN_BYTES.to_numpy(dtype=float),0),cap).sum())
        clipped=dict(in_bytes_upper_cap=int(cap),original_sum=float(raw.IN_BYTES.sum()),clipped_sum=clipped_sum,
                     lost_sum=float(raw.IN_BYTES.sum())-clipped_sum,
                     lost_fraction=1-clipped_sum/float(raw.IN_BYTES.sum()) if raw.IN_BYTES.sum() else None)
    started=time.perf_counter()
    with threadpool_limits(limits=1):synthetic,ledger=run_variant(raw,schema,prep,load_runtime)
    if not np.isfinite(synthetic.to_numpy(dtype=float)).all() or list(synthetic.columns)!=list(raw.columns):raise RuntimeError('Invalid preprocessing output.')
    manifest=dict(status='completed',mechanism=MECHANISM,synthetic_sha256=digest(prep/'synthetic.csv'),
                  schema_sha256=digest(args.schema),rows=len(raw),privacy_guarantee_claimed=False,privacy_ledger=ledger,
                  research_tuning='Candidate selection may use private offline development metrics; no certified release claim.')
    (prep/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    metrics=diagnostics(raw,synthetic)
    if any(r['relative_error'] is None for r in metrics):raise RuntimeError('Fixed common-development score became undefined.')
    (private/'query_diagnostics.json').write_text(json.dumps(metrics,indent=2)+'\n')
    report=dict(status='completed',engine=args.engine,rows=len(raw),elapsed_seconds=time.perf_counter()-started,
                score=float(np.mean([r['relative_error'] for r in metrics])),
                max_count_relative_error=max(r['relative_error'] for r in metrics if r['query']!='sum_in_bytes'),
                sum_relative_error=metrics[-1]['relative_error'],clipping_bias=clipped,
                private_metrics_path=str(private/'query_diagnostics.json'),preprocess_manifest=str(prep/'manifest.json'),
                synthetic_sha256=manifest['synthetic_sha256'],privacy_guarantee_claimed=False)
    (out/'result.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:report[k] for k in ['status','engine','rows','score','max_count_relative_error','sum_relative_error','elapsed_seconds']}))

if __name__=='__main__':main()
