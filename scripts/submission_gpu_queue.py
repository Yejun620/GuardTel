"""Two resource-bounded submission queues with a fixed completion deadline."""
import argparse
import copy
from datetime import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import pickle
import shlex
import shutil
import signal
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import PYTHON,BASELINE_PYTHON,CPU_ENV,FLAGS,read,write,sha,verify,now,protected_snapshot
from scripts.paper_remote_corr import runtime_source,ssh

BASE=ROOT/'runs/paper_submission_gpu_2026-12-05'
DEFS=ROOT/'configs/paper_submission_gpu_2026-12-05'
REMOTE='/home/yjlee/guardtel_submission_gpu_20261205'
UUIDS=dict(local='GPU-931669ab-e4a3-5c5a-857e-63a16d065f8b',remote='GPU-a4fa7108-1479-6d3c-2f9a-faf519135192')
DEADLINE='2026-12-08T12:00:00+09:00'


def jobs(platform):
    result=[]
    def add(label,seed=42,epochs=200,family='native',profile=False,dependency=None,**kwargs):
        result.append(dict(id=label,seed=seed,epochs=epochs,family=family,profile=profile,
            dependency=dependency,expected_gpu_mib=3072 if family=='ctgan' else 1024,
            process_limit_mib=4096 if family=='ctgan' else 1024,**kwargs))
    if platform=='remote':
        add('profile_native',epochs=2,profile=True)
        add('profile_split',epochs=2,profile=True,continuous=0,categorical=10)
        for seed in (48,49):
            for c in (10,0):add(f'reg{c}_seed{seed}',seed,continuous=c,categorical=c,dependency=['profile_native','profile_split'],variant=f'reg{c}')
        for seed in (42,43,44):
            for cont,cat,label in ((0,10,'continuous_off'),(10,0,'categorical_off'),(1,1,'lambda1'),(3,3,'lambda3')):
                add(f'{label}_seed{seed}',seed,continuous=cont,categorical=cat,dependency=['profile_native','profile_split'],variant=label)
    else:
        add('profile_capacity',epochs=2,profile=True,hidden_dim=1024)
        add('profile_diagonal',epochs=2,profile=True,model_type='vae')
        add('profile_ctgan',epochs=2,family='ctgan',profile=True)
        for seed in (42,43,44):
            for hidden in (256,1024):add(f'hidden{hidden}_seed{seed}',seed,hidden_dim=hidden,dependency=['profile_capacity'],variant=f'hidden{hidden}')
            add(f'diagonal_seed{seed}',seed,model_type='vae',dependency=['profile_diagonal'],variant='diagonal')
            add(f'trajectory_seed{seed}',seed,epochs=400,snapshots=[50,100,200,400],dependency=['profile_capacity'],variant='trajectory')
            add(f'ctgan_seed{seed}',seed,epochs=300,family='ctgan',dependency=['profile_ctgan'],variant='ctgan')
    return result


