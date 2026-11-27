#!/usr/bin/env python3
"""After current category training, build all controls and evaluate public suites."""
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.team_scale_postflight import digest,write


def main():
    out=ROOT/'runs/team_category_head_2026-11-21';lock=(out/'watch.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    names=['scripts/train_team_category_head.py','app/category_output_head.py','app/category_output_sampler.py',
           'scripts/build_team_category_banks.py','scripts/evaluate_team_category_head.py','scripts/watch_team_category_experiment.py']
    pins={name:digest(ROOT/name) for name in names}
    write(out/'execution_manifest.json',dict(files=pins,gpu_memory_cap=None,concurrency_cap=None,final_scoring_enabled=False))
    def verify():
        for name,expected in pins.items():
            if digest(ROOT/name)!=expected:raise ValueError('Category experiment code changed: '+name)
    try:
        while True:
            verify();states={}
            for seed in (42,43,44):
                p=out/f'seed{seed}/progress.json';states[str(seed)]=json.loads(p.read_text())
                if states[str(seed)]['state']=='failed':raise RuntimeError(f'Seed{seed} failed: '+str(states[str(seed)].get('error')))
                if states[str(seed)]['state']!='completed':
                    pid=states[str(seed)]['pid'];status=Path(f'/proc/{pid}/status')
                    if not status.exists() or 'State:\tZ' in status.read_text():raise RuntimeError(f'Seed{seed} process exited before completion')
            write(out/'state.json',dict(state='gpu_training',seeds=states,final_queries_executed=0))
            if all(s['state']=='completed' for s in states.values()):break
            time.sleep(5)
        verify();write(out/'state.json',dict(state='matched_bank_generation',final_queries_executed=0))
        processes=[];handles=[]
        for seed in (42,43,44):
            log=(out/f'seed{seed}_generation.log').open('a');handles.append(log)
            processes.append(subprocess.Popen([sys.executable,'-B','scripts/build_team_category_banks.py','--seed',str(seed)],cwd=ROOT,
                env={**os.environ,'CUDA_VISIBLE_DEVICES':'0','PYTHONDONTWRITEBYTECODE':'1'},stdout=log,stderr=subprocess.STDOUT))
        for process in processes:
            if process.wait()!=0:raise RuntimeError('Matched-bank generation failed; see preserved per-seed log')
        for log in handles:log.close()
        verify();write(out/'state.json',dict(state='cpu_public_evaluation',final_queries_executed=0))
        with (out/'cpu_evaluation.log').open('a') as log:
            subprocess.run([sys.executable,'-B','scripts/evaluate_team_category_head.py'],cwd=ROOT,
                env={**os.environ,'CUDA_VISIBLE_DEVICES':'','PYTHONDONTWRITEBYTECODE':'1'},stdout=log,stderr=subprocess.STDOUT,check=True)
        write(out/'state.json',dict(state='completed',final_queries_executed=0))
    except BaseException as error:
        write(out/'state.json',dict(state='failed',error=f'{type(error).__name__}: {error}',final_queries_executed=0));raise


if __name__=='__main__':main()
