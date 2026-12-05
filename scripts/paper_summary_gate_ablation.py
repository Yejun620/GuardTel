"""Same synopsis and midpoint: interval guard OFF/ON, no generator changes."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import PYTHON,CPU_ENV,FLAGS,read,write,sha,verify,now
from scripts.paper_cpu_finish import OUT as PARENT,DEFS as PARENT_DEFS
OUT=PARENT/'interval_guard_ablation'


def freeze():
    target=OUT/'protocol.json'
    if target.exists():p=read(target);verify(p['files']);return p
    parent=read(PARENT_DEFS/'protocol.json');files=[Path(__file__).resolve(),ROOT/'app/paper_schema_summary.py',ROOT/'app/paper_reliability.py',PARENT_DEFS/'protocol.json']
    for label,spec in parent['sources'].items():
        files += [ROOT/spec['defs']/'queries.json']
        files += [p for p in (PARENT/'schema_summaries'/label).rglob('*') if p.is_file()]
    p=dict(registered_utc=now(),sources=parent['sources'],methods=['midpoint_off','same_midpoint_guard_on','projected_certificate'],
        scope='Post-hoc component test on already evaluated archives; not a new blind study or novel interval theorem',
        rule='For conditional COUNT/SUM use floor((lower+upper)/2); OFF always returns it, ON returns the identical point iff certified for the whole interval. Projected certificate is the prior rich summary. Global statistics are exact and unchanged in all arms.',
        files={str(p.relative_to(ROOT)):sha(p) for p in files},**FLAGS)
    write(target,p,exclusive=True);return p


def serve():
    from scripts.paper_serving_worker import boundary
    denied=boundary()
    from app.paper_schema_summary import SchemaSummary
    from app.paper_reliability import certified
    p=read(OUT/'protocol.json');verify(p['files']);output={}
    for label,spec in p['sources'].items():
        queries=read(ROOT/spec['defs']/'queries.json');s=SchemaSummary(PARENT/'schema_summaries'/label);rows=[]
        for q in queries:
            projected=s.evaluate(q)
            if q['family'] in ('count','sum'):
                query=dict(aggregate={'function':q['family']},predicates=q['predicates'])
                if q['family']=='sum':query['aggregate']['column']='IN_BYTES'
                lower,upper=s.grid.bounds(query);midpoint=(lower+upper)//2
                guarded=midpoint if certified(q,midpoint,[lower,upper]) else None
            else:midpoint=guarded=projected
            rows.append(dict(id=q['id'],family=q['family'],group=q['group'],split=q['split'],
                estimates=dict(midpoint_off=midpoint,same_midpoint_guard_on=guarded,projected_certificate=projected)))
        output[label]=rows
    if denied:raise PermissionError(str(denied))
    write(OUT/'decisions.json',dict(cohorts=output,raw_reads=0,label_reads=0,**FLAGS),exclusive=True)
    write(OUT/'seal.json',dict(sha256=sha(OUT/'decisions.json'),protocol_sha256=sha(OUT/'protocol.json'),utc=now(),**FLAGS),exclusive=True)


def run():
    p=freeze()
    if (OUT/'completed.json').exists():return
    subprocess.run([PYTHON,'-B',str(Path(__file__).resolve()),'--serve'],cwd=ROOT,env=CPU_ENV,check=True)
    if sha(OUT/'decisions.json')!=read(OUT/'seal.json')['sha256']:raise ValueError('Decision seal differs')
    from app.paper_stats import serious
    from scripts.paper_reliability_analysis import metric,paired_bootstrap
    reports={}
    for label,spec in p['sources'].items():
        truth=read(ROOT/spec['root']/'offline_labels/evaluation_truth.json')['truths'];queries=read(ROOT/spec['defs']/'queries.json');indexed={q['id']:q for q in queries};graded=[]
        for row in read(OUT/'decisions.json')['cohorts'][label]:
            estimates=row['estimates']
            if estimates['same_midpoint_guard_on'] is not None and estimates['midpoint_off']!=estimates['same_midpoint_guard_on']:
                raise ValueError('OFF/ON changed the accepted estimate')
            for method,point in estimates.items():
                graded.append(dict(method=method,id=row['id'],family=row['family'],group=row['group'],split=row['split'],
                    estimate=point,truth=truth[row['id']],shown=point is not None,
                    serious=serious(indexed[row['id']],point,truth[row['id']]) if point is not None else False))
        evaluation=[r for r in graded if r['split']=='evaluation']
        summary=[]
        for method in p['methods']:
            for family in ['ALL']+sorted({r['family'] for r in evaluation}):
                selected=[r for r in evaluation if r['method']==method and (family=='ALL' or r['family']==family)]
                summary.append(dict(method=method,family=family,**metric(selected)))
        reports[label]=summary
        write(OUT/(label+'_paired.json'),dict(rows=paired_bootstrap(evaluation,reference='midpoint_off'),**FLAGS),exclusive=True)
    verify(p['files'])
    write(OUT/'results.json',dict(cohorts=reports,accepted_estimates_identical_off_on=True,**FLAGS),exclusive=True)
    write(OUT/'completed.json',dict(status='completed',utc=now(),**FLAGS),exclusive=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--serve',action='store_true');args=parser.parse_args()
    if args.serve:serve()
    else:run()
