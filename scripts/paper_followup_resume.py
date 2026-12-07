"""Versioned recovery: preserve interrupted runs, add a missing helper import."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.paper_followup_common import *


def prepare_recovery():
    history=OUT/'recovery_missing_import_v1'
    if (history/'manifest.json').exists():
        from scripts.paper_common import verify as checks
        checks(read(history/'manifest.json')['recovery_code']);return
    verify(read(DEFS/'protocol.json'))
    for job in planned_jobs():
        directory=OUT/'jobs'/job['id']
        completed=directory/'completed.json'
        if completed.exists():
            d=read(completed)['result']
            if d.get('bank') and sha(ROOT/d['bank'])!=d['bank_sha256']:raise ValueError('Completed bank changed')
            continue
        if directory.exists():
            for marker in ('started.json',):
                if (directory/marker).exists():
                    pid=read(directory/marker)['pid'];proc=Path(f'/proc/{pid}/cmdline')
                    if proc.exists() and b'paper_followup_job' in proc.read_bytes():raise RuntimeError('Prior worker still alive')
            target=history/'jobs'/job['id'];target.parent.mkdir(parents=True,exist_ok=True)
            shutil.move(str(directory),str(target))
        if job['family']=='corr_off':
            source=OUT/f"correlation/seed{job['seed']}"
            if source.exists():
                target=history/f"correlation/seed{job['seed']}";target.parent.mkdir(parents=True,exist_ok=True)
                shutil.move(str(source),str(target))
    if (OUT/'state.json').exists():copy=history/'previous_state.json';copy.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(OUT/'state.json',copy)
    files=[Path(__file__),ROOT/'scripts/paper_followup_resume_worker.py',ROOT/'tests/test_app_paper_followup_recovery.py']
    write(history/'manifest.json',dict(reason='native_config import was missing before any native training began',
        change='Process-local explicit import only; same frozen original worker, scientific parameters and phase barriers',
        interrupted_training='Preserved in recovery directory; restart from original initialization because optimizer states were not saved',
        completed_tvae_reused=True,python_hash_seed='Set to training seed before launching Python for subsequent tasks',
        recovery_code={str(p.relative_to(ROOT)):sha(p) for p in files},utc=now(),**FLAGS),exclusive=True)


def launch(command,label,gpu=False):
    env=dict(CPU_ENV,PYTHONUNBUFFERED='1');destination=OUT/'logs'
    if gpu:
        job=next(j for j in planned_jobs() if j['id']==label)
        env.update(CUDA_VISIBLE_DEVICES='0',PYTHONHASHSEED=str(job['seed']))
        command=[command[0],'-B','scripts/paper_followup_resume_worker.py','--id',label]
    with (destination/(label+'.resume.log')).open('a') as log:
        return subprocess.Popen(command,cwd=ROOT,env=env,stdout=log,stderr=log,start_new_session=True)


if __name__=='__main__':
    prepare_recovery()
    import scripts.paper_followup_queue as queue
    queue.launch=launch
    queue.main()
