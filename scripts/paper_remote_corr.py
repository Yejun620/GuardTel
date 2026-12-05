"""Stage, launch, collect, and evaluate the explicitly authorized remote ablation."""
import argparse
import ast
import copy
import hashlib
import json
import os
from pathlib import Path
import pickle
import shlex
import shutil
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import PYTHON,CPU_ENV,FLAGS,read,write,sha,verify,now,protected_snapshot

OUT=ROOT/'runs/paper_ton_remote_ablation_2026-12-05'
DEFS=ROOT/'configs/paper_ton_remote_ablation_2026-12-05'
HOST='rtx2080'
REMOTE='/home/yjlee/guardtel_ton_ablation_20261205'
GPU_UUID='GPU-a4fa7108-1479-6d3c-2f9a-faf519135192'
REMOTE_PYTHON='/home/yjlee/zizo_env/bin/python'
SEEDS=[42,43,44]


def ssh(command):
    return subprocess.check_output(['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8',HOST,command],text=True,timeout=40)


def runtime_source(source):
    names=['unwrap_model','_base_train_loop','_log_metrics','vae_train_loop','init_model']
    tree=ast.parse(source);found={n.name:ast.get_source_segment(source,n) for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names}
    if set(found)!=set(names):raise ValueError('Upstream training functions changed')
    header='''import torch,logging,json
from tqdm import tqdm
from torch.nn.parallel import DistributedDataParallel as DDP
from opacus import GradSampleModule
from prvtel.config import Config
from prvtel.models.VAE_corr import VAE as VAE_corr,RNNVAE,sigmoid,BETA_SCALE
from prvtel.models.VAE import VAE
from prvtel.ml.visualization import VisdomLogger
'''
    return header+'\n\n'+'\n\n'.join(found[n] for n in names)+'\n'


def planned_jobs():
    profiles=[dict(id=f'profile_c{c}',seed=42,coefficient=c,epochs=2,profile=True) for c in (10,0)]
    return profiles+[dict(id=f'seed{s}_c{c}',seed=s,coefficient=c,epochs=200,profile=False) for s in SEEDS for c in (10,0)]


def ablation_queries():
    from scripts.paper_ton_common import fresh_workload
    queries=[copy.deepcopy(q) for q in fresh_workload()]
    for q in queries:
        for a in q['predicates']:
            if a['column']=='FLOW_DURATION_MILLISECONDS':a['value']={0:1,250:555,911:1889}[a['value']]
        q['group']=hashlib.sha256(json.dumps(q['predicates'],sort_keys=True).encode()).hexdigest()[:20]
        q.pop('id');q['id']=hashlib.sha256(json.dumps(q,sort_keys=True).encode()).hexdigest()[:24]
    return queries


