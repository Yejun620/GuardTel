"""CPU1: strong-synopsis residuals; CPU2: measured cost; then manuscript input."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_cic5_eval_common import *


def boundary(phase):
    from scripts.paper_serving_worker import boundary as base
    denied=base();archive=(ROOT/read(DEFS/'protocol.json')['archive']['path']).resolve()
    def audit(event,args):
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if path==archive or any(x in path.parts for x in ('offline_labels','evaluation','analysis')):
                denied.append(str(path));raise PermissionError('CIC5 retained-only serving blocks raw/labels')
    sys.addaudithook(audit);return denied


def summary_features(phase):
    from app.submission_stats import ConditionalSynopsis
    from app.conditional_histogram import HistogramSynopsis
    denied=boundary(phase);folder=phase_dir(phase);p=read(folder/'config/protocol.json');qs=read(DEFS/'queries.json')
    for dataset,entries in p['summaries'].items():
        for base,name in entries.items():
            target=folder/f'synopsis_features/fresh/{dataset}_{base}.json'
            if target.exists():continue
            engine=(HistogramSynopsis if 'histogram' in base else ConditionalSynopsis)(ROOT/name)
            write(target,dict(rows=[engine.evaluate(q) for q in qs],source=name,
                source_files={k:v for k,v in p['retained_files'].items() if k.startswith(name+'/')},
                questions_sha256=sha(DEFS/'queries.json'),raw_reads=0,label_reads=0),exclusive=True)
    if denied:raise PermissionError(str(denied))


def child(phase,action,cohort=None,base=None):
    command=[PYTHON,'-B',str(Path(__file__).resolve()),'--phase',phase,'--action',action]
    if cohort:command+=['--cohort',cohort]
    if base:command+=['--base',base]
    subprocess.run(command,cwd=ROOT,env=ENV,check=True)


def finalize(phase,p):
    import numpy as np
    folder=phase_dir(phase);rows=[];residual=[]
    for cohort,spec in p['cohorts'].items():
        for base in BASES:
            value=read(folder/f'evaluation/fresh/{cohort}_{base}.json')
            rows.extend(dict(cohort=cohort,dataset=spec['dataset'],seeds=value['seeds'],**r) for r in value['rows'])
            if base=='large_histogram':
                for r in value['rows']:
                    if r['stratum']=='nonempty':residual.append(dict(cohort=cohort,seeds=value['seeds'],**r))
    write(folder/'evaluation/summary.json',dict(rows=rows,large_synopsis_residuals=residual,
        scope=p['scope'],phase=phase,utc=now(),**FLAGS),exclusive=True)
    # A useful contribution must survive comparison with a strong synopsis.
    for row in residual:
        if row['method']=='large_histogram_summary' and row['unsafe_answers']:
            raise AssertionError('Unsafe certified large synopsis')
    if phase=='previous3seed':
        from scripts.paper_cic5_resources import measure
        measure(phase)
    else:
        # All measured paths use one fixed seed42 and do not use peer disagreement.
        # Verify the exact seed42 decisions before reusing the fresh-object timings.
        old=phase_dir('previous3seed')
        if not (old/'resources/results.json').exists():
            from scripts.paper_cic5_resources import measure
            measure(phase)
        else:
            for cohort in p['cohorts']:
                for base in ('grid','histogram','large_histogram'):
                    with np.load(folder/f'serving/fresh/{cohort}_{base}.npz',allow_pickle=False) as new:
                        a={k:new[k].copy() for k in new.files}
                    with np.load(old/f'serving/fresh/{cohort}_{base}.npz',allow_pickle=False) as previous:
                        b={k:previous[k].copy() for k in previous.files}
                    ai=list(a['seeds']).index('42');bi=list(b['seeds']).index('42')
                    for method in VARIANTS:
                        if method not in a['methods']:continue
                        am=list(a['methods']).index(method);bm=list(b['methods']).index(method)
                        if not np.array_equal(a['points'][ai,am],b['points'][bi,bm],equal_nan=True) or not np.array_equal(a['status'][ai,am],b['status'][bi,bm]):
                            raise AssertionError('Measured seed42 policy changed after seed extension')
            file=folder/'resources/results.json'
            value=read(old/'resources/results.json');value['reused_from']=str((old/'resources/results.json').relative_to(ROOT))
            value['seed42_points_and_status_verified_identical_after_extension']=True;write(file,value,exclusive=True)
    verify(p['code_files']);verify(p['inputs']);verify(p['retained_files']);verify(p['protected_files'])
    write(folder/'completed.json',dict(status='completed',phase=phase,cohorts=list(p['cohorts']),
        metrics=str((folder/'evaluation/summary.json').relative_to(ROOT)),resources=str((folder/'resources/results.json').relative_to(ROOT)),utc=now(),**FLAGS),exclusive=True)


def run(phase):
    folder=phase_dir(phase)
    if (folder/'completed.json').exists():return
    p=register(phase);w=adapter(phase)
    for cohort in p['cohorts']:child(phase,'extract',cohort)
    child(phase,'summary')
    for cohort in p['cohorts']:
        for base in BASES:w.calibrate(cohort,'fresh',base)
    for cohort in p['cohorts']:
        for base in BASES:child(phase,'decide',cohort,base)
    # Serving is sealed before any existing evaluation references are read for scoring.
    for cohort in p['cohorts']:
        for base in BASES:
            if not (folder/f'evaluation/fresh/{cohort}_{base}.json').exists():w.summarize(cohort,'fresh',base)
    finalize(phase,p)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--phase',required=True,choices=['previous3seed','final5seed'])
    parser.add_argument('--action');parser.add_argument('--cohort');parser.add_argument('--base');a=parser.parse_args()
    if os.environ.get('CUDA_VISIBLE_DEVICES')!='':raise RuntimeError('CPU evaluation requires CUDA disabled')
    if not a.action:run(a.phase)
    elif a.action=='extract':adapter(a.phase).extract_action(a.cohort,'fresh')
    elif a.action=='summary':summary_features(a.phase)
    elif a.action=='decide':adapter(a.phase).decide_action(a.cohort,'fresh',a.base)
    else:raise ValueError(a.action)
