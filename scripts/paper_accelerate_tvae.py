"""Adopt the pending seed49 without changing any frozen training/scoring code.

Briefly suspend only the queue coordinator, not its training children. Monitor
all three TVAE jobs while seed49 runs, publish its normal completion record,
then resume the original coordinator so its existing analysis/draft chain runs.
A separate watchdog resumes the coordinator if this accelerator dies.
"""
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_tvae_common import OUT,DEFS,BASELINE_PYTHON,CPU_ENV,FLAGS,read,write,now,verify
from scripts.paper_gpu_queue import snapshot

EXTRA=ROOT/'runs/paper_extra_2026-12-03'


def owned(pid,needle=None):
    path=Path(f'/proc/{pid}')
    if path.stat().st_uid!=os.getuid():raise PermissionError('Only own processes may be coordinated')
    if needle and needle not in (path/'cmdline').read_bytes().replace(b'\0',b' ').decode():
        raise ValueError('Unexpected coordinator command')


def run():
    EXTRA.mkdir(parents=True,exist_ok=True)
    lock=(EXTRA/'accelerator.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    protocol=read(DEFS/'protocol.json');verify(protocol)
    state=read(OUT/'state.json')
    if (OUT/'models/seed49').exists():
        write(EXTRA/'acceleration_state.json',dict(state='not_needed',reason='seed49 already started or completed'));return
    controller=state['controller_pid'];owned(controller,'scripts/paper_tvae_queue.py')
    watchdog_code='''import os,signal,sys,time
parent,coordinator=map(int,sys.argv[1:])
for _ in range(7200):
 try:os.kill(parent,0)
 except ProcessLookupError:
  try:os.kill(coordinator,signal.SIGCONT)
  except ProcessLookupError:pass
  break
 time.sleep(1)
'''
    watchdog=subprocess.Popen([sys.executable,'-B','-c',watchdog_code,str(os.getpid()),str(controller)],
                               stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    proc=None;began=time.monotonic();peak=0;samples=0
    status=dict(state='starting',accelerator_pid=os.getpid(),coordinator_pid=controller,**FLAGS)
    try:
        os.kill(controller,signal.SIGSTOP)
        if (OUT/'models/seed49').exists():raise RuntimeError('Coordinator already claimed seed49; no duplicate started')
        s=snapshot()
        if len(s['own_gpu_processes'])!=len(s['all_gpu_memory']) or s['free_mib']<3072:
            raise RuntimeError('Additional exclusive-GPU capacity no longer available')
        env=dict(CPU_ENV,CUDA_VISIBLE_DEVICES='0',PYTHONHASHSEED='49',
                 LOKY_MAX_CPU_COUNT='2',NUMEXPR_MAX_THREADS='2',PYTHONUNBUFFERED='1')
        with (OUT/'logs/seed49.log').open('a') as log:
            proc=subprocess.Popen([BASELINE_PYTHON,'-B','-u','scripts/paper_tvae_train.py','--seed','49'],
                                  cwd=ROOT,env=env,stdout=log,stderr=log,start_new_session=True)
            status.update(state='training_seed49',seed49_pid=proc.pid,started_utc=now(),
                          original_training_children_continue=True)
            monitored={k:v['pid'] for k,v in state.get('active',{}).items()}
            monitored['seed49']=proc.pid
            while proc.poll() is None:
                s=snapshot();memory=s['all_gpu_memory'].get(proc.pid,0)
                peak=max(peak,memory);samples+=bool(memory)
                observed={name:s['all_gpu_memory'].get(pid,0) for name,pid in monitored.items()}
                for name,value in observed.items():
                    if value>=5120:raise MemoryError('TVAE memory budget exceeded: '+name)
                status.update(updated_utc=now(),process_mib=memory,peak_process_mib=peak,
                              monitored_process_memory_mib=observed)
                write(EXTRA/'acceleration_state.json',status);time.sleep(1)
            if proc.returncode:raise RuntimeError('Accelerated seed49 failed; preserved log')
        completed=read(OUT/'models/seed49/completed.json')
        if completed['epochs']!=300 or completed['generated_rows']!=100000 or not samples:
            raise ValueError('Missing completion/GPU measurement proof')
        measurement=dict(status='passed',seed=49,profile=False,peak_process_mib=peak,gpu_samples=samples,
                         elapsed_seconds=time.monotonic()-began,training=completed,
                         scheduling='Additional concurrently executed job authorized on 2026-12-03',**FLAGS)
        write(OUT/'measurements/seed49.json',measurement,exclusive=True)
        status.update(state='completed',finished_utc=now())
    except BaseException as exc:
        status.update(state='failed',error=repr(exc),updated_utc=now());raise
    finally:
        if proc is not None and proc.poll() is None:
            os.killpg(proc.pid,signal.SIGTERM)
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
        try:os.kill(controller,signal.SIGCONT)
        except ProcessLookupError:pass
        watchdog.terminate();watchdog.wait()
        write(EXTRA/'acceleration_state.json',status)


if __name__=='__main__':run()