def prepare():
    import numpy as np
    import pandas as pd
    target=DEFS/'protocol.json'
    if target.exists():p=read(target);verify(p['files']);verify(p['protected_files']);return p
    payload=OUT/'payload';payload.mkdir(parents=True)
    upstream=ROOT/'external/PrvTel'
    sources={};copied=[]
    for name in ('prvtel/models/VAE_corr.py','prvtel/models/VAE.py','prvtel/models/regularizers.py','prvtel/config.py','prvtel/ml/visualization.py'):
        dest=payload/'upstream'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(upstream/name,dest);copied.append(upstream/name)
    shutil.copyfile(ROOT/'scripts/paper_remote_corr_worker.py',payload/'remote_worker.py')
    shutil.copyfile(ROOT/'scripts/prvtel_progress.py',payload/'prvtel_progress.py')
    original=(upstream/'prvtel/ml/training.py').read_text()
    (payload/'native_runtime.py').write_text(runtime_source(original))
    for seed in SEEDS:
        source=ROOT/f'runs/paper_ton_models_2026-12-04/jobs/ton_native_{seed}/training'
        values=pd.read_parquet(source/'training.parquet').to_numpy(dtype='float32')
        folder=payload/'inputs';folder.mkdir(exist_ok=True)
        np.savez_compressed(folder/f'seed{seed}.npz',values=values)
        params=pickle.loads((source/'model_init_params.pkl').read_bytes())
        write(folder/f'seed{seed}.params.json',params,exclusive=True)
        cfg=read(source/'resolved_config.json')
        if cfg['training']['batch_size']!=128 or cfg['training']['epochs']!=200:raise ValueError('Paired optimizer recipe changed')
        sources[str(seed)]=dict(training=str(source.relative_to(ROOT)),encoded_parquet_sha256=sha(source/'training.parquet'),
            encoded_tensor_sha256=hashlib.sha256(values.tobytes()).hexdigest(),preprocessor_sha256=sha(source/'preprocessors.pkl'),
            manifest_sha256=sha(source/'manifest.json'))
    queries=ablation_queries()
    write(DEFS/'queries.json',queries,exclusive=True)
    payload_files={str(f.relative_to(payload)):sha(f) for f in payload.rglob('*') if f.is_file()}
    remote=dict(jobs=planned_jobs(),gpu_uuid=GPU_UUID,payload_files=payload_files,**FLAGS)
    write(payload/'protocol.json',remote,exclusive=True)
    files=copied+[ROOT/'scripts'/n for n in ('paper_remote_corr.py','paper_remote_corr_worker.py','paper_remote_corr_evaluate.py','prvtel_progress.py')]
    files += [upstream/'prvtel/ml/training.py',ROOT/'tests/test_app_paper_remote_corr.py',DEFS/'queries.json']
    files += list(payload.rglob('*'));files=[f for f in files if f.is_file()]
    for v in sources.values():files += [ROOT/v['training']/n for n in ('training.parquet','preprocessors.pkl','manifest.json','resolved_config.json')]
    protected,missing=protected_snapshot()
    p=dict(version='remote-paired-correlation-v1',registered_utc=now(),jobs=planned_jobs(),sources=sources,
        gpu_uuid=GPU_UUID,remote_host_alias=HOST,remote_directory=REMOTE,max_active_jobs=2,process_limit_mib=1024,
        environment_control='Both coefficients10 and0 retrained under the same remote PyTorch2.1.2+cu121; do not attribute a change from the older PyTorch2.5.1 baseline to the coefficient',
        experiment='Same encoded inputs, architecture, seed, initial tensor fingerprint, optimizer, epochs and generation recipe; change only two correlation coefficients',
        evaluation='New fixed conditional queries, three paired primary seeds, same TVAE/Copula references. Full five-peer G2 is unavailable and omitted. All methods sealed before scoring.',
        queries_sha256=sha(DEFS/'queries.json'),files={str(f.relative_to(ROOT)):sha(f) for f in dict.fromkeys(files)},
        protected_files=protected,previously_missing_files=missing,**FLAGS)
    write(target,p,exclusive=True);return p


def remote_snapshot():
    code="""import json,pathlib,os,subprocess
base=pathlib.Path(%r)
result={'jobs':{},'gpu':subprocess.check_output(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits'],text=True).strip(),'memory':{}}
raw=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,used_memory','--format=csv,noheader,nounits'],text=True)
for line in raw.splitlines():
 p,m=line.split(',');result['memory'][p.strip()]=int(m)
for d in (base/'out').glob('*'):
 if not d.is_dir():continue
 a={}
 for name in ('started','progress','completed','failed'):
  f=d/(name+'.json')
  if f.exists():a[name]=json.loads(f.read_text())
 if 'started' in a:
  pid=a['started']['pid']
  try:
   f=pathlib.Path('/proc')/str(pid);stat=(f/'stat').read_text();tail=stat[stat.rindex(')')+2:].split()
   a['alive']=f.stat().st_uid==os.getuid() and tail[0]!='Z' and tail[19]==a['started']['proc_start']
  except OSError:a['alive']=False
 result['jobs'][d.name]=a
print(json.dumps(result))
"""%REMOTE
    return json.loads(ssh('python3 -c '+shlex.quote(code)))


def stage():
    p=prepare()
    ssh('mkdir -p '+shlex.quote(REMOTE+'/payload')+' '+shlex.quote(REMOTE+'/logs'))
    subprocess.run(['rsync','-az',str(OUT/'payload')+'/',HOST+':'+REMOTE+'/payload/'],check=True)
    return p


