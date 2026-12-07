#!/usr/bin/env python3
"""Wait for the three active GPU head runs, then perform CPU-only evaluation."""
import json
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.team_scale_postflight import digest,write


def main():
    out=ROOT/'runs/team_byte_head_2026-11-21'
    lock=(out/'watch.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    names=['scripts/train_team_byte_head.py','app/context_byte_head.py','app/context_byte_correction.py',
           'scripts/evaluate_team_byte_head.py','scripts/watch_team_byte_experiment.py']
    pins={name:digest(ROOT/name) for name in names}
    write(out/'execution_manifest.json',dict(files=pins,gpu_memory_cap=None,concurrency_cap=None,final_scoring_enabled=False))
    def verify():
        for name,expected in pins.items():
            if digest(ROOT/name)!=expected:raise ValueError('Head experiment code changed: '+name)
    try:
        while True:
            verify();states={}
            for seed in (42,43,44):
                path=out/f'seed{seed}/progress.json';states[str(seed)]=json.loads(path.read_text()) if path.exists() else dict(state='starting')
                if states[str(seed)]['state']=='failed':raise RuntimeError(f'Seed{seed}: '+str(states[str(seed)].get('error')))
                if states[str(seed)]['state'] not in ('starting','completed'):
                    pid=states[str(seed)]['pid'];status=Path(f'/proc/{pid}/status')
                    if not status.exists() or 'State:\tZ' in status.read_text():raise RuntimeError(f'Seed{seed} worker exited without completion')
            write(out/'state.json',dict(state='gpu_training',seeds=states,final_queries_executed=0))
            if all(s['state']=='completed' for s in states.values()):break
            time.sleep(5)
        verify();write(out/'state.json',dict(state='cpu_evaluation',final_queries_executed=0))
        with (out/'cpu_evaluation.log').open('a') as log:
            subprocess.run([sys.executable,'-B','scripts/evaluate_team_byte_head.py'],cwd=ROOT,
                env={**os.environ,'CUDA_VISIBLE_DEVICES':'','PYTHONDONTWRITEBYTECODE':'1'},
                stdout=log,stderr=subprocess.STDOUT,check=True)
        write(out/'state.json',dict(state='completed',final_queries_executed=0))
    except BaseException as error:
        write(out/'state.json',dict(state='failed',error=f'{type(error).__name__}: {error}',final_queries_executed=0));raise


if __name__=='__main__':main()
