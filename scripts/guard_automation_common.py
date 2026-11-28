"""Versioned helpers for the user-authorized sequential CPU/GPU queue."""
from datetime import datetime,timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
OUT=ROOT/'runs/guard_automation_2026-11-27'
DEFS=ROOT/'configs/integration/guard_automation_2026-11-27'
FLAGS=dict(final_queries_executed=0,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False,automatic_promotion=False)
CPU_ENV=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',CUDA_VISIBLE_DEVICES='',OMP_NUM_THREADS='2',OPENBLAS_NUM_THREADS='2',MKL_NUM_THREADS='2',MPLCONFIGDIR='/tmp/guard_automation_mpl')


def now():return datetime.now(timezone.utc).isoformat()
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def read(path):return json.loads(Path(path).read_text())


def write(path,value,exclusive=False):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    body=json.dumps(value,indent=2,allow_nan=False)+'\n'
    if exclusive:
        with path.open('x') as stream:stream.write(body)
    else:
        temp=path.with_suffix(path.suffix+'.tmp');temp.write_text(body);temp.replace(path)


def item(path):return dict(path=str(Path(path).relative_to(ROOT)),sha256=sha(path))


def protected_files():
    previous=read(ROOT/'runs/guard_refinement_2026-11-27/manifest.json')
    result=dict(previous['files'],**previous['protected_files'])
    for p in (ROOT/'runs/guard_refinement_2026-11-27/final').rglob('*.json'):result[str(p.relative_to(ROOT))]=sha(p)
    return result


def verify(files):
    for name,expected in files.items():
        if sha(ROOT/name)!=expected:raise ValueError('Frozen input changed: '+name)


def invoke(payload):
    result=subprocess.run([sys.executable,'-B','scripts/guard_automation_worker.py'],cwd=ROOT,env=CPU_ENV,
                          input=json.dumps(payload),capture_output=True,text=True)
    if result.returncode:raise RuntimeError(result.stderr[-5000:])
    value=json.loads(result.stdout)
    if value['forbidden_attempts'] or value['offline_modules_imported']:raise AssertionError('Serving boundary failed')
    return value['rows']


def bad(point,q,labels,contract,relative=None):
    t=labels[q['id']];key='count' if q['aggregate']['function']=='count' else 'sum:IN_BYTES'
    rel=contract['serious_error']['tau_rel'] if relative is None else relative
    return abs(point-t)>max(rel*abs(t),contract['serious_error']['tau_abs'][key])


def metric(points,qs,labels,contract,relative=None):
    values=[bad(p,q,labels,contract,relative) for p,q in zip(points,qs) if p is not None]
    n,k=len(values),sum(values)
    return dict(queries=len(qs),answered=n,serious_errors=k,acceptable_answers=n-k,
                coverage=n/len(qs),risk=k/n if n else None)
