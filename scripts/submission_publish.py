"""Publish aggregate submission results and the small serving-replay bundle."""
import argparse
from pathlib import Path
import shutil
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import read,write,sha,FLAGS,now
DEST=ROOT/'docs/results/paper_submission_2026-12-05'
STUDIES=('paper_submission_2026-12-05','paper_submission_cpu_2026-12-05','paper_submission_audit_2026-12-05','paper_submission_gpu_2026-12-05')
ALLOWED={'official_ton_fidelity.json','error_attribution.json','summary.json','state.json','completed.json','gpu_finished.json',
    'property_results.json','integrity_results.json','latency_results.json','portable_replay_results.json','finishing_analysis.json',
    'paper_scope_audit.json','strict_tolerance_metrics.json','excluded_incomplete_cohorts.json'}


def scored(value):
    if isinstance(value,dict):
        if ('id' in value or 'query_id' in value) and any(k in value for k in ('truth','reference','point','estimate')):return True
        return any(scored(v) for v in value.values())
    return isinstance(value,list) and any(scored(v) for v in value)


def publish():
    target=DEST/'manifest.json';previous=read(target)['files'] if target.exists() else {}
    for name,expected in previous.items():
        if sha(DEST/name)!=expected:raise ValueError('Preserve edited public artifact: '+name)
    files={}
    for study in STUDIES:
        for source in (ROOT/'runs'/study).rglob('*.json'):
            parts=source.relative_to(ROOT/'runs'/study).parts
            if any(p in ('serving','offline_labels','verification','corruption','property_archives','payload','out','bundles','synopses','summaries','portable') for p in parts):continue
            if source.name not in ALLOWED and not(source.parent.name=='evaluation' and source.name.endswith(('_metrics.json','_paired.json'))):continue
            value=read(source)
            if scored(value):raise ValueError('Per-question labels excluded: '+str(source))
            name=str(source.relative_to(ROOT/'runs'));dest=DEST/name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,dest);files[name]=sha(dest)
    replay=ROOT/'runs/paper_submission_audit_2026-12-05/GuardTel_portable_serving_replay.zip'
    if replay.exists():
        dest=DEST/replay.name;shutil.copyfile(replay,dest);files[replay.name]=sha(dest)
    # Make claim links resolve to the copied aggregate JSON, without pointing at ignored runs/.
    claims_path=ROOT/'runs/paper_submission_audit_2026-12-05/claim_evidence_map.json'
    if claims_path.exists():
        claims=read(claims_path)
        for claim in claims['claims']:
            source=Path(claim['source']);claim['source']=str((DEST/source.relative_to('runs')).relative_to(ROOT))
            if sha(ROOT/claim['source'])!=claim['source_sha256']:raise ValueError('Published claim source changed')
        dest=DEST/'claim_evidence_map.json';write(dest,claims);files[dest.name]=sha(dest)
    write(target,dict(files=files,scope='Aggregate evidence plus a non-private retained-summary serving replay; no raw archives, checkpoints, generated row banks or scored query labels',utc=now(),**FLAGS))


def run(wait):
    if not wait:publish();return
    while True:
        audit=ROOT/'runs/paper_submission_audit_2026-12-05/state.json'
        if audit.exists() and read(audit)['status']=='failed':raise RuntimeError('CPU audit failed; publication halted')
        if (ROOT/'runs/paper_submission_audit_2026-12-05/completed.json').exists():break
        time.sleep(30)
    publish()
    while True:
        states=[]
        for platform in ('local','remote'):
            source=ROOT/f'runs/paper_submission_gpu_2026-12-05/{platform}/state.json'
            states.append(read(source)['status'])
        if all(s in ('completed','partial','failed') for s in states):publish();return
        time.sleep(60)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--wait',action='store_true');args=parser.parse_args();run(args.wait)
