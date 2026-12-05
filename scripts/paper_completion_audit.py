"""Independent result verification, honest capability/cost tables, five criteria."""
import bisect
from collections import Counter
import csv
import math
from pathlib import Path
import sqlite3
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_tvae_common import OUT,DEFS,BASE_OUT,BASE_DEFS,SEEDS,FLAGS,read,write,sha,verify

PRIMARY=['off','simple@0.75','guard@0.75','hybrid','summary','sketch','sketch_upstream','GaussianCopula','TVAE-UniformPorts']


def independent_answers(values,queries):
    """SQLite COUNT/SUM; stdlib sorting, sets and bin counters for statistics.

    Does not call Table, numpy.quantile, numpy.unique, or the production entropy
    or serious-error helpers. The public schema/bin boundaries are shared.
    """
    from app.paper_stats import COLUMNS,BIN_STARTS
    rows=values.tolist() if hasattr(values,'tolist') else values
    n=len(rows);positions={c:i for i,c in enumerate(COLUMNS)}
    bins={c:[bisect.bisect_right(BIN_STARTS[c],r[i])-1 for r in rows] for i,c in enumerate(COLUMNS)}
    conn=sqlite3.connect(':memory:')
    conn.execute('CREATE TABLE flows ('+','.join(c+' INTEGER' for c in COLUMNS)+')')
    conn.executemany('INSERT INTO flows VALUES ('+','.join('?' for _ in COLUMNS)+')',rows)
    conn.execute('CREATE INDEX dst_proto ON flows(L4_DST_PORT,PROTOCOL)')
    cache={};answers={}
    try:
        for q in queries:
            family=q['family'];group=q['group']
            if family in ('count','sum'):
                if group not in cache:
                    atoms=q['predicates'];ops={'eq':'=','ge':'>=','lt':'<'}
                    where=' AND '.join(a['column']+ops[a['operator']]+'?' for a in atoms)
                    if any(a['column'] not in positions for a in atoms):raise ValueError('Invalid field')
                    count,total=conn.execute('SELECT COUNT(*),SUM(IN_BYTES) FROM flows WHERE '+where,
                                            [a['value'] for a in atoms]).fetchone()
                    cache[group]=(count,total or 0)
                answer=cache[group][0 if family=='count' else 1]
            elif family=='quantile':
                c=q['fields'][0];key=('sorted',c)
                if key not in cache:cache[key]=sorted(r[positions[c]] for r in rows)
                pos=(n-1)*q['q'];lo=int(math.floor(pos));fraction=pos-lo
                ordered=cache[key];answer=ordered[lo]+fraction*(ordered[min(lo+1,n-1)]-ordered[lo])
            elif family=='entropy':
                c=q['fields'][0];key=('entropy',c)
                if key not in cache:
                    probabilities=[count/n for count in Counter(bins[c]).values()]
                    cache[key]=-sum(p*math.log(p) for p in probabilities)
                answer=cache[key]
            elif family=='cardinality':
                a,b=[positions[c] for c in q['fields']]
                answer=len({(row[a],row[b]) for row in rows})
            elif family=='frequency':
                a,b=q['fields'];key=('joint',a,b)
                if key not in cache:cache[key]=Counter(zip(bins[a],bins[b]))
                answer=cache[key].get(tuple(q['bins']),0)/n
            else:raise ValueError('Unknown family')
            answers[q['id']]=float(answer)
    finally:conn.close()
    return answers


def independent_flags(rows,truths,queries,relative=.5):
    indexed={q['id']:q for q in queries};p=read(DEFS/'protocol.json')
    for row in rows:
        q=indexed[row['id']];truth=truths[row['id']]
        if not math.isclose(row['truth'],truth,rel_tol=1e-12,abs_tol=1e-8):raise ValueError('Stored truth mismatch')
        if row['shown']!=(row['estimate'] is not None):raise ValueError('Shown/estimate mismatch')
        scale=max(relative*abs(truth),p['scoring']['floors'][q['family']])
        wrong=abs(row['estimate']-truth)>scale if row['shown'] else False
        if row['serious']!=wrong:raise ValueError('Serious-error flag mismatch')
        if row['shown'] and not math.isclose(row['normalized_error'],abs(row['estimate']-truth)/scale,
                                            rel_tol=1e-12,abs_tol=1e-12):raise ValueError('Normalized error mismatch')
    return len(rows)


def metric(rows):
    shown=[r for r in rows if r['shown']];wrong=sum(r['serious'] for r in shown)
    return dict(queries=len(rows),answered=len(shown),serious_errors=wrong,
                coverage=len(shown)/len(rows) if rows else None,risk=wrong/len(shown) if shown else None)


