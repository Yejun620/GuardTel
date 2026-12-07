"""Append-only registration for CPU reliability policies, separate from Draft1."""
import hashlib
import json
import random
from pathlib import Path
from scripts.paper_common import ROOT,PYTHON,CPU_ENV,FLAGS,read,write,sha,now,protected_snapshot,verify
OUT=ROOT/'runs/paper_reliability_2026-12-03'
DEFS=ROOT/'configs/paper_reliability_2026-12-03'
BASE=ROOT/'runs/paper_benchmark_2026-12-02'
BASE_DEFS=ROOT/'configs/paper_benchmark_2026-12-02'
TVAE=ROOT/'runs/paper_tvae_2026-12-03'
SEEDS=[42,43,44,48,49]
METHODS=['off','guard_quantile','hybrid','summary_only','summary_first','interval_certificate','heterogeneous_veto']
METHODS += [f'{name}_{target}' for name in ('calibrated','calibrated_hetero','combined') for target in ('05','10','20')]


def workload():
    from scripts.paper_protocol import queries
    rng=random.Random(2026120304);result=[]
    for item in queries():
        if item['family'] in ('count','sum'):continue
        q={k:v for k,v in item.items() if k not in ('id','split')}
        if q['family']=='quantile':
            old=[.1,.25,.5,.75,.9,.95,.99];new=[.05,.2,.35,.6,.8,.925,.975];q['q']=new[old.index(q['q'])]
        if q['family']=='frequency':
            old=[(0,0),(0,1),(1,1),(2,3),(3,2),(4,4),(5,6),(8,8)]
            new=[(0,2),(1,0),(2,2),(3,3),(4,1),(6,5),(7,7),(8,0)]
            q['bins']=list(new[old.index(tuple(q['bins']))])
        result.append(q)
    ports=[0,21,22,25,53,67,80,110,123,143,161,389,443,445,465,587,993,995,1433,3306,3389,5060,8080,8443]
    for i in range(600):
        atoms=[dict(column='FLOW_DURATION_MILLISECONDS',operator='ge',value=rng.randrange(1,1999))]
        if i%4!=0:atoms.append(dict(column='L4_DST_PORT',operator='eq',value=rng.choice(ports) if i<480 else rng.randrange(1024,65536)))
        if i%4!=1:atoms.append(dict(column='PROTOCOL',operator='eq',value=rng.choice([6,17,1,58])))
        atoms.append(dict(column='OUT_PKTS',operator='ge',value=rng.choice([0,1,2,3,7,15,31])))
        if i%3==0:atoms.append(dict(column='IN_PKTS',operator='lt',value=rng.choice([3,7,31,127,511,1001])))
        group='reliability:'+hashlib.sha256(json.dumps(atoms,sort_keys=True).encode()).hexdigest()[:20]
        for family in ('count','sum'):result.append(dict(family=family,group=group,predicates=atoms))
    groups={}
    for q in result:
        family='operational' if q['family'] in ('count','sum') else q['family']
        groups.setdefault(family,set()).add(q['group'])
    split={}
    for values in groups.values():
        ordered=sorted(values,key=lambda v:hashlib.sha256(('reliability-20261203:'+v).encode()).digest())
        a=max(1,len(ordered)//2);b=max(1,len(ordered)//5)
        for i,g in enumerate(ordered):split[g]='calibration' if i<a else 'development' if i<a+b else 'evaluation'
    for q in result:
        q['id']=hashlib.sha256(json.dumps(q,sort_keys=True).encode()).hexdigest()[:20];q['split']=split[q['group']]
    if len(result)!=1516 or len({q['id'] for q in result})!=1516:raise ValueError('Duplicate or missing query')
    return result


def freeze():
    path=DEFS/'protocol.json'
    if path.exists():p=read(path);verify(p['files']);verify(p['protected_files']);return p
    queries=workload();write(DEFS/'queries.json',queries,exclusive=True)
    files=[ROOT/'app/paper_reliability.py']+[ROOT/'scripts'/n for n in
        ('paper_reliability_common.py','paper_reliability_serve.py','paper_reliability_cpu.py','paper_reliability_analysis.py')]
    files += [ROOT/'tests/test_app_paper_reliability.py',ROOT/'app/paper_stats.py',ROOT/'app/grid_synopsis.py',BASE_DEFS/'protocol.json',DEFS/'queries.json']
    banks={}
    for seed in SEEDS:
        banks[str(seed)]=dict(native=str((BASE/f'retained/seed{seed}/bank.npz').relative_to(ROOT)),
            tvae=str((TVAE/f'models/seed{seed}/bank.npz').relative_to(ROOT)),copula=str((BASE/f'copula/seed{seed}.npz').relative_to(ROOT)))
        files += [ROOT/n for n in banks[str(seed)].values()]
    files += [BASE/'summary/metadata.json',BASE/'summary/cells.npz']
    protected,missing=protected_snapshot()
    p=dict(version='cpu-reliability-supplement-v1',registered_utc=now(),**FLAGS,
        scope='Post-hoc policy hypotheses on the previously explored original100k archive; no new blind-dataset or distribution-free risk guarantee.',
        archive=read(BASE_DEFS/'protocol.json')['archive'],banks=banks,seeds=SEEDS,methods=METHODS,
        summary=str((BASE/'summary').relative_to(ROOT)),queries_sha256=sha(DEFS/'queries.json'),
        workload=dict(queries=1516,conditional_groups=600,seed=2026120304,
            split='Group-disjoint50/20/30 by family; COUNT/SUM share a predicate group',
            caveat='Global entropy/cardinality values were previously explored; conditional predicates are newly generated from public literals. Same original archive.'),
        calibration=dict(targets=[.05,.1,.2],quantiles=[i/20 for i in range(1,21)],min_answers=20,min_groups=5,
            selection='Per seed/family/score, choose maximum answered calibration queries among cuts with observed serious-error rate <= target; no feasible cut => abstain',
            guarantee='Empirical target only; correlated queries, small families and distribution shift preclude a formal error guarantee',
            supervision='Only calibration query truths are constructed before frozen serving decisions. No development/evaluation truth used for fitting.'),
        evaluation=dict(serious_error=read(BASE_DEFS/'protocol.json')['serious_error'],bootstrap_replicates=2000,
            comparisons='Paired same generated samples; risk/coverage, exact matched-count diagnostics, family/zero breakdown, error sensitivity and model/summary contributions',
            final_seal='Seal every method decision before constructing any development/evaluation labels'),
        pending_validation='Apply the frozen policies to newly generated archive banks after the existing GPU queue finishes, using an append-only prospective runner; no tuning on its evaluation labels.',
        files={str(p.relative_to(ROOT)):sha(p) for p in files},protected_files=protected,previously_missing_files=missing)
    write(path,p,exclusive=True);return p
