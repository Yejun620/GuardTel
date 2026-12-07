"""CPU construction, calibration, independent checks and conditional evaluation."""
from collections import Counter
import fcntl
import itertools
import math
from pathlib import Path
import resource
import shutil
import sqlite3
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_conditional_common import *


def build_summaries(p):
    from scripts.paper_baselines import source
    from scripts.build_grid_synopsis import build,public_cuts
    from app.paper_stats import COLUMNS
    for label,spec in p['sources'].items():
        dest=OUT/'summaries'/spec['schema_source']
        if (dest/'bounds.json').exists():continue
        raw=source({'archive':spec['archive']});dest.mkdir(parents=True,exist_ok=True)
        if spec.get('schema_path'):
            shutil.copytree(ROOT/spec['schema_path']/'fine_grid',dest/'fine_grid')
        else:build(raw,public_cuts('fine'),dest/'fine_grid',spec['archive']['sha256'])
        write(dest/'bounds.json',dict(rows=len(raw),ranges={c:[int(raw[c].min()),int(raw[c].max())] for c in COLUMNS},
            archive_sha256=spec['archive']['sha256'],builder='All8 global minima/maxima and public joint-grid counts/sums; no query or label inputs',**FLAGS),exclusive=True)
    files={str(f.relative_to(ROOT)):sha(f) for f in (OUT/'summaries').rglob('*') if f.is_file()}
    write(OUT/'summary_manifest.json',dict(files=files,**FLAGS),exclusive=True)


def raw_frame(spec):
    from scripts.paper_baselines import source
    return source({'archive':spec['archive']})


def unsafe(q,point,reference):
    if point is None:return False
    if reference['point'] is None:return True
    from app.paper_stats import serious
    return serious(q,point,reference['point'])


def calibrate(p,features,queries):
    from app.conditional_stats import ConditionalTable
    import numpy as np
    output={}
    for label,spec in p['sources'].items():
        if not spec['banks']:output[label]={};continue
        raw=raw_frame(spec);table=ConditionalTable(raw.to_numpy(),len(raw))
        truths={q['id']:table.evaluate(q) for q in queries if q['split']=='calibration'}
        write(OUT/f'offline_labels/{label}_calibration_truth.json',dict(rows=truths),exclusive=True)
        cohort=features[label];output[label]={}
        for seed,items in cohort['seeds'].items():
            rules={}
            for family in sorted({q['family'] for q in queries}):
                cal=[(q,r) for q,r,g in zip(queries,items,cohort['grid']) if q['split']=='calibration' and q['family']==family
                    and not g['certified'] and not g['empty_certified'] and r['native']['point'] is not None and r['support']>0 and r['scores']['veto'] is not None]
                values=[r['scores']['veto'] for q,r in cal];cuts=sorted({float(np.quantile(values,x,method='higher')) for x in p['gates']['calibration_quantiles']}) if values else []
                viable=[]
                for cutoff in cuts:
                    shown=[(q,r) for q,r in cal if r['scores']['veto']<=cutoff];blocks={q['block'] for q,r in shown}
                    if len(shown)<p['gates']['min_calibration_answers'] or len(blocks)<p['gates']['min_calibration_blocks']:continue
                    wrong=sum(unsafe(q,r['native']['point'],truths[q['id']]) for q,r in shown)
                    risk=wrong/len(shown)
                    if risk<=p['gates']['calibration_target']:viable.append(dict(cutoff=cutoff,answers=len(shown),risk=risk,blocks=len(blocks)))
                rules[family]=max(viable,key=lambda x:(x['answers'],-x['cutoff'])) if viable else dict(cutoff=None,answers=0,risk=None,blocks=0)
                rules[family]['residual_calibration_cases']=len(cal)
            output[label][seed]=rules
    write(OUT/'calibration/rules.json',dict(cohorts=output,features_sha256=sha(OUT/'serving/features.json'),
        scope='Residual calibration cases only; observed target, no formal risk guarantee',**FLAGS),exclusive=True)


