#!/usr/bin/env python3
"""Finish the authorized queue without repeating completed GPU training."""
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.guard_automation_common import OUT,FLAGS,CPU_ENV,read,write,sha,item,verify,now
from scripts.run_guard_automation import evaluate_gpu,pilot_pass

RESUME=OUT/'resume_2026-11-28'
NEW_SOURCES=('scripts/resume_guard_automation.py','scripts/guard_auto_generate_v2.py','app/replay_roundoff.py','tests/test_replay_roundoff.py')
GPU_ENV={**os.environ,'CUDA_VISIBLE_DEVICES':'0','PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2','MKL_NUM_THREADS':'2'}


def main():
    with (OUT/'controller.lock').open('a') as controller_lock:
        fcntl.flock(controller_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        original=read(OUT/'controller_manifest.json');design=read(OUT/'design.json')
        verify(original['files']);verify(design['protected_files'])
        for stage in range(1,10):assert read(OUT/f'stage{stage}/report.json')['state']=='completed'
        head=OUT/'stage10/seed42';assert read(head/'progress.json')['state']=='completed'
        for name,v in read(head/'manifest.json')['files'].items():assert sha(head/name)==v['sha256']
        if (head/'runtime').exists() or (head/'evaluation').exists():raise FileExistsError('Existing postflight outputs require explicit audit')
        if read(OUT/'state.json')['state']!='failed':raise RuntimeError('Only the failed authorized queue can be resumed here')
        RESUME.mkdir(parents=True,exist_ok=False)
        write(RESUME/'original_failed_state.json',read(OUT/'state.json'),True)
        files=dict(original['files'],**{name:sha(ROOT/name) for name in NEW_SOURCES})
        for name in ('head_weights.pt','head_config.json','manifest.json'):
            p=head/name;files[str(p.relative_to(ROOT))]=sha(p)
        write(RESUME/'manifest.json',dict(files=files,original_manifest=item(OUT/'controller_manifest.json'),
            preserved_failed_state=item(RESUME/'original_failed_state.json'),
            reason='Completed training reused. Native replay integer drift is explicitly bounded; retained bank and unaffected fields remain unchanged.',
            method_and_metrics_changed=False,selection_partition='tuning',**FLAGS),True)
        progress=dict(state='running',pid=os.getpid(),started_at=now(),completed=list(range(1,10)),resume=str(RESUME.relative_to(ROOT)),**FLAGS)
        def state(phase,**fields):
            progress.update(fields,phase=phase,updated_at=now())
            write(RESUME/'state.json',progress);write(OUT/'state.json',progress)
            print(now(),phase,fields,flush=True)
        def command(args,log,env):
            verify(files);verify(design['protected_files'])
            with (RESUME/log).open('x') as stream:
                subprocess.run([sys.executable,'-B',*args],cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,check=True)
        def pair(stage,seed,already_trained=False):
            with (OUT/'gpu.lock').open('a') as gpu_lock:
                fcntl.flock(gpu_lock,fcntl.LOCK_EX)
                while True:
                    p=subprocess.run(['nvidia-smi','--id=0','--query-gpu=memory.free','--format=csv,noheader,nounits'],capture_output=True,text=True,check=True)
                    if int(p.stdout.strip())>=1024:break
                    state('waiting_for_gpu',stage=stage,seed=seed);time.sleep(30)
                if not already_trained:
                    state('gpu_training',stage=stage,seed=seed)
                    command(['scripts/guard_auto_gpu.py','--stage',str(stage),'--seed',str(seed)],f'stage{stage}_seed{seed}_train.log',GPU_ENV)
                state('gpu_postflight',stage=stage,seed=seed,training_reused=already_trained)
                command(['scripts/guard_auto_generate_v2.py','--stage',str(stage),'--seed',str(seed)],f'stage{stage}_seed{seed}_generate.log',GPU_ENV if stage==10 else CPU_ENV)
            state('cpu_evaluation',stage=stage,seed=seed)
            return evaluate_gpu(stage,seed)
        try:
            metrics=pair(10,42,already_trained=True)
            verdict=pilot_pass(metrics['independent']['tuning'],metrics['joint']['tuning'],design)
            pilot=dict(verdict=verdict,control='independent',candidate='joint')
            write(OUT/'stage10/report.json',dict(state='completed',pilot_seed=42,pilot=pilot,
                recovery_manifest=item(RESUME/'manifest.json'),**FLAGS),True)
            progress['completed'].append(10);state('pilot_completed',stage=10,repeat_qualified=verdict['passed'])
            nine=read(OUT/'stage9/report.json')['pilot'];pilots={'9':nine,'10':pilot}
            winners=[int(stage) for stage,p in pilots.items() if p['verdict']['passed']]
            write(OUT/'stage11/decision.json',dict(regimes=winners,pilots=pilots,selection_partition='tuning',**FLAGS),True)
            repetitions={}
            for stage in winners:
                for seed in (43,44):repetitions[f'stage{stage}_seed{seed}']=pair(stage,seed)
            write(OUT/'stage11/report.json',dict(state='completed' if winners else 'skipped',regimes=winners,repetitions=repetitions,
                reason=None if winners else 'Neither pilot met the prespecified matched-control improvement rule',all_seeds_reported=True,**FLAGS),True)
            verify(files);verify(design['protected_files'])
            write(OUT/'report.json',dict(state='completed',stages={str(i):item(OUT/f'stage{i}/report.json') for i in range(1,12)},
                gpu_regimes_repeated=winners,recovery_manifest=item(RESUME/'manifest.json'),**FLAGS),True)
            progress['completed'].append(11);state('completed',state='completed',stage=11)
        except BaseException as error:
            state('failed',state='failed',error=f'{type(error).__name__}: {error}');raise


if __name__=='__main__':main()
