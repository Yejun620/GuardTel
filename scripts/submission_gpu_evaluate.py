"""Convert completed submission jobs into explicitly named generator cohorts."""
import argparse
import copy
import os
from pathlib import Path
import pickle
import shutil
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.submission_gpu_queue import BASE,DEFS
from scripts.paper_common import PYTHON,CPU_ENV,FLAGS,read,write,sha,verify,now


def bank_for(out,job,p,checkpoint=None):
    import numpy as np
    from app.native_bundle import NativeBundleGenerator
    from app.paper_stats import COLUMNS
    original=ROOT/p['sources'][str(job['seed'])]['training'];worker=out/'out'/job['id']
    if job['family']=='ctgan':return str((worker/'bank.npz').relative_to(ROOT))
    label=job['id']+('_epoch'+str(checkpoint) if checkpoint else '')
    destination=out/'bundles'/label
    if (destination/'bank.npz').exists():return str((destination/'bank.npz').relative_to(ROOT))
    if destination.exists():raise RuntimeError('Interrupted generated bank preserved: '+label)
    destination.mkdir(parents=True)
    model=worker/(f'checkpoint_epoch{checkpoint}.pth' if checkpoint else 'model.pth')
    result=read(worker/'completed.json')
    expected=result['snapshots'][str(checkpoint)] if checkpoint else result['checkpoint_sha256']
    if sha(model)!=expected:raise ValueError('Checkpoint changed')
    manifest=read(original/'manifest.json')
    for name in manifest['files']:
        if name not in ('model.pth','model_init_params.pkl','resolved_config.json'):shutil.copyfile(original/name,destination/name)
    shutil.copyfile(model,destination/'model.pth')
    params=read(worker/'model_params.json')
    with (destination/'model_init_params.pkl').open('wb') as f:pickle.dump(params,f)
    config=read(original/'resolved_config.json');config['model']=params['config'];config['submission_experiment']=dict(job=job,snapshot=checkpoint,environment=result['environment'])
    write(destination/'resolved_config.json',config,exclusive=True)
    manifest.update(artifact_version=label)
    manifest['files']={name:dict(sha256=sha(destination/name),bytes=(destination/name).stat().st_size) for name in manifest['files']}
    write(destination/'manifest.json',manifest,exclusive=True)
    generator=NativeBundleGenerator(destination,sha(destination/'manifest.json'));arrays=[]
    for batch in range(5):
        rows=generator.sample(202612020+job['seed']*10+batch,20000)
        values=np.asarray([[row[c] for c in COLUMNS] for row in rows],dtype='int64')
        if values.shape!=(20000,8) or np.any(values<0):raise ValueError('Generated primary bank invalid')
        arrays.append(values)
    np.savez_compressed(destination/'bank.npz',values=np.concatenate(arrays))
    return str((destination/'bank.npz').relative_to(ROOT))


def prepare(platform):
    out=BASE/platform;defs=DEFS/platform;p=read(defs/'protocol.json');verify(p['files']);verify(p['protected_files'])
    target=defs/'evaluation/protocol.json'
    if target.exists():return
    old=read(ROOT/'configs/paper_ton_models_2026-12-04/conditional_recovered_v1/protocol.json');ton=old['sources']['ton100k']
    groups={};roles={}
    for job in p['jobs']:
        if job['profile'] or not (out/'out'/job['id']/'completed.json').exists():continue
        if job['family']=='ctgan' and read(out/'out'/job['id']/'completed.json')['generated_rows']!=100000:raise ValueError('CTGAN row count differs')
        snapshots=job.get('snapshots') or [None]
        for epoch in snapshots:
            variant=job['variant']+('_'+str(epoch) if epoch else '')
            groups.setdefault(variant,{})[str(job['seed'])]=bank_for(out,job,p,epoch)
            roles[variant]='CTGAN+UniformPorts' if job['family']=='ctgan' else 'DiagonalVAE' if job.get('model_type')=='vae' else 'PrvTelCovarianceVAE'
    if platform=='remote':
        for c in (10,0):
            key='reg'+str(c)
            for seed in (42,43,44):groups.setdefault(key,{})[str(seed)]=f'runs/paper_ton_remote_ablation_2026-12-05/bundles/seed{seed}_c{c}/bank.npz'
            roles[key]='PrvTelCovarianceVAE'
        groups['same_environment_control3']={str(s):f'runs/paper_ton_remote_ablation_2026-12-05/bundles/seed{s}_c10/bank.npz' for s in (42,43,44)}
    else:groups['same_environment_control3']={str(s):ton['banks'][str(s)]['native'] for s in (42,43,44)}
    roles['same_environment_control3']='PrvTelCovarianceVAE'
    sources={};excluded={}
    for name,banks in groups.items():
        expected={42,43,44,48,49} if name in ('reg0','reg10') else {42,43,44}
        if set(map(int,banks))!=expected:excluded[name]='Incomplete registered seed set';continue
        spec=copy.deepcopy(ton);spec.update(seeds=sorted(expected),primary_generator=roles[name],
            schema_path='runs/paper_conditional_2026-12-04/summaries/ton100k',
            scope='New fixed workload, registered GPU variant; internal native/PRVTEL slot denotes primary generator role, see primary_generator')
        spec['banks']={s:dict(ton['banks'][s],native=bank) for s,bank in banks.items()};sources[name]=spec
    methods=[m for m in old['methods'] if m!='native_g2']
    old.update(version='submission-generator-portfolio-v1',sources=sources,methods=methods,seeds=[42,43,44],
        queries_sha256=p['queries_sha256'],files=dict(p['files']),offline_input_files={},scope=p['scientific_scope'])
    old['files']={name:value for name,value in old['files'].items() if '/payload/inputs/' not in name and not name.endswith('/training.parquet')}
    write(defs/'evaluation/queries.json',read(DEFS/'queries.json'),exclusive=True)
    old['files'][str((defs/'evaluation/queries.json').relative_to(ROOT))]=sha(defs/'evaluation/queries.json')
    for spec in sources.values():
        for bank in spec['banks'].values():
            for name in bank.values():old['files'][name]=sha(ROOT/name)
    write(target,old,exclusive=True)
    write(out/'excluded_incomplete_cohorts.json',dict(cohorts=excluded,**FLAGS),exclusive=True)


def bind(platform):
    import scripts.paper_conditional_common as common
    out=BASE/platform/'evaluation';defs=DEFS/platform/'evaluation'
    common.OUT=out;common.DEFS=defs
    import scripts.paper_conditional_run as runner
    import scripts.paper_conditional_serve as server
    runner.OUT=server.OUT=out;runner.DEFS=server.DEFS=defs;runner.os=os
    runner.METHODS=server.METHODS=read(defs/'protocol.json')['methods']
    def child(stage):
        with (out/(stage+'.log')).open('a') as log:
            subprocess.run([PYTHON,'-B',str(Path(__file__).resolve()),'--platform',platform,'--stage',stage],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)
    runner.child=child
    return runner,server


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--platform',choices=['local','remote'],required=True);parser.add_argument('--stage',choices=['features','decisions']);args=parser.parse_args()
    if args.stage:
        runner,server=bind(args.platform);{'features':server.extract,'decisions':server.decide}[args.stage]()
    else:
        prepare(args.platform);runner,server=bind(args.platform);runner.run()