def independent(values,queries):
    """SQLite masks/aggregates; stdlib quantiles; independent of serving engine."""
    from app.paper_stats import COLUMNS,BIN_STARTS
    from app.conditional_stats import validate,predicate_key
    conn=sqlite3.connect(':memory:');conn.execute('CREATE TABLE flows ('+','.join(c+' INTEGER' for c in COLUMNS)+')')
    conn.executemany('INSERT INTO flows VALUES ('+','.join('?' for c in COLUMNS)+')',values.tolist())
    conn.execute('CREATE INDEX conditions ON flows(PROTOCOL,L4_DST_PORT)');cache={};answer={}
    try:
        for q in queries:
            validate(q);key=predicate_key(q);args=[v for c,op,v in key];where=' AND '.join(c+{'eq':'=','ge':'>=','lt':'<'}[op]+'?' for c,op,v in key) or '1'
            if key not in cache:cache[key]=conn.execute('SELECT COUNT(*), SUM(CAST(IN_BYTES AS REAL)) FROM flows WHERE '+where,args).fetchone()
            n,total=cache[key];family=q['family']
            if family=='count':point=float(n)
            elif family=='sum':point=float(total or 0)
            elif n==0:point=None
            elif family=='quantile':
                column=q['fields'][0];ordered_key=(key,column)
                if ordered_key not in cache:cache[ordered_key]=[r[0] for r in conn.execute('SELECT '+column+' FROM flows WHERE '+where+' ORDER BY '+column,args)]
                ordered=cache[ordered_key];position=(n-1)*q['q'];lo=math.floor(position);fraction=position-lo
                point=float(ordered[lo]+fraction*(ordered[min(lo+1,n-1)]-ordered[lo]))
            else:
                extra=[];parameters=list(args)
                for column,b in zip(q['fields'],q['bins']):
                    starts=BIN_STARTS[column];extra.append(column+'>=?');parameters.append(starts[b])
                    if b+1<len(starts):extra.append(column+'<?');parameters.append(starts[b+1])
                hits=conn.execute('SELECT COUNT(*) FROM flows WHERE '+where+' AND '+' AND '.join(extra),parameters).fetchone()[0]
                point=hits/n
            answer[q['id']]=dict(point=point,support=n,defined=point is not None)
    finally:conn.close()
    return answer


def compare(actual,expected,label):
    if set(actual)!=set(expected):raise ValueError('Independent IDs differ '+label)
    for key,a in actual.items():
        b=expected[key]
        if a['support']!=b['support'] or (a['point'] is None)!=(b['point'] is None):raise ValueError('Conditional semantics differ '+label+':'+key)
        if a['point'] is not None and not math.isclose(a['point'],b['point'],rel_tol=1e-12,abs_tol=1e-8):raise ValueError('Independent point differs '+label+':'+key)


def metrics(rows):
    numeric=[r for r in rows if r['point'] is not None];defined=[r for r in rows if r['reference_defined']]
    numeric_defined=[r for r in numeric if r['reference_defined']];services=[r for r in rows if r['status']!='ABSTAIN']
    return dict(queries=len(rows),reference_defined=len(defined),reference_empty=sum(r['reference_support']==0 for r in rows),
        numeric_answers=len(numeric),numeric_answer_rate=len(numeric)/len(rows) if rows else None,
        defined_numeric_coverage=len(numeric_defined)/len(defined) if defined else None,
        numeric_serious_errors=sum(r['numeric_serious'] for r in numeric_defined),
        numeric_risk=sum(r['numeric_serious'] for r in numeric_defined)/len(numeric_defined) if numeric_defined else None,
        invalid_numeric_on_undefined=sum(not r['reference_defined'] for r in numeric),
        certified_empty_answers=sum(r['status']=='EMPTY_CERTIFIED' for r in rows),
        service_answers=len(services),service_coverage=len(services)/len(rows) if rows else None,
        unsafe_answers=sum(r['unsafe'] for r in services),service_risk=sum(r['unsafe'] for r in services)/len(services) if services else None)


def model_costs(spec,p):
    summary=sum(f.stat().st_size for f in (OUT/'summaries'/spec['schema_source']).rglob('*') if f.is_file())
    costs={}
    if not spec['banks']:return dict(grid_midpoint=[summary],grid_certified=[summary])
    native={s:(ROOT/b['native']).stat().st_size for s,b in spec['banks'].items()}
    allnative=sum(native.values())
    for method in METHODS:
        values=[]
        for seed,b in spec['banks'].items():
            one=native[seed];tv=(ROOT/b['tvae']).stat().st_size;gc=(ROOT/b['copula']).stat().st_size
            if method in ('grid_midpoint','grid_certified'):size=summary
            elif method in ('native_off','native_simple'):size=one
            elif method=='native_g2':size=allnative
            elif method=='tvae_off':size=tv
            elif method=='copula_off':size=gc
            elif method=='grid_model_certificate':size=summary+one
            else:size=one+tv+gc+(summary if method.startswith('grid_') else 0)
            values.append(size)
        costs[method]=values
    return costs


