"""Submit all four jobs, run early CPU work, then five-seed evaluation and paper."""
import argparse
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.paper_cic5_common import *


def launch(name,command,gpu=False,seed=None):
    env=dict(ENV,CUDA_VISIBLE_DEVICES='0' if gpu else '')
    if seed is not None:env['PYTHONHASHSEED']=str(seed)
    logs=OUT/'logs';logs.mkdir(parents=True,exist_ok=True)
    with (logs/(name+'.log')).open('a') as log:
        return subprocess.Popen(command,cwd=ROOT,env=env,stdout=log,stderr=log,start_new_session=True)


def ready(name):
    file=OUT/(name+'_ready.json')
    if not file.exists():return False
    verify(read(file)['files']);return True


def run():
    OUT.mkdir(parents=True,exist_ok=True);lock=(OUT/'queue.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=freeze();active={};done=set();failed={};pre=None;pre_started=False;cop=None
    for job in p['jobs']:
        folder=OUT/'jobs'/job['id']
        if (folder/'completed.json').exists():done.add(job['id'])
        elif folder.exists():raise RuntimeError('Prior incomplete attempt preserved: '+job['id'])
    if not (OUT/'copula/completed.json').exists():
        cop=launch('copula48_49',[BASELINE_PYTHON,'-B',str(ROOT/'scripts/paper_cic5_worker.py'),'--copula'])
    while len(done)<len(p['jobs']):
        if not pre_started and not (OUT/'cpu/previous3seed/completed.json').exists() and ready('cpu'):
            pre=launch('cpu_previous3seed',[PYTHON,'-B',str(ROOT/'scripts/paper_cic5_evaluate.py'),'--phase','previous3seed'])
            pre_started=True
        if pre is not None and pre.poll() is not None:
            if pre.returncode:failed['cpu_previous3seed']=pre.returncode
            pre=None
        if cop is not None and cop.poll() is not None:
            if cop.returncode:failed['copula']=cop.returncode
            cop=None
        for key,(proc,job) in list(active.items()):
            if proc.poll() is None:continue
            if proc.returncode or not (OUT/'jobs'/key/'completed.json').exists():failed[key]=proc.returncode
            else:done.add(key)
            del active[key]
        for job in p['jobs']:
            if len(active)>=4:break
            if job['id'] in done or job['id'] in active or job['id'] in failed:continue
            executable=PYTHON if job['family']=='native' else BASELINE_PYTHON
            proc=launch(job['id'],[executable,'-B',str(ROOT/'scripts/paper_cic5_worker.py'),'--id',job['id']],gpu=True,seed=job['seed'])
            active[job['id']]=(proc,job)
        raw=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,used_memory','--format=csv,noheader,nounits'],text=True)
        memory={int(v[0]):int(v[1]) for row in raw.splitlines() if len(v:=[x.strip() for x in row.split(',')])==2 and all(x.isdigit() for x in v)}
        for key,(proc,job) in active.items():
            used=memory.get(proc.pid,0);file=OUT/'monitor'/(key+'.json');old=read(file) if file.exists() else {}
            write(file,dict(pid=proc.pid,current_mib=used,peak_mib=max(used,old.get('peak_mib',0)),utc=now()))
            if used>job['process_limit_mib']:
                os.killpg(proc.pid,signal.SIGTERM);failed[key]='Observed1GiB budget exceeded'
        write(OUT/'state.json',dict(status='gpu_training',completed=sorted(done),
            active={key:dict(pid=proc.pid,phase='admitted' if (OUT/'jobs'/key/'started.json').exists() else 'waiting_for_slot') for key,(proc,job) in active.items()},
            cpu_previous3seed_pid=pre.pid if pre else None,copula_pid=cop.pid if cop else None,failed=failed,
            queued=[j['id'] for j in p['jobs'] if j['id'] not in done and j['id'] not in active],pid=os.getpid(),utc=now(),**FLAGS))
        if failed and not active:raise RuntimeError(str(failed))
        time.sleep(5)
    write(OUT/'gpu_completed.json',dict(status='completed',jobs=sorted(done),utc=now(),**FLAGS),exclusive=True)
    if cop is not None:
        cop.wait()
        if cop.returncode:raise RuntimeError('Copula failed')
    while not ready('cpu'):
        write(OUT/'state.json',dict(status='waiting_for_registered_cpu_runner',utc=now(),**FLAGS));time.sleep(5)
    if pre:
        pre.wait()
        if pre.returncode:raise RuntimeError('Previous3seed CPU failed')
    if failed:raise RuntimeError(str(failed))
    write(OUT/'state.json',dict(status='five_seed_cpu_evaluation',utc=now(),**FLAGS))
    final=launch('cpu_final5seed',[PYTHON,'-B',str(ROOT/'scripts/paper_cic5_evaluate.py'),'--phase','final5seed']);final.wait()
    if final.returncode:raise RuntimeError('Five-seed CPU evaluation failed')
    while not ready('paper'):
        write(OUT/'state.json',dict(status='waiting_for_registered_paper_builder',utc=now(),**FLAGS));time.sleep(5)
    write(OUT/'state.json',dict(status='paper_rebuild',utc=now(),**FLAGS))
    paper=launch('paper_draft6',[PYTHON,'-B',str(ROOT/'scripts/paper_write_draft6.py')]);paper.wait()
    if paper.returncode:raise RuntimeError('Paper rebuild failed; inspect paper_draft6.log')
    verify(p['files']);verify(p['protected_files'])
    write(OUT/'completed.json',dict(status='completed',gpu_jobs=sorted(done),cpu='cpu/final5seed',paper='paper/GuardTel Draft6.pdf',utc=now(),**FLAGS),exclusive=True)
    write(OUT/'state.json',dict(status='completed',utc=now(),**FLAGS))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--prepare-only',action='store_true');args=parser.parse_args()
    if args.prepare_only:print(dict(new_jobs=len(freeze()['jobs']),gpu_scope_cap=4,owner_cap=6))
    else:
        try:run()
        except BaseException as exc:
            write(OUT/'queue_failed.json',dict(error=repr(exc),utc=now()),exclusive=True)
            write(OUT/'state.json',dict(status='failed',error=repr(exc),utc=now(),**FLAGS));raise
