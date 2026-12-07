"""Collect paired checkpoints into pinned CPU bundles, then seal a new workload."""
import argparse
import copy
import os
from pathlib import Path
import shutil
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_remote_corr import OUT,DEFS,SEEDS
from scripts.paper_common import PYTHON,CPU_ENV,FLAGS,read,write,sha,verify,now
EOUT=OUT/'conditional';EDEFS=DEFS/'conditional'
METHODS=['native_off','tvae_off','copula_off','native_simple','native_veto','tvae_veto','grid_midpoint',
         'grid_certified','grid_then_native_veto','grid_then_tvae_veto','grid_then_calibrated','grid_model_certificate']


def bundles(p):
    import numpy as np
    from app.native_bundle import NativeBundleGenerator
    from app.paper_stats import COLUMNS
    banks={}
    for coefficient in (10,0):
        banks[coefficient]={}
        for seed in SEEDS:
            source=ROOT/p['sources'][str(seed)]['training'];target=OUT/f'bundles/seed{seed}_c{coefficient}'
            original=read(source/'manifest.json')
            result=read(OUT/f'jobs/seed{seed}_c{coefficient}/completed.json')
            if not target.exists():
                target.mkdir(parents=True)
                for name in original['files']:
                    if name not in ('model.pth','resolved_config.json'):shutil.copyfile(source/name,target/name)
                shutil.copyfile(OUT/f'jobs/seed{seed}_c{coefficient}/model.pth',target/'model.pth')
                config=read(source/'resolved_config.json');config['paired_ablation']=dict(coefficient=coefficient,remote_environment=result['environment'])
                write(target/'resolved_config.json',config,exclusive=True)
                original.update(artifact_version=f'paired_ton_seed{seed}_coefficient{coefficient}')
                original['files']={name:dict(sha256=sha(target/name),bytes=(target/name).stat().st_size) for name in original['files']}
                write(target/'manifest.json',original,exclusive=True)
                generator=NativeBundleGenerator(target,sha(target/'manifest.json'));arrays=[]
                for batch in range(5):
                    rows=generator.sample(202612020+seed*10+batch,20000)
                    values=np.asarray([[r[c] for c in COLUMNS] for r in rows],dtype='int64')
                    if np.any(values<0):raise ValueError('Generated negative values')
                    arrays.append(values)
                np.savez_compressed(target/'bank.npz',values=np.concatenate(arrays))
            elif not (target/'bank.npz').exists():raise RuntimeError('Interrupted CPU bundle preserved')
            banks[coefficient][str(seed)]=str((target/'bank.npz').relative_to(ROOT))
    return banks


def prepare():
    p=read(DEFS/'protocol.json');verify(p['files']);verify(p['protected_files'])
    if (EDEFS/'protocol.json').exists():return
    generated=bundles(p)
    old=read(ROOT/'configs/paper_ton_models_2026-12-04/conditional_recovered_v1/protocol.json')
    ton=old['sources']['ton100k'];sources={}
    for coefficient in (10,0):
        spec=copy.deepcopy(ton);spec.update(seeds=SEEDS,schema_source='ton100k',
            schema_path='runs/paper_conditional_2026-12-04/summaries/ton100k',
            scope=f'Paired remote environment, coefficient{coefficient}, exact fixed encoded inputs and three training seeds')
        spec['banks']={str(s):dict(ton['banks'][str(s)],native=generated[coefficient][str(s)]) for s in SEEDS}
        sources['ton_c'+str(coefficient)]=spec
    old.update(version='paired-ton-correlation-conditional-v1',sources=sources,seeds=SEEDS,methods=METHODS,
               registered_utc=p['registered_utc'],query_count=len(read(DEFS/'queries.json')),queries_sha256=p['queries_sha256'],
               scope=p['experiment'],files=dict(p['files']),offline_input_files={})
    write(EDEFS/'queries.json',read(DEFS/'queries.json'),exclusive=True)
    old['files'][str((EDEFS/'queries.json').relative_to(ROOT))]=sha(EDEFS/'queries.json')
    # Training tensors/preprocessors remain offline inputs, not serving hash dependencies.
    from scripts.paper_ton_resume import partition_inputs
    serving={};offline={}
    for name,value in old['files'].items():
        if '/payload/inputs/' in name or name.endswith('/training.parquet') or name.endswith('/preprocessors.pkl'):
            offline[name]=value
        else:serving[name]=value
    old['files']=serving;old['offline_input_files']=offline
    for spec in sources.values():
        for bank in spec['banks'].values():
            for name in bank.values():old['files'][name]=sha(ROOT/name)
    for f in (ROOT/'runs/paper_conditional_2026-12-04/summaries/ton100k').rglob('*'):
        if f.is_file():old['files'][str(f.relative_to(ROOT))]=sha(f)
    write(EDEFS/'protocol.json',old,exclusive=True)


def bind():
    import scripts.paper_conditional_common as common
    common.OUT=EOUT;common.DEFS=EDEFS
    import scripts.paper_conditional_run as runner
    import scripts.paper_conditional_serve as server
    runner.OUT=server.OUT=EOUT;runner.DEFS=server.DEFS=EDEFS;runner.os=os
    runner.METHODS=server.METHODS=METHODS
    def child(stage):
        with (EOUT/(stage+'.log')).open('a') as log:
            subprocess.run([PYTHON,'-B',str(Path(__file__).resolve()),'--stage',stage],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)
    runner.child=child
    return runner,server


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--stage',choices=['features','decisions']);args=parser.parse_args()
    if args.stage:
        runner,server=bind();{'features':server.extract,'decisions':server.decide}[args.stage]()
    else:
        prepare();runner,server=bind();runner.run()