def evaluate(p,features,queries):
    import numpy as np
    from app.conditional_stats import ConditionalTable
    from app.paper_stats import serious,tolerance
    from scripts.paper_reliability_analysis import paired_bootstrap
    path=OUT/'serving/decisions.json';seal=read(OUT/'serving/decisions_seal.json')
    if sha(path)!=seal['sha256'] or sha(OUT/'calibration/rules.json')!=seal['rules_sha256']:raise ValueError('Serving decision seal differs')
    predictions=read(path);reports={};cache={};raw_cache={};indexed={q['id']:q for q in queries}
    for label,spec in p['sources'].items():
        raw=raw_frame(spec);rawkey=spec['archive']['sha256']
        if rawkey not in raw_cache:raw_cache[rawkey]=independent(raw.to_numpy(),queries)
        truth=raw_cache[rawkey];table=ConditionalTable(raw.to_numpy(),len(raw))
        actual={q['id']:table.evaluate(q) for q in queries};compare(actual,truth,'raw '+label)
        write(OUT/f'offline_labels/{label}_evaluation_truth.json',dict(rows=truth,after_decisions_sha256=sha(path)),exclusive=True)
        checked=0
        for seed,items in features[label]['seeds'].items():
            for kind in ('native','tvae','copula'):
                bank=ROOT/spec['banks'][seed][kind];key=sha(bank)
                write(OUT/'verification_progress.json',dict(cohort=label,seed=seed,model=kind,utc=now()))
                if key not in cache:cache[key]=independent(np.load(bank,allow_pickle=False)['values'],queries)
                compare({q['id']:r[kind] for q,r in zip(queries,items)},cache[key],label+':'+seed+':'+kind);checked+=len(queries)
        for q,g in zip(queries,features[label]['grid']):
            ref=truth[q['id']]
            if g['empty_certified'] and ref['support']!=0:raise ValueError('False empty certificate')
            if ref['point'] is not None:
                if g['interval'] is None:raise ValueError('Missing interval for defined answer')
                lo,hi=g['interval']
                if not lo-1e-8<=ref['point']<=hi+1e-8:raise ValueError('Conditional interval fails containment '+q['id'])
            if g['certified'] and unsafe(q,g['point'],ref):raise ValueError('Unsafe synopsis certificate')
        graded=[]
        for study in ('cohorts','matched'):
            for row in predictions.get(study,{}).get(label,[]):
                ref=truth[row['id']];point=row['point'];numeric=point is not None
                numeric_wrong=numeric and ref['point'] is not None and serious(indexed[row['id']],point,ref['point'])
                invalid=numeric and ref['point'] is None;empty_wrong=row['status']=='EMPTY_CERTIFIED' and ref['support']>0
                value=dict(row,study=study,reference=ref['point'],reference_defined=ref['point'] is not None,reference_support=ref['support'],
                    numeric_serious=bool(numeric_wrong),unsafe=bool(numeric_wrong or invalid or empty_wrong))
                if row['certified'] and value['unsafe']:raise ValueError('Certified output is unsafe')
                graded.append(value)
        write(OUT/f'evaluation/{label}_graded.json',dict(rows=graded,**FLAGS),exclusive=True)
        summaries=[]
        for study in ('cohorts','matched'):
            methods=sorted({r['method'] for r in graded if r['study']==study})
            for method in methods:
                for split in ('development','calibration','evaluation'):
                    selected=[r for r in graded if r['study']==study and r['method']==method and r['split']==split]
                    for family in ['ALL']+sorted({r['family'] for r in selected}):
                        part=selected if family=='ALL' else [r for r in selected if r['family']==family]
                        summaries.append(dict(method=method,study=study,split=split,family=family,**metrics(part)))
        evaluation=[r for r in graded if r['study']=='cohorts' and r['split']=='evaluation'];sources=[];sensitivity=[]
        for method in sorted({r['method'] for r in evaluation}):
            selected=[r for r in evaluation if r['method']==method]
            grid_by_id={q['id']:g for q,g in zip(queries,features[label]['grid'])}
            added=[r for r in selected if r['source'].startswith(('PRVTEL','TVAE')) and r['point'] is not None
                and not grid_by_id[r['id']]['certified'] and not grid_by_id[r['id']]['empty_certified']]
            sources.append(dict(method=method,source_counts=dict(Counter(r['source'] for r in selected if r['status']!='ABSTAIN')),
                model_added=metrics(added),nonempty=metrics([r for r in selected if r['reference_support']>0])))
            for tau in (.1,.25,.5,1.):
                converted=[]
                for row in selected:
                    wrong=(abs(row['point']-row['reference'])>max(tau*abs(row['reference']),p['serious_error']['floors'][row['family']])) if row['point'] is not None and row['reference_defined'] else False
                    converted.append(dict(row,numeric_serious=wrong,unsafe=bool(wrong or (row['point'] is not None and not row['reference_defined']) or (row['status']=='EMPTY_CERTIFIED' and row['reference_support']>0))))
                sensitivity.append(dict(method=method,tau=tau,**metrics(converted)))
        # Reuse grouped bootstrap with service answers and unsafe outputs as Bernoulli flags.
        boot=[dict(r,shown=r['status']!='ABSTAIN',serious=r['unsafe']) for r in evaluation]
        reference='grid_certified'
        write(OUT/f'evaluation/{label}_paired.json',dict(rows=paired_bootstrap(boot,reference=reference),
            note='Service-coverage/unsafe-risk block bootstrap; numeric and empty-status metrics reported separately',**FLAGS),exclusive=True)
        write(OUT/f'evaluation/{label}_metrics.json',dict(rows=summaries,sources=sources,sensitivity=sensitivity,**FLAGS),exclusive=True)
        reports[label]=dict(scope=spec['scope'],archive_sha256=spec['archive']['sha256'],unique_queries=len(queries),
            unique_evaluation_queries=sum(q['split']=='evaluation' for q in queries),model_seeds=spec['seeds'],
            models_available=bool(spec['banks']),all_intervals_contain_reference=True,independent_model_checks=checked,
            independent_raw_checks=len(queries),evaluation=[r for r in summaries if r['split']=='evaluation' and r['family']=='ALL'],
            source_breakdown=sources,retained_bytes_by_method=model_costs(spec,p))
        write(OUT/'evaluation/summary_partial.json',dict(cohorts=reports,**FLAGS))
    write(OUT/'evaluation/summary.json',dict(cohorts=reports,**FLAGS),exclusive=True)
    return reports


