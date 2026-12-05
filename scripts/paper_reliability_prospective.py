"""Wait for already-authorized GPU cohorts, apply frozen CPU policies unchanged."""
import copy
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_reliability_common import *
FOLLOWUP=ROOT/'runs/paper_followup_2026-12-03'


def child(cohort,call):
    out=OUT/'prospective'/cohort;defs=DEFS/'prospective'/cohort
    code=('from pathlib import Path; import scripts.paper_reliability_common as c; '
          f'c.OUT=Path({str(out)!r});c.DEFS=Path({str(defs)!r});c.SEEDS=[42,43,44];'+call)
    with (out/'execution.log').open('a') as log:
        subprocess.run([PYTHON,'-B','-c',code],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)


def apply(cohort):
    destination=OUT/'prospective'/cohort;defs=DEFS/'prospective'/cohort
    if (destination/'completed.json').exists():return
    source=FOLLOWUP/'cohorts'/cohort
    protocol=copy.deepcopy(read(DEFS/'protocol.json'))
    protocol.update(scope='Prospective application of numerically unchanged original-archive thresholds on another source-row-disjoint archive from the same trace; no error-rate guarantee',
                    archive=read(ROOT/f'configs/paper_followup_2026-12-03/cohorts/{cohort}/protocol.json')['archive'],seeds=[42,43,44],
                    summary=str((source/'summary').relative_to(ROOT)))
    protocol['banks']={str(s):dict(native=str((source/f'retained/seed{s}/bank.npz').relative_to(ROOT)),
        tvae=str((source/f'tvae/seed{s}/bank.npz').relative_to(ROOT)),copula=str((source/f'copula/seed{s}.npz').relative_to(ROOT))) for s in [42,43,44]}
    files=[ROOT/'scripts/paper_reliability_prospective.py',OUT/'calibration/thresholds.json']
    files += [ROOT/n for b in protocol['banks'].values() for n in b.values()]
    files += [source/'summary/metadata.json',source/'summary/cells.npz']
    protocol['files'].update({str(p.relative_to(ROOT)):sha(p) for p in files})
    protocol['peer_count_shift']='Reference has five native seeds (four peers); new cohorts have three (two peers). Report this shift explicitly; not a pure archive-size effect.'
    protocol['refit']=False
    destination.mkdir(parents=True,exist_ok=True)
    if not (defs/'protocol.json').exists():
        write(defs/'queries.json',read(DEFS/'queries.json'),exclusive=True);write(defs/'protocol.json',protocol,exclusive=True)
    child(cohort,'from scripts.paper_reliability_serve import features_stage;features_stage()')
    thresholds=copy.deepcopy(read(OUT/'calibration/thresholds.json'))
    thresholds.update(calibration_features_sha256=thresholds['features_sha256'],
        features_sha256=sha(destination/'serving/features.json'),
        source_thresholds_sha256=sha(OUT/'calibration/thresholds.json'),refit=False)
    write(destination/'calibration/thresholds.json',thresholds,exclusive=True)
    child(cohort,'from scripts.paper_reliability_serve import decisions_stage;decisions_stage()')
    child(cohort,'from scripts.paper_reliability_analysis import analyze;analyze()')
    write(destination/'completed.json',dict(status='completed',refit=False,source_thresholds_sha256=sha(OUT/'calibration/thresholds.json'),utc=now(),**FLAGS),exclusive=True)


def watch():
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'prospective.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    remaining=['disjoint100k','disjoint50k','disjoint200k'];done=[]
    while remaining:
        ready=(OUT/'completed.json').exists()
        for cohort in list(remaining):
            if ready and (FOLLOWUP/'cohorts'/cohort/'completed.json').exists():
                apply(cohort);remaining.remove(cohort);done.append(cohort)
        write(OUT/'prospective_state.json',dict(status='waiting' if remaining else 'completed',done=done,
            waiting_for=remaining,pid=os.getpid(),utc=now(),**FLAGS))
        if remaining:time.sleep(30)


if __name__=='__main__':watch()
