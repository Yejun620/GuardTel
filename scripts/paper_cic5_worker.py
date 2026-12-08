"""Reuse the pinned family training arithmetic in a separate output namespace."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import time
import types

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_cic5_common import *


def training_adapter():
    source=ROOT/'scripts/paper_cic_gpu_worker.py';w=types.ModuleType('scripts._cic5_training');w.__file__=str(source)
    exec(compile(source.read_text(),str(source),'exec'),w.__dict__)
    w.OUT=OUT;w.DEFS=DEFS
    return w


def copula(p):
    import numpy as np
    from sdv.single_table import GaussianCopulaSynthesizer
    from app.paper_stats import COLUMNS
    folder=OUT/'copula';folder.mkdir(parents=True,exist_ok=False)
    model=GaussianCopulaSynthesizer.load(filepath=str(CIC/'copula/model.pkl'));banks=[]
    for seed in (48,49):
        arrays=[];seeds=[]
        for batch in range(5):
            draw=p['retained']['latent_seed_base']+seed*10+batch;seeds.append(draw);model._set_random_state(draw)
            values=model.sample(num_rows=20000,batch_size=20000)[list(COLUMNS)].to_numpy(dtype=float)
            if not np.isfinite(values).all() or np.any(values<0) or np.any(values>=2**63):raise ValueError('Invalid Copula output')
            arrays.append(np.rint(values).astype('int64'))
        file=folder/f'seed{seed}.npz';np.savez_compressed(file,values=np.concatenate(arrays))
        banks.append(dict(seed=seed,path=str(file.relative_to(ROOT)),sha256=sha(file),rows=100000,generation_seeds=seeds))
    write(folder/'completed.json',dict(status='completed',source_model_sha256=sha(CIC/'copula/model.pkl'),
        refit=False,banks=banks,note='Same deterministic Copula fit, two added sampling repeats, not new independent fits.',utc=now(),**FLAGS),exclusive=True)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--id');parser.add_argument('--copula',action='store_true');args=parser.parse_args()
    p=read(DEFS/'protocol.json');verify(p['files']);verify(p['protected_files'])
    if args.copula:copula(p);return
    from scripts.paper_cic5_admission import wait
    wait(args.id)
    uuid=subprocess.check_output(['nvidia-smi','--id=0','--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
    if uuid!=p['gpu_uuid']:raise RuntimeError('Wrong GPU')
    job=next(j for j in p['jobs'] if j['id']==args.id);directory=OUT/'jobs'/job['id'];directory.mkdir(parents=True,exist_ok=False)
    write(directory/'started.json',dict(job=job,pid=os.getpid(),gpu_uuid=uuid,utc=now()),exclusive=True)
    start=time.monotonic()
    try:
        w=training_adapter();result=w.native(job,p) if job['family']=='native' else w.tvae(job,p)
        if result['generated_rows']!=100000:raise ValueError('Wrong bank row count')
        verify(p['files']);verify(p['protected_files'])
        write(directory/'completed.json',dict(status='completed',job=job,result=result,seconds=time.monotonic()-start,utc=now(),**FLAGS),exclusive=True)
    except BaseException as exc:
        write(directory/'failed.json',dict(error=repr(exc),utc=now()),exclusive=True);raise


if __name__=='__main__':main()
