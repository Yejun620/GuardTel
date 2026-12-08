"""Registered five-seed CIC extension; previous experiments stay immutable."""
import copy
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import PYTHON,BASELINE_PYTHON,CPU_ENV,FLAGS,read,write,sha,verify,now

NAME='paper_cic_five_seed_2026-12-08_v2'
OUT=ROOT/'runs'/NAME
DEFS=ROOT/'configs'/NAME
CIC=ROOT/'runs/paper_cic_gpu_2026-12-07_v2'
CIC_DEFS=ROOT/'configs/paper_cic_gpu_2026-12-07_v2'
GPU_UUID='GPU-931669ab-e4a3-5c5a-857e-63a16d065f8b'
ENV=dict(CPU_ENV,PYTHONUNBUFFERED='1',NUMEXPR_NUM_THREADS='1')


def jobs():
    return [dict(id=f'cic_{family}_{seed}',family=family,seed=seed,profile=False,
        epochs=200 if family=='native' else 300,expected_gpu_mib=1024,process_limit_mib=1024)
        for family in ('native','tvae') for seed in (48,49)]


def freeze():
    target=DEFS/'protocol.json'
    if target.exists():
        p=read(target);verify(p['files']);verify(p['protected_files']);return p
    old=read(CIC_DEFS/'protocol.json');verify(old['files']);verify(old['protected_files'])
    if read(CIC/'completed.json')['status']!='completed':raise RuntimeError('Original CIC experiment incomplete')
    for family in ('native','tvae'):
        proof=read(CIC/'jobs'/('profile_'+family)/'completed.json')
        if proof['result']['torch_peak_mib']>=700:raise RuntimeError('Previous family profile exceeds budget')
    files=[ROOT/'scripts'/n for n in ('paper_cic5_common.py','paper_cic5_worker.py','paper_cic5_queue.py',
        'paper_cic5_admission.py','paper_cic_gpu_worker.py','paper_cic_gpu_common.py','paper_tvae_train.py',
        'paper_tvae_common.py','run_prvtel_pilot.py','prvtel_progress.py')]
    files += [CIC_DEFS/'protocol.json',CIC/'completed.json',ROOT/old['archive']['path'],
        CIC/'copula/model.pkl',ROOT/'tests/test_app_cic5.py']
    for family in ('native','tvae'):files.append(CIC/'jobs'/('profile_'+family)/'completed.json')
    for job in jobs():
        if job['family']!='native':continue
        config=copy.deepcopy(read(CIC_DEFS/'native/cic_native_42.json'))
        config.update(name=job['id'],seed=job['seed'])
        path=DEFS/'native'/(job['id']+'.json');write(path,config,exclusive=True);files.append(path)
    p=dict(version=NAME,registered_utc=now(),archive=old['archive'],dataset=old['dataset'],gpu_uuid=GPU_UUID,
        jobs=jobs(),new_training_seeds=[48,49],all_training_seeds=[42,43,44,48,49],
        max_active_gpu_jobs=4,owner_total_gpu_cap=6,physical_reserve_mib=2048,
        authorization='User explicitly requested CPU1/2/3 and all four listed TITAN jobs together; preceding request authorized owner GPU cap6.',
        admission='Scoped GuardTel reservation in the shared registry and shared lock; retain the Main-project policy and .max_mine files unchanged. At most four matching workers, owner total<=6, physical reserve2GiB.',
        retained=old['retained'],training=old['training'],gates=old['gates'],serious_error=old['serious_error'],
        profiles_reused='Completed same-archive/same-hyperparameter family profiles, process peaks320/252MiB; capped at1GiB per worker.',
        evaluation_plan=dict(workload='Unchanged public-broad2,754 questions;864evaluation; existing independent references reused.',
            methods='All existing17 policies plus large-histogram summary/both/calibrated/certificate; identical primary points and retained banks within each comparison.',
            calibration='Frozen algorithm fit only on calibration questions, separately for each residual synopsis family; never on evaluation labels.',
            small_and_large='Evaluate the original small synopses and the already selected public-refinement1MiB-budget histogram; no new cut or checkpoint selection.',
            resources='Fresh CPU child measurements for seed42 over all864evaluation questions;3 repeats; whole-process GNU-time RSS, shared host load disclosed.',
            manuscript='Update IEEE paper from completed aggregate evidence after numeric/source/geometry/source-replay verification.'),
        scope='Exploratory five-seed extension on already examined CIC data/questions, plus post-hoc strong-synopsis comparison. No unseen-network, independent-query, full-PrvTel-reproduction or formal empirical-risk guarantee.',
        preflight_revision=dict(previous='paper_cic_five_seed_2026-12-08_v1',training_started=False,
            reason='Controller completion-state correction before execution; previous registration and source saved.'),
        files=dict(old['files'],**{str(f.relative_to(ROOT)):sha(f) for f in files}),protected_files=old['protected_files'],**FLAGS)
    write(target,p,exclusive=True);return p
