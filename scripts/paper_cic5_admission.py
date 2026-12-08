"""Only the four explicitly authorized CIC workers get the scoped owner cap."""
import argparse
import copy
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),'/home/yjlee/Main/Research/scheduling']
import gpu_admission as shared
from scripts.paper_cic5_common import DEFS,NAME,PYTHON,read


def wait(job_id):
    p=read(DEFS/'protocol.json');job=next(j for j in p['jobs'] if j['id']==job_id)
    if Path(sys.argv[0]).resolve()!=ROOT/'scripts/paper_cic5_worker.py':raise PermissionError('Exact approved worker only')
    pid=os.getpid();proc=shared.process(pid)
    if proc is None or proc['uid']!=os.getuid():raise PermissionError('Own worker only')
    request=dict(pid=pid,start=proc['start'],created=time.time(),command=proc['command'],
        category='small',need_mib=job['expected_gpu_mib'],scope=NAME,job_id=job_id)
    previous=None
    while True:
        with shared.locked():
            state=shared.read(shared.STATE,dict(admitted={},waiting={}))
            snap=shared.snapshot();running=shared.reconcile(state,snap)
            state['waiting'].setdefault(str(pid),request)
            policy=copy.deepcopy(shared.read(shared.POLICY))
            # This override is local to this request, never written to shared policy.
            policy['max_jobs']=p['owner_total_gpu_cap'];policy['reserve_mib']=max(policy['reserve_mib'],p['physical_reserve_mib'])
            count=sum(j.get('scope')==NAME for j in state['admitted'].values())
            ok,reason=shared.allowed(running,request,snap['free_mib'],policy,p['owner_total_gpu_cap'])
            if count>=p['max_active_gpu_jobs']:ok=False;reason='GuardTel scope cap'
            if ok:
                try:shared.GATE.mkdir()
                except FileExistsError:ok=False;reason='shared launch lease'
                else:
                    inode=shared.GATE.stat().st_ino
                    state['admitted'][str(pid)]=dict(request,admitted_utc=shared.stamp())
                    state['waiting'].pop(str(pid),None);shared.write(shared.STATE,state)
                    subprocess.Popen([PYTHON,str(Path(__file__)), '--lease',str(pid),proc['start'],str(inode)],
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
                    print(f'[GuardTel admission] {job_id}: scope<=4, own total<=6, reserve>=2GiB; existing Main caps unchanged',flush=True)
                    return
            state['waiting'][str(pid)]['reason']=reason;shared.write(shared.STATE,state)
        if reason!=previous:print('[GuardTel admission] waiting: '+reason,flush=True);previous=reason
        time.sleep(3)


def lease(pid,start,inode):
    try:
        for _ in range(10):
            proc=shared.process(pid)
            if proc is None or proc['start']!=start:return
            if not shared.GATE.exists() or shared.GATE.stat().st_ino!=inode:return
            observed=shared.snapshot()['own'].get(str(pid))
            if observed and observed['memory_mib']>=128:return
            os.utime(shared.GATE,None);time.sleep(2)
    finally:shared.release(inode)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--lease',nargs=3);a=parser.parse_args()
    if a.lease:lease(int(a.lease[0]),a.lease[1],int(a.lease[2]))
