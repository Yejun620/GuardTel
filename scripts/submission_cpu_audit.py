"""Durable independent correctness, deployment-cost and portable-replay audits."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import PYTHON,CPU_ENV,FLAGS,read,write,sha,verify,now
OUT=ROOT/'runs/paper_submission_audit_2026-12-05'
STUDY=ROOT/'runs/paper_submission_cpu_2026-12-05'
DEFS=ROOT/'configs/paper_submission_audit_2026-12-05'


def register():
    target=DEFS/'protocol.json'
    if target.exists():p=read(target);verify(p['files']);return p
    paths=[Path(__file__),ROOT/'scripts/submission_finish_analysis.py',ROOT/'app/submission_stats.py',ROOT/'app/conditional_histogram.py',ROOT/'scripts/build_submission_synopses.py']
    p=dict(registered_utc=now(),seed=2026120504,fuzz_archives=12,queries_per_archive=160,
        interval_solver_cases=5000,latency_repeats=3,warm_queries=256,
        scope='Engineering property and deployment-cost checks; no new efficacy test or formal verification claim',
        files={str(f.relative_to(ROOT)):sha(f) for f in paths},**FLAGS)
    write(target,p,exclusive=True);return p


def reference(values,q):
    from app.paper_stats import COLUMNS,BIN_STARTS
    selected=[]
    for row in values:
        accept=True
        for a in q['predicates']:
            x=int(row[COLUMNS.index(a['column'])]);v=a['value'];op=a['operator']
            accept=accept and (x==v if op=='eq' else x>=v if op=='ge' else x<v)
        if accept:selected.append(row)
    n=len(selected);family=q['family']
    if family=='count':return Fraction(n),n
    if family=='sum':return Fraction(sum(int(r[3]) for r in selected)),n
    if not n:return None,0
    if family=='quantile':
        ordered=sorted(int(r[COLUMNS.index(q['fields'][0])]) for r in selected)
        index=(n-1)*Fraction(str(q['q']));lo=index.numerator//index.denominator;part=index-lo
        return ordered[lo]*(1-part)+ordered[min(lo+1,n-1)]*part,n
    hits=0
    for row in selected:
        inside=True
        for c,b in zip(q['fields'],q['bins']):
            starts=BIN_STARTS[c];v=int(row[COLUMNS.index(c)])
            inside=inside and v>=starts[b] and (b+1==len(starts) or v<starts[b+1])
        hits+=inside
    return Fraction(hits,n),n


def properties(p):
    import numpy as np
    import pandas as pd
    from app.paper_stats import COLUMNS,absolute_floor
    from app.submission_stats import ConditionalSynopsis,certified_point,ConditionalTable
    from app.conditional_histogram import HistogramSynopsis
    from scripts.build_submission_synopses import build_candidates
    rng=np.random.default_rng(p['seed']);checks=certificates=0
    for i in range(p['fuzz_archives']):
        values=np.column_stack([rng.choice([0,1,6,17,22,53,80,127,128,129,443,1024,4097,65535],96) for _ in COLUMNS])
        values[:,2]=rng.choice([0,6,17,58,255],96)
        if i%3==0:values[:3,3]=2**40;values[:3,7]=2**35
        frame=pd.DataFrame(values,columns=COLUMNS);folder=OUT/f'property_archives/{i}'
        folder.mkdir(parents=True,exist_ok=True);path=folder/'archive.csv';frame.to_csv(path,index=False)
        archive=dict(path=str(path.relative_to(ROOT)),sha256=sha(path),rows=len(frame))
        selection=build_candidates(archive,folder/'synopses')
        engines=[]
        for level in ('coarse','medium','fine'):
            base=folder/'synopses'/level
            engines.append(ConditionalSynopsis(base/'grid'))
            variants=[c for c in selection['candidates'] if c['level']==level and c['kind']=='histogram']
            engines.append(HistogramSynopsis(ROOT/max(variants,key=lambda c:c['cells'])['path']))
        for j in range(p['queries_per_archive']):
            predicates=[]
            for _ in range(j%4):
                column=COLUMNS[int(rng.integers(8))];value=int(rng.choice([0,1,7,17,53,128,129,1777,65535,65536,2**35]))
                predicates.append(dict(column=column,operator=str(rng.choice(['eq','ge','lt'])),value=value))
            family=('count','sum','quantile','frequency')[j%4];q=dict(family=family,predicates=predicates,fields=[])
            if family=='quantile':q.update(fields=['IN_BYTES' if j%8==2 else 'FLOW_DURATION_MILLISECONDS'],q=(0,.25,.5,.95,1)[j%5])
            if family=='frequency':q.update(fields=['PROTOCOL','L4_DST_PORT'],bins=[int(rng.integers(9)),int(rng.integers(9))])
            truth,n=reference(values,q)
            for engine in engines:
                g=engine.evaluate(q);checks+=1
                if g['empty_certified']:
                    if n:raise AssertionError('False empty property')
                    continue
                if truth is None:
                    if g['certified']:raise AssertionError('Certified undefined numerical answer')
                    continue
                lower,upper=g['interval']
                lower=max(0.,float(np.nextafter(lower,-np.inf)));upper=float(np.nextafter(upper,np.inf))
                if not Fraction(str(lower))<=truth<=Fraction(str(upper)):raise AssertionError('Outer interval property')
                if g['certified']:
                    certificates+=1
                    if abs(Fraction(str(g['point']))-truth)>max(Fraction(1,2)*truth,Fraction(str(absolute_floor(q)))):
                        raise AssertionError('Numerical certificate property')
    solver=0
    for _ in range(p['interval_solver_cases']):
        lo=Fraction(int(rng.integers(100000)),int(rng.integers(1,100)));hi=lo+Fraction(int(rng.integers(100000)),100)
        relative=(0,.01,.1,.5,.99)[int(rng.integers(5))];floor=(0,1,10,1024)[int(rng.integers(4))]
        point=certified_point(lo,hi,relative,floor)
        if point is not None:
            for t in (lo,hi,(lo+hi)/2):
                if abs(Fraction(str(point))-t)>max(Fraction(str(relative))*t,floor):raise AssertionError('Exact solver property')
        solver+=1
    overflow_rejected=False
    try:ConditionalTable(np.full((1,8),2**63,dtype='uint64'),1)
    except ValueError:overflow_rejected=True
    if not overflow_rejected:raise AssertionError('Unsigned overflow accepted')
    write(OUT/'property_results.json',dict(archive_cases=p['fuzz_archives'],operator_interval_checks=checks,
        numerical_certificates_checked=certificates,exact_solver_cases=solver,overflow_rejected=True,failures=0,
        note='Randomized tests support implementation correctness; the paper interval argument is a separate mathematical claim.',utc=now(),**FLAGS),exclusive=True)


def integrity():
    from app.submission_stats import ConditionalSynopsis
    from app.conditional_histogram import HistogramSynopsis
    from scripts.submission_cpu_study import verify_bank
    tests=[];source=OUT/'property_archives/0/synopses/fine'
    def rejected(name,fn):
        try:fn()
        except (ValueError,PermissionError):tests.append(dict(case=name,rejected=True))
        else:raise AssertionError('Mutation was accepted: '+name)
    base=source/'grid';folder=OUT/'corruption/cells';shutil.copytree(base,folder)
    file=folder/'fine_grid/cells.npz';file.write_bytes(file.read_bytes()+b'changed')
    rejected('grid_payload_checksum',lambda:ConditionalSynopsis(folder))
    folder=OUT/'corruption/archive';shutil.copytree(base,folder)
    meta=read(folder/'bounds.json');meta['archive_sha256']='0'*64;write(folder/'bounds.json',meta)
    rejected('synopsis_wrong_archive',lambda:ConditionalSynopsis(folder))
    folder=OUT/'corruption/version';shutil.copytree(base,folder)
    file=folder/'fine_grid/metadata.json';expected=sha(file);meta=read(file);meta['version']='unknown-version';write(file,meta)
    rejected('pinned_metadata_wrong_version',lambda:verify({str(file):expected}))
    rejected('bank_wrong_archive_before_io',lambda:verify_bank(Path('/nonexistent'),dict(archive_sha256='wrong',archive_rows=1),dict(sha256='right',rows=1)))
    hist=max((p for p in source.glob('hist_*')),key=lambda p:int(p.name[5:]))
    folder=OUT/'corruption/histogram';shutil.copytree(hist,folder)
    file=folder/'histograms.npz';file.write_bytes(file.read_bytes()+b'changed')
    rejected('histogram_payload_checksum',lambda:HistogramSynopsis(folder))
    probe=subprocess.run([PYTHON,'-B',str(Path(__file__)),'--stage','boundary'],cwd=ROOT,env=CPU_ENV,check=True,capture_output=True,text=True)
    write(OUT/'integrity_results.json',dict(cases=tests,boundary=json.loads(probe.stdout),utc=now(),**FLAGS),exclusive=True)


def boundary_probe():
    from scripts.paper_serving_worker import boundary
    denied=boundary();cases=0
    for path in (ROOT/'data/probe.csv',ROOT/'runs/oracle/probe',ROOT/'runs/irrelevant/anything_truth.json'):
        try:path.read_bytes()
        except PermissionError:cases+=1
        else:raise AssertionError('Serving boundary failed')
    print(json.dumps(dict(attempts=cases,blocked=cases,audit_denials=len(denied),limitation='Python audit hook, not OS security isolation')))


def latency_worker(cohort,variant):
    import numpy as np
    from app.submission_stats import ConditionalSynopsis,ConditionalTable,apply_nonempty_guard
    from app.conditional_histogram import HistogramSynopsis
    from app.paper_stats import tolerance
    from scripts.paper_serving_worker import boundary
    denied=boundary();p=read(ROOT/'configs/paper_submission_cpu_2026-12-05/protocol.json');spec=p['sources'][cohort]
    q=[q for q in read(ROOT/'configs/paper_submission_cpu_2026-12-05/queries.json') if q['split']=='evaluation'][:256]
    start=time.perf_counter();banks=[];size=0;synopsis=None
    if variant in ('clipped_summary','guard_both'):
        path=STUDY/'summaries'/spec['schema_source'];synopsis=ConditionalSynopsis(path)
        size+=sum(f.stat().st_size for f in path.rglob('*') if f.is_file())
    elif variant.startswith('hist_'):
        entry=read(STUDY/f'synopses/{cohort}/selection.json')['selected'][variant[5:]]['histogram']
        if entry is None:print(json.dumps(dict(cohort=cohort,variant=variant,available=False)));return
        synopsis=HistogramSynopsis(ROOT/entry['path']);size=entry['bytes']
    kinds=('native','tvae','copula') if variant=='guard_both' else (variant,) if variant in ('native','tvae','copula') else ()
    for kind in kinds:
        path=ROOT/spec['banks']['42'][kind];banks.append(ConditionalTable(np.load(path,allow_pickle=False)['values'],spec['archive']['rows']));size+=path.stat().st_size
    init=time.perf_counter()-start
    def ask(query):
        g=synopsis.evaluate(query) if synopsis else None
        if g and (g['certified'] or g['empty_certified']):return g['point']
        if not banks:return None
        rows=[b.evaluate(query) for b in banks];point=rows[0]['point']
        if variant!='guard_both':return point
        accepted=point is not None and rows[0]['support']>0 and all(r['point'] is not None and abs(r['point']-point)<=tolerance(query,point) for r in rows[1:])
        answer=apply_nonempty_guard(query,dict(point=point if accepted else None),g)
        return answer['point']
    begin=time.perf_counter();ask(q[0]);first=time.perf_counter()-begin
    times=[]
    for query in q:
        begin=time.perf_counter();ask(query);times.append(time.perf_counter()-begin)
    if denied:raise AssertionError('Latency serving boundary violation')
    print(json.dumps(dict(cohort=cohort,variant=variant,available=True,retained_bytes=size,seed=42,
        initialization_ms=init*1000,first_query_ms=first*1000,warm_queries=len(q),warm_p50_ms=float(np.quantile(times,.5))*1000,
        warm_p95_ms=float(np.quantile(times,.95))*1000,warm_mean_ms=float(np.mean(times))*1000,process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        raw_reads=0,label_reads=0,cache_state='New Python process and new objects; OS page cache is not flushed',**FLAGS)))


def latency(p):
    rows=[]
    for cohort in ('new100k','ton100k'):
        for variant in ('clipped_summary','native','tvae','copula','guard_both','hist_65536','hist_262144','hist_1048576'):
            for repeat in range(p['latency_repeats']):
                start=time.perf_counter()
                result=subprocess.run([PYTHON,'-B',str(Path(__file__)),'--stage','latency_worker','--cohort',cohort,'--variant',variant],cwd=ROOT,env=CPU_ENV,capture_output=True,text=True,check=True)
                rows.append(dict(json.loads(result.stdout),repeat=repeat,subprocess_wall_ms=(time.perf_counter()-start)*1000))
                write(OUT/'latency_progress.json',dict(cohort=cohort,variant=variant,repeat=repeat,utc=now()))
    write(OUT/'latency_results.json',dict(rows=rows,concurrent_workload=True,caveat='Measurements are under active shared-host compute load; not isolated latency guarantees',utc=now(),**FLAGS),exclusive=True)


def portable():
    bundle=OUT/'portable';bundle.mkdir();manifest={};cases=[]
    paths=['app/__init__.py','app/conditional_stats.py','app/submission_stats.py','app/conditional_histogram.py','app/paper_stats.py','app/paper_schema_summary.py','app/grid_synopsis.py','src/guardtel/__init__.py','src/guardtel/query.py']
    for name in paths:
        target=bundle/name;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(ROOT/name,target);manifest[name]=sha(target)
    queries=read(ROOT/'configs/paper_submission_cpu_2026-12-05/queries.json');queries=[q for q in queries if q['split']=='evaluation'][:256]
    from app.conditional_histogram import HistogramSynopsis
    for cohort in ('new100k','ton100k'):
        entry=read(STUDY/f'synopses/{cohort}/selection.json')['selected']['1048576']['histogram']
        if entry is None:continue
        target=bundle/'retained'/cohort;shutil.copytree(ROOT/entry['path'],target)
        engine=HistogramSynopsis(target)
        cases.append(dict(path='retained/'+cohort,queries=queries,expected=[engine.evaluate(q) for q in queries]))
        for f in target.rglob('*'):
            if f.is_file():manifest[str(f.relative_to(bundle))]=sha(f)
    write(bundle/'cases.json',cases);manifest['cases.json']=sha(bundle/'cases.json')
    script='''import hashlib,json,sys\nfrom pathlib import Path\nsys.path[:0]=[str(Path.cwd()),str(Path.cwd()/"src")]\nfrom app.conditional_histogram import HistogramSynopsis\nmanifest=json.loads(Path("manifest.json").read_text())\nfor name,digest in manifest.items():\n assert hashlib.sha256(Path(name).read_bytes()).hexdigest()==digest,name\nchecks=0\nfor case in json.loads(Path("cases.json").read_text()):\n engine=HistogramSynopsis(case["path"])\n for query,expected in zip(case["queries"],case["expected"]):\n  assert engine.evaluate(query)==expected\n  checks+=1\nprint(json.dumps(dict(status="passed",exact_replayed_answers=checks,raw_archives_in_bundle=False)))\n'''
    (bundle/'replay.py').write_text(script);manifest['replay.py']=sha(bundle/'replay.py');write(bundle/'manifest.json',manifest)
    (bundle/'requirements.txt').write_text('numpy==1.26.4\n')
    (bundle/'README.txt').write_text('Python 3.10+ and NumPy 1.26.4. Run: python -B replay.py\nContains non-private aggregates, source, query inputs and deterministic serving outputs. No raw archives, generated banks, model weights, or accuracy labels. This is a serving replay, not the full training/evaluation reproduction.\n')
    archive=OUT/'GuardTel_portable_serving_replay.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for f in bundle.rglob('*'):
            if f.is_file():z.write(f,str(f.relative_to(bundle)))
    with tempfile.TemporaryDirectory(prefix='guardtel-clean-replay-',dir='/tmp') as tmp:
        with zipfile.ZipFile(archive) as z:z.extractall(tmp)
        result=subprocess.run([PYTHON,'-I','-B',str(Path(tmp)/'replay.py')],cwd=tmp,env=CPU_ENV,capture_output=True,text=True,check=True)
    write(OUT/'portable_replay_results.json',dict(json.loads(result.stdout),zip_bytes=archive.stat().st_size,zip_sha256=sha(archive),
        clean_directory=True,isolated_python=True,note='Uses the installed NumPy, not a newly downloaded environment',utc=now(),**FLAGS),exclusive=True)


def finishing_analysis():
    from scripts.submission_finish_analysis import run
    run()


def run():
    import fcntl
    OUT.mkdir(parents=True,exist_ok=True);lock=(OUT/'run.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=register()
    for name,action in [('properties',lambda:properties(p)),('integrity',integrity)]:
        path=OUT/('property_results.json' if name=='properties' else 'integrity_results.json')
        if path.exists():continue
        write(OUT/'state.json',dict(status='running',step=name,pid=os.getpid(),utc=now()));action()
    while not (STUDY/'completed.json').exists():
        state=read(STUDY/'state.json')
        if state['status']=='failed':raise RuntimeError('Main CPU study failed: '+state.get('error',''))
        write(OUT/'state.json',dict(status='waiting',step='main_cpu_study',utc=now()));time.sleep(30)
    for name,action in [('latency_results',lambda:latency(p)),('portable_replay_results',portable),('finishing_analysis',finishing_analysis)]:
        if (OUT/(name+'.json')).exists():continue
        write(OUT/'state.json',dict(status='running',step=name,utc=now()));action()
    verify(p['files']);write(OUT/'completed.json',dict(status='completed',utc=now(),**FLAGS),exclusive=True)
    write(OUT/'state.json',dict(status='completed',utc=now(),**FLAGS))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--stage',choices=['boundary','latency_worker']);parser.add_argument('--cohort');parser.add_argument('--variant');args=parser.parse_args()
    if args.stage=='boundary':boundary_probe()
    elif args.stage=='latency_worker':latency_worker(args.cohort,args.variant)
    else:
        try:run()
        except BaseException as exc:
            write(OUT/'state.json',dict(status='failed',error=repr(exc),utc=now(),**FLAGS));raise
