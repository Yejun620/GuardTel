#!/usr/bin/env python3
"""Measure actual retained-file closure and CPU latency; no oracle/final reads."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from scripts.team_scale_postflight import digest,write

CHILD=r'''
import json,os,sys,time
from pathlib import Path
import numpy as np
root=Path(os.environ['GT_ROOT']).resolve();sys.path.insert(0,str(root));sys.path.insert(0,str(root/'src'))
payload=json.load(sys.stdin);opened=set();blocked=[]
forbidden=[root/'data',root/'runs/oracle',root/'configs/evaluation/query_split_v1/final_queries.json',root/'configs/integration/team_scale_v2_2026-11-21/reserved_final.json']
def hook(event,args):
 if event=='import' and args[0] in ('guardtel.oracle','guardtel.offline'):raise PermissionError('Offline import denied')
 if event=='open' and isinstance(args[0],(str,bytes)):
  p=Path(os.fsdecode(args[0])).resolve()
  if any(p==q or q in p.parents for q in forbidden) or 'truth' in p.name or 'graded' in p.name or p.name in ('reference_input.csv','training.parquet'):
   blocked.append(str(p));raise PermissionError('Raw/final read denied')
  if root in p.parents and p.suffix not in ('.py','.pyc') and p.is_file():opened.add(str(p))
sys.addaudithook(hook)
from app.team_scale import ScaleService
start=time.perf_counter();service=ScaleService(Path(payload['runtime']));startup=time.perf_counter()-start
queries=payload['queries']
for q in queries:service.ask(q)
records=[]
for repeat in range(payload['repeats']):
 for q in queries:
  start=time.perf_counter();answer=service.ask(q);json.dumps(answer,allow_nan=False)
  records.append(dict(ms=1000*(time.perf_counter()-start),route=answer['decision'],aggregate=q['aggregate']['function']))
def stats(rows):
 a=np.array([r['ms'] for r in rows]);return dict(calls=len(a),p50_ms=float(np.median(a)),p95_ms=float(np.quantile(a,.95)),maximum_ms=float(a.max())) if len(a) else None
print(json.dumps(dict(startup_seconds=startup,overall=stats(records),by_route={name:stats([r for r in records if r['route']==name]) for name in ('ANSWER','SUMMARY','ABSTAIN')},by_aggregate={name:stats([r for r in records if r['aggregate']==name]) for name in ('count','sum')},opened=sorted(opened),forbidden_attempts=blocked)))
'''


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repeats',type=int,default=3);args=p.parse_args()
    contract=json.loads((ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json').read_text())
    spec=contract['suites']['development'];path=ROOT/spec['path']
    if digest(path)!=spec['sha256']:raise ValueError('Development suite changed')
    queries=json.loads(path.read_text())['queries'];reports={}
    for scale in ('20k','100k'):
        reports[scale]={}
        for seed in (42,43,44):
            runtime=ROOT/f'runs/team_seed_stability_2026-11-21/{scale}/seed{seed}'
            result=subprocess.run([sys.executable,'-B','-c',CHILD],cwd=ROOT,
                env={**os.environ,'GT_ROOT':str(ROOT),'CUDA_VISIBLE_DEVICES':'','PYTHONDONTWRITEBYTECODE':'1'},
                input=json.dumps(dict(runtime=str(runtime),queries=queries,repeats=args.repeats)),
                text=True,capture_output=True,check=True)
            measured=json.loads(result.stdout);assert not measured['forbidden_attempts']
            closure={p:Path(p).stat().st_size for p in measured['opened']}
            model=runtime.parent/'models'/f'seed{seed}'
            model_files={str(p):p.stat().st_size for p in model.iterdir() if p.is_file()}
            index=json.loads((runtime/'serving_index.json').read_text());summary=ROOT/index['summary']['path']
            measured['storage']=dict(fixed_evidence_service_bytes=sum(closure.values()),
                deployed_model_extension_bytes=sum(model_files.values()),
                model_plus_fixed_evidence_bytes=sum(closure.values())+sum(model_files.values()),
                summary_only_bytes=summary.stat().st_size,actual_retained_files=closure,
                model_files=model_files,summary_supported_queries=sum(1 for q in queries if all(p['column'] in ('PROTOCOL','L4_DST_PORT','IN_BYTES') for p in q['predicates'])))
            reports[scale][str(seed)]=measured
    report=dict(scope='CPU service+JSON latency on public development144, warm steady-state; startup includes integrity checks',
        reports=reports,queries=144,repeats=args.repeats,shared_software_runtime_excluded=True,
        storage_semantics='Fixed-evidence service reuses the exact pools. Retaining the model additionally enables fresh sampling but no extra accuracy claim. Summary-only answers a restricted workload.',
        final_queries_executed=0,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
    write(ROOT/'runs/team_cpu_diagnostics_2026-11-21/runtime_cost.json',report)
    for scale,seeds in reports.items():
        for seed,r in seeds.items():print(scale,seed,'p95_ms',r['overall']['p95_ms'],'fixed_MB',r['storage']['fixed_evidence_service_bytes']/1e6,'model_plus_MB',r['storage']['model_plus_fixed_evidence_bytes']/1e6)


if __name__=='__main__':main()
