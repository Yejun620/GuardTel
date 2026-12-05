#!/usr/bin/env python3
"""Shared-TITAN queue: measured <1GiB smoke, then fresh seeds48/49 after CPU1-5.

Counts *all* GPU processes owned by this user, honours Research/.max_mine <=2,
uses the shared launch gate, never signals another job, and preserves failures.
"""
import argparse
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.paper_common import OUT, DEFS, PYTHON, FLAGS, now, sha, read, write, native_config

RESEARCH = Path('/home/yjlee/Main/Research')
GATE = RESEARCH/'.gpu_gate'


def snapshot():
    line = subprocess.check_output(['nvidia-smi','--id=0','--query-gpu=memory.free,memory.used',
                                    '--format=csv,noheader,nounits'], text=True, timeout=15)
    free, used = [int(x.strip()) for x in line.strip().split(',')]
    raw = subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,used_memory',
                                  '--format=csv,noheader,nounits'], text=True, timeout=15)
    own = {}; all_memory = {}
    for line in raw.splitlines():
        pid, memory = [int(x.strip()) for x in line.split(',')]
        all_memory[pid] = memory
        try:
            if Path(f'/proc/{pid}').stat().st_uid == os.getuid():
                own[pid] = memory
        except FileNotFoundError:
            pass
    limit = min(2, int((RESEARCH/'.max_mine').read_text().strip())) if (RESEARCH/'.max_mine').exists() else 2
    return dict(free_mib=free, used_mib=used, own_gpu_processes=own,
                all_gpu_memory=all_memory, own_job_limit=limit)


def may_start(s):
    return len(s['own_gpu_processes']) < s['own_job_limit'] and s['free_mib'] >= 2048


def release_gate(inode):
    try:
        if GATE.stat().st_ino == inode:
            GATE.rmdir()
    except (FileNotFoundError, OSError):
        pass


def wait_slot(state):
    while True:
        try:
            s = snapshot()
            state.update(state='waiting_gpu', snapshot=s, updated_utc=now())
            write(OUT/'gpu_state.json', state)
            if may_start(s):
                try:
                    GATE.mkdir()
                except FileExistsError:
                    pass
                else:
                    inode = GATE.stat().st_ino
                    if may_start(snapshot()):
                        return inode
                    release_gate(inode)
        except (subprocess.SubprocessError, ValueError, OSError) as exc:
            state.update(state='waiting_gpu', resource_error=str(exc), updated_utc=now())
            write(OUT/'gpu_state.json', state)
        time.sleep(20)


