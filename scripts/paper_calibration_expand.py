"""Registered larger calibration workload; three nested sample budgets, fixed gate."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import PYTHON,CPU_ENV,FLAGS,read,write,sha,verify,now,protected_snapshot

OUT=ROOT/'runs/paper_calibration_expand_2026-12-05'
DEFS=ROOT/'configs/paper_calibration_expand_2026-12-05'
PARENT_DEFS=ROOT/'configs/paper_ton_models_2026-12-04/conditional_recovered_v1'
ARMS={'20':.2,'50':.5,'100':1.}


def signature(q):return tuple(sorted((a['column'],a['operator'],a['value']) for a in q['predicates']))


def workload():
    """Public literals only; no archive, features, or answer-dependent selection."""
    old=[]
    for p in (ROOT/'configs/paper_conditional_2026-12-04/queries.json',ROOT/'configs/paper_ton_models_2026-12-04/queries.json'):
        old+=read(p)
    used={signature(q) for q in old};base=[]
    def atom(c,op,v):return dict(column=c,operator=op,value=int(v))
    ports=[0,21,22,25,53,67,80,110,123,143,161,389,443,445,465,587,993,995,1433,3306,3389,5060,8080,8443]
    for proto in (6,17):
        for port in ports:
            for packets in (1,3,5,8,12,24,48,96):
                base.append([atom('PROTOCOL','eq',proto),atom('L4_DST_PORT','eq',port),atom('IN_PKTS','ge',packets)])
    for proto in (6,17):
        for field in ('IN_PKTS','OUT_PKTS'):
            for packets in (3,5,6,7,10,12,20,24,40,48,80,96):
                base.append([atom('PROTOCOL','eq',proto),atom(field,'ge',packets),atom('L4_SRC_PORT','ge',1)])
    blocks=[]
    for b in base:
        packet=next(a['column'] for a in b if a['column'] in ('IN_PKTS','OUT_PKTS'))
        kind='service' if any(a['column']=='L4_DST_PORT' for a in b) else 'broad:'+packet
        parent=[a for a in b if a['column']!=packet]
        blocks.append(hashlib.sha256(json.dumps([kind,parent],sort_keys=True).encode()).hexdigest()[:20])
    ordered=sorted(set(blocks),key=lambda b:hashlib.sha256(('cal-expand-20261205:'+b).encode()).digest())
    ncal=int(len(ordered)*.8);cal=set(ordered[:ncal]);queries=[]
    for i,(b,block) in enumerate(zip(base,blocks)):
        for duration in (0,333,1227):
            pred=b+[atom('FLOW_DURATION_MILLISECONDS','ge',duration)]
            group=hashlib.sha256(json.dumps(pred,sort_keys=True).encode()).hexdigest()[:20]
            specs=[dict(family='count'),dict(family='sum'),dict(family='quantile',fields=['IN_BYTES'],q=.5),
                   dict(family='quantile',fields=['IN_BYTES'],q=.95),dict(family='quantile',fields=['FLOW_DURATION_MILLISECONDS'],q=.95),
                   dict(family='frequency',fields=['IN_BYTES','OUT_PKTS'],bins=[[2,1],[3,2],[4,3]][i%3])]
            for spec in specs:
                q=dict(spec,predicates=pred,block=block,group=group,template='public_dense',grid_alignment='public_cut' if duration==0 else 'off_grid',
                       split='calibration' if block in cal else 'evaluation')
                if signature(q) in used:raise ValueError('Previously scored condition reused')
                q['id']=hashlib.sha256(json.dumps(q,sort_keys=True).encode()).hexdigest()[:24];queries.append(q)
    return queries


def calibration_blocks(queries,fraction):
    blocks=sorted({q['block'] for q in queries if q['split']=='calibration'},key=lambda b:hashlib.sha256(('nested-cal:'+b).encode()).digest())
    return set(blocks[:max(1,int(len(blocks)*fraction))])


def freeze():
    target=DEFS/'protocol.json'
    if target.exists():
        p=read(target);verify(p['files']);verify(p['offline_input_files']);verify(p['protected_files']);return p
    original=read(PARENT_DEFS/'protocol.json');verify(original['files']);verify(original['offline_input_files']);verify(original['protected_files'])
    p=copy.deepcopy(original);queries=workload()
    write(DEFS/'queries.json',queries,exclusive=True)
    p.update(version='calibration-size-ladder-v1',registered_utc=now(),scope='Prospective new public-literal questions on previously explored datasets; fixed20/50/100% calibration size diagnostic, no evaluation-based selection',
             query_count=len(queries),query_seed=2026120502,queries_sha256=sha(DEFS/'queries.json'),
             calibration_sizes=ARMS,calibration_blocks={arm:sorted(calibration_blocks(queries,f)) for arm,f in ARMS.items()})
    p['sources']['new100k']['schema_path']='runs/paper_conditional_2026-12-04/summaries/new100k'
    p['sources']['ton100k']['schema_path']='runs/paper_conditional_2026-12-04/summaries/ton100k'
    for source in p['sources'].values():source['scope']=p['scope']
    p['methods']=list(original['methods'])+['grid_then_calibrated_20','grid_then_calibrated_50']
    extra=[Path(__file__).resolve(),ROOT/'tests/test_app_paper_calibration_expand.py',DEFS/'queries.json',PARENT_DEFS/'protocol.json']
    p['files'].update({str(f.relative_to(ROOT)):sha(f) for f in extra})
    write(target,p,exclusive=True);return p


def bind():
    import scripts.paper_conditional_common as common
    common.OUT=OUT;common.DEFS=DEFS
    import scripts.paper_conditional_run as runner
    import scripts.paper_conditional_serve as server
    runner.OUT=server.OUT=OUT;runner.DEFS=server.DEFS=DEFS;runner.os=os
    runner.METHODS=list(common.METHODS)+['grid_then_calibrated_20','grid_then_calibrated_50']
    return runner,server


def child(stage):
    with (OUT/(stage+'.log')).open('a') as log:
        subprocess.run([PYTHON,'-B',str(Path(__file__).resolve()),'--stage',stage],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)


def serve(stage):
    runner,server=bind()
    original_boundary=server.boundary
    def boundary():
        denied=original_boundary()
        def hook(event,args):
            if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
                path=Path(os.fsdecode(args[0])).resolve()
                if OUT in path.parents and any(v in path.parts for v in ('offline_labels','evaluation')):
                    denied.append(str(path));raise PermissionError('Calibration arm labels denied')
        sys.addaudithook(hook);return denied
    server.boundary=boundary
    if stage=='features':server.extract();return
    p=read(DEFS/'protocol.json');queries=read(DEFS/'queries.json');features=read(OUT/'serving/features.json')['cohorts']
    old_write=server.write
    def write_all(path,value,**kwargs):
        if Path(path)==OUT/'serving/decisions.json':
            from app.conditional_stats import ConditionalSynopsis
            for cohort,spec in p['sources'].items():
                synopsis=ConditionalSynopsis(OUT/'summaries'/spec['schema_source'])
                for arm in ('20','50'):
                    rules=read(OUT/f'arms/{arm}/calibration/rules.json')['cohorts'][cohort]
                    for seed in spec['seeds']:
                        for i,q in enumerate(queries):
                            item=features[cohort]['seeds'][str(seed)][i];grid=features[cohort]['grid'][i]
                            answer=server.answer('grid_then_calibrated',q,item,grid,features[cohort]['cutoffs'][str(seed)],rules[str(seed)],p,synopsis)
                            value['cohorts'][cohort].append(dict(method='grid_then_calibrated_'+arm,seed=seed,id=q['id'],family=q['family'],
                                group=q['block'],predicate_group=q['group'],split=q['split'],template=q['template'],**answer))
        if Path(path)==OUT/'serving/decisions_seal.json':
            value['calibration_arm_rules_sha256']={arm:sha(OUT/f'arms/{arm}/calibration/rules.json') for arm in ('20','50')}
        return old_write(path,value,**kwargs)
    server.write=write_all;server.decide()


def run():
    import fcntl
    OUT.mkdir(parents=True,exist_ok=True);lock=(OUT/'run.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=freeze();runner,server=bind();queries=read(DEFS/'queries.json')
    if (OUT/'completed.json').exists():return
    def state(step):write(OUT/'state.json',dict(status='running',step=step,pid=os.getpid(),utc=now(),**FLAGS))
    try:
        state('build_synopses_and_retained_features');runner.build_summaries(p);child('features')
        features=read(OUT/'serving/features.json')['cohorts'];source=OUT/'serving/features.json'
        for arm,fraction in ARMS.items():
            state('calibrate_'+arm+'_percent');blocks=set(p['calibration_blocks'][arm])
            subset=[dict(q,split='calibration' if q['split']=='calibration' and q['block'] in blocks else 'development' if q['split']=='calibration' else q['split']) for q in queries]
            dest=OUT if arm=='100' else OUT/'arms'/arm
            if dest!=OUT:
                target=dest/'serving/features.json';target.parent.mkdir(parents=True,exist_ok=True);os.link(source,target)
            runner.OUT=dest;runner.calibrate(p,features,subset)
        runner.OUT=OUT
        state('seal_all_fixed_calibration_arms');child('decisions')
        seal=read(OUT/'serving/decisions_seal.json')
        for arm,expected in seal['calibration_arm_rules_sha256'].items():
            if sha(OUT/f'arms/{arm}/calibration/rules.json')!=expected:raise ValueError('Arm calibration seal changed')
        state('independent_sql_scoring');runner.evaluate(p,features,queries)
        verify(p['files']);verify(p['offline_input_files']);verify(p['protected_files'])
        write(OUT/'completed.json',dict(status='completed',serving_raw_reads=0,serving_label_reads=0,utc=now(),**FLAGS),exclusive=True)
        write(OUT/'state.json',dict(status='completed',utc=now(),**FLAGS))
    except BaseException as exc:
        write(OUT/'state.json',dict(status='failed',error=repr(exc),utc=now(),**FLAGS));raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--stage',choices=['features','decisions']);args=parser.parse_args()
    serve(args.stage) if args.stage else run()
