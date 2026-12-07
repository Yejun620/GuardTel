#!/usr/bin/env python3
"""Stage1: label-free conditional sampling with paired coarse-cluster splits."""
import bisect
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.guard_automation_common import OUT,DEFS,FLAGS,read,write,sha,protected_files,verify
from scripts.audit_team_query_history import PRIVATE,queries,identity
from scripts.prepare_research_suites import complement_groups
from scripts.build_grid_synopsis import public_cuts
from studio.ports import KNOWN_PORTS
from guardtel.query import COLUMNS,validate


def prepare():
    if DEFS.exists():raise FileExistsError('Conditional definitions already exist')
    from guardtel.contract import load_contract
    load_contract(require_frozen=True)
    pins=protected_files();verify(pins)
    excluded=set()
    roots=[ROOT/'configs',ROOT/'app',ROOT/'sunghyun_lab/guard3',PRIVATE/'configs',
           ROOT/'team_workspaces/bilol-calibration/configs',ROOT/'team_workspaces/bilol-retention/configs']
    for path in sorted({p for root in roots if root.exists() for p in root.rglob('*.json')}):
        excluded.update(identity(q,True) for q in queries(read(path)))
    grids=read(ROOT/'configs/evaluation/contract_v1.json')['calibration']['grids'];fine=public_cuts('fine')
    ports=sorted({p.port for p in KNOWN_PORTS});numeric=[c for c in COLUMNS if c not in ('PROTOCOL','L4_SRC_PORT','L4_DST_PORT')]
    rng=random.Random(2026112703);target=256
    from app.grid_synopsis import GridSynopsis
    retained=ROOT/'runs/team_research_2026-11-26/grids/fine';summary=GridSynopsis(retained)
    contract=read(ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json')
    pools={name:[] for name in ('tuning','calibration','conditional_validation','mixed_validation')}
    counts={name:{'count':0,'sum':0} for name in ('tuning','calibration','conditional_validation')}
    clusters=set();mixed_cells={}
    for family in ('public','interior'):
        for stratum in ('operator','general'):
            for arity in (2,3):mixed_cells[(family,stratum,arity)]=0
    OUT.mkdir(parents=True,exist_ok=True);DEFS.mkdir(parents=True)
    design=dict(version='guard-automation-v1',seed=2026112703,conditional_per_aggregate_per_split=target,
        mixed_validation_groups=512,split='SHA256 of polarity-independent public-bin cluster, modulo4; paired COUNT/SUM stay together',
        calibration_family_size=54,calibration_rule='One cutoff per score/aggregate/seed fixed using tuning only; separate calibration screen empirical<=.05 and adjusted binomial upper<=.10',
        score_families=['g2','interval_width','postrepair_logit'],source_model_families_max=3,
        gpu9_need=dict(sum_nae_min=.05,sum_serious_fraction_min=.10),
        gpu10_need=dict(invalid_joint_mass_min=.05,category_error_fraction_min=.10),
        gpu11_pilot_pass=dict(sum_error_reduction_min=.10,no_increase_in_serious_errors=True,acceptable_answers_not_lower=True),
        sequence=list(range(1,12)),gpu_order='9 then10 then11, one GPU process at a time, each conditional decision recorded',
        randomness_offsets=[100000,200000,300000],protected_files=pins,**FLAGS)
    write(OUT/'design.json',design,True)
    write(OUT/'stage1/progress.json',dict(state='running',selected=counts,**FLAGS))
    accepted_groups=0
    for attempt in range(800000):
        complete=all(v>=target for c in counts.values() for v in c.values()) and all(v>=64 for v in mixed_cells.values())
        if complete:break
        family=rng.choice(('public','interior'));stratum=rng.choice(('operator','general'));arity=rng.choice((2,3))
        columns=sorted(rng.sample(['PROTOCOL','L4_DST_PORT','IN_BYTES'] if stratum=='operator' else list(COLUMNS),arity))
        if stratum=='general' and set(columns)<={'PROTOCOL','L4_DST_PORT','IN_BYTES'}:continue
        changed=rng.choice([c for c in columns if c in numeric]) if any(c in numeric for c in columns) else None
        if family=='interior' and changed is None:continue
        atoms=[];cluster=[]
        for c in columns:
            if c=='PROTOCOL':value,op=rng.choice([1,6,17]),rng.choice(['eq','ne'])
            elif c.endswith('_PORT'):value,op=rng.choice(ports if stratum=='operator' else grids[c]),rng.choice(['eq','ne'])
            else:
                op=rng.choice(['lt','ge'])
                if family=='interior' and c==changed:
                    intervals=[(a,b) for a,b in zip(grids[c][:-1],grids[c][1:]) if b-a>2]
                    a,b=rng.choice(intervals);value=rng.randint(a+1,b-1)
                    if value in fine[c]:value=next((v for v in range(a+1,min(b,a+20)) if v not in fine[c]),value)
                else:value=rng.choice([128,1024,8192,65536] if stratum=='operator' else grids[c])
            atoms.append(dict(column=c,operator=op,value=value))
            location=('edge',value) if value in fine[c] else ('bin',bisect.bisect_right(fine[c],value)-1)
            cluster.append((c,location))
        if family=='interior' and not any(a['column'] in numeric and a['value'] not in fine[a['column']] for a in atoms):continue
        coarse=hashlib.sha256(json.dumps(cluster,separators=(',',':')).encode()).hexdigest()
        if coarse in clusters:continue
        partition=int(coarse[:12],16)%4
        if partition<3 and family!='interior':continue
        if partition==3 and mixed_cells[(family,stratum,arity)]>=64:continue
        q=dict(aggregate=dict(function='count',column=None),predicates=atoms);validate(q);group=identity(q,True)
        if group in excluded or any(g in excluded for g in complement_groups(q)):continue
        name=('tuning','calibration','conditional_validation','mixed_validation')[partition]
        pair=[];eligibility={}
        for fn,col in (('count',None),('sum','IN_BYTES')):
            query=dict(q,aggregate=dict(function=fn,column=col),id=f'auto_{name}_{group[:16]}_{fn}',
                       group=group,cluster=coarse,family=family,stratum=stratum,partition=name)
            gap=summary.ask(query,contract)['estimate'] is None
            eligibility[fn]=gap and partition<3 and counts[name][fn]<target
            query['calibration_eligible']=eligibility[fn];pair.append(query)
        clusters.add(coarse)
        if partition<3 and not any(eligibility.values()):continue
        excluded.add(group);accepted_groups+=1;pools[name].extend(pair)
        if partition<3:
            for fn in eligibility:counts[name][fn]+=int(eligibility[fn])
        else:mixed_cells[(family,stratum,arity)]+=1
        if accepted_groups%100==0:
            write(OUT/'stage1/progress.json',dict(state='running',attempts=attempt+1,selected=counts,mixed_groups=sum(mixed_cells.values()),**FLAGS))
            print('Selected conditional groups',accepted_groups,counts,flush=True)
    else:raise RuntimeError('Insufficient distinct serving-visible clusters; no duplicates substituted')
    specifications={}
    for name,rows in pools.items():
        path=DEFS/(name+'.json');write(path,dict(queries=rows,oracle_answers_computed=False),True)
        specifications[name]=dict(path=str(path.relative_to(ROOT)),sha256=sha(path),queries=len(rows),groups=len(rows)//2)
    write(OUT/'stage1/report.json',dict(state='completed',suites=specifications,eligible=counts,
        coarse_clusters=len(clusters),selected_groups=accepted_groups,attempts=attempt+1,
        selection_used_oracle=False,synopsis_metadata_sha256=sha(retained/'metadata.json'),
        limitations=['Coarse-cluster separation reduces near-duplicate leakage; it does not establish deployment independence.',
                     'Conditional calibration targets the fine synopsis abstention region, not the full workload.'],**FLAGS),True)
    verify(pins);print(json.dumps(dict(state='completed',eligible=counts,suites=specifications)),flush=True)


if __name__=='__main__':
    try:prepare()
    except BaseException as error:
        if (OUT/'stage1/progress.json').exists():
            value=read(OUT/'stage1/progress.json');value.update(state='failed',error=f'{type(error).__name__}: {error}')
            write(OUT/'stage1/progress.json',value)
        raise
