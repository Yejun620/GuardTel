"""One resource-admitted ToN GPU worker, or the CPU Copula comparator."""
import argparse
import copy
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(ROOT/'scripts'),'/home/yjlee/Main/Research/scheduling']
from scripts.paper_ton_common import *


def native(job,p):
    import numpy as np
    from app.native_bundle import NativeBundleGenerator
    from app.paper_stats import COLUMNS
    destination=OUT/'jobs'/job['id'];training=destination/'training'
    config=read(DEFS/'native_template.json');config.update(seed=job['seed'],name=job['id'])
    config['training']['epochs']=job['epochs']
    config['generation']['rows']=200 if job['profile'] else 20000
    path=DEFS/'native'/f"{job['id']}.json";write(path,config,exclusive=True)
    original=ROOT/'scripts/run_prvtel_pilot.py'
    sys.argv=['run_prvtel_pilot.py','--config',str(path),'--out',str(training)]
    exec(compile(native_source(original.read_text()),str(original),'exec'),dict(__file__=str(original),__name__='__main__'))
    summary=read(training/'summary.json')
    if summary['source_sha256']!=p['archive']['sha256'] or summary['dataset']!='NF-ToN-IoT-v2':raise ValueError('Wrong training archive')
    if summary['epochs']!=job['epochs'] or not all(summary['checks'].values()):raise ValueError('Native checks failed')
    if job['profile']:return dict(profile=True,training_seconds=summary['elapsed_seconds'],torch_peak_mib=summary['gpu_peak_allocated_mib'])
    names=read(ROOT/'runs/paper_benchmark_2026-12-02/models/seed48/manifest.json')['files']
    write(training/'manifest.json',dict(artifact_version=job['id'],dataset=p['dataset'],archive_sha256=p['archive']['sha256'],
        files={name:dict(sha256=sha(training/name),bytes=(training/name).stat().st_size) for name in names},**FLAGS),exclusive=True)
    generator=NativeBundleGenerator(training,sha(training/'manifest.json'));arrays=[]
    for i in range(5):
        rows=generator.sample(202612020+job['seed']*10+i,20000)
        values=np.asarray([[row[c] for c in COLUMNS] for row in rows],dtype='int64')
        if values.shape!=(20000,8) or np.any(values<0):raise ValueError('Native generated bank invalid')
        arrays.append(values)
    bank=destination/'bank.npz';np.savez_compressed(bank,values=np.concatenate(arrays))
    return dict(bank=str(bank.relative_to(ROOT)),bank_sha256=sha(bank),archive=p['archive'],generated_rows=100000,
                model=str(training.relative_to(ROOT)),training_seconds=summary['elapsed_seconds'])


def tvae(job,p):
    import torch
    import scripts.paper_tvae_train as impl
    target=OUT/'jobs'/job['id'];defs=DEFS/'tvae'/job['id']
    write(defs/'protocol.json',dict(archive=p['archive'],epochs=300,profile_epochs=2,retained=p['retained'],
          code_files=p['files'],base_files={},**FLAGS),exclusive=True)
    impl.OUT=target;impl.DEFS=defs
    original_cap=torch.cuda.set_per_process_memory_fraction
    def cap(fraction,device=None):
        total=torch.cuda.get_device_properties(0).total_memory
        return original_cap(min(fraction,700*2**20/total),device=device)
    torch.cuda.set_per_process_memory_fraction=cap
    result=impl.run(job['seed'],profile=job['profile'])
    directory=target/'models'/('profile' if job['profile'] else f"seed{job['seed']}")
    if job['profile']:return dict(profile=True,training_seconds=result['total_seconds'],torch_peak_mib=result['torch_peak_allocated_mib'])
    return dict(bank=str((directory/'bank.npz').relative_to(ROOT)),bank_sha256=result['bank_sha256'],
                archive=p['archive'],generated_rows=result['generated_rows'],model=str(directory.relative_to(ROOT)),training_seconds=result['total_seconds'])


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--id');parser.add_argument('--copula',action='store_true');args=parser.parse_args()
    p=read(DEFS/'protocol.json');verify(p['files']);verify(p['protected_files'])
    if args.copula:
        import scripts.paper_baselines as impl
        impl.OUT=OUT;impl.SEEDS=SEEDS
        impl.copula({'archive':p['archive']});return
    job=next(j for j in p['jobs'] if j['id']==args.id)
    from gpu_admission import wait_for_slot
    wait_for_slot(budget_mib=1024)
    uuid=subprocess.check_output(['nvidia-smi','--id=0','--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
    if uuid!=p['gpu_uuid']:raise RuntimeError('Wrong GPU; TITAN UUID mismatch')
    path=OUT/'jobs'/job['id'];path.mkdir(parents=True,exist_ok=True)
    write(path/'started.json',dict(pid=os.getpid(),job=job,gpu_uuid=uuid,utc=now(),**FLAGS),exclusive=True)
    try:
        result=native(job,p) if job['family']=='native' else tvae(job,p)
        if not job['profile'] and result['generated_rows']!=100000:raise ValueError('Retained row count mismatch')
        verify(p['files']);verify(p['protected_files'])
        write(path/'completed.json',dict(status='completed',job=job,result=result,utc=now(),**FLAGS),exclusive=True)
    except BaseException as exc:
        write(path/'failed.json',dict(error=repr(exc),utc=now(),**FLAGS),exclusive=True);raise


if __name__=='__main__':main()