def prepare(platform):
    import numpy as np
    import pandas as pd
    out=BASE/platform;defs=DEFS/platform;target=defs/'protocol.json'
    if target.exists():
        p=read(target);verify(p['files']);verify(p['protected_files']);return p
    payload=out/'payload';payload.mkdir(parents=True)
    upstream=ROOT/'external/PrvTel';source_files=[]
    for name in ('prvtel/models/VAE_corr.py','prvtel/models/VAE.py','prvtel/models/regularizers.py','prvtel/config.py','prvtel/ml/visualization.py'):
        dest=payload/'upstream'/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(upstream/name,dest);source_files.append(upstream/name)
    shutil.copyfile(ROOT/'scripts/submission_gpu_worker.py',payload/'remote_worker.py')
    shutil.copyfile(ROOT/'scripts/paper_remote_corr_worker.py',payload/'remote_base.py')
    shutil.copyfile(ROOT/'scripts/prvtel_progress.py',payload/'prvtel_progress.py')
    (payload/'native_runtime.py').write_text(runtime_source((upstream/'prvtel/ml/training.py').read_text()))
    seeds=(42,43,44,48,49) if platform=='remote' else (42,43,44);sources={}
    for seed in seeds:
        source=ROOT/f'runs/paper_ton_models_2026-12-04/jobs/ton_native_{seed}/training'
        folder=payload/'inputs';folder.mkdir(exist_ok=True)
        values=pd.read_parquet(source/'training.parquet').to_numpy(dtype='float32')
        np.savez_compressed(folder/f'seed{seed}.npz',values=values)
        params=pickle.loads((source/'model_init_params.pkl').read_bytes())
        write(folder/f'seed{seed}.params.json',params,exclusive=True)
        sources[str(seed)]=dict(training=str(source.relative_to(ROOT)),tensor_sha256=hashlib.sha256(values.tobytes()).hexdigest(),
            manifest_sha256=sha(source/'manifest.json'),params_sha256=sha(source/'model_init_params.pkl'))
        source_files += [source/n for n in ('training.parquet','manifest.json','model_init_params.pkl')]
    archive=read(ROOT/'runs/paper_conditional_2026-12-04/external_ready.json')['archive']
    archive=dict(archive,absolute_path=str(ROOT/archive['path']))
    from scripts.paper_ton_common import fresh_workload
    queries=[copy.deepcopy(q) for q in fresh_workload()]
    for q in queries:
        for a in q['predicates']:
            if a['column']=='FLOW_DURATION_MILLISECONDS':a['value']={0:3,250:733,911:2333}[a['value']]
        q['group']=hashlib.sha256(json.dumps(q['predicates'],sort_keys=True).encode()).hexdigest()[:20]
        q.pop('id');q['id']=hashlib.sha256(json.dumps(q,sort_keys=True).encode()).hexdigest()[:24]
    query_path=DEFS/'queries.json'
    if query_path.exists():
        if read(query_path)!=queries:raise ValueError('Submission GPU queries changed')
    else:write(query_path,queries,exclusive=True)
    portable=dict(platform=platform,jobs=jobs(platform),gpu_uuid=UUIDS[platform],archive=archive,
        payload_files={str(f.relative_to(payload)):sha(f) for f in payload.rglob('*') if f.is_file()},**FLAGS)
    write(payload/'protocol.json',portable,exclusive=True)
    files=source_files+[ROOT/'scripts'/n for n in ('submission_gpu_queue.py','submission_gpu_worker.py','submission_gpu_evaluate.py')]
    files += [ROOT/'tests/test_app_submission_gpu.py',query_path]+list(payload.rglob('*'))
    files=[f for f in files if f.is_file()]
    protected,missing=protected_snapshot()
    p=dict(version='deadline-bounded-submission-gpu-v1',registered_utc=now(),platform=platform,jobs=jobs(platform),
        sources=sources,archive=archive,gpu_uuid=UUIDS[platform],max_active_jobs=4,
        aggregate_gpu_limit_mib=4096 if platform=='remote' else None,physical_reserve_mib=2048,
        deadline=DEADLINE,cpu_verification_reserve_seconds=7200,queries_sha256=sha(query_path),
        scientific_scope='Registered exploratory follow-up on ToN exact encoded inputs; no final-label-based candidate selection or automatic promotion.',
        environment_control='Remote component comparisons use remotePyTorch2.1.2 controls; local capacity/diagonal/trajectory use local2.5.1 controls. Do not attribute framework differences to loss coefficients.',
        trajectory_note='Fixed400-epoch beta schedule; saved50/100/200/400 training-selected checkpoints form one trajectory, not a pure epoch-only comparison against the old200-epoch schedule.',
        selection='Continuous/categorical/intermediate controls follow a dev-only indication of lower no-penalty risk in two of three seeds; all candidates reported.',
        files={str(f.relative_to(ROOT)):sha(f) for f in dict.fromkeys(files)},protected_files=protected,previously_missing_files=missing,**FLAGS)
    write(target,p,exclusive=True);return p


def remote_snapshot():
    import scripts.paper_remote_corr as old
    previous=old.REMOTE;old.REMOTE=REMOTE
    try:return old.remote_snapshot()
    finally:old.REMOTE=previous


