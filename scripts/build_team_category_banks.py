#!/usr/bin/env python3
"""Matched native/field-NN/category-head draw banks. No queries or truths."""
import argparse
import contextlib
import json
from pathlib import Path
import sys
import time

import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from app.category_output_sampler import CategoryAblationSampler
from scripts.team_scale_postflight import digest,write
from scripts.evaluate_team_byte_head import npz

VARIANTS=('native_matched','field_nn','field_nn_byte','category_head','category_head_byte')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seed',type=int,required=True);args=p.parse_args()
    seed=args.seed;out=ROOT/'runs/team_category_head_2026-11-21';started=time.perf_counter()
    bundle=ROOT/f'runs/team_seed_stability_2026-11-21/100k/models/seed{seed}'
    with contextlib.redirect_stdout(sys.stderr):sampler=CategoryAblationSampler(bundle,out/f'seed{seed}',ROOT/f'runs/team_byte_head_2026-11-21/seed{seed}')
    index=json.loads((ROOT/f'runs/team_seed_stability_2026-11-21/100k/seed{seed}/serving_index.json').read_text())
    source=ROOT/index['pools']['path']
    if digest(source)!=index['pools']['sha256']:raise ValueError('Native pool changed')
    with np.load(source) as archive:base={name:archive[name].copy() for name in archive.files}
    arrays={variant:{name:np.empty_like(value) for name,value in base.items()} for variant in VARIANTS}
    contract=index['contract'];rows=contract['per_pool_rows']
    for i,draw_seed in enumerate(contract['pool_seeds']):
        sl=slice(i*rows,(i+1)*rows);result=sampler.draw(draw_seed,rows,{c:a[sl] for c,a in base.items()})
        for variant,data in result.items():
            for column,value in data.items():arrays[variant][column][sl]=value
        write(out/f'seed{seed}/bank_progress.json',dict(state='running',seed=seed,completed_draws=i+1,total_draws=len(contract['pool_seeds']),elapsed_seconds=time.perf_counter()-started))
    reference_seed=2000+seed;references=sampler.draw(reference_seed,rows)
    for variant in VARIANTS:
        target=out/variant/f'seed{seed}';target.mkdir(parents=True,exist_ok=True)
        npz(target/'pools.npz',arrays[variant]);pd.DataFrame(references[variant],columns=list(base)).to_csv(target/'reference.csv',index=False)
        write(target/'generation_manifest.json',dict(variant=variant,seed=seed,native_pool_sha256=digest(source),
            category_manifest_sha256=digest(out/f'seed{seed}/manifest.json'),
            byte_manifest_sha256=digest(ROOT/f'runs/team_byte_head_2026-11-21/seed{seed}/manifest.json'),
            pool_seeds=contract['pool_seeds'],reference_seed=reference_seed,reference_sampler_changed=True,
            matched_native_control_included=True,final_queries_executed=0,
            privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False))
    write(out/f'seed{seed}/bank_progress.json',dict(state='completed',seed=seed,elapsed_seconds=time.perf_counter()-started))


if __name__=='__main__':main()
