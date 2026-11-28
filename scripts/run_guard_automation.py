#!/usr/bin/env python3
"""Persistent, locked CPU1–8 -> conditional GPU9 ->10 ->11 controller."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.guard_automation_common import OUT,FLAGS,CPU_ENV,read,write,sha,item,verify,now
from scripts.guard_auto_calibrate import suites,contract,score_report
from scripts.guard_auto_cpu import extract,transport

SOURCE_NAMES=('scripts/guard_automation_common.py','scripts/prepare_guard_automation.py','scripts/guard_automation_worker.py',
    'scripts/guard_auto_calibrate.py','scripts/fit_conditional_guard.py','scripts/guard_auto_cpu.py','scripts/guard_auto_boundary.py',
    'scripts/guard_auto_install.py','scripts/run_guard_automation.py','scripts/guard_auto_gpu.py','scripts/guard_auto_generate.py',
    'app/conditional_guard.py','app/guard_joint_head.py')


def needs_gpu9(stats,design):
    rule=design['gpu9_need']
    return stats['sum_nae']>=rule['sum_nae_min'] and stats['sum_serious_fraction']>=rule['sum_serious_fraction_min']


def needs_gpu10(stats,design):
    rule=design['gpu10_need']
    return stats['invalid_joint_mass']>=rule['invalid_joint_mass_min'] and stats['category_error_fraction']>=rule['category_error_fraction_min']


def pilot_pass(control,candidate,design):
    rule=design['gpu11_pilot_pass'];den=control['sum_nae']
    improvement=(den-candidate['sum_nae'])/den if den else 0
    passed=(improvement>=rule['sum_error_reduction_min'] and candidate['serious_errors']<=control['serious_errors']
            and candidate['acceptable_answers']>=control['acceptable_answers'])
    return dict(passed=passed,sum_error_reduction=improvement,control=control,candidate=candidate)


def gpu_diagnostics():
    import numpy as np
    import pandas as pd
    from scripts.guard_automation_common import bad
    c=contract();truth=read(OUT/'stage2/labels.json');stats=read(OUT/'stage2/archive_stats.json');cases=[]
    raw=pd.read_csv(ROOT/'runs/team_scale100k_2026-11-21/native_seed42/reference_input.csv',usecols=['PROTOCOL','L4_DST_PORT'])
    known=set(zip(raw.PROTOCOL,raw.L4_DST_PORT))
    for seed in (42,43,44):
        rows=[r for r in read(OUT/f'stage2/features/backoff_seed{seed}.json') if r['query']['partition']=='tuning']
        sums=[r for r in rows if r['query']['aggregate']['function']=='sum']
        category=[r for r in rows if r['query']['aggregate']['function']=='count' and
                  any(a['column'] in ('L4_DST_PORT','PROTOCOL') for a in r['query']['predicates'])]
        index=read(ROOT/f'runs/team_strengthening_2026-11-27/context_backoff/seed{seed}/serving_index.json')
        with np.load(ROOT/index['pools']['path'],allow_pickle=False) as bank:
            invalid=float(np.mean([(int(p),int(d)) not in known for p,d in zip(bank['PROTOCOL'],bank['L4_DST_PORT'])]))
        cases.append(dict(seed=seed,sum_nae=float(np.mean([abs(r['model_estimate']-truth[r['query']['id']])/stats['total_bytes'] for r in sums])),
            sum_serious_fraction=float(np.mean([bad(r['model_estimate'],r['query'],truth,c) for r in sums])),
            invalid_joint_mass=invalid,category_error_fraction=float(np.mean([bad(r['model_estimate'],r['query'],truth,c) for r in category]))))
    return dict(cases=cases,**{k:float(np.mean([v[k] for v in cases])) for k in cases[0] if k!='seed'},
        selection_partition='tuning',training_pair_vocabulary='Original 100k archive; unsupported combinations are a diagnostic, not proof of invalid network traffic')


def run_command(cmd,log,env=CPU_ENV):
    with log.open('x') as stream:
        subprocess.run([sys.executable,'-B',*cmd],cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,check=True)


def evaluate_gpu(stage,seed):
    import numpy as np
    from scripts.guard_automation_common import bad
    d=OUT/f'stage{stage}/seed{seed}';groups=suites();qs=[q for values in groups.values() for q in values]
    config=read(d/'head_config.json')
    cases={arm:dict(runtime=str((d/'runtime'/arm).relative_to(ROOT)),synopsis='runs/team_research_2026-11-26/grids/fine') for arm in config['arms']}
    features=extract(d/'evaluation',cases,qs);policy=transport(read(OUT/'stage3/policy.json'),cases)
    c=contract();truth=read(OUT/'stage2/labels.json');total=read(OUT/'stage2/archive_stats.json')['total_bytes']
    result={part:score_report(features,values,truth,c,policy) for part,values in groups.items()};raw_metrics={}
    for arm,rows in features.items():
        raw_metrics[arm]={}
        for part in groups:
            chosen=[r for r in rows if r['query']['partition']==part]
            errors=[bad(r['model_estimate'],r['query'],truth,c) for r in chosen]
            sums=[r for r in chosen if r['query']['aggregate']['function']=='sum']
            raw_metrics[arm][part]=dict(sum_nae=float(np.mean([abs(r['model_estimate']-truth[r['query']['id']])/total for r in sums])),
                serious_errors=int(sum(errors)),acceptable_answers=len(errors)-int(sum(errors)),queries=len(chosen))
    write(d/'evaluation/report.json',dict(state='completed',suites=result,raw_model=raw_metrics,
        scope='New exploratory tuning/calibration/validation only; original Gate and peer references frozen, policy transported, no final claims',**FLAGS),True)
    return raw_metrics


def run_gpu_pair(stage,seed,state):
    # Lock covers training and generation, and does not reserve or kill other GPU jobs.
    with (OUT/'gpu.lock').open('a') as stream:
        fcntl.flock(stream,fcntl.LOCK_EX)
        env={**os.environ,'CUDA_VISIBLE_DEVICES':'0','PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'2','OPENBLAS_NUM_THREADS':'2','MKL_NUM_THREADS':'2'}
        while True:
            p=subprocess.run(['nvidia-smi','--query-gpu=memory.free','--format=csv,noheader,nounits','--id=0'],capture_output=True,text=True)
            if p.returncode:raise RuntimeError('GPU status unavailable: '+p.stderr)
            if int(p.stdout.strip())>=1024:break
            state('waiting_for_gpu',stage=stage,seed=seed);time.sleep(30)
        state('gpu_training',stage=stage,seed=seed)
        run_command(['scripts/guard_auto_gpu.py','--stage',str(stage),'--seed',str(seed)],OUT/f'stage{stage}_seed{seed}_train.log',env)
        state('gpu_postflight',stage=stage,seed=seed)
        run_command(['scripts/guard_auto_generate.py','--stage',str(stage),'--seed',str(seed)],OUT/f'stage{stage}_seed{seed}_generate.log',env if stage==10 else CPU_ENV)
    state('gpu_cpu_evaluation',stage=stage,seed=seed)
    return evaluate_gpu(stage,seed)


def main(start_at):
    OUT.mkdir(parents=True,exist_ok=True)
    with (OUT/'controller.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        progress=dict(state='running',pid=os.getpid(),started_at=now(),completed=[],conditional=[],**FLAGS)
        def state(phase,**fields):
            progress.update(fields,phase=phase,updated_at=now());write(OUT/'state.json',progress)
            print(now(),phase,fields,flush=True)
        try:
            design=read(OUT/'design.json');verify(design['protected_files'])
            pins={name:sha(ROOT/name) for name in SOURCE_NAMES}
            # Sources pinned here; prior CPU data generation already records its own input commitments.
            write(OUT/'controller_manifest.json',dict(files=pins,design=item(OUT/'design.json'),
                dependencies='CPU1–8 in order; GPU9 then10 only when tuning diagnostics qualify; GPU11 uses tuning-only matched comparisons',**FLAGS),True)
            for stage in range(1,9):
                report=OUT/f'stage{stage}/report.json'
                if stage<start_at:
                    while not report.exists():
                        state('waiting_for_prior_cpu',stage=stage);time.sleep(15)
                    assert read(report)['state']=='completed'
                else:
                    state('cpu',stage=stage);verify(pins)
                    if stage==1:cmd=['scripts/prepare_guard_automation.py']
                    elif stage<=3:cmd=['scripts/guard_auto_calibrate.py','--stage',str(stage)]
                    elif stage<=7:cmd=['scripts/guard_auto_cpu.py','--stage',str(stage)]
                    else:cmd=['scripts/guard_auto_install.py']
                    run_command(cmd,OUT/f'controller_stage{stage}.log');assert read(report)['state']=='completed'
                progress['completed'].append(stage);state('cpu_completed',stage=stage)
            diag=gpu_diagnostics();write(OUT/'gpu_diagnostics.json',diag,True)
            winners=[];pilots={}
            for stage,test in ((9,needs_gpu9),(10,needs_gpu10)):
                decision=dict(stage=stage,run=bool(test(diag,design)),diagnostics=item(OUT/'gpu_diagnostics.json'),selection_partition='tuning',**FLAGS)
                write(OUT/f'stage{stage}/decision.json',decision,True)
                progress['conditional'].append(decision);state('gpu_decision',stage=stage,run=decision['run'])
                if not decision['run']:
                    write(OUT/f'stage{stage}/report.json',dict(state='skipped',reason='Prespecified tuning diagnostic threshold not reached',**FLAGS),True)
                    continue
                verify(pins);metrics=run_gpu_pair(stage,42,state);control,candidate=('continued_nll','sum_aware') if stage==9 else ('independent','joint')
                verdict=pilot_pass(metrics[control]['tuning'],metrics[candidate]['tuning'],design)
                pilots[str(stage)]=dict(verdict=verdict,control=control,candidate=candidate)
                write(OUT/f'stage{stage}/report.json',dict(state='completed',pilot_seed=42,pilot=pilots[str(stage)],**FLAGS),True)
                if verdict['passed']:winners.append(stage)
                progress['completed'].append(stage);state('gpu_pilot_completed',stage=stage,repeat_qualified=verdict['passed'])
            write(OUT/'stage11/decision.json',dict(regimes=winners,pilots=pilots,selection_partition='tuning',**FLAGS),True)
            repetitions={}
            for stage in winners:
                for seed in (43,44):
                    verify(pins);repetitions[f'stage{stage}_seed{seed}']=run_gpu_pair(stage,seed,state)
            write(OUT/'stage11/report.json',dict(state='completed' if winners else 'skipped',regimes=winners,repetitions=repetitions,
                reason=None if winners else 'Neither pilot met the prespecified matched-control improvement rule',all_seeds_reported=True,**FLAGS),True)
            verify(pins);verify(design['protected_files'])
            progress['completed'].append(11);state('completed',state='completed',stage=11)
            result={str(i):item(OUT/f'stage{i}/report.json') for i in range(1,12)}
            write(OUT/'report.json',dict(state='completed',stages=result,gpu_regimes_repeated=winners,**FLAGS),True)
        except BaseException as error:
            state('failed',state='failed',error=f'{type(error).__name__}: {error}');raise


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--start-at',type=int,default=1);p.add_argument('--status',action='store_true');a=p.parse_args()
    if a.status:print(json.dumps(read(OUT/'state.json'),indent=2))
    else:main(a.start_at)
