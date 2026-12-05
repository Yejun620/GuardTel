"""Durable two-worker TITAN queue, with full-seed completion -> CPU evaluation."""
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.paper_ton_common import *


def launch(job=None,copula=False):
    executable=BASELINE_PYTHON if copula or job['family']=='tvae' else PYTHON
    name='copula' if copula else job['id']
    command=[executable,'-B',str(ROOT/'scripts/paper_ton_job.py')]+(['--copula'] if copula else ['--id',job['id']])
    env=dict(CPU_ENV,PYTHONUNBUFFERED='1',CUDA_VISIBLE_DEVICES='' if copula else '0')
    if job:env['PYTHONHASHSEED']=str(job['seed'])
    logs=OUT/'logs';logs.mkdir(parents=True,exist_ok=True)
    with (logs/(name+'.log')).open('a') as log:
        return subprocess.Popen(command,cwd=ROOT,env=env,stdout=log,stderr=log,start_new_session=True)


def eligible(job,done):
    return job['profile'] or all('profile_'+family in done for family in ('native','tvae'))


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'queue.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=freeze();active={};done=set();failed={};cpu=None
    for job in p['jobs']:
        path=OUT/'jobs'/job['id']
        if (path/'completed.json').exists():done.add(job['id'])
        elif (path/'started.json').exists():raise RuntimeError('Prior interrupted job preserved: '+job['id'])
    if not (OUT/'copula/completed.json').exists():cpu=launch(copula=True)
    try:
        while len(done)<len(p['jobs']):
            if cpu is not None and cpu.poll() is not None:
                if cpu.returncode:raise RuntimeError('CPU Copula failed; inspect logs/copula.log')
                cpu=None
            for key,(proc,job) in list(active.items()):
                if proc.poll() is None:continue
                if proc.returncode or not (OUT/'jobs'/key/'completed.json').exists():failed[key]=proc.returncode
                else:done.add(key)
                del active[key]
            if not failed:
                for job in p['jobs']:
                    if len(active)>=p['max_active_gpu_jobs']:break
                    if job['id'] not in done and job['id'] not in active and eligible(job,done):
                        active[job['id']]=(launch(job),job)
            if active:
                raw=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,used_memory','--format=csv,noheader,nounits'],text=True)
                memory={int(pid):int(used) for pid,used in (line.split(',') for line in raw.splitlines())}
                for key,(proc,job) in active.items():
                    used=memory.get(proc.pid,0);path=OUT/'jobs'/key/'memory.json';old=read(path) if path.exists() else {}
                    write(path,dict(pid=proc.pid,current_mib=used,peak_mib=max(used,old.get('peak_mib',0)),utc=now()))
                    if used>=job['process_limit_mib']:
                        os.killpg(proc.pid,signal.SIGTERM);failed[key]='VRAM budget exceeded'
            write(OUT/'state.json',dict(status='training' if not failed else 'finishing_active_jobs_after_failure',
                  done=sorted(done),active={key:value[0].pid for key,value in active.items()},failed=failed,
                  queued=[j['id'] for j in p['jobs'] if j['id'] not in done and j['id'] not in active],
                  cpu_pid=cpu.pid if cpu else None,pid=os.getpid(),gpu_uuid=p['gpu_uuid'],utc=now(),**FLAGS))
            if failed and not active:raise RuntimeError('Training failed: '+repr(failed))
            time.sleep(5)
        write(OUT/'gpu_completed.json',dict(status='completed',jobs=sorted(done),utc=now(),**FLAGS),exclusive=True)
        if cpu is not None:
            write(OUT/'state.json',dict(status='waiting_for_cpu_copula',pid=os.getpid(),utc=now(),**FLAGS))
            cpu.wait()
            if cpu.returncode:raise RuntimeError('CPU Copula failed')
        write(OUT/'state.json',dict(status='conditional_evaluation',pid=os.getpid(),utc=now(),**FLAGS))
        with (OUT/'logs/conditional.log').open('a') as log:
            subprocess.run([PYTHON,'-B',str(ROOT/'scripts/paper_ton_evaluate.py')],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)
        verify(p['files']);verify(p['protected_files'])
        write(OUT/'completed.json',dict(status='completed',results=str((EVAL_OUT/'evaluation/summary.json').relative_to(ROOT)),
              utc=now(),**FLAGS),exclusive=True)
        write(OUT/'state.json',dict(status='completed',utc=now(),**FLAGS))
    except BaseException as exc:
        write(OUT/'state.json',dict(status='failed',error=repr(exc),active={k:v[0].pid for k,v in active.items()},
              cpu_pid=cpu.pid if cpu else None,utc=now(),**FLAGS));raise


if __name__=='__main__':main()
