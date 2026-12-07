"""Append-only offline follow-up evaluation; never edits the team's Draft1."""
import argparse
import copy
import hashlib
import itertools
import math
from pathlib import Path
import random
import resource
import shutil
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(ROOT/'external/PrvTel')]
from scripts.paper_followup_common import *


def workload():
    """Public literals, frozen before labels. New conditional queries; same families."""
    from scripts.paper_protocol import queries as original
    source=original();result=[dict(q) for q in source if q['family'] not in ('count','sum')]
    rng=random.Random(2026120302)
    ports=[0,21,22,25,53,67,80,110,123,143,161,389,443,445,465,587,993,995,1433,3306,3389,5060,8080,8443]
    for i in range(240):
        predicates=[dict(column='L4_DST_PORT',operator='eq',value=ports[i%len(ports)] if i<168 else rng.randrange(1024,65536)),
            dict(column='PROTOCOL',operator='eq',value=rng.choice([6,17,1,58])),
            dict(column='FLOW_DURATION_MILLISECONDS',operator='ge',value=rng.randrange(2,997)),
            dict(column='OUT_PKTS',operator='ge',value=rng.choice([0,1,2,3,7,15,31]))]
        if i%3==0:predicates.append(dict(column='IN_PKTS',operator='lt',value=rng.choice([3,7,31,127,511,1001])))
        group='followup:'+hashlib.sha256(str(predicates).encode()).hexdigest()[:20]
        for family in ('count','sum'):
            q=dict(family=family,group=group,predicates=predicates)
            q['id']=hashlib.sha256(str(q).encode()).hexdigest()[:20];result.append(q)
    groups={}
    for q in result:
        family='operational' if q['family'] in ('count','sum') else q['family']
        groups.setdefault(family,set()).add(q['group'])
    split={}
    for family,values in groups.items():
        values=sorted(values,key=lambda v:hashlib.sha256(('followup-20261203:'+v).encode()).digest())
        k=max(1,len(values)//5)
        for i,g in enumerate(values):split[g]='calibration' if i<k else 'development' if i<2*k else 'evaluation'
    result=[dict(q,split=split[q['group']]) for q in result]
    if len(result)!=796 or len({q['id'] for q in result})!=796:raise AssertionError('Duplicate/missing workload')
    return result


def freeze_analysis():
    target=DEFS/'analysis_manifest.json'
    if target.exists():
        saved=read(target)
        from scripts.paper_common import verify as checks
        checks(saved['files']);return saved
    files=[ROOT/'scripts'/n for n in ('paper_followup_analysis.py','paper_followup_serving.py')]
    files += [ROOT/'tests/test_app_paper_followup_analysis.py']
    from scripts.paper_common import verify as checks
    checks(read(DEFS/'protocol.json')['execution_code_sha256'])
    queries=workload();write(DEFS/'queries.json',queries,exclusive=True)
    result=dict(registered_utc=now(),files={str(p.relative_to(ROOT)):sha(p) for p in files},
        queries_sha256=sha(DEFS/'queries.json'),query_count=len(queries),**FLAGS)
    write(target,result,exclusive=True);return result


def bind(cohort):
    import scripts.paper_common as common
    common.OUT=OUT/'cohorts'/cohort;common.DEFS=DEFS/'cohorts'/cohort;common.SEEDS=SEEDS
    return common.OUT,common.DEFS


def copy_file(source,destination):
    destination.parent.mkdir(parents=True,exist_ok=True)
    if destination.exists():
        if sha(source)!=sha(destination):raise ValueError('Existing retained file differs')
    else:shutil.copyfile(source,destination)


def job_bank(family,cohort,seed):
    for j in planned_jobs():
        if j['family']==family and j['cohort']==cohort and j['seed']==seed and not j.get('profile'):
            completion=read(OUT/'jobs'/j['id']/'completed.json')['result']
            path=ROOT/completion['bank']
            if sha(path)!=completion['bank_sha256']:raise ValueError('Training bank changed')
            return path,ROOT/completion['model']
    raise KeyError((family,cohort,seed))


def inputs(cohort):
    import numpy as np
    from scripts.paper_baselines import source,sketches
    from scripts.build_grid_synopsis import build,public_cuts
    destination,defs=bind(cohort);destination.mkdir(parents=True,exist_ok=True)
    archive=dataset_for(cohort)
    p=copy.deepcopy(read(BASE_DEFS/'protocol.json'))
    p.update(version='followup-cohort-v1',archive=archive,seeds=SEEDS,
        scope='Supplemental single-trace source-row-disjoint and scale study; no privacy guarantee',
        query_count=796,queries_sha256=sha(DEFS/'queries.json'),
        retained=dict(batches=5,rows_per_batch=archive['rows']//5,total_rows=archive['rows'],latent_seed_base=202612020))
    p['protection']['peers']='Two other fixed training seeds, no best model selection'
    copy_file(DEFS/'queries.json',defs/'queries.json')
    if not (defs/'protocol.json').exists():write(defs/'protocol.json',p,exclusive=True)
    elif read(defs/'protocol.json')!=p:raise ValueError('Cohort protocol changed')
    old=cohort in ('reference100k','label100k')
    for seed in SEEDS:
        native=BASE/f'retained/seed{seed}/bank.npz' if old else job_bank('native',cohort,seed)[0]
        tvae=TVAE/f'models/seed{seed}/bank.npz' if cohort=='reference100k' else job_bank('tvae',cohort,seed)[0]
        copy_file(native,destination/f'retained/seed{seed}/bank.npz')
        copy_file(tvae,destination/f'tvae/seed{seed}/bank.npz')
    if old:
        for kind,names in {'summary':['metadata.json','cells.npz'],'sketch':['metadata.json','sketches.npz'],
                           'copula':['model.pkl','sdv_metadata.json']+[f'seed{s}.npz' for s in SEEDS]}.items():
            for name in names:copy_file(BASE/kind/name,destination/kind/name)
    else:
        frame=source(p)
        if not (destination/'summary/metadata.json').exists():build(frame,public_cuts('medium'),destination/'summary',archive['sha256'])
        if not (destination/'sketch/metadata.json').exists():sketches(frame,destination/'sketch')
        if not (destination/'copula/completed.json').exists():
            from sdv.metadata import SingleTableMetadata
            from sdv.single_table import GaussianCopulaSynthesizer
            meta=SingleTableMetadata();meta.detect_from_dataframe(frame)
            if meta.primary_key is not None:meta.remove_primary_key()
            from app.paper_stats import COLUMNS
            for c in COLUMNS:meta.update_column(column_name=c,sdtype='categorical' if c in COLUMNS[:3] else 'numerical')
            np.random.seed(202612025);random.seed(202612025);began=time.monotonic()
            synth=GaussianCopulaSynthesizer(meta,default_distribution='beta',enforce_min_max_values=True,enforce_rounding=True)
            synth.fit(frame);root=destination/'copula';root.mkdir(parents=True,exist_ok=True)
            synth.save(filepath=str(root/'model.pkl'));meta.save_to_json(filepath=str(root/'sdv_metadata.json'))
            for seed in SEEDS:
                synth._set_random_state(seed+202612020);sample=synth.sample(num_rows=archive['rows'],batch_size=20000)
                values=sample[list(COLUMNS)].to_numpy(dtype=float)
                if not np.isfinite(values).all() or np.any(values<0) or np.any(values>=2**63):raise ValueError('Invalid Copula generation')
                np.savez_compressed(root/f'seed{seed}.npz',values=np.rint(values).astype('int64'))
            write(root/'completed.json',dict(rows=archive['rows'],seeds=SEEDS,seconds=time.monotonic()-began,
                note='One deterministic fit, three generation repeats; not three training seeds',**FLAGS),exclusive=True)
    retained={str(f.relative_to(ROOT)):sha(f) for folder in ('retained','tvae','copula','summary','sketch')
              for f in (destination/folder).rglob('*') if f.is_file()}
    write(destination/'stage7/completed.json',dict(retained_files=retained,**FLAGS),exclusive=True)
    return destination,defs


def fidelity(values,raw,method,seed):
    import pandas as pd
    from app.paper_stats import COLUMNS
    from scripts.paper_upstream import evaluator
    from scripts.paper_evaluate import automatic_bins_safe,finite
    generated=pd.DataFrame(values,columns=COLUMNS)
    if len(generated)!=len(raw):raise ValueError('Fidelity row budget mismatch')
    up=evaluator();safe=[c for c in COLUMNS if all(x[c].nunique()<=10 or automatic_bins_safe(x[c].to_numpy()) for x in (raw,generated))]
    ent=up.calculate_entropy_difference(raw[safe],generated[safe]) if safe else pd.Series(dtype=float)
    return finite(dict(method=method,seed=seed,original_rows=len(raw),synthetic_rows=len(generated),
        upstream_entropy=ent.to_dict(),entropy_unavailable=[c for c in COLUMNS if c not in safe],
        upstream_ks=up.calculate_ks_test(raw,generated).to_dict(),
        upstream_mean_cdf_distance=up.calculate_mean_quantile_error(raw,generated).to_dict(),
        upstream_cross_dim=up.calculate_cross_dim_metrics(raw,generated).to_dict()))


def check_answers(actual,expected,where):
    if set(actual)!=set(expected):raise ValueError('Answer IDs differ: '+where)
    for key,value in actual.items():
        if not math.isclose(value,expected[key],rel_tol=1e-12,abs_tol=1e-8):raise ValueError('Independent mismatch: '+where+':'+key)


def bootstrap(rows,queries,reps=2000):
    """Paired predicate-group bootstrap, conditional on this single archive."""
    import numpy as np
    methods=sorted({r['method'] for r in rows});result=[];paired=[]
    rng=np.random.default_rng(2026120309)
    for family in ['ALL']+sorted({r['family'] for r in rows}):
        groups=sorted({r['group'] for r in rows if family=='ALL' or r['family']==family})
        draws=rng.integers(0,len(groups),(reps,len(groups)));risks={}
        for method in methods:
            counts={g:[0,0,0] for g in groups}
            for r in rows:
                if r['method']==method and r['group'] in counts and (family=='ALL' or r['family']==family):
                    a=counts[r['group']];a[0]+=1;a[1]+=r['shown'];a[2]+=r['serious']
            sums=np.asarray([counts[g] for g in groups])[draws].sum(axis=1)
            risk=np.divide(sums[:,2],sums[:,1],out=np.full(reps,np.nan),where=sums[:,1]>0)
            coverage=sums[:,1]/np.maximum(sums[:,0],1);valid=risk[np.isfinite(risk)];risks[method]=risk
            result.append(dict(method=method,family=family,
                coverage_ci95=np.quantile(coverage,[.025,.975]).tolist(),
                risk_ci95=np.quantile(valid,[.025,.975]).tolist() if len(valid) else None,
                valid_replicates=len(valid)))
        for method in ('guard@0.75','simple@0.75','hybrid'):
            if method in risks and 'off' in risks:
                delta=risks[method]-risks['off'];delta=delta[np.isfinite(delta)]
                paired.append(dict(method=method,reference='off',family=family,
                    risk_change_ci95=np.quantile(delta,[.025,.975]).tolist() if len(delta) else None,valid_replicates=len(delta)))
    return dict(cluster_bootstrap=result,paired_risk_changes=paired,
                note='Paired predicate groups; seeds are not independent datasets; conditional one-trace intervals')


def evaluate(cohort):
    import numpy as np
    from app.paper_stats import COLUMNS,Table,serious,tolerance
    from scripts.paper_baselines import source
    from scripts.paper_completion_audit import independent_answers
    destination=OUT/'cohorts'/cohort;defs=DEFS/'cohorts'/cohort
    if (destination/'completed.json').exists():return read(destination/'completed.json')
    destination,defs=inputs(cohort)
    variant='TVAE-LabelPorts' if cohort=='label100k' else 'TVAE-UniformPorts'
    began=time.monotonic()
    subprocess.run([BASELINE_PYTHON,'-B','scripts/paper_followup_serving.py','--cohort',cohort,'--variant',variant],
                   cwd=ROOT,env=CPU_ENV,check=True)
    serving_seconds=time.monotonic()-began
    # Both seals are checked before the first construction of this cohort's labels.
    tvpath=destination/'serving/tvae_predictions.json';tvseal=read(destination/'serving/tvae_seal.json')
    if sha(tvpath)!=tvseal['predictions_sha256'] or sha(defs/'protocol.json')!=tvseal['protocol_sha256']:
        raise ValueError('TVAE seal mismatch')
    bind(cohort)
    import scripts.paper_evaluate as grading
    grading.OUT=destination;grading.DEFS=defs;grading.SEEDS=SEEDS
    grading.score()
    q=read(defs/'queries.json');byid={x['id']:x for x in q};p=read(defs/'protocol.json')
    truths=read(destination/'offline_labels/truth.json')['truths'];raw=source(p)
    check_answers(truths,independent_answers(raw[list(COLUMNS)].to_numpy(),q),'raw truth')
    native_predictions=read(destination/'serving/predictions.json')
    for seed in SEEDS:
        for key,folder in (('native','retained'),('copula','copula')):
            path=destination/(f'retained/seed{seed}/bank.npz' if folder=='retained' else f'copula/seed{seed}.npz')
            bank=np.load(path,allow_pickle=False)['values']
            answers={x['id']:x['point'] for x in native_predictions[key][str(seed)]}
            check_answers(answers,independent_answers(bank,q),f'{key} seed{seed}')
    intervals=0
    for item in native_predictions['summary']:
        if item['interval'] is None:continue
        lower,upper=item['interval'];truth=truths[item['id']]
        if not lower<=truth<=upper:raise ValueError('Summary interval misses truth')
        if item['point'] is not None and serious(byid[item['id']],item['point'],truth):
            raise ValueError('Accepted summary point exceeds the error limit')
        intervals+=1
    combined=list(read(destination/'evaluation/graded.json')['rows']);tv=read(tvpath);tvrows=[];fidelities=[]
    checked_estimates=0
    for seed in SEEDS:
        values=np.load(destination/f'tvae/seed{seed}/bank.npz',allow_pickle=False)['values']
        answers={x['id']:x['point'] for x in tv['predictions'][str(seed)]}
        check_answers(answers,independent_answers(values,q),f'TVAE seed{seed}');checked_estimates+=len(answers)
        for key,point in answers.items():
            query=byid[key];truth=truths[key]
            tvrows.append(dict(method=variant,seed=seed,id=key,family=query['family'],group=query['group'],split=query['split'],
                estimate=point,truth=truth,shown=True,serious=serious(query,point,truth),normalized_error=abs(point-truth)/tolerance(query,truth)))
        fidelities.append(fidelity(values,raw,variant,seed))
    combined+=tvrows
    # Independent arithmetic validates EVERY stored method's flags, not just TVAE.
    floors=p['serious_error']['floors']
    for r in combined:
        scale=max(.5*abs(r['truth']),floors[r['family']]);expected=abs(r['estimate']-r['truth'])>scale if r['shown'] else False
        if r['serious']!=expected:raise ValueError('Independent serious-error mismatch')
    write(destination/'evaluation/combined_graded.json',dict(rows=combined,**FLAGS),exclusive=True)
    evaluation=[r for r in combined if r['split']=='evaluation'];reports=[]
    for method in sorted({r['method'] for r in evaluation}):
        for seed in sorted({r['seed'] for r in evaluation if r['method']==method},key=lambda s:-1 if s is None else s):
            selected=[r for r in evaluation if r['method']==method and r['seed']==seed]
            for family in ['ALL']+sorted({r['family'] for r in selected}):
                part=selected if family=='ALL' else [r for r in selected if r['family']==family]
                reports.append(dict(method=method,seed=seed,family=family,**grading.metrics(part)))
    write(destination/'evaluation/combined_metrics.json',dict(rows=reports,**FLAGS),exclusive=True)
    grading.official_fidelity();grading.statistics()
    write(destination/'evaluation/tvae_fidelity.json',dict(results=fidelities,**FLAGS),exclusive=True)
    write(destination/'statistics/combined_bootstrap.json',bootstrap(evaluation,q),exclusive=True)
    # Cross-seed risk/coverage spread, kept separate from query-group uncertainty.
    spreads=[]
    for method in sorted({r['method'] for r in reports}):
        selected=[r for r in reports if r['method']==method and r['family']=='ALL']
        risks=[r['risk'] for r in selected if r['risk'] is not None]
        spreads.append(dict(method=method,seeds=[r['seed'] for r in selected],
            coverage_mean=float(np.mean([r['coverage'] for r in selected])),
            risk_mean=float(np.mean(risks)) if risks else None,
            risk_min=min(risks) if risks else None,risk_max=max(risks) if risks else None))
    secondary_cpu(cohort,evaluation,q,truths,variant)
    result=dict(status='completed',cohort=cohort,rows=len(raw),queries=len(q),seeds=SEEDS,
        source_row_scope='same original archive, already explored' if cohort in ('reference100k','label100k') else 'same trace, rows disjoint from original paper100k',
        independent_truth_checks=len(truths),independent_tvae_estimates=checked_estimates,
        independent_native_copula_estimates=len(q)*len(SEEDS)*2,summary_intervals_checked=intervals,
        independently_checked_error_flags=len(combined),serving_seconds=serving_seconds,
        peak_analysis_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        seed_spread=spreads,completed_utc=now(),**FLAGS)
    write(destination/'completed.json',result,exclusive=True);return result


def secondary_cpu(cohort,rows,queries,truths,variant):
    import numpy as np
    from app.paper_stats import Table,serious
    from scripts.paper_evaluate import metrics
    destination=OUT/'cohorts'/cohort;p=read(DEFS/'cohorts'/cohort/'protocol.json')
    # Sensitivity includes TVAE and distinguishes supported families/zero answers.
    results=[]
    for tau in (.1,.25,.5,1.):
        for method in sorted({r['method'] for r in rows}):
            for stratum in ('ALL','zero','nonzero'):
                selected=[dict(r,serious=abs(r['estimate']-r['truth'])>max(tau*abs(r['truth']),p['serious_error']['floors'][r['family']]) if r['shown'] else False)
                    for r in rows if r['method']==method and (stratum=='ALL' or (r['truth']==0)==(stratum=='zero'))]
                results.append(dict(tau=tau,method=method,stratum=stratum,**metrics(selected)))
    write(destination/'statistics/sensitivity_zero_strata.json',dict(rows=results,**FLAGS),exclusive=True)
    # COUNT/SUM only: avoid conflating smaller retained samples and cardinality bias.
    selected=[q for q in queries if q['split']=='evaluation' and q['family'] in ('count','sum')]
    budget=[];timings=[]
    for method,folder in [('PrvTel','retained'),(variant,'tvae'),('GaussianCopula','copula')]:
        for seed in SEEDS:
            path=destination/(f'{folder}/seed{seed}.npz' if folder=='copula' else f'{folder}/seed{seed}/bank.npz')
            values=np.load(path,allow_pickle=False)['values'];rng=np.random.default_rng(2026120310+seed)
            permutation=rng.permutation(len(values))
            for fraction in (.1,.2,.5,1.):
                count=int(len(values)*fraction);sub=values[permutation[:count]];table=Table(sub,p['archive']['rows']);items=[]
                begin=time.monotonic();times=[]
                for query in selected:
                    t=time.perf_counter();point=table.evaluate(query)[0];times.append(time.perf_counter()-t)
                    truth=truths[query['id']]
                    items.append(dict(shown=True,serious=serious(query,point,truth),normalized_error=abs(point-truth)/max(.5*abs(truth),p['serious_error']['floors'][query['family']])))
                budget.append(dict(method=method,seed=seed,retained_rows=count,fraction=fraction,
                    seconds=time.monotonic()-begin,**metrics(items)))
                timings.append(dict(method=method,seed=seed,fraction=fraction,median_ms=float(np.median(times)*1000),
                    p95_ms=float(np.quantile(times,.95)*1000),retained_file_bytes=path.stat().st_size,
                    estimated_dense_subset_bytes=sub.nbytes,cache_note='Warm in-process table query timing; not end-to-end chat latency'))
    write(destination/'statistics/retained_row_budget.json',dict(scope='Unprotected COUNT/SUM sample-budget diagnostic, fixed models, no policy refit',rows=budget,**FLAGS),exclusive=True)
    file_costs={folder:sum(f.stat().st_size for f in (destination/folder).rglob('*') if f.is_file())
                for folder in ('retained','tvae','copula','summary','sketch')}
    model_costs={}
    for family in ('native','tvae'):
        if cohort=='reference100k':
            dirs=[(ROOT/f'runs/team_seed_stability_2026-11-21/100k/models/seed{s}') if family=='native' else TVAE/f'models/seed{s}' for s in SEEDS]
        elif cohort=='label100k' and family=='native':
            dirs=[ROOT/f'runs/team_seed_stability_2026-11-21/100k/models/seed{s}' for s in SEEDS]
        else:dirs=[job_bank(family,cohort,s)[1] for s in SEEDS]
        model_costs[family]=[sum((d/n).stat().st_size for n in (['model.pkl','metadata.json'] if family=='tvae' else list(read(d/'manifest.json')['files']))) for d in dirs]
    write(destination/'statistics/cost_runtime.json',dict(retained_folder_bytes=file_costs,
        generator_bundle_bytes_by_seed=model_costs,table_query_timings=timings,
        caveat='Retained folders are cohorts of three seeds; sketch folder contains both variants sharing vocabularies; Copula folder includes its optional generator. Do not equate folder totals to per-method serving cost.',**FLAGS),exclusive=True)


def corr_extension():
    destination=OUT/'correlation/results.json'
    if destination.exists():return
    import scripts.paper_corr_ablation as impl
    impl.OUT=OUT;impl.SEEDS=[48,49];impl.evaluate()
    new=read(destination);old=read(EXTRA/'correlation/results.json')
    write(OUT/'correlation/five_seed_results.json',dict(status='completed',seeds=[42,43,44,48,49],
        ablation=old['ablation']+new['ablation'],matched_baseline=old['matched_baseline']+new['matched_baseline'],
        note='Component-only paired fidelity ablation. Not an independent vanilla VAE; no Gate or final-policy promotion.',**FLAGS),exclusive=True)


def deterministic_check():
    import numpy as np
    from app.native_bundle import NativeBundleGenerator
    from sdv.single_table import TVAESynthesizer
    native=job_bank('native','disjoint100k',42)[1];tvae=job_bank('tvae','disjoint100k',42)[1]
    generator=NativeBundleGenerator(native,sha(native/'manifest.json'))
    a=generator.sample(731,1000);b=generator.sample(731,1000)
    if a!=b:raise ValueError('Native same-seed generation is not deterministic')
    synth=TVAESynthesizer.load(filepath=str(tvae/'model.pkl'))
    synth._set_random_state(731);a=synth.sample(num_rows=1000)
    synth._set_random_state(731);b=synth.sample(num_rows=1000)
    if not np.array_equal(a.to_numpy(),b.to_numpy()):raise ValueError('TVAE same-seed generation is not deterministic')
    write(OUT/'generation_repeatability.json',dict(status='completed',rows=1000,native=True,tvae=True,
        scope='Same saved model and same latent seed; not a claim of bitwise reproducible full training',**FLAGS),exclusive=True)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--phase',choices=['A','B']);parser.add_argument('--freeze-only',action='store_true')
    args=parser.parse_args();freeze_analysis()
    if args.freeze_only:return
    if not args.phase:parser.error('--phase or --freeze-only required')
    p=read(DEFS/'protocol.json');verify(p)
    if args.phase=='B' and not (OUT/'phase_A_completed.json').exists():raise RuntimeError('A evaluation barrier not passed')
    for job in p['jobs']:
        if job['phase']==args.phase and not (OUT/'jobs'/job['id']/'completed.json').exists():raise RuntimeError('Training incomplete: '+job['id'])
    cohorts=['disjoint100k','reference100k'] if args.phase=='A' else ['label100k','disjoint50k','disjoint200k']
    results=[]
    for cohort in cohorts:
        # A separate process avoids mutable module-global rebinding crossing cohorts.
        subprocess.run([BASELINE_PYTHON,'-B','-c',
            'from scripts.paper_followup_analysis import evaluate; evaluate('+repr(cohort)+')'],cwd=ROOT,env=CPU_ENV,check=True)
        results.append(read(OUT/'cohorts'/cohort/'completed.json'))
    if args.phase=='A':corr_extension();deterministic_check()
    verify(p);freeze_analysis()
    write(OUT/f'phase_{args.phase}_completed.json',dict(status='completed',phase=args.phase,cohorts=results,
        protocol_sha256=sha(DEFS/'protocol.json'),analysis_manifest_sha256=sha(DEFS/'analysis_manifest.json'),utc=now(),**FLAGS),exclusive=True)


if __name__=='__main__':main()
