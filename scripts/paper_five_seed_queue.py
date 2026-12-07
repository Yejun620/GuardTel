"""Append four authorized GPU jobs after the existing frozen follow-up queue."""
import argparse
import copy
import fcntl
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src'),'/home/yjlee/Main/Research/scheduling']
from scripts.paper_common import PYTHON,BASELINE_PYTHON,CPU_ENV,FLAGS,read,write,sha,now,verify,protected_snapshot,native_config
OUT=ROOT/'runs/paper_five_seed_2026-12-03'
DEFS=ROOT/'configs/paper_five_seed_2026-12-03'
FOLLOWUP=ROOT/'runs/paper_followup_2026-12-03'
FOLLOWUP_DEFS=ROOT/'configs/paper_followup_2026-12-03'
RELIABILITY=ROOT/'runs/paper_reliability_2026-12-03'
RELIABILITY_DEFS=ROOT/'configs/paper_reliability_2026-12-03'
SEEDS=[42,43,44,48,49]


def jobs():
    return [dict(id=f'extra_{family}_{seed}',family=family,cohort='disjoint100k',seed=seed,
        rows=100000,epochs=200 if family=='native' else 300,encoding='uniform',
        expected_gpu_mib=1024,process_limit_mib=1024)
        for seed in (48,49) for family in ('native','tvae')]


def predecessor_ready(state,has_verified_marker):
    return state.get('status')=='completed' and has_verified_marker


def freeze():
    target=DEFS/'protocol.json'
    if target.exists():
        p=read(target);verify(p['execution_code_sha256']);verify(p['protected_files']);return p
    prior=read(FOLLOWUP_DEFS/'protocol.json');verify(prior['execution_code_sha256']);verify(prior['protected_files'])
    source=read(RELIABILITY_DEFS/'protocol.json');verify(source['files']);verify(source['protected_files'])
    files=dict(prior['execution_code_sha256'])
    files.update(source['files'])
    for path in (Path(__file__).resolve(),ROOT/'tests/test_app_paper_five_seed.py',FOLLOWUP_DEFS/'protocol.json',
                 FOLLOWUP_DEFS/'analysis_manifest.json',RELIABILITY_DEFS/'protocol.json',RELIABILITY/'calibration/thresholds.json'):
        files[str(path.relative_to(ROOT))]=sha(path)
    protected,missing=protected_snapshot()
    p=dict(version='five-seed-archive-extension-v1',registered_utc=now(),jobs=jobs(),seeds=SEEDS,
        archive=read(FOLLOWUP/'data_ready.json')['archives']['100000'],
        dependency='Existing follow-up queue status completed AND verified phase_B_completed.json; then fill global GPU slots immediately',
        scientific_recipe='Reuse unchanged native/TVAE worker functions; explicit native_config import; 200/300 epochs; fixed source100k; no quality-based tuning',
        retained=dict(batches=5,rows_per_batch=20000,total_rows=100000,latent_seed_base=202612020),
        cpu_followup='Reuse completed fresh seeds42/43/44 and the existing new-archive summary/Copula fit; sample Copula48/49; apply numerically frozen reliability thresholds across five seeds before offline scoring',
        calibration_refit=False,thresholds_sha256=sha(RELIABILITY/'calibration/thresholds.json'),
        interpretation='Same NF-UNSW trace; five training seeds are not five datasets. Prospective frozen-policy validation, no privacy or unconditional risk guarantee.',
        execution_code_sha256=files,protected_files=protected,previously_missing_files=missing,**FLAGS)
    write(target,p,exclusive=True);return p


def check(p):verify(p['execution_code_sha256']);verify(p['protected_files'])


def worker(job_id):
    p=read(DEFS/'protocol.json');check(p)
    job=next(j for j in p['jobs'] if j['id']==job_id)
    from gpu_admission import wait_for_slot
    wait_for_slot(budget_mib=job['expected_gpu_mib'])
    directory=OUT/'jobs'/job_id
    if (directory/'started.json').exists():raise RuntimeError('Preserve previous attempt before retry: '+job_id)
    write(directory/'started.json',dict(job=job,pid=os.getpid(),utc=now()),exclusive=True)
    import scripts.paper_followup_job as implementation
    implementation.OUT=OUT;implementation.DEFS=DEFS;implementation.native_config=native_config
    result=implementation.native(job) if job['family']=='native' else implementation.tvae(job)
    if result['generated_rows']!=100000 or sha(ROOT/result['bank'])!=result['bank_sha256']:
        raise ValueError('Generated bank validation failed')
    check(p)
    write(directory/'completed.json',dict(status='completed',job=job,result=result,utc=now(),**FLAGS),exclusive=True)


