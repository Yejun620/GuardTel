"""Finite, detached TITAN queue: profiles -> six fits -> sealed CPU evaluation."""
import argparse
from datetime import datetime
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.paper_cic_gpu_common import *


def launch(job=None):
    copula = job is None
    executable = BASELINE_PYTHON if copula or job['family'] == 'tvae' else PYTHON
    name = 'copula' if copula else job['id']
    command = [executable, '-B', str(ROOT / 'scripts/paper_cic_gpu_worker.py')]
    command += ['--copula'] if copula else ['--id', name]
    env = dict(ENV, CUDA_VISIBLE_DEVICES='' if copula else '0')
    if job: env['PYTHONHASHSEED'] = str(job['seed'])
    logs = OUT / 'logs'; logs.mkdir(parents=True, exist_ok=True)
    with (logs / (name + '.log')).open('a') as log:
        return subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=log, start_new_session=True)


def monitor(active):
    data = subprocess.check_output(['nvidia-smi', '--query-compute-apps=pid,used_memory',
        '--format=csv,noheader,nounits'], text=True, timeout=15)
    memories = {}
    for line in data.splitlines():
        parts = [s.strip() for s in line.split(',')]
        if len(parts) == 2 and all(s.isdigit() for s in parts): memories[int(parts[0])] = int(parts[1])
    exceeded = {}
    for key, (proc, job) in active.items():
        used = memories.get(proc.pid, 0); path = OUT / 'monitor' / (key + '.json')
        previous = read(path) if path.exists() else {}
        write(path, dict(pid=proc.pid, current_mib=used, peak_mib=max(used, previous.get('peak_mib', 0)), utc=now()))
        if used > job['process_limit_mib']:
            # Only this queue's own child process group may be stopped.
            if proc.poll() is None: os.killpg(proc.pid, signal.SIGTERM)
            exceeded[key] = 'Observed VRAM exceeded 1 GiB budget; attempt preserved'
    return exceeded


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args(); OUT.mkdir(parents=True, exist_ok=True)
    lock = (OUT / 'queue.lock').open('a'); fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    p = freeze()
    if args.prepare_only:
        print(dict(jobs=len(p['jobs']), full_training_jobs=6, max_concurrent=3,
            protocol_sha256=sha(DEFS / 'protocol.json'))); return
    if (OUT / 'completed.json').exists(): raise RuntimeError('Experiment already complete')
    done = set(); active = {}; failed = {}; cpu = None
    for job in p['jobs']:
        folder = OUT / 'jobs' / job['id']
        if (folder / 'completed.json').exists(): done.add(job['id'])
        elif folder.exists(): raise RuntimeError('Prior incomplete attempt preserved: ' + job['id'])
    if not (OUT / 'copula/completed.json').exists(): cpu = launch()
    try:
        while len(done) < len(p['jobs']):
            if cpu is not None and cpu.poll() is not None:
                if cpu.returncode: failed['copula'] = cpu.returncode
                cpu = None
            for key, (proc, job) in list(active.items()):
                if proc.poll() is None: continue
                path = OUT / 'jobs' / key / 'completed.json'
                if proc.returncode or not path.exists(): failed[key] = proc.returncode
                else:
                    result = read(path)['result']
                    if job['profile'] and result['torch_peak_mib'] >= 700:
                        failed[key] = 'Profile too large for the registered allocation budget'
                    else: done.add(key)
                del active[key]
            deadline = datetime.fromisoformat(p['deadline']).timestamp()
            if time.time() >= deadline and len(done) < len(p['jobs']):
                failed.setdefault('deadline', 'No new GPU starts after Dec 8 noon KST')
            if not failed:
                for job in p['jobs']:
                    if len(active) >= p['max_active_gpu_jobs']: break
                    if job['id'] not in done and job['id'] not in active and eligible(job, done):
                        active[job['id']] = (launch(job), job)
            if active: failed.update(monitor(active))
            state = dict(status='training' if not failed else 'finishing_active_after_failure',
                done=sorted(done), active={key: dict(pid=proc.pid,
                    phase='admitted' if (OUT / 'jobs' / key / 'started.json').exists() else 'waiting_for_slot')
                    for key, (proc, job) in active.items()}, failed=failed,
                queued=[j['id'] for j in p['jobs'] if j['id'] not in done and j['id'] not in active],
                cpu_pid=cpu.pid if cpu else None, pid=os.getpid(), utc=now(), **FLAGS)
            write(OUT / 'state.json', state)
            if failed and not active: raise RuntimeError(repr(failed))
            time.sleep(5)
        write(OUT / 'gpu_completed.json', dict(jobs=sorted(done), utc=now(), **FLAGS), exclusive=True)
        if cpu is not None:
            write(OUT / 'state.json', dict(status='waiting_for_cpu_copula', pid=os.getpid(), utc=now()))
            cpu.wait()
            if cpu.returncode: raise RuntimeError('Copula failed')
        if not (OUT / 'copula/completed.json').exists(): raise RuntimeError('Missing Copula baseline')
        write(OUT / 'state.json', dict(status='cpu_evaluation', pid=os.getpid(), utc=now(), **FLAGS))
        with (OUT / 'logs/evaluation.log').open('a') as log:
            subprocess.run([PYTHON, '-B', str(ROOT / 'scripts/paper_cic_gpu_evaluate.py')],
                cwd=ROOT, env=ENV, stdout=log, stderr=log, check=True)
        verify(p['files']); verify(p['protected_files'])
        write(OUT / 'completed.json', dict(status='completed', result=str((OUT / 'evaluation/summary.json').relative_to(ROOT)),
            utc=now(), **FLAGS), exclusive=True)
        write(OUT / 'state.json', dict(status='completed', utc=now(), **FLAGS))
    except BaseException as exc:
        write(OUT / 'state.json', dict(status='failed', error=repr(exc),
            active={key: proc.pid for key, (proc, job) in active.items()},
            cpu_pid=cpu.pid if cpu else None, utc=now(), **FLAGS)); raise


if __name__ == '__main__': main()
