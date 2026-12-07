"""Independent post-hoc diagnostics from saved results; no gate re-tuning."""
import argparse
from fractions import Fraction
import math
from pathlib import Path
import resource
import subprocess
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_extra_common import OUT,DEFS,BASE,BASE_DEFS,TVAE,SEEDS,BASELINE_PYTHON,CPU_ENV,FLAGS,read,write,sha,verify


def interval_certified(lower,upper,point,relative,absolute):
    r=Fraction(str(relative));b=Fraction(str(absolute));x=Fraction(str(point))
    return (Fraction(upper)-max(r*upper,b)<=x<=Fraction(lower)+max(r*lower,b)
            and lower<=x<=upper)


def gate():
    p=read(BASE/'serving/predictions.json');queries=read(BASE_DEFS/'queries.json')
    truth=read(BASE/'offline_labels/truth.json')['truths'];indexed={q['id']:q for q in queries}
    graded=read(BASE/'evaluation/graded.json')['rows']
    wrong={(str(r['seed']),r['id']):r['serious'] for r in graded if r['method']=='off'}
    rows=[]
    for seed,items in p['native'].items():
        for item in items:
            q=indexed[item['id']]
            if q['split']!='evaluation':continue
            evidence=item['evidence'];shown=item['decisions']['guard@0.75'] is not None
            cutoff=p['cutoffs'][seed][q['family']]['0.75']['gate_score']
            expected=evidence['support']>0 and evidence['gate_score']<=cutoff
            if shown!=expected:raise ValueError('Saved Gate decision inconsistent with frozen threshold')
            rows.append(dict(seed=int(seed),id=q['id'],family=q['family'],zero_reference=truth[q['id']]==0,
                zero_support=evidence['support']==0,shown=shown,wrong=wrong[(seed,q['id'])],
                accepted_wrong=shown and wrong[(seed,q['id'])],rejected_correct=not shown and not wrong[(seed,q['id'])],
                rejected_for_support=evidence['support']==0,
                rejected_for_score=evidence['support']>0 and evidence['gate_score']>cutoff,
                low_disagreement_wrong=shown and wrong[(seed,q['id'])] and evidence['disagreement']<=1))
    summary=[]
    for family in ['ALL']+sorted({r['family'] for r in rows}):
        for zero in (None,False,True):
            part=[r for r in rows if (family=='ALL' or r['family']==family) and (zero is None or r['zero_reference']==zero)]
            counts={key:sum(r[key] for r in part) for key in ('shown','wrong','accepted_wrong','rejected_correct','rejected_for_support','rejected_for_score','low_disagreement_wrong')}
            summary.append(dict(family=family,zero_reference=zero,queries=len(part),**counts,
                risk=counts['accepted_wrong']/counts['shown'] if counts['shown'] else None))
    write(OUT/'cpu/gate_diagnosis.json',dict(status='completed',summary=summary,
        interpretation='Descriptive analysis of already sealed results, not new accuracy evidence. Zero SUM does not imply no flows.',
        primary_policy_changed=False,**FLAGS),exclusive=True)


def intervals():
    p=read(BASE/'serving/predictions.json');queries={q['id']:q for q in read(BASE_DEFS/'queries.json')}
    truth=read(BASE/'offline_labels/truth.json')['truths'];contract=read(BASE_DEFS/'protocol.json')['serious_error']
    rows=[]
    for item in p['summary']:
        q=queries[item['id']]
        if item['interval'] is None:continue
        lower,upper=item['interval'];point=item['point'];t=truth[q['id']]
        if not lower<=t<=upper:raise ValueError('Summary interval fails to contain the stored reference')
        floor=contract['floors'][q['family']]
        if point is not None and not interval_certified(lower,upper,point,.5,floor):
            raise ValueError('Summary point not certified for the entire interval')
        rows.append(dict(id=q['id'],family=q['family'],split=q['split'],exact=lower==upper,
                         answered=point is not None,zero_interval=lower==upper==0,width=upper-lower))
    counts=[]
    for family in ('count','sum'):
        for split in ('calibration','development','evaluation'):
            part=[r for r in rows if r['family']==family and r['split']==split]
            counts.append(dict(family=family,split=split,checked=len(part),answered=sum(r['answered'] for r in part),
                exact=sum(r['exact'] for r in part),zero_interval=sum(r['zero_interval'] for r in part)))
    write(OUT/'cpu/summary_interval_audit.json',dict(status='completed',all_bounds_contain_reference=True,
        accepted_points_certified_over_whole_interval=True,checked=len(rows),counts=counts,
        implementation='Independent rational endpoint inequalities; no serving policy changes',**FLAGS),exclusive=True)


