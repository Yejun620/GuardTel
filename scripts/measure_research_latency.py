#!/usr/bin/env python3
"""Warm CPU kernels on public development queries; separate audited children."""
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'runs/team_research_2026-11-26'
CHILD=r'''
import json,os,sys,time,resource,platform
from pathlib import Path
root=Path.cwd();sys.path[:0]=[str(root),str(root/'src')]
p=json.load(sys.stdin)
def hook(event,args):
    if event=='import' and args[0] in ('guardtel.oracle','guardtel.offline'):
        raise PermissionError('offline module denied')
    if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
        name=Path(os.fsdecode(args[0])).resolve()
        if any(name==root/v or root/v in name.parents for v in ('data','runs/oracle','docs/results')) or any(v in name.name for v in ('truth','new_final_','reserved_final')):
            raise PermissionError('raw/evaluator/final denied')
sys.addaudithook(hook)
started=time.perf_counter()
if p['kind']=='grid':
    from app.grid_synopsis import GridSynopsis
    service=GridSynopsis(root/p['path'])
    def ask(q):return service.ask(q,p['contract'])
else:
    from app.team_scale import ScaleService
    service=ScaleService(root/p['path'])
    def ask(q):return service.ask(q)
load_ms=1000*(time.perf_counter()-started)
for q in p['queries']:ask(q)
times=[]
for q in p['queries']:
    start=time.perf_counter_ns();ask(q);times.append((time.perf_counter_ns()-start)/1e6)
import numpy as np
print(json.dumps(dict(load_ms=load_ms,warm_requests=len(times),warm_median_ms=float(np.median(times)),warm_p95_ms=float(np.quantile(times,.95)),peak_rss_native=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,rss_units='bytes' if platform.system()=='Darwin' else 'KiB',platform=platform.platform(),raw_reads_allowed=False)))
'''


def main():
    m=json.loads((OUT/'manifest.json').read_text())
    spec=m['definitions']['suites']['development']
    queries=json.loads((ROOT/spec['path']).read_text())['queries']
    cases=[dict(id=c['id'],kind='generated',path=c['path'],n=c['n'],seed=c['seed']) for c in m['cases']]
    cases += [dict(id='grid_'+level,kind='grid',path=v['path']) for level,v in m['grids'].items()]
    results={}
    for case in cases:
        payload=dict(case,queries=queries,contract=m['contract'])
        proc=subprocess.run([sys.executable,'-B','-c',CHILD],cwd=ROOT,input=json.dumps(payload),text=True,capture_output=True,
                            env={**os.environ,'CUDA_VISIBLE_DEVICES':'','PYTHONDONTWRITEBYTECODE':'1'})
        if proc.returncode:raise RuntimeError(proc.stderr)
        results[case['id']]=dict(case,**json.loads(proc.stdout))
        print(case['id'],results[case['id']]['warm_p95_ms'],flush=True)
    result=dict(cases=results,scope='Public development, warm kernel timings; one warm pass then one measured pass; excludes HTTP transport and separately reports startup',
                generated_kernel='Original ScaleService hybrid, not the more expensive all-comparator ResearchReplay',
                training_performed=False,final_queries_executed=0,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
    (OUT/'latency.json').write_text(json.dumps(result,indent=2)+'\n')


if __name__=='__main__':main()