def official_summary(results):
    """Mean official metrics with common entropy fields, not silent omissions."""
    common=set.intersection(*[{c for c,v in r['upstream_entropy'].items() if v is not None} for r in results])
    def average(values):return sum(values)/len(values) if values else None
    def values(r,key,row):
        return [v[row] for c,v in r[key].items() if c not in ('mean','std')
                and isinstance(v,dict) and v.get(row) is not None]
    summary=[]
    for method in ('native','GaussianCopula','TVAE-UniformPorts'):
        selected=[r for r in results if r['method']==method]
        collect=lambda key,row:[v for r in selected for v in values(r,key,row)]
        summary.append(dict(method=method,ks=average(collect('upstream_ks','Max-quantile-difference')),
            mean_cdf_distance=average(collect('upstream_mean_cdf_distance','mean_quantile_error')),
            entropy_relative_error_common=average([r['upstream_entropy'][c] for r in selected for c in common]),
            entropy_common_fields=sorted(common),
            cardinality_relative_error=average(collect('upstream_cross_dim','cardinality_err_rate')),
            upstream_flattened_frequency=average(collect('upstream_cross_dim','freq_err_2d')),
            note='Means across five fixed runs; cross-dimensional values inherit upstream two-decimal rounding.'))
    return summary


def storage_costs():
    import numpy as np
    def size(p):return p.stat().st_size
    native=[size(BASE_OUT/f'retained/seed{s}/bank.npz') for s in SEEDS]
    copula=[size(BASE_OUT/f'copula/seed{s}.npz') for s in SEEDS]
    tvae=[size(OUT/f'models/seed{s}/bank.npz') for s in SEEDS]
    summary=sum(size(BASE_OUT/f'summary/{name}') for name in ('metadata.json','cells.npz'))
    # Materialize each sketch closure separately: do not count the combined
    # two-variant research container as if a service needed both variants.
    sketches={};meta=read(BASE_OUT/'sketch/metadata.json')
    for label,suffix in (('sketch','_matrix'),('sketch_upstream','_upstream_matrix')):
        selected={}
        with np.load(BASE_OUT/'sketch/sketches.npz',allow_pickle=False) as data:
            for name in meta['spec']:
                selected[name+'_matrix']=data[name+suffix];selected[name+'_vocab']=data[name+'_vocab']
        path=OUT/f'cost_artifacts/{label}.npz';path.parent.mkdir(parents=True,exist_ok=True)
        np.savez_compressed(path,**selected)
        metadata=OUT/f'cost_artifacts/{label}.json'
        write(metadata,dict(spec=meta['spec'],rows=100000,variant=label,npz_sha256=sha(path)))
        sketches[label]=size(path)+size(metadata)
    native_models=[]
    for s in SEEDS:
        completed=read(BASE_OUT/f'retained/seed{s}/completed.json');bundle=ROOT/completed['bundle']
        manifest=read(bundle/'manifest.json')
        native_models.append(sum(size(bundle/n) for n in manifest['files'])+size(bundle/'manifest.json'))
    avg=lambda values:sum(values)/len(values)
    generator_models=dict(off=avg(native_models),**{'simple@0.75':avg(native_models),
        'guard@0.75':sum(native_models),'hybrid':sum(native_models)},
        GaussianCopula=size(BASE_OUT/'copula/model.pkl')+size(BASE_OUT/'copula/sdv_metadata.json'),
        **{'TVAE-UniformPorts':avg([sum(size(OUT/f'models/seed{s}/{n}') for n in ('model.pkl','metadata.json')) for s in SEEDS])})
    retained={'off':avg(native),'simple@0.75':avg(native),'guard@0.75':sum(native),
        'hybrid':sum(native)+summary,'summary':summary,'GaussianCopula':avg(copula),
        'TVAE-UniformPorts':avg(tvae),**sketches}
    return [dict(method=m,retained_serving_bytes=retained[m],optional_generator_artifact_bytes=generator_models.get(m,0),
        note=('Five peer banks required; generator artifacts optional for fixed-bank service' if m in ('guard@0.75','hybrid')
              else 'Single service bank; mean across runs where applicable. Sketch vocabularies included.')) for m in PRIMARY]


