"""Fixed ToN generator extension; two GPU profiles then ten full training runs."""
import copy
import hashlib
import json
import random
from pathlib import Path
from scripts.paper_common import ROOT,PYTHON,BASELINE_PYTHON,CPU_ENV,FLAGS,read,write,sha,now,verify,protected_snapshot,native_config

OUT=ROOT/'runs/paper_ton_models_2026-12-04'
DEFS=ROOT/'configs/paper_ton_models_2026-12-04'
EVAL_OUT=OUT/'conditional'
EVAL_DEFS=DEFS/'conditional'
SEEDS=[42,43,44,48,49]
GPU_UUID='GPU-931669ab-e4a3-5c5a-857e-63a16d065f8b'


def jobs():
    profile=[dict(id=f'profile_{family}',family=family,seed=20261204,epochs=2,profile=True,
                  expected_gpu_mib=1024,process_limit_mib=1024) for family in ('native','tvae')]
    full=[dict(id=f'ton_{family}_{seed}',family=family,seed=seed,epochs=200 if family=='native' else 300,
               profile=False,expected_gpu_mib=1024,process_limit_mib=1024)
          for seed in SEEDS for family in ('native','tvae')]
    return profile+full


def native_source(source):
    """Change only the pilot's static dataset label; preserve all numerical code."""
    old="'dataset': 'NF-UNSW-NB15-v2'"
    if source.count(old)!=1:raise ValueError('Native pilot metadata anchor changed')
    return source.replace(old,"'dataset': 'NF-ToN-IoT-v2'")


def fresh_workload():
    rng=random.Random(2026120405);blocks=[]
    def atom(c,op,v):return dict(column=c,operator=op,value=int(v))
    for proto in (6,17):
        for field in ('IN_PKTS','OUT_PKTS'):
            for cutoff in (2,8,32,128):blocks.append(('broad',[atom('PROTOCOL','eq',proto),atom(field,'ge',cutoff)]))
    ports=[0,21,22,25,53,67,80,110,123,143,161,389,443,445,465,587,993,995,1433,3306,3389,5060,8080,8443]
    for port in ports:
        for proto in (6,17):blocks.append(('service',[atom('PROTOCOL','eq',proto),atom('L4_DST_PORT','eq',port),atom('IN_PKTS','ge',2)]))
    old=read(ROOT/'configs/paper_conditional_2026-12-04/queries.json')
    excluded={a['value'] for q in old for a in q['predicates'] if a['column']=='L4_DST_PORT'}|set(ports)
    available=[v for v in range(1024,65536) if v not in excluded]
    for i,port in enumerate(rng.sample(available,32)):
        blocks.append(('rare',[atom('PROTOCOL','eq',(6,17)[i%2]),atom('L4_DST_PORT','eq',port)]))
    bykind={};queries=[]
    for i,(kind,base) in enumerate(blocks):
        block=hashlib.sha256(json.dumps(base,sort_keys=True).encode()).hexdigest()[:20]
        bykind.setdefault(kind,[]).append(block)
        for duration in (0,250,911):
            predicates=base+[atom('FLOW_DURATION_MILLISECONDS','ge',duration)]
            group=hashlib.sha256(json.dumps(predicates,sort_keys=True).encode()).hexdigest()[:20]
            specs=[dict(family='count'),dict(family='sum'),dict(family='quantile',fields=['IN_BYTES'],q=.5),
                   dict(family='quantile',fields=['IN_BYTES'],q=.95),dict(family='quantile',fields=['FLOW_DURATION_MILLISECONDS'],q=.95),
                   dict(family='frequency',fields=['IN_BYTES','OUT_PKTS'],bins=[[2,1],[3,2],[4,3]][i%3])]
            for spec in specs:
                q=dict(spec,predicates=predicates,block=block,group=group,template=kind,
                       grid_alignment='public_cut' if duration==0 else 'off_grid')
                q['id']=hashlib.sha256(json.dumps(q,sort_keys=True).encode()).hexdigest()[:24];queries.append(q)
    splits={}
    for values in bykind.values():
        values=sorted(values,key=lambda v:hashlib.sha256(('ton-models-20261204:'+v).encode()).digest())
        a=int(len(values)*.4);b=int(len(values)*.3)
        for i,v in enumerate(values):splits[v]='development' if i<a else 'calibration' if i<a+b else 'evaluation'
    queries=[dict(q,split=splits[q['block']]) for q in queries]
    def signature(q):return tuple(sorted((a['column'],a['operator'],a['value']) for a in q['predicates']))
    if {signature(q) for q in old}&{signature(q) for q in queries}:raise ValueError('Previously scored predicate reused')
    if len(queries)!=1728 or len({q['id'] for q in queries})!=1728:raise ValueError('Wrong workload size')
    return queries


