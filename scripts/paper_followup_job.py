"""One admitted GPU PID; reuse frozen scientific implementations unchanged."""
import argparse
import os
from pathlib import Path
import runpy
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(ROOT/'external/PrvTel'),
              '/home/yjlee/Main/Research/scheduling']
from scripts.paper_followup_common import *


def corr_protocol():
    sources={}
    for seed in (48,49):
        training=BASE/f'gpu/seed{seed}';bundle=BASE/f'models/seed{seed}'
        for name in ('preprocessors.pkl','model_init_params.pkl','model.pth'):
            if sha(training/name)!=sha(bundle/name):raise ValueError('Paired source mismatch')
        sources[str(seed)]=dict(training=str(training.relative_to(ROOT)),bundle=str(bundle.relative_to(ROOT)),
            encoded_sha256=sha(training/'training.parquet'),preprocessor_sha256=sha(training/'preprocessors.pkl'))
    target=DEFS/'correlation/protocol.json'
    p=dict(sources=sources,profile_epochs=2,epochs=200,files={})
    if not target.exists():write(target,p,exclusive=True)
    return target.parent


def native(job):
    import numpy as np
    import torch
    from app.native_bundle import NativeBundleGenerator
    from app.paper_stats import COLUMNS
    archive=dataset_for(job['cohort']);target=OUT/'jobs'/job['id']/'training'
    cfg=native_config(job['seed'],job['epochs'])
    cfg.update(name=job['id'],input=archive['path'])
    if 'rows' in cfg:cfg['rows']=archive['rows']
    config=DEFS/'native'/f"{job['id']}.json";write(config,cfg,exclusive=True)
    sys.argv=['run_prvtel_pilot.py','--config',str(config),'--out',str(target)]
    runpy.run_path(str(ROOT/'scripts/run_prvtel_pilot.py'),run_name='__main__')
    summary=read(target/'summary.json')
    if summary['epochs']!=job['epochs'] or not all(summary['checks'].values()):raise ValueError('Native training failed checks')
    if summary['source_sha256']!=archive['sha256']:raise ValueError('Training archive mismatch')
    names=['model.pth','model_init_params.pkl','preprocessors.pkl','resolved_config.json',
           'PORTS.ann','PORTS_idx_map.pkl','PROTOCOL.ann','PROTOCOL_idx_map.pkl']
    # Actual bundle names are given by the original artifact contract.
    reference=read(BASE/'models/seed48/manifest.json')['files']
    names=list(reference)
    manifest=dict(artifact_version=job['id'],archive_sha256=archive['sha256'],**FLAGS,
        files={n:dict(sha256=sha(target/n),bytes=(target/n).stat().st_size) for n in names})
    write(target/'manifest.json',manifest,exclusive=True)
    gen=NativeBundleGenerator(target,sha(target/'manifest.json'));arrays=[]
    for i in range(5):
        rows=gen.sample(202612020+job['seed']*10+i,archive['rows']//5)
        values=np.asarray([[r[c] for c in COLUMNS] for r in rows],dtype='int64')
        if np.any(values<0):raise ValueError('Invalid generated value/overflow')
        arrays.append(values)
    bank=OUT/'jobs'/job['id']/'bank.npz';np.savez_compressed(bank,values=np.concatenate(arrays))
    return dict(bank=str(bank.relative_to(ROOT)),bank_sha256=sha(bank),archive=archive,
                generated_rows=sum(len(a) for a in arrays),model=str(target.relative_to(ROOT)))


def tvae(job):
    import torch
    import scripts.paper_tvae_train as impl
    from scripts.paper_tvae_common import verify as original_verify
    archive=dataset_for(job['cohort']);target=OUT/'jobs'/job['id'];defs=DEFS/'tvae'/job['id']
    protocol=dict(archive=archive,epochs=job['epochs'],profile_epochs=2,
        retained=dict(batches=5,rows_per_batch=archive['rows']//5,total_rows=archive['rows'],latent_seed_base=202612020),
        code_files=read(DEFS/'protocol.json')['execution_code_sha256'],base_files={})
    write(defs/'protocol.json',protocol,exclusive=True)
    impl.OUT=target;impl.DEFS=defs
    if job.get('encoding')=='label':
        original=impl.make_synth
        def labelled(frame,epochs,gpu=True):
            from rdt.transformers import LabelEncoder
            synth,meta=original(frame,epochs,gpu)
            synth.update_transformers({c:LabelEncoder(add_noise=True) for c in ('L4_SRC_PORT','L4_DST_PORT')})
            return synth,meta
        impl.make_synth=labelled
    # Resource-only cap, scientific parameters and output handling unchanged.
    original_cap=torch.cuda.set_per_process_memory_fraction
    def capped(fraction,device=None):
        total=torch.cuda.get_device_properties(0).total_memory
        return original_cap(min(fraction,700*2**20/total),device=device)
    torch.cuda.set_per_process_memory_fraction=capped
    result=impl.run(job['seed'],profile=job.get('profile',False))
    model=target/'models'/('profile' if job.get('profile') else f"seed{job['seed']}")
    return dict(bank=str((model/'bank.npz').relative_to(ROOT)),bank_sha256=result['bank_sha256'],
                archive=archive,generated_rows=result['generated_rows'],model=str(model.relative_to(ROOT)))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--id',required=True);args=parser.parse_args()
    p=read(DEFS/'protocol.json');verify(p)
    job=next(j for j in p['jobs'] if j['id']==args.id)
    from gpu_admission import wait_for_slot
    wait_for_slot(budget_mib=job['expected_gpu_mib'])
    directory=OUT/'jobs'/job['id'];directory.mkdir(parents=True,exist_ok=True)
    write(directory/'started.json',dict(pid=os.getpid(),utc=now(),job=job),exclusive=True)
    if job['family']=='native':result=native(job)
    elif job['family']=='tvae':result=tvae(job)
    else:
        import scripts.paper_corr_ablation as impl
        impl.OUT=OUT;impl.DEFS=corr_protocol()
        result=impl.train(job['seed'])
        if result['generation_status']!='passed':raise ValueError(result['generation_error'])
    verify(p)
    write(directory/'completed.json',dict(status='completed',job=job,result=result,utc=now(),**FLAGS),exclusive=True)


if __name__=='__main__':main()