def run():
    import numpy as np
    import pandas as pd
    p=read(DEFS/'protocol.json');verify(p)
    target=OUT/'completion_audit.json'
    if target.exists():
        for name,expected in read(target)['result_files'].items():
            if sha(ROOT/name)!=expected:raise ValueError('Audited result changed')
        return read(target)
    workload=read(BASE_DEFS/'queries.json');indexed={q['id']:q for q in workload}
    truths=read(BASE_OUT/'offline_labels/truth.json')['truths']
    original_rows=read(BASE_OUT/'evaluation/graded.json')['rows']
    tvae_rows=read(OUT/'evaluation/graded.json')['rows'];all_rows=original_rows+tvae_rows
    # Independently check every truth and all five complete TVAE point vectors.
    archive=ROOT/p['archive']['path']
    if sha(archive)!=p['archive']['sha256']:raise ValueError('Archive changed before independent audit')
    from app.paper_stats import COLUMNS
    raw=pd.read_csv(archive)[list(COLUMNS)].to_numpy(dtype=np.int64)
    independent=independent_answers(raw,workload)
    for q in workload:
        if not math.isclose(independent[q['id']],truths[q['id']],rel_tol=1e-12,abs_tol=1e-8):
            raise AssertionError('Independent full truth verification failed: '+q['id'])
    predictions=read(OUT/'serving/predictions.json');point_checks=0
    for seed in SEEDS:
        bank=OUT/f'models/seed{seed}/bank.npz';complete=read(OUT/f'models/seed{seed}/completed.json')
        if sha(bank)!=complete['bank_sha256']:raise ValueError('TVAE bank changed before audit')
        values=np.load(bank,allow_pickle=False)['values'];answers=independent_answers(values,workload)
        for item in predictions['rows'][str(seed)]:
            if not math.isclose(answers[item['id']],item['point'],rel_tol=1e-12,abs_tol=1e-8):
                raise AssertionError('Independent TVAE point verification failed')
            point_checks+=1
    flag_checks=independent_flags(all_rows,truths,workload)
    native=read(BASE_OUT/'serving/predictions.json');off_on_checks=0
    for seed,items in native['native'].items():
        for item in items:
            if item['decisions']['off']!=item['point']:raise ValueError('OFF point altered')
            for name,point in item['decisions'].items():
                if name.startswith(('guard@','simple@')) and point is not None and point!=item['point']:
                    raise ValueError('OFF/ON changes generated estimate, not just protection')
            off_on_checks+=1
    held=[r for r in all_rows if r['split']=='evaluation' and r['method'] in PRIMARY]
    eq=[q for q in workload if q['split']=='evaluation'];families=sorted({q['family'] for q in eq})
    # Capability is reported separately. Unsupported answers are neither right
    # nor zero-risk successes, and are absent from matched-capability rankings.
    capabilities={m:families[:] for m in PRIMARY}
    capabilities['summary']=['count','sum']
    capabilities['sketch']=capabilities['sketch_upstream']=['quantile','entropy','frequency']
    combined=[];strata=[]
    base_ci=read(BASE_OUT/'statistics/results.json')['cluster_bootstrap']
    rng=np.random.default_rng(202612029)
    for method in PRIMARY:
        for family in ['ALL']+families:
            rows=[r for r in held if r['method']==method and (family=='ALL' or r['family']==family)]
            result=dict(method=method,family=family,**metric(rows))
            old=next((x for x in base_ci if x['method']==method and x['family']==family),None)
            if old:result.update(coverage_ci95=old['coverage_ci95'],risk_ci95=old['risk_ci95'])
            else:
                groups=sorted({r['group'] for r in rows});counts={g:[0,0,0] for g in groups}
                for r in rows:
                    a=counts[r['group']];a[0]+=1;a[1]+=r['shown'];a[2]+=r['serious']
                matrix=np.asarray([counts[g] for g in groups])
                draws=rng.integers(0,len(groups),(2000,len(groups)));totals=matrix[draws].sum(axis=1)
                risk=np.divide(totals[:,2],totals[:,1],out=np.full(2000,np.nan),where=totals[:,1]>0)
                valid=risk[np.isfinite(risk)]
                result.update(coverage_ci95=np.quantile(totals[:,1]/totals[:,0],[.025,.975]).tolist(),
                              risk_ci95=np.quantile(valid,[.025,.975]).tolist() if len(valid) else None)
            combined.append(result)
            for zero in (True,False):
                selected=[r for r in rows if (r['truth']==0)==zero]
                strata.append(dict(method=method,family=family,truth_is_zero=zero,**metric(selected)))
    costs=storage_costs()
    failures=[]
    for method in PRIMARY:
        for family in families:
            wrong=sorted([r for r in held if r['method']==method and r['family']==family and r['serious']],
                         key=lambda r:r['normalized_error'],reverse=True)
            seen=set()
            for row in wrong:
                if row['id'] in seen:continue
                seen.add(row['id']);failures.append(dict(row,query=indexed[row['id']]))
                if len(seen)==3:break
    seed_stats=[r for r in read(BASE_OUT/'evaluation/metrics.json')['rows']+
                read(OUT/'evaluation/metrics.json')['rows'] if r['split']=='evaluation' and r['method'] in PRIMARY]
    fidelity=(read(BASE_OUT/'evaluation/official_fidelity.json')['results']+
              read(OUT/'evaluation/official_fidelity.json')['results'])
    report=dict(metrics=combined,per_seed=seed_stats,capabilities=capabilities,zero_nonzero_strata=strata,
        official_fidelity_summary=official_summary(fidelity),
        costs=costs,failures=failures,evaluation_queries=len(eq),
        caveats=['One archive, no independent-dataset generalization.',
                 'TVAE is a port-UniformEncoder adaptation, not vanilla one-hot TVAE.',
                 'Gaussian Copula is one deterministic fit with five generation repeats.',
                 'Native and TVAE have five training seeds; repetitions are not independent datasets.',
                 'Models, summaries and sketches retain different information; cost and capability tables are mandatory.',
                 'Original benchmark labels were already scored before this TVAE supplement.',
                 'Official upstream flattened-pair frequency is not joint frequency; entropy unavailable fields are explicit.',
                 'Zero wrong among shown answers is not a population guarantee; no answers has undefined risk.'],**FLAGS)
    write(OUT/'analysis/combined_results.json',report,exclusive=True)
    with (OUT/'analysis/main_metrics.csv').open('x',newline='') as stream:
        fieldnames=['method','family','queries','answered','serious_errors','coverage','risk']
        writer=csv.DictWriter(stream,fieldnames=fieldnames,extrasaction='ignore');writer.writeheader();writer.writerows(combined)
    write(OUT/'analysis/independent_verification.json',dict(truth_values_checked=len(independent),
          tvae_estimates_checked=point_checks,scored_flags_checked=flag_checks,off_on_points_checked=off_on_checks,
          implementation='SQLite + Python sorting, sets, Counter and math; independent of serving statistics',**FLAGS),exclusive=True)
    expected={q['id'] for q in workload}
    # Coverage/capability checks also prove every intended method was executed
    # on the shared workload rather than simply omitting unsupported tasks.
    shared=all({r['id'] for r in all_rows if r['method']==m}==expected for m in PRIMARY)
    fidelity=(read(BASE_OUT/'evaluation/official_fidelity.json')['results']+
              read(OUT/'evaluation/official_fidelity.json')['results'])
    fidelity_complete=all({r['seed'] for r in fidelity if r['method']==method}==set(SEEDS)
                          for method in ('native','GaussianCopula','TVAE-UniformPorts'))
    for m in ('summary','sketch','sketch_upstream'):
        if any(r['shown'] and r['family'] not in capabilities[m] for r in held if r['method']==m):
            raise ValueError('Unsupported task falsely shown as a successful answer')
    trained=all(read(OUT/f'models/seed{s}/completed.json')['epochs']==300 for s in SEEDS)
    native_fresh=all(read(BASE_OUT/f'gpu_measurements/seed{s}.json')['epochs']==200 for s in (48,49))
    criteria=[dict(id=1,passed=shared and fidelity_complete,detail='Same frozen workload and official generator fidelity executed; capability matrix and task-family metrics explicit. No all-method common task intersection is claimed.'),
        dict(id=2,passed=off_on_checks==len(SEEDS)*len(workload),detail='Identical PrvTel samples and accepted point estimates for OFF/ON; summary augmentation separated.'),
        dict(id=3,passed=trained and native_fresh,detail='Five PrvTel seeds incl fresh48/49, five independently fitted TVAE seeds, Copula and two labeled sketch variants.'),
        dict(id=4,passed=bool(costs) and bool(combined),detail='Risk/coverage, supported families, retention/generator costs, zero/nonzero strata and failures saved.'),
        dict(id=5,passed=len(independent)==len(workload) and point_checks==len(SEEDS)*len(workload),detail='Every frozen truth and TVAE point independently checked; every saved serious-error flag recomputed.' )]
    verify(p)
    paths=[OUT/'analysis/combined_results.json',OUT/'analysis/independent_verification.json',
           OUT/'evaluation/completed.json',OUT/'serving/seal.json',OUT/'training_completed.json']
    result=dict(ready_for_draft=all(c['passed'] for c in criteria),criteria=criteria,
        means='Experiments and verification are sufficiently complete to draft; does not certify superiority, venue acceptance, privacy, or generalization.',
        result_files={str(path.relative_to(ROOT)):sha(path) for path in paths},**FLAGS)
    write(target,result,exclusive=True);print(result)
    return result


if __name__=='__main__':run()
