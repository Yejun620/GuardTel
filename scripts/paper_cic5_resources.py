"""GNU-time fresh-process costs for fixed seed42 and identical frozen decisions."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_cic5_eval_common import *


def fingerprint(points,status):
    rows=[(None if x is None or not math.isfinite(float(x)) else format(float(x),'.17g'),int(s)) for x,s in zip(points,status)]
    return hashlib.sha256(json.dumps(rows,separators=(',',':')).encode()).hexdigest()


def serve(q,variant,synopsis,tables,rules,floors):
    if synopsis:
        g=synopsis.evaluate(q)
        if g['certified'] or g['empty_certified']:return g['point'],2 if g['empty_certified'] else 1
        if not tables:return None,0
        if q['family'] not in ('count','sum') and not g['nonempty_certified']:return None,0
    values=[table.evaluate(q) for table in tables];point=values[0]['point']
    if variant=='primary_off':return point,0 if point is None else 1
    if point is None or values[0]['support']<=0 or any(v['point'] is None for v in values[1:]):return None,0
    scale=max(.5*abs(point),floors[q['family']]);score=max(abs(v['point']-point)/scale for v in values[1:])
    cutoff=rules[q['family']]['chosen']['cutoff'] if rules else 1.
    return (point,1) if cutoff is not None and math.isfinite(score) and score<=cutoff else (None,0)


def worker(phase,cohort,variant,repeat):
    import numpy as np
    from app.submission_stats import ConditionalTable
    from app.conditional_histogram import HistogramSynopsis
    from scripts.paper_cic5_evaluate import boundary
    denied=boundary(phase);folder=phase_dir(phase);p=read(folder/'config/protocol.json');spec=p['cohorts'][cohort]
    qs=[q for q in read(DEFS/'queries.json') if q['split']=='evaluation']
    base='histogram' if variant=='histogram_summary' else 'large_histogram'
    start=time.perf_counter();size=0;synopsis=None;tables=[];rules=None
    if variant!='primary_off':
        directory=ROOT/p['summaries'][spec['dataset']][base];synopsis=HistogramSynopsis(directory)
        size+=sum(f.stat().st_size for f in directory.rglob('*') if f.is_file())
    kinds=('native',) if variant=='primary_off' else ('native','tvae','copula') if not variant.endswith('_summary') else ()
    for kind in kinds:
        path=ROOT/spec['banks']['42'][kind];values=np.load(path,allow_pickle=False)['values']
        tables.append(ConditionalTable(values,spec['archive']['rows']));size+=path.stat().st_size
    if variant.endswith('_calibrated'):
        rules=read(folder/f'calibration/fresh/{cohort}_{base}.json')['rules']['42']
    initialized=time.perf_counter()-start
    def ask(q):return serve(q,variant,synopsis,tables,rules,p['serious_error']['floors'])
    start=time.perf_counter();ask(qs[0]);first=time.perf_counter()-start
    elapsed=[];points=[];statuses=[]
    for q in qs:
        start=time.perf_counter();point,status=ask(q);elapsed.append(time.perf_counter()-start)
        points.append(point);statuses.append(status)
    if denied:raise PermissionError(str(denied))
    print(json.dumps(dict(cohort=cohort,variant=variant,repeat=repeat,seed=42,queries=len(qs),retained_bytes=size,
        initialization_ms=initialized*1000,first_query_ms=first*1000,
        warm_p50_ms=float(np.quantile(elapsed,.5))*1000,warm_p95_ms=float(np.quantile(elapsed,.95))*1000,
        warm_mean_ms=float(np.mean(elapsed))*1000,process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        decision_fingerprint=fingerprint(points,statuses),raw_reads=0,label_reads=0,
        excludes='Original records, generator weights, code/config/query storage; same fixed seed42 path.',**FLAGS)))


def measure(phase):
    import numpy as np
    folder=phase_dir(phase);target=folder/'resources/results.json'
    if target.exists():return read(target)
    p=read(folder/'config/protocol.json');ev=np.asarray([q['split']=='evaluation' for q in read(DEFS/'queries.json')]);rows=[]
    for cohort in p['cohorts']:
        for variant in VARIANTS:
            base='grid' if variant=='primary_off' else 'histogram' if variant=='histogram_summary' else 'large_histogram'
            with np.load(folder/f'serving/fresh/{cohort}_{base}.npz',allow_pickle=False) as a:
                si=list(a['seeds']).index('42');mi=list(a['methods']).index(variant)
                expected=fingerprint(a['points'][si,mi,ev],a['status'][si,mi,ev])
            for repeat in range(3):
                rss=folder/f'resources/{cohort}_{variant}_{repeat}.rss';rss.parent.mkdir(parents=True,exist_ok=True)
                command=['/usr/bin/time','-f','%M','-o',str(rss),PYTHON,'-B',str(Path(__file__).resolve()),
                    '--phase',phase,'--cohort',cohort,'--variant',variant,'--repeat',str(repeat)]
                result=subprocess.run(command,cwd=ROOT,env=ENV,capture_output=True,text=True,check=True)
                value=json.loads(result.stdout)
                if value['decision_fingerprint']!=expected:raise AssertionError(('Runtime policy differs from sealed decision',cohort,variant,repeat))
                value['external_peak_rss_kib']=int(rss.read_text().strip());rows.append(value)
                write(folder/'resources/progress.json',dict(completed=len(rows),total=45,cohort=cohort,variant=variant,repeat=repeat,utc=now()))
    aggregate=[]
    for cohort in p['cohorts']:
        for variant in VARIANTS:
            selected=[r for r in rows if r['cohort']==cohort and r['variant']==variant]
            aggregate.append(dict(cohort=cohort,variant=variant,repeats=3,retained_bytes=selected[0]['retained_bytes'],
                median_warm_p95_ms=float(np.median([r['warm_p95_ms'] for r in selected])),
                median_initialization_ms=float(np.median([r['initialization_ms'] for r in selected])),
                median_peak_rss_mib=float(np.median([r['external_peak_rss_kib']/1024 for r in selected]))))
    record=dict(rows=rows,aggregate=aggregate,measurement='45 fresh GNU-time Python children; all864evaluation questions per corpus, fixed seed42, three repeats. OS page cache not flushed; concurrent shared-host GPU/CPU work, not isolated latency guarantees.',
        all_decision_fingerprints_match=True,utc=now(),**FLAGS)
    write(target,record,exclusive=True);return record


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--phase',required=True);parser.add_argument('--cohort',required=True)
    parser.add_argument('--variant',required=True);parser.add_argument('--repeat',type=int,required=True);a=parser.parse_args()
    worker(a.phase,a.cohort,a.variant,a.repeat)