def launch(job):
    executable=PYTHON if job['family']=='native' else BASELINE_PYTHON
    env=dict(CPU_ENV,CUDA_VISIBLE_DEVICES='0',PYTHONHASHSEED=str(job['seed']),PYTHONUNBUFFERED='1')
    logs=OUT/'logs';logs.mkdir(parents=True,exist_ok=True)
    with (logs/(job['id']+'.log')).open('a') as log:
        return subprocess.Popen([executable,'-B',str(Path(__file__).resolve()),'--worker',job['id']],
            cwd=ROOT,env=env,stdout=log,stderr=log,start_new_session=True)


def run_cpu_child(stage):
    out=OUT/'reliability_5seeds';defs=DEFS/'reliability_5seeds'
    code=('from pathlib import Path;import scripts.paper_reliability_common as c;'
        f'c.OUT=Path({str(out)!r});c.DEFS=Path({str(defs)!r});c.SEEDS={SEEDS!r};')
    if stage=='analysis':code+='from scripts.paper_reliability_analysis import analyze;analyze()'
    else:code+=f'from scripts.paper_reliability_serve import {stage}_stage;{stage}_stage()'
    with (OUT/'cpu.log').open('a') as log:
        subprocess.run([PYTHON,'-B','-c',code],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)


def postflight():
    import numpy as np
    from sdv.single_table import GaussianCopulaSynthesizer
    p=read(DEFS/'protocol.json');check(p)
    if (OUT/'cpu_completed.json').exists():return
    source=FOLLOWUP/'cohorts/disjoint100k';target=OUT/'copula'
    target.mkdir(parents=True,exist_ok=True)
    synth=GaussianCopulaSynthesizer.load(filepath=str(source/'copula/model.pkl'))
    from app.paper_stats import COLUMNS
    for seed in (48,49):
        path=target/f'seed{seed}.npz'
        if path.exists():raise RuntimeError('Partial Copula output preserved: '+str(path))
        synth._set_random_state(seed+202612020)
        sampled=synth.sample(num_rows=100000,batch_size=20000)
        values=sampled[list(COLUMNS)].to_numpy(dtype=float)
        if not np.isfinite(values).all() or np.any(values<0) or np.any(values>=2**63):raise ValueError('Invalid Copula values')
        np.savez_compressed(path,values=np.rint(values).astype('int64'))
    protocol=copy.deepcopy(read(RELIABILITY_DEFS/'protocol.json'))
    protocol.update(scope='Prospective frozen-policy validation on a source-row-disjoint100k archive from the same trace, five seeds and four PrvTel peers matching the original reliability experiment; no distribution-free risk guarantee',
        archive=p['archive'],summary=str((source/'summary').relative_to(ROOT)),seeds=SEEDS,refit=False)
    protocol['banks']={}
    for seed in SEEDS:
        if seed in (42,43,44):
            bank=dict(native=str((source/f'retained/seed{seed}/bank.npz').relative_to(ROOT)),
                tvae=str((source/f'tvae/seed{seed}/bank.npz').relative_to(ROOT)),
                copula=str((source/f'copula/seed{seed}.npz').relative_to(ROOT)))
        else:
            bank={kind:read(OUT/f'jobs/extra_{kind}_{seed}/completed.json')['result']['bank'] for kind in ('native','tvae')}
            bank['copula']=str((target/f'seed{seed}.npz').relative_to(ROOT))
        protocol['banks'][str(seed)]=bank
    protocol['files'].update(p['execution_code_sha256'])
    artifacts=[ROOT/n for bank in protocol['banks'].values() for n in bank.values()]
    artifacts += [source/'summary/metadata.json',source/'summary/cells.npz',source/'copula/model.pkl',DEFS/'protocol.json']
    protocol['files'].update({str(f.relative_to(ROOT)):sha(f) for f in artifacts})
    defs=DEFS/'reliability_5seeds';out=OUT/'reliability_5seeds'
    write(defs/'queries.json',read(RELIABILITY_DEFS/'queries.json'),exclusive=True)
    write(defs/'protocol.json',protocol,exclusive=True)
    run_cpu_child('features')
    rules=copy.deepcopy(read(RELIABILITY/'calibration/thresholds.json'))
    if sha(RELIABILITY/'calibration/thresholds.json')!=p['thresholds_sha256']:raise ValueError('Frozen thresholds changed')
    rules.update(calibration_features_sha256=rules['features_sha256'],features_sha256=sha(out/'serving/features.json'),
        source_thresholds_sha256=p['thresholds_sha256'],refit=False)
    write(out/'calibration/thresholds.json',rules,exclusive=True)
    run_cpu_child('decisions');run_cpu_child('analysis');check(p)
    write(OUT/'cpu_completed.json',dict(status='completed',refit=False,results=str((out/'evaluation/summary.json').relative_to(ROOT)),utc=now(),**FLAGS),exclusive=True)