def field_domain():
    import numpy as np
    from app.paper_stats import COLUMNS
    with np.load(BASE/'sketch/sketches.npz',allow_pickle=False) as data:
        domains={c:data[f'column_{i}_vocab'] for i,c in enumerate(COLUMNS[:3])}
    with np.load(BASE/'summary/cells.npz',allow_pickle=False) as cells:
        reference_mean=float(cells['sums'].sum())/float(cells['counts'].sum())
    rows=[]
    cases=[('native',s,BASE/f'retained/seed{s}/bank.npz') for s in (42,43,44,48,49)]
    cases += [('GaussianCopula',s,BASE/f'copula/seed{s}.npz') for s in (42,43,44,48,49)]
    # Finish the TVAE portion when its training queue has produced all banks.
    cases += [('TVAE-UniformPorts',s,TVAE/f'models/seed{s}/bank.npz') for s in (42,43,44,48,49)]
    for method,seed,path in cases:
        if method=='TVAE-UniformPorts':
            while not (TVAE/'training_completed.json').exists():time.sleep(10)
        x=np.load(path,allow_pickle=False)['values'];bytes_=x[:,3]
        rows.append(dict(method=method,seed=seed,rows=len(x),
            outside_field_vocabulary={c:float((~np.isin(x[:,i],domains[c])).mean()) for i,c in enumerate(COLUMNS[:3])},
            byte_mean=float(bytes_.mean()),reference_byte_mean_from_retained_summary=reference_mean,
            byte_mean_ratio=float(bytes_.mean())/reference_mean,
            byte_quantiles=np.quantile(bytes_,[.5,.9,.99,.999,1]).tolist(),
            zero_byte_fraction=float((bytes_==0).mean())))
        write(OUT/'cpu/field_domain_progress.json',dict(completed_cases=len(rows),last_method=method,last_seed=seed))
    write(OUT/'cpu/field_domain_and_tails.json',dict(status='completed',rows=rows,
        reference='Retained CountSketch candidate vocabularies and summary global count/byte total; raw records not read.',
        interpretation='Post-hoc generator diagnostics, not proof of gate reliability',**FLAGS),exclusive=True)


def load_case(case,seed):
    import numpy as np
    from app.paper_stats import Table
    started=time.monotonic();sample_seconds=None
    if case.endswith('_bank'):
        path=(BASE/f'retained/seed{seed}/bank.npz' if case=='native_bank' else
              BASE/f'copula/seed{seed}.npz' if case=='copula_bank' else TVAE/f'models/seed{seed}/bank.npz')
        data=np.load(path,allow_pickle=False)['values'];Table(data,100000)
        array_bytes=data.nbytes
    else:
        array_bytes=None
        if case=='native_model':
            from app.native_bundle import NativeBundleGenerator
            completion=read(BASE/f'retained/seed{seed}/completed.json');path=ROOT/completion['bundle']
            model=NativeBundleGenerator(path,completion['manifest_sha256'])
            loaded=time.monotonic();records=model.sample(2026120301,1000)
            if len(records)!=1000:raise ValueError('Native sampler probe incomplete')
        else:
            from sdv.single_table import GaussianCopulaSynthesizer,TVAESynthesizer
            path=BASE/'copula/model.pkl' if case=='copula_model' else TVAE/f'models/seed{seed}/model.pkl'
            cls=GaussianCopulaSynthesizer if case=='copula_model' else TVAESynthesizer
            model=cls.load(str(path));loaded=time.monotonic()
            model._set_random_state(2026120301);sample=model.sample(num_rows=1000)
            if len(sample)!=1000:raise ValueError('SDV sampler probe incomplete')
        sample_seconds=time.monotonic()-loaded
    write(OUT/f'cpu/load_cases/{case}_{seed}.json',dict(case=case,seed=seed,
        total_seconds=time.monotonic()-started,sample_1000_seconds=sample_seconds,
        peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        values_array_bytes=array_bytes,
        note='Fresh process; OS file cache not cleared; no benchmark queries or reference answers used',**FLAGS),exclusive=True)


def loading():
    def execute(case,seed):
        if (OUT/f'cpu/load_cases/{case}_{seed}.json').exists():return
        log=OUT/f'cpu/load_cases/{case}_{seed}.log';log.parent.mkdir(parents=True,exist_ok=True)
        with log.open('a') as stream:
            subprocess.run([BASELINE_PYTHON,'-B',str(Path(__file__)),'--task','load_case','--case',case,'--seed',str(seed)],
                           cwd=ROOT,env=dict(CPU_ENV,OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1'),
                           stdout=stream,stderr=stream,check=True,timeout=600)
    for seed in (42,43,44,48,49):
        for case in ('native_bank','native_model','copula_bank'):execute(case,seed)
    execute('copula_model',42)
    while not (TVAE/'training_completed.json').exists():time.sleep(10)
    for seed in (42,43,44,48,49):
        for case in ('tvae_bank','tvae_model'):execute(case,seed)
    rows=[read(p) for p in sorted((OUT/'cpu/load_cases').glob('*.json'))]
    write(OUT/'cpu/load_costs.json',dict(status='completed',rows=rows,**FLAGS),exclusive=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--task',required=True,choices=['gate','intervals','field_domain','loading','load_case'])
    p.add_argument('--case');p.add_argument('--seed',type=int)
    args=p.parse_args()
    if args.task=='load_case':load_case(args.case,args.seed)
    else:
        verify(read(DEFS/'protocol.json'))
        dict(gate=gate,intervals=intervals,field_domain=field_domain,loading=loading)[args.task]()
        write(OUT/f'cpu/{args.task}_completed.json',dict(status='completed',task=args.task,**FLAGS),exclusive=True)