def child(stage):
    with (OUT/(stage+'.log')).open('a') as log:
        subprocess.run([PYTHON,'-B','scripts/paper_conditional_serve.py',stage],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)


def run():
    OUT.mkdir(parents=True,exist_ok=True);lock=(OUT/'run.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=freeze();started=time.monotonic()
    def state(step):write(OUT/'state.json',dict(status='running',step=step,pid=os.getpid(),elapsed_seconds=time.monotonic()-started,utc=now(),**FLAGS))
    try:
        if (OUT/'completed.json').exists():return
        state('build_compact_synopses');build_summaries(p)
        state('retained_only_conditional_features');child('features')
        path=OUT/'serving/features.json'
        if sha(path)!=read(OUT/'serving/features_seal.json')['sha256']:raise ValueError('Feature seal differs')
        evidence=read(path)['cohorts'];queries=read(DEFS/'queries.json')
        state('calibration_labels_only');calibrate(p,evidence,queries)
        state('seal_all_fixed_decisions');child('decisions')
        state('independent_conditional_scoring');evaluate(p,evidence,queries)
        verify(p['files']);verify(p['protected_files']);verify(read(OUT/'summary_manifest.json')['files'])
        write(OUT/'completed.json',dict(status='completed',seconds=time.monotonic()-started,peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
            serving_raw_reads=0,serving_label_reads=0,utc=now(),**FLAGS),exclusive=True)
        write(OUT/'state.json',dict(status='completed',seconds=time.monotonic()-started,utc=now(),**FLAGS))
    except BaseException as exc:
        write(OUT/'state.json',dict(status='failed',error=repr(exc),utc=now(),**FLAGS));raise


if __name__=='__main__':run()