def queue():
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'queue.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=freeze()
    while True:
        previous=read(FOLLOWUP/'state.json') if (FOLLOWUP/'state.json').exists() else {}
        if predecessor_ready(previous,(FOLLOWUP/'phase_B_completed.json').exists()):break
        write(OUT/'state.json',dict(status='waiting_for_preceding_queue',queued=[j['id'] for j in p['jobs']],
            predecessor_status=previous.get('status'),predecessor_phase=previous.get('phase'),pid=os.getpid(),utc=now(),**FLAGS))
        time.sleep(15)
    barrier=read(FOLLOWUP/'phase_B_completed.json')
    if (barrier.get('status')!='completed' or
        barrier.get('protocol_sha256')!=sha(FOLLOWUP_DEFS/'protocol.json') or
        barrier.get('analysis_manifest_sha256')!=sha(FOLLOWUP_DEFS/'analysis_manifest.json')):
        raise ValueError('Preceding CPU verification marker is invalid')
    check(p)
    done=set();active={};failed={}
    for job in p['jobs']:
        directory=OUT/'jobs'/job['id']
        if (directory/'completed.json').exists():done.add(job['id'])
        elif (directory/'started.json').exists():raise RuntimeError('Interrupted output needs inspection: '+job['id'])
    while len(done)+len(failed)<len(p['jobs']):
        for key,(proc,job) in list(active.items()):
            if proc.poll() is None:continue
            if proc.returncode or not (OUT/'jobs'/key/'completed.json').exists():failed[key]=proc.returncode
            else:done.add(key)
            del active[key]
        if not failed:
            for job in p['jobs']:
                if len(active)>=4:break
                if job['id'] in done or job['id'] in active:continue
                active[job['id']]=(launch(job),job)
        if active:
            raw=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid,used_memory','--format=csv,noheader,nounits'],text=True)
            observed={int(a):int(b) for a,b in (line.split(',') for line in raw.splitlines())}
            for key,(proc,job) in active.items():
                used=observed.get(proc.pid,0);path=OUT/'jobs'/key/'memory.json';old=read(path) if path.exists() else {}
                write(path,dict(pid=proc.pid,current_mib=used,peak_mib=max(used,old.get('peak_mib',0)),utc=now()))
                if used>=job['process_limit_mib']:os.killpg(proc.pid,signal.SIGTERM);failed[key]='VRAM budget exceeded'
        write(OUT/'state.json',dict(status='training' if not failed else 'finishing_other_active_jobs_after_failure',
            done=sorted(done),active={k:v[0].pid for k,v in active.items()},failed=failed,utc=now(),**FLAGS))
        if failed and not active:break
        time.sleep(5)
    if failed:
        write(OUT/'state.json',dict(status='failed',failed=failed,done=sorted(done),utc=now(),**FLAGS));return
    write(OUT/'state.json',dict(status='cpu_validation',done=sorted(done),utc=now(),**FLAGS))
    with (OUT/'cpu_controller.log').open('a') as log:
        subprocess.run([BASELINE_PYTHON,'-B',str(Path(__file__).resolve()),'--postflight'],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)
    write(OUT/'state.json',dict(status='completed',done=sorted(done),utc=now(),**FLAGS))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--worker');parser.add_argument('--postflight',action='store_true');parser.add_argument('--freeze',action='store_true')
    args=parser.parse_args()
    try:
        if args.worker:worker(args.worker)
        elif args.postflight:postflight()
        elif args.freeze:print(freeze()['jobs'])
        else:queue()
    except BaseException as exc:
        if not args.worker and not args.freeze:
            write(OUT/'state.json',dict(status='failed',step='cpu_postflight' if args.postflight else 'queue',
                error=repr(exc),utc=now(),**FLAGS))
        raise
