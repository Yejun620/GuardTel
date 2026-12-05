"""Preregistered conditional-query study; old frozen suites are never reused."""
import hashlib
import json
import random
from pathlib import Path
from scripts.paper_common import ROOT,PYTHON,CPU_ENV,FLAGS,read,write,sha,now,verify,protected_snapshot
OUT=ROOT/'runs/paper_conditional_2026-12-04'
DEFS=ROOT/'configs/paper_conditional_2026-12-04'
SEEDS=[42,43,44,48,49]
METHODS=['native_off','tvae_off','copula_off','native_simple','native_g2','native_veto','tvae_veto',
         'grid_midpoint','grid_certified','grid_then_native_veto','grid_then_tvae_veto','grid_then_calibrated','grid_model_certificate']
SUMMARY_METHODS=['grid_midpoint','grid_certified']


def workload():
    rng=random.Random(2026120403);blocks=[]
    def atom(c,op,v):return dict(column=c,operator=op,value=int(v))
    for proto in (6,17):
        for field in ('IN_PKTS','OUT_PKTS'):
            for threshold in (1,4,16,64):blocks.append(('broad',[atom('PROTOCOL','eq',proto),atom(field,'ge',threshold)]))
    ports=[0,21,22,25,53,67,80,110,123,143,161,389,443,445,465,587,993,995,1433,3306,3389,5060,8080,8443]
    for port in ports:
        for proto in (6,17):blocks.append(('service',[atom('PROTOCOL','eq',proto),atom('L4_DST_PORT','eq',port)]))
    for i,port in enumerate(rng.sample(range(1024,65536),32)):
        blocks.append(('rare',[atom('PROTOCOL','eq',(6,17)[i%2]),atom('L4_DST_PORT','eq',port)]))
    result=[];bykind={}
    for i,(kind,base) in enumerate(blocks):
        block=hashlib.sha256(json.dumps(base,sort_keys=True).encode()).hexdigest()[:20]
        bykind.setdefault(kind,[]).append(block)
        for duration in (0,100,713):
            predicates=base+[atom('FLOW_DURATION_MILLISECONDS','ge',duration)]
            group=hashlib.sha256(json.dumps(predicates,sort_keys=True).encode()).hexdigest()[:20]
            specs=[dict(family='count'),dict(family='sum'),dict(family='quantile',fields=['IN_BYTES'],q=.5),
                dict(family='quantile',fields=['IN_BYTES'],q=.95),dict(family='quantile',fields=['FLOW_DURATION_MILLISECONDS'],q=.95),
                dict(family='frequency',fields=['IN_BYTES','OUT_PKTS'],bins=[[2,1],[3,2],[4,3]][i%3])]
            for spec in specs:
                q=dict(spec,predicates=predicates,group=group,block=block,template=kind,grid_alignment='public_cut' if duration!=713 else 'off_grid')
                q['id']=hashlib.sha256(json.dumps(q,sort_keys=True).encode()).hexdigest()[:24];result.append(q)
    splits={}
    for kind,values in bykind.items():
        values=sorted(values,key=lambda v:hashlib.sha256(('conditional-20261204:'+v).encode()).digest());a=int(len(values)*.4);b=int(len(values)*.3)
        for i,v in enumerate(values):splits[v]='development' if i<a else 'calibration' if i<a+b else 'evaluation'
    result=[dict(q,split=splits[q['block']]) for q in result]
    if len(result)!=1728 or len({q['id'] for q in result})!=1728:raise ValueError('Workload duplicate/missing query')
    return result