def launch(job):
    command=['nohup','env','PYTHONPATH='+REMOTE+'/deps:'+REMOTE+'/payload/upstream','OMP_NUM_THREADS=1','OPENBLAS_NUM_THREADS=1',
             'MKL_NUM_THREADS=1','PYTHONUNBUFFERED=1','PYTHONDONTWRITEBYTECODE=1','TQDM_MININTERVAL=30',
             REMOTE_PYTHON,REMOTE+'/payload/remote_worker.py','--id',job['id']]
    remote=' '.join(map(shlex.quote,command))+' > '+shlex.quote(REMOTE+'/logs/'+job['id']+'.log')+' 2>&1 < /dev/null &\necho $!'
    return int(ssh(remote).strip())


def collect(job):
    target=OUT/'jobs'/job['id'];target.mkdir(parents=True,exist_ok=True)
    subprocess.run(['rsync','-az',HOST+':'+REMOTE+'/out/'+job['id']+'/',str(target)+'/'],check=True)
    result=read(target/'completed.json')
    if sha(target/'model.pth')!=result['checkpoint_sha256']:raise ValueError('Transferred checkpoint checksum mismatch')


def queue():
    import fcntl
    OUT.mkdir(parents=True,exist_ok=True);lock=(OUT/'queue.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=stage();done=set();active={};launched={};last_state={}
    try:
        while len(done)<len(p['jobs']):
            snap=remote_snapshot();last_state=snap
            for job in p['jobs']:
                key=job['id'];state=snap['jobs'].get(key,{})
                if key in done:continue
                if 'completed' in state:
                    collect(job);done.add(key);active.pop(key,None)
                elif 'failed' in state:raise RuntimeError('Remote job failed: '+key+':'+str(state['failed']))
                elif state.get('alive'):active[key]=state['started']['pid']
                elif 'started' in state:raise RuntimeError('Interrupted remote job preserved: '+key)
            for job in p['jobs']:
                if len(active)>=2:break
                if job['id'] in done or job['id'] in active:continue
                if not job['profile'] and not {'profile_c10','profile_c0'}<=done:continue
                if int(snap['gpu'])<4096:break
                active[job['id']]=launch(job);launched[job['id']]=active[job['id']]
            for key,pid in active.items():
                used=snap['memory'].get(str(pid),0)
                record=OUT/'memory'/f'{key}.json';old=read(record) if record.exists() else {}
                write(record,dict(pid=pid,peak_mib=max(used,old.get('peak_mib',0)),current_mib=used,utc=now()))
                if used>=1024:raise RuntimeError('Remote GPU memory exceeded budget: '+key)
            write(OUT/'state.json',dict(status='remote_training',active=active,done=sorted(done),
                queued=[j['id'] for j in p['jobs'] if j['id'] not in done and j['id'] not in active],
                gpu_uuid=GPU_UUID,remote=HOST,pid=os.getpid(),utc=now(),**FLAGS))
            time.sleep(10)
        for seed in SEEDS:
            a=read(OUT/f'jobs/seed{seed}_c10/completed.json');b=read(OUT/f'jobs/seed{seed}_c0/completed.json')
            for key in ('initial_state_sha256','encoded_tensor_sha256','environment'):
                if a[key]!=b[key]:raise ValueError('Paired control differs: '+key)
        write(OUT/'gpu_completed.json',dict(status='completed',done=sorted(done),utc=now(),**FLAGS),exclusive=True)
        write(OUT/'state.json',dict(status='cpu_generation_and_evaluation',pid=os.getpid(),utc=now(),**FLAGS))
        with (OUT/'cpu.log').open('a') as log:
            subprocess.run([PYTHON,'-B',str(ROOT/'scripts/paper_remote_corr_evaluate.py')],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)
        verify(p['files']);verify(p['protected_files'])
        write(OUT/'completed.json',dict(status='completed',utc=now(),**FLAGS),exclusive=True)
        write(OUT/'state.json',dict(status='completed',utc=now(),**FLAGS))
    except BaseException as exc:
        write(OUT/'state.json',dict(status='failed',error=repr(exc),active=active,done=sorted(done),utc=now(),**FLAGS));raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--prepare',action='store_true');args=parser.parse_args()
    prepare() if args.prepare else queue()