def freeze():
    target=DEFS/'protocol.json'
    if target.exists():
        p=read(target);verify(p['files']);verify(p['protected_files']);return p
    ready=read(ROOT/'runs/paper_conditional_2026-12-04/external_ready.json')
    archive=ready['archive']
    if sha(ROOT/archive['path'])!=archive['sha256']:raise ValueError('ToN archive changed')
    paths=[ROOT/'scripts'/name for name in ('paper_ton_common.py','paper_ton_job.py','paper_ton_queue.py','paper_ton_evaluate.py',
          'run_prvtel_pilot.py','prvtel_progress.py','paper_tvae_train.py','paper_tvae_common.py','paper_baselines.py',
          'paper_common.py','paper_conditional_common.py','paper_conditional_serve.py','paper_conditional_run.py',
          'paper_reliability_analysis.py','build_grid_synopsis.py')]
    paths += [ROOT/'app'/name for name in ('conditional_stats.py','native_bundle.py','paper_stats.py','paper_schema_summary.py','grid_synopsis.py')]
    paths += [ROOT/'tests/test_app_paper_ton.py',ROOT/archive['path'],ROOT/'configs/paper_conditional_2026-12-04/protocol.json',
              ROOT/'configs/paper_five_seed_2026-12-03/reliability_5seeds/protocol.json',
              ROOT/'runs/paper_conditional_2026-12-04/external_ready.json',
              ROOT/'runs/paper_benchmark_2026-12-02/models/seed48/manifest.json',
              ROOT/'runs/team_experiment_sequence_2026-11-24/stage1_seed_extension/configs/seed45.engine.json']
    for name in ('new100k','ton100k'):
        paths += [p for p in (ROOT/f'runs/paper_conditional_2026-12-04/summaries/{name}').rglob('*') if p.is_file()]
    upstream=ROOT/'external/PrvTel'
    paths += [p for folder in ('prvtel','scripts/port2vec') for p in (upstream/folder).rglob('*.py')]
    queries=fresh_workload();write(DEFS/'queries.json',queries,exclusive=True);paths.append(DEFS/'queries.json')
    protected,missing=protected_snapshot()
    native=native_config(42,200);native.update(input=archive['path'],dataset='NF-ToN-IoT-v2',scope='Non-private ToN-IoT eight-field adaptation; no original paper reproduction')
    native['training']['gpu_memory_gib']=.75
    write(DEFS/'native_template.json',native,exclusive=True);paths.append(DEFS/'native_template.json')
    import subprocess
    versions={}
    for label,executable,names in [('native',PYTHON,('torch','numpy','pandas','scipy','gensim','dask','annoy')),
                                  ('baseline',BASELINE_PYTHON,('sdv','ctgan','rdt','copulas','torch','numpy','pandas','scipy'))]:
        code='import importlib.metadata as m,json;print(json.dumps({p:m.version(p) for p in '+repr(names)+'}))'
        versions[label]=json.loads(subprocess.check_output([executable,'-B','-c',code],text=True))
    p=dict(version='ton-five-seed-generators-v1',registered_utc=now(),archive=archive,dataset='NF-ToN-IoT-v2',environment=versions,
        jobs=jobs(),seeds=SEEDS,gpu_uuid=GPU_UUID,max_active_gpu_jobs=2,
        resources=dict(profile_required=True,profile_epochs=2,process_limit_mib=1024,reserve_mib=2048,
                       global_admission='Reuse the existing owner-only four-job resource gate; do not change other research jobs'),
        retained=dict(batches=5,rows_per_batch=20000,total_rows=100000,latent_seed_base=202612020),
        training=dict(native_epochs=200,tvae_epochs=300,native_metadata_only_replacement=True,
                      tvae='Unchanged SDV TVAE + UniformEncoder ports, same hyperparameters as prior UNSW study',
                      selection='No quality-based stopping, checkpoint selection, or evaluation-label tuning'),
        questions=dict(count=len(queries),sha256=sha(DEFS/'queries.json'),random_seed=2026120405,
                       split='Whole public-literal context blocks, stratified40/30/remainder; no previous conditional predicate reuse'),
        evaluation=dict(cohorts=['new100k','ton100k'],policy_source='configs/paper_conditional_2026-12-04/protocol.json',
                        policy_change=False,calibration='Same fixed algorithm, separate calibration labels per archive; no evaluation labels',
                        comparison='13 fixed policies; matched counts, residual-model risk, nonempty and nonzero strata, storage, independent SQLite checks',
                        boundary='Serving inputs and answers sealed before reference scoring; original rows only offline'),
        interpretation='Both archives have already been explored for other queries; new query-block evaluation, not an unseen-dataset claim. Copula uses one fit and five generation repeats.',
        files={str(path.relative_to(ROOT)):sha(path) for path in dict.fromkeys(paths)},
        protected_files=protected,previously_missing_files=missing,**FLAGS)
    write(target,p,exclusive=True);return p