def freeze():
    target=DEFS/'protocol.json'
    if target.exists():p=read(target);verify(p['files']);verify(p['protected_files']);return p
    from scripts.paper_cpu_finish import freeze as prior_freeze
    prior=prior_freeze();old=read(ROOT/'configs/paper_reliability_2026-12-03/protocol.json')
    new=read(ROOT/'configs/paper_five_seed_2026-12-03/reliability_5seeds/protocol.json')
    external=read(OUT/'external_ready.json')
    sources={}
    for label,p in [('original',old),('new100k',new)]:
        sources[label]=dict(archive=p['archive'],banks=p['banks'],schema_source=label,
            schema_path=f'runs/paper_cpu_finish_2026-12-04/schema_summaries/{label}',seeds=SEEDS,
            scope='Previously explored archive, new frozen conditional query workload')
    corr=json.loads(json.dumps(sources['original']));corr['schema_source']='original'
    for seed,path in prior['corr_banks'].items():corr['banks'][seed]['native']=path
    corr['scope']='Same original archive, paired correlation-penalty0 banks; not an additional dataset';sources['original_corr0']=corr
    sources['ton100k']=dict(archive=external['archive'],banks={},schema_source='ton100k',seeds=[None],
        scope='Independent ToN-IoT dataset; CPU synopsis/certificate validation only; no trained generator generalization claim')
    queries=workload();write(DEFS/'queries.json',queries,exclusive=True)
    code=[ROOT/'app/conditional_stats.py']+[ROOT/'scripts'/n for n in ('paper_conditional_common.py','paper_conditional_serve.py','paper_conditional_run.py')]
    code += [ROOT/'tests/test_app_conditional_stats.py',DEFS/'queries.json',ROOT/'app/paper_stats.py',ROOT/'app/paper_schema_summary.py',ROOT/'app/grid_synopsis.py']
    for source in sources.values():
        code += [ROOT/path for bank in source['banks'].values() for path in bank.values()]
        if source.get('schema_path'):code += [f for f in (ROOT/source['schema_path']).rglob('*') if f.is_file()]
    code += [OUT/'external_ready.json',OUT/'external_registration.json',ROOT/'scripts/paper_conditional_external.py']
    protected,missing=protected_snapshot()
    p=dict(version='conditional-retained-query-v1',registered_utc=now(),sources=sources,methods=METHODS,seeds=SEEDS,
        query_count=len(queries),queries_sha256=sha(DEFS/'queries.json'),query_seed=2026120403,
        split='Context blocks stratified broad/service/rare: development40%, calibration30%, remaining evaluation; all duration variants and operators in a block stay together',
        semantics=dict(count_sum='Empty original subset => numeric0',quantile_frequency='Empty original subset => undefined; any shown number is a semantic error',
            probability='Conditional denominator equals number of matching records, not archive size',quantile='Linear interpolation over matching records',
            certified_empty='Only a retained interval upper count0 certifies no matches; empty synthetic samples alone do not prove absence'),
        bounds=dict(quantile='Possible-cell lower-value order statistic at floor((N_lower-1)*q); certain-cell upper-value statistic at ceil((N_upper-1)*q) when available, otherwise possible maximum',
            frequency='Numerator count outer bounds divided by denominator outer bounds; numerical certificate requires denominator lower>0',
            note='Standard conservative interval reasoning, no claim of a novel general theorem; exact non-private retained aggregates required'),
        gates=dict(score_quantile=.75,min_defined_native_peers=3,min_defined_batches=3,veto_tolerance=1.,
            calibration_target=.05,calibration_quantiles=[i/20 for i in range(1,21)],min_calibration_answers=20,min_calibration_blocks=5,
            calibration_scope='Fit only residual queries not answered/certified-empty by synopsis; calibration labels only; no formal distribution-free guarantee'),
        serious_error=dict(tau_rel=.5,floors=dict(count=10,sum=49368.737,quantile=1,frequency=.001)),
        evaluation=dict(primary='Defined-numeric coverage, numeric serious-error risk, semantic errors on undefined questions, service coverage/risk including certified empty statuses',
            repeats='Model seeds share the same archive/questions; deterministic synopsis repeated only for paired comparisons, not independent replications',
            bootstrap_blocks='Predicate context blocks; uncertainty conditional on each archive',bootstrap_replicates=2000,
            promotion='No automatic deployment or final-label-based method selection'),
        scope='New query evaluation over previously explored UNSW archives plus independent ToN synopsis validation. Not full PrvTel reproduction or privacy guarantee.',
        files={str(path.relative_to(ROOT)):sha(path) for path in dict.fromkeys(code)},protected_files=protected,previously_missing_files=missing,**FLAGS)
    write(target,p,exclusive=True);return p
