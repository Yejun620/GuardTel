#!/usr/bin/env python3
"""Offline CPU codec/generator separation for one archived training run.

No query suites, oracle answers or final definitions are loaded. Uses verified
model bundles and the matching training encoding, never modifies either.
"""
import argparse
import contextlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))
from scripts.team_scale_postflight import digest,write


def stats(a):
    a=np.asarray(a,dtype=float)
    return dict(rows=len(a),finite=bool(np.isfinite(a).all()),mean=float(a.mean()),
        total=float(a.sum()),maximum=float(a.max()),quantiles={str(q):float(np.quantile(a,q)) for q in (.5,.9,.99,.999)})


def decode(frame,transforms):
    value=frame.copy();stages=[]
    for transform in reversed(transforms):
        value=transform.inverse_transform(value)
        stage=dict(transform=type(transform).__name__)
        if 'IN_BYTES' in value:
            stage['IN_BYTES']=stats(value['IN_BYTES'])
            stage['domain']='bytes' if type(transform).__name__=='DaskLogTransformer' else 'log_bytes'
        if 'IN_BYTES.component' in value:
            stage['byte_component_counts']={str(k):int(v) for k,v in value['IN_BYTES.component'].value_counts().items()}
        stages.append(stage)
    return value,stages


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--scale',choices=['20k','100k'],required=True);p.add_argument('--seed',type=int,required=True)
    p.add_argument('--threads',type=int,default=2);p.add_argument('--probe-rows',type=int,default=20000)
    args=p.parse_args()
    if args.seed not in (42,43,44):raise ValueError('Unknown source seed')
    source=(ROOT/f'runs/nf_unsw_nb15_v2/native_reference_queue_2026-10-31/native_nonprivate_seed{args.seed}'
            if args.scale=='20k' else ROOT/f'runs/team_scale100k_2026-11-21/native_seed{args.seed}')
    bundle=ROOT/f'runs/team_seed_stability_2026-11-21/{args.scale}/models/seed{args.seed}'
    from app.native_bundle import NativeBundleGenerator
    import torch
    torch.set_num_threads(args.threads)
    with contextlib.redirect_stdout(sys.stderr),threadpool_limits(args.threads):
        generator=NativeBundleGenerator(bundle,digest(bundle/'manifest.json'))
        raw=pd.read_csv(source/'reference_input.csv')
        summary=json.loads((source/'summary.json').read_text())
        if digest(source/'reference_input.csv')!=summary['training_reference_sha256']:
            raise ValueError('Training archive copy changed')
        encoded=pd.read_parquet(source/'training.parquet')[generator.pre['encoded_columns']]
        if len(encoded)!=len(raw):raise ValueError('Raw/encoded row alignment mismatch')
        recovered,codec_stages=decode(encoded.astype('float32'),generator.pre['transforms'])
        roundtrip=np.rint(recovered['IN_BYTES'].to_numpy()).clip(0)
        with torch.random.fork_rng(devices=[]),torch.inference_mode():
            torch.manual_seed(1000)
            prior=torch.cat([generator.model.generate(min(512,args.probe_rows-i))
                for i in range(0,args.probe_rows,512)]).numpy()
            generated=pd.DataFrame(prior,columns=encoded.columns)
            reconstructed,generation_stages=decode(generated,generator.pre['transforms'])
            # Compare posterior reconstruction on a fixed random subset of the archive.
            ids=np.random.default_rng(20261121).choice(len(raw),min(10000,len(raw)),replace=False)
            x=torch.from_numpy(encoded.iloc[ids].to_numpy(dtype='float32'))
            posterior=[]
            torch.manual_seed(1010)
            for i in range(0,len(x),512):posterior.append(generator.model(x[i:i+512])[0])
            posterior=pd.DataFrame(torch.cat(posterior).numpy(),columns=encoded.columns)
            posterior_decoded,_=decode(posterior,generator.pre['transforms'])
    byte_columns=[c for c in encoded if c.startswith('IN_BYTES.component_')]
    values=[float(c.split('_')[-1]) for c in byte_columns]
    train_components=encoded[byte_columns].to_numpy().argmax(axis=1)
    gen_components=generated[byte_columns].to_numpy().argmax(axis=1)
    component_report=[]
    for i,value in enumerate(values):
        selected=gen_components==i
        component_report.append(dict(component=value,training_share=float(np.mean(train_components==i)),
            generated_share=float(selected.mean()),generated_byte_mean=float(reconstructed['IN_BYTES'][selected].mean()) if selected.any() else None,
            generated_byte_total=float(reconstructed['IN_BYTES'][selected].sum())))
    normalize=generated['IN_BYTES.normalized'].to_numpy()
    raw_stats=stats(raw['IN_BYTES']);codec=stats(roundtrip);synth=stats(np.rint(reconstructed['IN_BYTES']).clip(0))
    result=dict(scale=args.scale,seed=args.seed,raw=raw_stats,codec_roundtrip=codec,generated=synth,
        codec_sum_relative_error=abs(codec['total']-raw_stats['total'])/raw_stats['total'],
        generator_mean_ratio=synth['mean']/raw_stats['mean'],
        codec_mean_ratio=codec['mean']/raw_stats['mean'],
        posterior_subset_raw=stats(raw.iloc[ids]['IN_BYTES']),posterior_reconstruction=stats(np.rint(posterior_decoded['IN_BYTES']).clip(0)),
        components=component_report,generated_normalized_outside_unit=float(np.mean(abs(normalize)>1)),
        training_normalized_at_codec_bounds=float(np.mean(abs(encoded['IN_BYTES.normalized'].to_numpy())>=.989999)),
        generated_one_hot_has_invalid_entries=float(np.mean((generated[byte_columns].to_numpy()<0)|(generated[byte_columns].to_numpy()>1))),
        codec_stages=codec_stages,generation_stages=generation_stages,
        source_sha256={name:digest(source/name) for name in ('model.pth','preprocessors.pkl','training.parquet','reference_input.csv')},
        privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False,final_queries_executed=0)
    out=ROOT/f'runs/team_cpu_diagnostics_2026-11-21/codec/{args.scale}_seed{args.seed}.json'
    write(out,result)
    print(json.dumps({k:result[k] for k in ('scale','seed','codec_sum_relative_error','generator_mean_ratio','codec_mean_ratio')}))


if __name__=='__main__':main()