def launch_remote(job):
    command=['nohup','env','PYTHONPATH='+REMOTE+'/deps:'+REMOTE+'/payload/upstream','OMP_NUM_THREADS=1','OPENBLAS_NUM_THREADS=1',
        'MKL_NUM_THREADS=1','PYTHONUNBUFFERED=1','PYTHONDONTWRITEBYTECODE=1','TQDM_MININTERVAL=30',
        '/home/yjlee/zizo_env/bin/python',REMOTE+'/payload/remote_worker.py','--id',job['id']]
    command=' '.join(map(shlex.quote,command))+' > '+shlex.quote(REMOTE+'/logs/'+job['id']+'.log')+' 2>&1 < /dev/null &\necho $!'
    return int(ssh(command).strip())


def launch_local(job):
    out=BASE/'local';logs=out/'logs';logs.mkdir(exist_ok=True)
    executable=BASELINE_PYTHON if job['family']=='ctgan' else PYTHON
    env=dict(CPU_ENV,CUDA_VISIBLE_DEVICES='0',PYTHONUNBUFFERED='1',TQDM_MININTERVAL='30')
    with (logs/(job['id']+'.log')).open('a') as log:
        return subprocess.Popen([executable,'-B',str(out/'payload/remote_worker.py'),'--id',job['id']],
            cwd=ROOT,env=env,stdout=log,stderr=log,start_new_session=True)


def before_deadline(job,p,profile_seconds=None,current=None):
    current=time.time() if current is None else current
    estimate=max(900,job['epochs']*20) if profile_seconds is None else max(900,profile_seconds*job['epochs']/2*2)
    return current+estimate+p['cpu_verification_reserve_seconds']<datetime.fromisoformat(p['deadline']).timestamp()


def stop_owned(platform,key,pid,state):
    if platform=='local':os.killpg(pid,signal.SIGTERM);return
    expected=state.get('started',{}).get('proc_start')
    if expected is None:raise RuntimeError('Cannot verify remote worker identity for termination')
    code="""import pathlib,os,signal
p=pathlib.Path('/proc')/str(%d)
stat=(p/'stat').read_text();tail=stat[stat.rindex(')')+2:].split()
assert p.stat().st_uid==os.getuid() and tail[19]==%r
os.kill(%d,signal.SIGTERM)
"""%(pid,expected,pid)
    ssh('python3 -c '+shlex.quote(code))


