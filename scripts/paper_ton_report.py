"""Post-hoc descriptive audit and stricter synopsis recertification, never policy tuning."""
from collections import Counter
from fractions import Fraction
import math
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import FLAGS,read,write,sha,verify,now
from scripts.paper_ton_resume import RECOVERY_OUT as OUT,RECOVERY_DEFS as DEFS


def run():
    import numpy as np
    from app.conditional_stats import real_certificate
    from app.paper_stats import absolute_floor
    from scripts.paper_conditional_run import metrics
    if not (OUT/'completed.json').exists():raise RuntimeError('Finish and verify the fixed experiment before descriptive analysis')
    protocol=read(DEFS/'protocol.json');verify(protocol['files']);verify(protocol['offline_input_files']);verify(protocol['protected_files'])
    definition=DEFS/'descriptive_report_v1.json'
    registration=dict(scope='Post-hoc descriptive reporting and recertification at fixed stricter tolerances; no change to original experiment or model policy',
        relative_budgets=[.1,.25,.5],absolute_floors=protocol['serious_error']['floors'],bootstrap_replicates=2000,
        bootstrap_seed=2026120501,code_sha256=sha(Path(__file__)),queries_sha256=sha(DEFS/'queries.json'),
        decisions_sha256=sha(OUT/'serving/decisions.json'),results_sha256=sha(OUT/'evaluation/summary.json'),**FLAGS)
    if definition.exists():
        if read(definition)!=registration:raise ValueError('Report registration changed')
    else:write(definition,registration,exclusive=True)
    queries=read(DEFS/'queries.json');indexed={q['id']:q for q in queries}
    features=read(OUT/'serving/features.json')['cohorts'];result={}
    for cohort in protocol['sources']:
        rows=read(OUT/f'evaluation/{cohort}_graded.json')['rows']
        rows=[r for r in rows if r['study']=='cohorts' and r['split']=='evaluation']
        truths=read(OUT/f'offline_labels/{cohort}_evaluation_truth.json')['rows']
        grid={q['id']:g for q,g in zip(queries,features[cohort]['grid'])}
        blocks=sorted({q['block'] for q in queries if q['split']=='evaluation'})
        rng=np.random.default_rng(registration['bootstrap_seed'])
        draws=rng.integers(0,len(blocks),(registration['bootstrap_replicates'],len(blocks)))
        methods={}
        for method in sorted({r['method'] for r in rows}):
            selected=[r for r in rows if r['method']==method]
            residual=[r for r in selected if r['point'] is not None and r['source'].startswith(('PRVTEL','TVAE'))
                      and not grid[r['id']]['certified'] and not grid[r['id']]['empty_certified']]
            counts=np.asarray([[sum(r['group']==block for r in residual),sum(r['group']==block and r['unsafe'] for r in residual)] for block in blocks])
            sums=counts[draws].sum(axis=1)
            risk=np.divide(sums[:,1],sums[:,0],out=np.full(len(sums),np.nan),where=sums[:,0]>0)
            finite=risk[np.isfinite(risk)]
            magnitude={}
            for row in selected:
                if row['reference_support']==0 or not row['reference_defined'] or row['point'] is None:continue
                q=indexed[row['id']];key=q['family']
                if q['family']=='quantile':key+=':'+q['fields'][0]+':'+str(q['q'])
                absolute=abs(row['point']-row['reference'])
                magnitude.setdefault(key,[]).append((absolute,absolute/row['reference'] if row['reference']>0 else None))
            magnitude={key:dict(numeric_answers=len(values),median_absolute_error=float(np.median([v[0] for v in values])),
                         p95_absolute_error=float(np.quantile([v[0] for v in values],.95)),
                         positive_reference_answers=sum(v[1] is not None for v in values),
                         median_relative_error_positive_reference=float(np.median([v[1] for v in values if v[1] is not None])) if any(v[1] is not None for v in values) else None)
                       for key,values in magnitude.items()}
            methods[method]=dict(nonempty=metrics([r for r in selected if r['reference_support']>0]),
                nonzero=metrics([r for r in selected if r['reference_defined'] and r['reference']!=0]),
                zero=metrics([r for r in selected if r['reference_defined'] and r['reference']==0]),
                residual=metrics(residual),residual_unique_queries=len({r['id'] for r in residual}),
                residual_context_blocks=len({r['group'] for r in residual}),
                residual_risk_block_ci95=np.quantile(finite,[.025,.975]).tolist() if len(finite) else None,
                residual_risk_defined_bootstrap_draws=len(finite),
                residual_per_seed=[dict(seed=s,**metrics([r for r in residual if r['seed']==s])) for s in protocol['sources'][cohort]['seeds']],
                error_magnitude_by_operator=magnitude)
        recert=[]
        for relative in registration['relative_budgets']:
            selected=[]
            for q in queries:
                if q['split']!='evaluation':continue
                g=grid[q['id']];truth=truths[q['id']];point=None;status='ABSTAIN'
                if g['empty_certified']:status='EMPTY_CERTIFIED'
                elif g['interval'] is not None and (q['family'] in ('count','sum') or g['nonempty_certified']):
                    lower,upper=g['interval']
                    lower=max(0.,float(np.nextafter(lower,-np.inf)));upper=float(np.nextafter(upper,np.inf))
                    point=real_certificate(q,Fraction(str(lower)),Fraction(str(upper)),relative=relative)
                    if point is not None:status='ANSWER'
                wrong=(abs(point-truth['point'])>max(relative*abs(truth['point']),absolute_floor(q))) if point is not None and truth['point'] is not None else False
                unsafe=bool(wrong or (point is not None and truth['point'] is None) or (status=='EMPTY_CERTIFIED' and truth['support']>0))
                if unsafe:raise AssertionError('Strict recertification produced unsafe answer')
                selected.append(dict(id=q['id'],point=point,status=status,numeric_serious=bool(wrong),unsafe=unsafe,
                    reference=truth['point'],reference_defined=truth['point'] is not None,reference_support=truth['support']))
            recert.append(dict(relative=relative,unique_question_metrics=metrics(selected),
                nonempty=metrics([r for r in selected if r['reference_support']>0]),
                nonzero=metrics([r for r in selected if r['reference_defined'] and r['reference']!=0])))
        result[cohort]=dict(methods=methods,strict_recertification=recert)
    write(OUT/'evaluation/descriptive_report_v1.json',dict(cohorts=result,scope=registration['scope'],
          paired_bootstrap_note='Context-block uncertainty conditional on each dataset; seeds are paired repeats, not independent datasets; zero lower CI does not prove safety',
          registration_sha256=sha(definition),utc=now(),**FLAGS),exclusive=True)


if __name__=='__main__':run()