def run_job(label, seed, epochs, state):
    target = OUT/'gpu'/label
    if target.exists():
        summary = target/'summary.json'
        record = OUT/'gpu_measurements'/f'{label}.json'
        if summary.exists() and record.exists() and read(record)['status']=='passed':
            return read(record)
        raise RuntimeError('Incomplete output preserved; inspect before resuming: '+str(target))
    cfg = DEFS/f'{label}.json'
    if not cfg.exists():
        write(cfg, native_config(seed, epochs), exclusive=True)
    cfg_hash = sha(cfg)
    engine_hash = sha(ROOT/'scripts/run_prvtel_pilot.py')
    archive = ROOT/read(cfg)['input']
    expected_archive = read(ROOT/'runs/team_experiment_sequence_2026-11-24/stage1_seed_extension/training/seed45/summary.json')['source_sha256']
    if sha(archive)!=expected_archive:raise ValueError('Training archive differs from the pinned 100k reference')
    inode = wait_slot(state)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONHASHSEED=str(seed),
               CUDA_VISIBLE_DEVICES='0', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1',
               MKL_NUM_THREADS='1', PYTHONUNBUFFERED='1', MPLBACKEND='Agg')
    proc = None; peak = 0; samples = 0; started = time.monotonic()
    try:
        with (OUT/'gpu'/f'{label}.log').open('a') as log:
            proc = subprocess.Popen([PYTHON,'-B','scripts/run_prvtel_pilot.py',
                                     '--config',str(cfg),'--out',str(target)],
                                    cwd=ROOT, env=env, stdout=log, stderr=log, start_new_session=True)
            state.update(state='smoke_training' if epochs==2 else 'training', job=label,
                         pid=proc.pid, started_utc=now(), config_sha256=cfg_hash)
            write(OUT/'gpu_state.json',state)
            while proc.poll() is None:
                s = snapshot(); memory = s['all_gpu_memory'].get(proc.pid,0)
                peak = max(peak,memory); samples += bool(memory)
                state.update(peak_process_mib=peak, process_mib=memory, updated_utc=now())
                write(OUT/'gpu_state.json',state)
                if peak >= 1024:
                    os.killpg(proc.pid,signal.SIGTERM)
                    try:proc.wait(timeout=10)
                    except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()
                    raise RuntimeError('Own job exceeded the user-authorized <1GiB process-memory budget')
                if inode and memory:
                    release_gate(inode); inode=None
                elif inode:
                    # Avoid the other research queues treating our live preprocessing lease as stale.
                    if GATE.exists() and GATE.stat().st_ino==inode:os.utime(GATE,None)
                time.sleep(1)
            if proc.returncode:
                raise RuntimeError(f'{label} exited {proc.returncode}; see its preserved log')
        if sha(cfg)!=cfg_hash or sha(ROOT/'scripts/run_prvtel_pilot.py')!=engine_hash or sha(archive)!=expected_archive:
            raise ValueError('Training config/engine changed during execution')
        summary = read(target/'summary.json')
        if summary['seed']!=seed or summary['epochs']!=epochs or not all(summary['checks'].values()):
            raise ValueError('Training completion checks failed')
        if not samples or peak>=1024:
            raise ValueError('No valid sub-1GiB nvidia-smi process measurement obtained')
        value=dict(status='passed', job=label, seed=seed, epochs=epochs,
                   elapsed_seconds=time.monotonic()-started, peak_process_mib=peak,
                   torch_peak_allocated_mib=summary['gpu_peak_allocated_mib'],
                   gpu_samples=samples, config_sha256=cfg_hash, engine_sha256=engine_hash, **FLAGS)
        value['archive_sha256']=expected_archive
        write(OUT/'gpu_measurements'/f'{label}.json',value,exclusive=True)
        return value
    finally:
        if inode:release_gate(inode)
        if proc is not None and proc.poll() is None:
            os.killpg(proc.pid,signal.SIGTERM)
            try:proc.wait(timeout=10)
            except subprocess.TimeoutExpired:os.killpg(proc.pid,signal.SIGKILL);proc.wait()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--status',action='store_true');p.add_argument('--run',action='store_true')
    args=p.parse_args()
    if args.status:
        print((OUT/'gpu_state.json').read_text() if (OUT/'gpu_state.json').exists() else 'Not started')
        return
    if not args.run:p.error('--run or --status required')
    (OUT/'gpu').mkdir(parents=True,exist_ok=True);DEFS.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'gpu_queue.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    state=dict(state='starting',controller_pid=os.getpid(), jobs=['smoke','seed48','seed49'],**FLAGS)
    write(OUT/'gpu_state.json',state)
    try:
        smoke=run_job('smoke',480002,2,state)
        state.update(state='waiting_cpu1_5',smoke=smoke,updated_utc=now())
        write(OUT/'gpu_state.json',state)
        while not (OUT/'stage5/completed.json').exists():
            if (OUT/'failure.json').exists():raise RuntimeError('CPU prerequisite failed; full training not started')
            time.sleep(15)
        results=[]
        for seed in [48,49]:results.append(run_job(f'seed{seed}',seed,200,state))
        state.update(state='completed',completed_utc=now(),measurements=results)
        write(OUT/'gpu_state.json',state)
        write(OUT/'stage6/completed.json',dict(status='completed',jobs=results,**FLAGS),exclusive=True)
    except BaseException as exc:
        state.update(state='failed',error=f'{type(exc).__name__}: {exc}',updated_utc=now())
        write(OUT/'gpu_state.json',state)
        raise


if __name__=='__main__':main()
