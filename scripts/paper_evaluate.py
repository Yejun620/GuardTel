"""Offline scoring AFTER a hash-sealed retained-only serving run."""
import csv
import math
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
import numpy as np
import pandas as pd
from app.paper_stats import Table,COLUMNS,serious,tolerance
from scripts.paper_common import OUT,DEFS,FLAGS,SEEDS,read,write,sha
from scripts.paper_upstream import evaluator


def finite(value):
    if isinstance(value,(np.integer,)): return int(value)
    if isinstance(value,(float,np.floating)):return float(value) if math.isfinite(value) else None
    if isinstance(value,dict):return {str(k):finite(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [finite(v) for v in value]
    return value


def metrics(rows):
    shown=[r for r in rows if r['shown']]
    errors=sum(r['serious'] for r in shown)
    return dict(queries=len(rows),answered=len(shown),serious_errors=errors,
        coverage=len(shown)/len(rows) if rows else None,
        risk=errors/len(shown) if shown else None,
        mean_normalized_error=float(np.mean([r['normalized_error'] for r in shown])) if shown else None)


def score():
    p=read(DEFS/'protocol.json');seal=read(OUT/'serving/seal.json')
    path=OUT/'serving/predictions.json'
    if sha(path)!=seal['predictions_sha256'] or sha(DEFS/'protocol.json')!=seal['protocol_sha256']:
        raise ValueError('Serving seal mismatch')
    predictions=read(path);queries=read(DEFS/'queries.json')
    # This is the first construction of new query labels. It cannot feed back
    # into the already sealed serving process or its calibration cutoffs.
    from scripts.paper_baselines import source
    raw=source(p);table=Table(raw[list(COLUMNS)].to_numpy(),len(raw))
    truths={q['id']:table.evaluate(q)[0] for q in queries}
    write(OUT/'offline_labels/truth.json',dict(truths=truths,after_serving_sha256=sha(path)),exclusive=True)
    indexed={q['id']:q for q in queries};graded=[]
    def append(method,seed,item,estimate):
        q=indexed[item['id']];truth=truths[q['id']]
        shown=estimate is not None
        graded.append(dict(method=method,seed=seed,id=q['id'],family=q['family'],group=q['group'],
            split=q['split'],estimate=estimate,truth=truth,shown=shown,
            serious=serious(q,estimate,truth) if shown else False,
            normalized_error=abs(estimate-truth)/tolerance(q,truth) if shown else None))
    for seed,items in predictions['native'].items():
        for item in items:
            for method,estimate in item['decisions'].items():append(method,int(seed),item,estimate)
    for seed,items in predictions['copula'].items():
        for item in items:append('GaussianCopula',int(seed),item,item['point'])
    for kind in ('summary','sketch','sketch_upstream'):
        for item in predictions[kind]:append(kind,None,item,item['point'])
    report=[]
    for method in sorted({r['method'] for r in graded}):
        seeds=sorted({r['seed'] for r in graded if r['method']==method},key=lambda x:-1 if x is None else x)
        for seed in seeds:
            for split in ('calibration','development','evaluation'):
                selected=[r for r in graded if r['method']==method and r['seed']==seed and r['split']==split]
                for family in ['ALL']+sorted({r['family'] for r in selected}):
                    part=selected if family=='ALL' else [r for r in selected if r['family']==family]
                    report.append(dict(method=method,seed=seed,split=split,family=family,**metrics(part)))
    write(OUT/'evaluation/graded.json',dict(rows=graded,source_predictions_sha256=sha(path),**FLAGS),exclusive=True)
    write(OUT/'evaluation/metrics.json',dict(rows=report,**FLAGS),exclusive=True)
    with (OUT/'evaluation/metrics.csv').open('x',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(report[0]));writer.writeheader();writer.writerows(report)
    return dict(status='completed',graded_rows=len(graded),queries=len(queries),
                serving_sha256=sha(path),truth_sha256=sha(OUT/'offline_labels/truth.json'),**FLAGS)


def automatic_bins_safe(values,maximum=1000000):
    # NumPy auto = max(Sturges, Freedman-Diaconis bin counts). Compute only
    # the width first; allocating bin edges on a heavy tail could exhaust RAM.
    values=np.asarray(values);lo,hi=float(values.min()),float(values.max())
    if lo==hi:return True
    q25,q75=np.percentile(values,[25,75])
    fd=2*(q75-q25)*len(values)**(-1/3)
    sturges=(hi-lo)/(np.log2(len(values))+1)
    width=min(fd,sturges) if fd>0 else sturges
    return bool(width>0 and (hi-lo)/width<=maximum)


def official_fidelity():
    p=read(DEFS/'protocol.json')
    from scripts.paper_baselines import source
    original=source(p);upstream=evaluator();result=[]
    for kind in ('native','GaussianCopula'):
        for seed in SEEDS:
            path=OUT/(f'retained/seed{seed}/bank.npz' if kind=='native' else f'copula/seed{seed}.npz')
            values=np.load(path,allow_pickle=False)['values']
            generated=pd.DataFrame(values,columns=COLUMNS)
            safe=[c for c in COLUMNS if all(x[c].nunique()<=10 or automatic_bins_safe(x[c].to_numpy())
                                          for x in (original,generated))]
            entropy=upstream.calculate_entropy_difference(original[safe],generated[safe]) if safe else pd.Series(dtype=float)
            ks=upstream.calculate_ks_test(original,generated)
            mean=upstream.calculate_mean_quantile_error(original,generated)
            cross=upstream.calculate_cross_dim_metrics(original,generated)
            result.append(finite(dict(method=kind,seed=seed,original_rows=len(original),synthetic_rows=len(generated),
                upstream_entropy=entropy.to_dict(),entropy_unavailable=[c for c in COLUMNS if c not in safe],
                upstream_ks=ks.to_dict(),upstream_mean_cdf_distance=mean.to_dict(),
                upstream_cross_dim=cross.to_dict(),
                caveats=['Upstream cross-dimension frequency flattens pairs; it is not joint-frequency distance.',
                         'Upstream cross-dimension routine rounds to two decimal places.',
                         'GuardTel abstention cannot alter whole-table fidelity. See selective metrics separately.'])))
            write(OUT/'evaluation/fidelity_progress.json',dict(method=kind,seed=seed))
    write(OUT/'evaluation/official_fidelity.json',dict(results=result,**FLAGS),exclusive=True)
    return result


def independent_check(queries,truths,raw):
    """A different implementation for labels: pandas operations, not Table."""
    from app.paper_stats import BIN_STARTS
    checks=[]
    for family in sorted({q['family'] for q in queries}):
        selected=sorted([q for q in queries if q['family']==family],key=lambda q:q['id'])[:12]
        for q in selected:
            if family in ('count','sum'):
                frame=raw
                for a in q['predicates']:
                    c,v=a['column'],a['value']
                    if a['operator']=='eq':frame=frame.loc[frame[c]==v]
                    elif a['operator']=='ge':frame=frame.loc[frame[c]>=v]
                    else:frame=frame.loc[frame[c]<v]
                value=float(len(frame) if family=='count' else sum(map(int,frame['IN_BYTES'])))
            elif family=='quantile':value=float(raw[q['fields'][0]].quantile(q['q'],interpolation='linear'))
            elif family=='cardinality':value=float(len(raw[q['fields']].drop_duplicates()))
            elif family=='entropy':
                c=q['fields'][0];edges=BIN_STARTS[c]+[float('inf')]
                counts=pd.cut(raw[c],bins=edges,right=False).value_counts(sort=False)
                prob=counts[counts>0]/len(raw);value=float(-(prob*np.log(prob)).sum())
            else:
                mask=pd.Series(True,index=raw.index)
                for c,b in zip(q['fields'],q['bins']):
                    edges=BIN_STARTS[c];lower=edges[b];upper=edges[b+1] if b+1<len(edges) else float('inf')
                    mask&=(raw[c]>=lower)&(raw[c]<upper)
                value=float(mask.mean())
            if not math.isclose(value,truths[q['id']],rel_tol=1e-12,abs_tol=1e-8):
                raise AssertionError('Independent label check failed: '+q['id'])
            checks.append(q['id'])
    return checks


def matched_selection(items,queries,k,score):
    """Ranks retained-only features. Never consumes labels/estimates of truth."""
    allowed={q['id'] for q in queries}
    candidates=[r for r in items if r['id'] in allowed and r['evidence']['support']>0]
    return [r['id'] for r in sorted(candidates,key=lambda r:(r['evidence'][score],r['id']))[:k]]


def statistics():
    p=read(DEFS/'protocol.json');queries=read(DEFS/'queries.json');indexed={q['id']:q for q in queries}
    seal=read(OUT/'serving/seal.json')
    if sha(OUT/'serving/predictions.json')!=seal['predictions_sha256']:raise ValueError('Serving predictions changed')
    predictions=read(OUT/'serving/predictions.json');rows=read(OUT/'evaluation/graded.json')['rows']
    rows=[r for r in rows if r['split']=='evaluation']
    truth=read(OUT/'offline_labels/truth.json')['truths']
    from scripts.paper_baselines import source
    checks=independent_check(queries,truth,source(p))
    sensitivity=[]
    for tau in p['serious_error']['sensitivity_tau_rel']:
        for method in sorted({r['method'] for r in rows}):
            for family in ['ALL']+sorted({r['family'] for r in rows}):
                selected=[dict(r,serious=serious(indexed[r['id']],r['estimate'],r['truth'],tau) if r['shown'] else False)
                          for r in rows if r['method']==method and (family=='ALL' or r['family']==family)]
                sensitivity.append(dict(tau_rel=tau,method=method,family=family,**metrics(selected)))
    matched=[]
    eq=[q for q in queries if q['split']=='evaluation']
    for seed in SEEDS:
        items=predictions['native'][str(seed)];byid={r['id']:r for r in items}
        for family in ['ALL']+sorted({q['family'] for q in eq}):
            qs=eq if family=='ALL' else [q for q in eq if q['family']==family]
            ids=[q['id'] for q in qs if byid[q['id']]['decisions']['guard@0.75'] is not None]
            for method,selected in [('GuardTel',ids),('simple rank',matched_selection(items,qs,len(ids),'simple_score'))]:
                wrong=sum(serious(indexed[i],byid[i]['point'],truth[i]) for i in selected)
                matched.append(dict(seed=seed,family=family,method=method,answered=len(selected),
                    queries=len(qs),coverage=len(selected)/len(qs),risk=wrong/len(selected) if selected else None,
                    note='Diagnostic matched coverage; rankings use sealed retained-only features, no labels'))
    rng=np.random.default_rng(p['statistics']['bootstrap_seed']);bootstrap=[]
    primary={'off','guard@0.75','simple@0.75','hybrid','summary','sketch','sketch_upstream','GaussianCopula'}
    boot_indices={}
    for family in ['ALL']+sorted({q['family'] for q in eq}):
        family_groups=sorted({q['group'] for q in eq if family=='ALL' or q['family']==family})
        draws=rng.integers(0,len(family_groups),(p['statistics']['bootstrap_replicates'],len(family_groups)))
        boot_indices[family]=(family_groups,draws)
        for method in sorted(primary):
            subset=[r for r in rows if r['method']==method and (family=='ALL' or r['family']==family)]
            counts={g:[0,0,0] for g in family_groups}
            for r in subset:
                a=counts[r['group']];a[0]+=1;a[1]+=r['shown'];a[2]+=r['serious']
            matrix=np.asarray([counts[g] for g in family_groups]);sums=matrix[draws].sum(axis=1)
            coverage=sums[:,1]/np.maximum(sums[:,0],1)
            risk=np.divide(sums[:,2],sums[:,1],out=np.full(len(sums),np.nan),where=sums[:,1]>0)
            valid=risk[np.isfinite(risk)]
            bootstrap.append(dict(method=method,family=family,**metrics(subset),
                coverage_ci95=np.quantile(coverage,[.025,.975]).tolist(),
                risk_ci95=np.quantile(valid,[.025,.975]).tolist() if len(valid) else None,
                valid_risk_bootstrap_replicates=len(valid),groups=len(family_groups),
                note='Cluster bootstrap on one archive; not a population-level or independent-dataset confidence claim'))
    # Paired change against the same underlying model and same query groups.
    paired=[]
    for family,(groups,draws) in boot_indices.items():
        arrays={}
        for method in ('off','guard@0.75','simple@0.75','hybrid'):
            counts={g:[0,0] for g in groups}
            for r in rows:
                if r['method']==method and r['group'] in counts and (family=='ALL' or r['family']==family):
                    counts[r['group']][0]+=r['shown'];counts[r['group']][1]+=r['serious']
            sums=np.asarray([counts[g] for g in groups])[draws].sum(axis=1)
            arrays[method]=np.divide(sums[:,1],sums[:,0],out=np.full(len(sums),np.nan),where=sums[:,0]>0)
        for method in ('guard@0.75','simple@0.75','hybrid'):
            delta=arrays[method]-arrays['off'];delta=delta[np.isfinite(delta)]
            paired.append(dict(family=family,comparison=method+' minus off',
                risk_change_ci95=np.quantile(delta,[.025,.975]).tolist() if len(delta) else None,
                valid_replicates=len(delta)))
    # Stable macro results avoid hiding failure on one statistic family.
    macro=[]
    for method in sorted(primary):
        families=[r for r in bootstrap if r['method']==method and r['family']!='ALL']
        risks=[r['risk'] for r in families if r['risk'] is not None]
        macro.append(dict(method=method,macro_coverage=float(np.mean([r['coverage'] for r in families])),
                          macro_risk_answered_families=float(np.mean(risks)) if risks else None,
                          families_with_defined_risk=len(risks),total_families=len(families)))
    write(OUT/'statistics/results.json',dict(sensitivity=sensitivity,matched_coverage=matched,
        cluster_bootstrap=bootstrap,paired_risk_changes=paired,macro=macro,
        independent_label_checks=len(checks),independent_checked_ids=checks,
        statistics_scope='One dataset; historical seeds42/43/44 plus fresh48/49; no method changes after final labels.',**FLAGS),exclusive=True)
    return dict(status='completed',independent_checks=len(checks),bootstrap_replicates=p['statistics']['bootstrap_replicates'],**FLAGS)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('step',choices=['score','fidelity','statistics'])
    step=parser.parse_args().step
    {'score':score,'fidelity':official_fidelity,'statistics':statistics}[step]()
