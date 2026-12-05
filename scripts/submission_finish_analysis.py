"""Aggregate new CPU evidence without selecting or modifying serving policies."""
from collections import defaultdict
import re
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import read,write,sha,FLAGS,now
OUT=ROOT/'runs/paper_submission_audit_2026-12-05'
STUDY=ROOT/'runs/paper_submission_cpu_2026-12-05'


def paired(left,right):
    """Paired context bootstrap; seed runs stay inside their parent contexts."""
    import numpy as np
    def totals(rows):
        groups=defaultdict(lambda:np.zeros(3))
        for r in rows:
            if r['reference_support']<=0:continue
            groups[r['group']]+=np.array([1,int(r['point'] is not None),int(r['numeric_serious'])])
        return groups
    a,b=totals(left),totals(right);keys=sorted(set(a)|set(b))
    x=np.array([a.get(k,np.zeros(3)) for k in keys]);y=np.array([b.get(k,np.zeros(3)) for k in keys])
    rng=np.random.default_rng(2026120505);indices=rng.integers(len(keys),size=(2000,len(keys)))
    x=x[indices].sum(axis=1);y=y[indices].sum(axis=1)
    coverage=y[:,1]/y[:,0]-x[:,1]/x[:,0]
    valid=(x[:,1]>0)&(y[:,1]>0);risk=y[valid,2]/y[valid,1]-x[valid,2]/x[valid,1]
    return dict(context_blocks=len(keys),bootstrap_draws=2000,coverage_difference_95=list(np.quantile(coverage,[.025,.975])),
        risk_difference_95=list(np.quantile(risk,[.025,.975])) if len(risk) else None,
        interpretation='Exploratory paired context bootstrap conditional on this archive; risk denominators can differ and training seeds are not datasets')


def run():
    from scripts.paper_conditional_run import metrics
    from scripts.submission_cpu_study import EXTRA
    summaries=[];pairs=[];claims=[];matched=[]
    for cohort in ('new100k','ton100k'):
        path=STUDY/f'evaluation/{cohort}_graded.json'
        rows=[r for r in read(path)['rows'] if r['split']=='evaluation' and r['study']=='cohorts']
        methods=defaultdict(list)
        for r in rows:methods[r['method']].append(r)
        for name in ('native_off','grid_certified',*EXTRA):
            selected=methods[name];nonempty=[r for r in selected if r['reference_support']>0]
            extra=[r for r in selected if r['point'] is not None and not r['certified']]
            summaries.append(dict(cohort=cohort,method=name,overall=metrics(selected),nonempty=metrics(nonempty),
                empirical_additional=metrics(extra),per_seed={str(seed):metrics([r for r in nonempty if r['seed']==seed]) for seed in sorted({r['seed'] for r in selected})}))
        for left,right in [('native_off','guard_both'),('clipped_summary','guard_both'),('guard_tvae_only','guard_both'),
                           ('guard_copula_only','guard_both'),('budget_1048576_histogram','guard_both')]:
            pairs.append(dict(cohort=cohort,left=left,right=right,**paired(methods[left],methods[right])))
        # Same primary point, same count within family and seed; retained score rankings only.
        qids={r['id']:r for r in read(ROOT/'configs/paper_submission_cpu_2026-12-05/queries.json')}
        features=read(STUDY/'serving/features.json')['cohorts'][cohort]
        query_list=read(ROOT/'configs/paper_submission_cpu_2026-12-05/queries.json')
        positions={q['id']:i for i,q in enumerate(query_list)}
        for seed in sorted({r['seed'] for r in rows}):
            primary={r['id']:r for r in methods['native_off'] if r['seed']==seed}
            base={r['id']:r for r in methods['clipped_summary'] if r['seed']==seed and r['status']!='ABSTAIN'}
            target=[r for r in methods['guard_both'] if r['seed']==seed and r['point'] is not None and not r['certified']]
            evidence=features['seeds'][str(seed)];clipped=features['submission']['clipped']
            for kind in ('tvae','copula','both'):
                chosen=[]
                for family in ('count','sum','quantile','frequency'):
                    k=sum(r['family']==family for r in target);candidates=[]
                    for query_id,row in primary.items():
                        if row['family']!=family or query_id in base or row['point'] is None:continue
                        i=positions[query_id];g=clipped[i];f=evidence[i]
                        if family in ('quantile','frequency') and not g['nonempty_certified']:continue
                        if f['support']<=0:continue
                        ds=[f['distances'][kind]] if kind!='both' else list(f['distances'].values())
                        if any(x is None for x in ds):continue
                        candidates.append((max(ds),query_id,row))
                    selected=sorted(candidates,key=lambda v:(v[0],v[1]))[:k]
                    if len(selected)!=k:raise AssertionError('Matched comparison lacks eligible candidates')
                    chosen.extend(v[2] for v in selected)
                matched.append(dict(cohort=cohort,seed=seed,score=kind,additional=metrics(chosen),
                    interpretation='Diagnostic evaluation-wide matched counts; no online target-coverage guarantee'))
        del rows,features
    write(OUT/'finishing_analysis.json',dict(summaries=summaries,paired=pairs,matched_primary=matched,utc=now(),**FLAGS),exclusive=True)
    source=OUT/'finishing_analysis.json'
    for i,r in enumerate(summaries):
        for metric in ('defined_numeric_coverage','numeric_risk','numeric_answers','numeric_serious_errors'):
            value=r['nonempty'][metric]
            claims.append(dict(key=r['cohort']+'.'+r['method']+'.'+metric,source=str(source.relative_to(ROOT)),source_sha256=sha(source),
                pointer=f'/summaries/{i}/nonempty/{metric}',value=value,
                scope='Evaluation questions with nonempty original subset, pooled across five training/sampling repeats; configured serious-error tolerance, not exact accuracy'))
    for c in claims:
        value=read(ROOT/c['source'])
        for part in c['pointer'].strip('/').split('/'):value=value[int(part)] if isinstance(value,list) else value[part]
        if value!=c['value']:raise AssertionError('Claim pointer mismatch')
    write(OUT/'claim_evidence_map.json',dict(claims=claims,all_resolved=True,
        note='Maps this new CPU study only. Earlier manuscript claims keep their prior study provenance.',utc=now(),**FLAGS),exclusive=True)
    tex=(ROOT/'paper/main.tex').read_text();citations=set()
    for group in re.findall(r'\\cite\{([^}]+)\}',tex):citations.update(x.strip() for x in group.split(','))
    bib=set(re.findall(r'\\bibitem\{([^}]+)\}',tex))
    missing=sorted(citations-bib)
    if missing:raise AssertionError('Missing bibliography entries: '+str(missing))
    write(OUT/'paper_scope_audit.json',dict(ieee_conference_class='\\documentclass[conference]{IEEEtran}' in tex,
        missing_citations=missing,manuscript_sha256=sha(ROOT/'paper/main.tex'),
        contribution_position='Auditable retained-only conditional serving, operator-specific conservative evidence, and controlled empirical comparisons; not invention of interval certification or selective prediction.',
        report_all_comparators=True,privacy_claim_allowed=False,full_prvtel_benchmark_claim_allowed=False,
        remaining_human_inputs=['Confirm actual target venue, page limit, author names, affiliations and author order.'],
        manuscript_update_pending='Incorporate these CPU aggregates and completed new GPU studies after reviewing all cohorts; existing Draft 3 is preserved.',
        existing_workload_note='Archives were previously explored. New predicate signatures do not make them unseen datasets.',utc=now(),**FLAGS),exclusive=True)