def queue(platform):
    out=BASE/platform;out.mkdir(parents=True,exist_ok=True)
    lock=(out/'queue.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=prepare(platform);active={};processes={};done=set();failed={};skipped={}
    if platform=='remote':
        ssh('mkdir -p '+shlex.quote(REMOTE+'/payload')+' '+shlex.quote(REMOTE+'/logs')+'\n'
            'test -e '+shlex.quote(REMOTE+'/deps')+' || ln -s /home/yjlee/guardtel_ton_ablation_20261205/deps '+shlex.quote(REMOTE+'/deps'))
        subprocess.run(['rsync','-az',str(out/'payload')+'/', 'rtx2080:'+REMOTE+'/payload/'],check=True)
    else:(out/'out').mkdir(exist_ok=True)
    try:
        while len(done)+len(failed)+len(skipped)<len(p['jobs']):
            if platform=='remote':snapshot=remote_snapshot();memory={int(k):v for k,v in snapshot['memory'].items()};free=int(snapshot['gpu']);states=snapshot['jobs']
            else:
                raw=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,used_memory','--format=csv,noheader,nounits'],text=True)
                memory={int(a):int(b) for a,b in (r.split(',') for r in raw.splitlines())};free=999999;states={}
                for job in p['jobs']:
                    directory=out/'out'/job['id'];state={}
                    for key in ('started','completed','failed','progress'):
                        path=directory/(key+'.json')
                        if path.exists():state[key]=read(path)
                    if state:states[job['id']]=state
            for job in p['jobs']:
                key=job['id'];state=states.get(key,{})
                if key in done or key in failed or key in skipped:continue
                if 'completed' in state:
                    if platform=='remote':
                        target=out/'out'/key;target.mkdir(parents=True,exist_ok=True)
                        subprocess.run(['rsync','-az','rtx2080:'+REMOTE+'/out/'+key+'/',str(target)+'/'],check=True)
                    done.add(key);active.pop(key,None)
                elif 'failed' in state:failed[key]=state['failed'];active.pop(key,None)
                elif platform=='remote' and state.get('alive'):active[key]=state['started']['pid']
                elif key in processes and processes[key].poll() is not None:
                    failed[key]=dict(exit_code=processes[key].returncode);active.pop(key,None)
                elif platform=='remote' and 'started' in state and not state.get('alive'):
                    failed[key]=dict(error='Interrupted remote attempt preserved');active.pop(key,None)
            for job in p['jobs']:
                key=job['id']
                if key in done or key in active or key in failed or key in skipped:continue
                deps=job.get('dependency') or []
                if any(d in failed or d in skipped for d in deps):skipped[key]='Required profile failed';continue
                if not all(d in done for d in deps):continue
                if not before_deadline(job,p):skipped[key]='Deadline reserve';continue
                if len(active)>=4:break
                if platform=='remote':
                    expected=sum(next(j for j in p['jobs'] if j['id']==k)['expected_gpu_mib'] for k in active)
                    if expected+job['expected_gpu_mib']>4096 or free<expected+job['expected_gpu_mib']+2048:continue
                    active[key]=launch_remote(job)
                else:
                    proc=launch_local(job);processes[key]=proc;active[key]=proc.pid
            total=0
            for key,pid in active.items():
                used=memory.get(pid,0);total+=used;dest=out/'memory'/f'{key}.json';old=read(dest) if dest.exists() else {}
                write(dest,dict(pid=pid,current_mib=used,peak_mib=max(used,old.get('peak_mib',0)),utc=now()))
                job=next(j for j in p['jobs'] if j['id']==key)
                if used>job['process_limit_mib']:
                    stop_owned(platform,key,pid,states.get(key,{}));raise RuntimeError('GPU process budget exceeded: '+key)
            if platform=='remote' and total>4096:
                key=next(reversed(active));stop_owned(platform,key,active[key],states.get(key,{}))
                raise RuntimeError('Aggregate remote4GiB limit exceeded; newest own worker stopped')
            write(out/'state.json',dict(status='training',platform=platform,active=active,done=sorted(done),failed=failed,skipped=skipped,
                aggregate_observed_mib=total,max_active_jobs=4,aggregate_limit_mib=p['aggregate_gpu_limit_mib'],
                queued=[j['id'] for j in p['jobs'] if j['id'] not in done|set(failed)|set(skipped)|set(active)],
                deadline=p['deadline'],pid=os.getpid(),utc=now(),**FLAGS))
            time.sleep(10)
        write(out/'gpu_finished.json',dict(done=sorted(done),failed=failed,skipped=skipped,status='completed' if not failed and not skipped else 'partial',utc=now(),**FLAGS),exclusive=True)
        write(out/'state.json',dict(status='cpu_generation_and_evaluation',utc=now(),**FLAGS))
        with (out/'evaluation.log').open('a') as log:
            subprocess.run([PYTHON,'-B',str(ROOT/'scripts/submission_gpu_evaluate.py'),'--platform',platform],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)
        verify(p['files']);verify(p['protected_files'])
        write(out/'completed.json',dict(status='completed' if not failed and not skipped else 'partial',failed=failed,skipped=skipped,utc=now(),**FLAGS),exclusive=True)
        write(out/'state.json',dict(status='completed' if not failed and not skipped else 'partial',utc=now(),**FLAGS))
    except BaseException as exc:
        write(out/'state.json',dict(status='failed',error=repr(exc),active=active,done=sorted(done),utc=now(),**FLAGS));raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--platform',choices=['local','remote'],required=True);args=parser.parse_args()
    queue(args.platform)
