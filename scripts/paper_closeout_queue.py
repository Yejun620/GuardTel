"""Run all independent closeout stages with at most two modest CPU workers."""
import argparse
import fcntl
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.paper_closeout_common import *

OUTPUTS=['01_independent_audit','02_seed_family_failures','03_matched_stability',
    '04_cic_richer_synopses','05_cic_official_fidelity','06_disjoint_sampling',
    '07_error_sensitivity','08_publish_verify']


def resources_ok(p):
    available=next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines() if line.startswith('MemAvailable:'))
    return available>=p['resource_policy']['min_available_memory_gib']*2**30 and shutil.disk_usage(ROOT).free>=10*2**30


def run():
    OUT.mkdir(parents=True,exist_ok=True);lock=(OUT/'queue.lock').open('a')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);p=freeze();active={};done=set();failed={};attempts={}
    for i,stem in enumerate(OUTPUTS,1):
        if (OUT/'analysis'/(stem+'.json')).exists():done.add(i)
    def stop(signum,frame):
        for proc in active.values():
            if proc.poll() is None:os.killpg(proc.pid,signal.SIGTERM)
        write(OUT/'state.json',dict(status='interrupted',completed=sorted(done),signal=signum,utc=now()))
        raise SystemExit(128+signum)
    signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    while len(done)+len(failed)<len(STAGES):
        for number,proc in list(active.items()):
            if proc.poll() is None:continue
            del active[number]
            if proc.returncode==0 and (OUT/'analysis'/(OUTPUTS[number-1]+'.json')).exists():done.add(number)
            elif attempts[number]>=2:failed[number]=dict(returncode=proc.returncode,attempts=attempts[number])
        for number,(name,deps) in enumerate(STAGES,1):
            if number in done or number in failed or number in active:continue
            if any(d in failed for d in deps):failed[number]=dict(dependency_failed=[d for d in deps if d in failed]);continue
            if len(active)>=p['resource_policy']['max_cpu_workers']:break
            if not all(d in done for d in deps) or not resources_ok(p):continue
            verify(p['code_files']);verify(p['protected_files'])
            attempts[number]=attempts.get(number,0)+1
            log=OUT/'logs'/f'{number:02d}_{name}.log';log.parent.mkdir(parents=True,exist_ok=True)
            with log.open('a') as stream:
                stream.write('\nATTEMPT '+str(attempts[number])+' '+now()+'\n');stream.flush()
                active[number]=subprocess.Popen([PYTHON,'-B',str(ROOT/'scripts/paper_closeout_worker.py'),'--stage',str(number)],
                    cwd=ROOT,env=ENV,stdout=stream,stderr=stream,start_new_session=True)
        write(OUT/'state.json',dict(status='running' if active else 'waiting_for_resources',
            completed=sorted(done),active={str(n):dict(name=STAGES[n-1][0],pid=proc.pid) for n,proc in active.items()},
            failed=failed,queued=[i for i in range(1,len(STAGES)+1) if i not in done and i not in active and i not in failed],
            total_stages=len(STAGES),pid=os.getpid(),utc=now(),**FLAGS))
        time.sleep(5)
    status='completed' if not failed else 'failed'
    write(OUT/'state.json',dict(status=status,completed=sorted(done),failed=failed,utc=now(),**FLAGS))
    if failed:raise RuntimeError(str(failed))
    verify(p['inputs']);verify(p['protected_files'])
    write(OUT/'completed.json',dict(status='completed',stages=sorted(done),utc=now(),**FLAGS),exclusive=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--prepare-only',action='store_true');args=parser.parse_args()
    if args.prepare_only:print(dict(stages=len(freeze()['stages']),sampling_banks=len(sampling_jobs()),cpu_only=True))
    else:
        if os.environ.get('CUDA_VISIBLE_DEVICES')!='':raise RuntimeError('Disable CUDA explicitly')
        os.nice(10);run()
