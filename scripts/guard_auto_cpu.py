#!/usr/bin/env python3
"""Sequential transfer, Monte Carlo, error-tail and global-grid CPU studies."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor,as_completed
import copy
import io
import json
from pathlib import Path
import subprocess
import sys
import zipfile
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.guard_automation_common import OUT,FLAGS,CPU_ENV,read,write,sha,item,invoke,metric,bad,verify
from scripts.guard_auto_calibrate import suites,contract,score_report


def transport(policy,cases):
    result=copy.deepcopy(policy)
    result['cutoffs']={case:copy.deepcopy(policy['transfer_cutoffs']) for case in cases}
    return result


def extract(directory,cases,qs):
    directory.mkdir(parents=True,exist_ok=True)
    pins={};result={}
    for case,v in cases.items():
        index=read(ROOT/v['runtime']/'serving_index.json')
        for e in (index['pools'],index['summary'],*index['references'].values()):
            assert sha(ROOT/e['path'])==e['sha256'];pins[e['path']]=e['sha256']
        p=ROOT/v['runtime']/'serving_index.json';pins[str(p.relative_to(ROOT))]=sha(p)
        for name in ('metadata.json','cells.npz'):
            p=ROOT/v['synopsis']/name;pins[str(p.relative_to(ROOT))]=sha(p)
    write(directory/'inputs.json',dict(cases=cases,files=pins),True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs={pool.submit(invoke,dict(**v,queries=qs)):case for case,v in cases.items()}
        for f in as_completed(jobs):
            case=jobs[f];result[case]=f.result();write(directory/'features'/(case+'.json'),result[case],True)
            print('Served',case,len(result[case]),flush=True)
    verify(pins)
    write(directory/'commitment.json',dict(before_truth=True,features={case:item(directory/'features'/(case+'.json')) for case in result},**FLAGS),True)
    return result


def stage4():
    import pandas as pd
    from scripts.build_grid_synopsis import build,public_cuts
    from guardtel.executor import ColumnarTable
    d=OUT/'stage4';groups=suites();qs=groups['conditional_validation']+groups['mixed_validation']
    cases={};contracts={};synopses={};truth={}
    for regime,seeds in (('stage1_seed_extension',(45,46,47)),('stage2_disjoint_archive',(42,43,44))):
        for seed in seeds:
            runtime=ROOT/f'runs/team_experiment_sequence_2026-11-24/{regime}/runtime/seed{seed}'
            c=read(runtime/'serving_index.json')['contract'];contracts[regime]=c
            if regime not in synopses:
                if regime=='stage1_seed_extension':synopses[regime]='runs/team_research_2026-11-26/grids/fine'
                else:
                    source=ROOT/c['archive_path'];assert sha(source)==c['archive_sha256']
                    target=d/'disjoint_fine';build(pd.read_csv(source),public_cuts('fine'),target,c['archive_sha256'])
                    synopses[regime]=str(target.relative_to(ROOT))
            cases[f'{regime}_seed{seed}']=dict(runtime=str(runtime.relative_to(ROOT)),synopsis=synopses[regime])
    features=extract(d,cases,qs);policy=transport(read(OUT/'stage3/policy.json'),cases)
    reports={}
    for regime,c in contracts.items():
        if regime=='stage1_seed_extension':labels=read(OUT/'stage2/labels.json')
        else:
            source=ROOT/c['archive_path'];assert sha(source)==c['archive_sha256']
            raw=ColumnarTable.from_csv(source);labels={q['id']:raw.execute(q,raw.rows)['estimate'] for q in qs}
        write(d/(regime+'_labels.json'),labels,True)
        selected={case:rows for case,rows in features.items() if case.startswith(regime)}
        reports[regime]={name:score_report(selected,groups[name],labels,c,policy)
                         for name in ('conditional_validation','mixed_validation')}
    write(d/'report.json',dict(state='completed',suites=reports,
        scope='Transported frozen policy; descriptive validation, no independent calibration guarantee. Conditional queries selected on archive A.',
        new_training_runs=0,**FLAGS),True)


def build_rng(offset):
    # Separate audited process: original training rows and query labels unavailable.
    from scripts.guard_auto_boundary import generation_boundary
    attempts=generation_boundary()
    import numpy as np
    import pandas as pd
    import torch
    torch.set_num_threads(2)
    from app.byte_backoff import ByteBackoff
    from app.context_byte_correction import ContextByteCorrection
    from scripts.evaluate_team_byte_head import npz
    d=OUT/'stage5'/f'rng_{offset}';references={};indices={};provenance={}
    for seed in (42,43,44):
        base=ROOT/f'runs/team_seed_stability_2026-11-21/100k/seed{seed}'
        index=read(base/'serving_index.json');p=ROOT/index['pools']['path'];assert sha(p)==index['pools']['sha256']
        with np.load(p,allow_pickle=False) as bank:source={k:bank[k].astype(np.int64) for k in bank.files}
        arrays={k:v.copy() for k,v in source.items()}
        head=ROOT/f'runs/team_byte_head_2026-11-21/seed{seed}'
        bundle=ROOT/f'runs/team_seed_stability_2026-11-21/100k/models/seed{seed}'
        context=ContextByteCorrection(head,bundle);backoff=ByteBackoff(head,bundle)
        n=index['contract']['per_pool_rows']
        for i,s in enumerate(index['contract']['pool_seeds']):
            sl=slice(i*n,(i+1)*n);block={k:v[sl] for k,v in source.items()}
            known,_=context.apply(block,s+offset);arrays['IN_BYTES'][sl],_=backoff.apply(block,known,s+offset)
        target=d/f'seed{seed}';target.mkdir(parents=True,exist_ok=False);npz(target/'pools.npz',arrays)
        frame=pd.read_csv(ROOT/f'runs/team_scale100k_2026-11-21/native_seed{seed}/synthetic.csv')
        values={k:frame[k].to_numpy() for k in frame.columns}
        known,_=context.apply(values,2000+seed+offset);frame['IN_BYTES'],_=backoff.apply(values,known,2000+seed+offset)
        frame.to_csv(target/'reference.csv',index=False);references[seed]=item(target/'reference.csv')
        old=read(ROOT/f'runs/team_strengthening_2026-11-27/context_backoff/seed{seed}/serving_index.json')
        indices[seed]=dict(old,pools=item(target/'pools.npz'))
        for k in source:
            if k!='IN_BYTES':assert np.array_equal(source[k],arrays[k])
        provenance[str(seed)]=dict(source=item(p),head_manifest=item(head/'manifest.json'),pool=item(target/'pools.npz'))
    for seed,index in indices.items():
        index['references']={f'seed{s}':v for s,v in references.items() if s!=seed}
        write(d/f'seed{seed}/serving_index.json',index,True)
    assert not attempts
    write(d/'generation.json',dict(rng_offset=offset,non_byte_fields_unchanged=True,weights_unchanged=True,
        thresholds_recalibrated=False,provenance=provenance,forbidden_attempts=attempts,**FLAGS),True)


def stage5():
    d=OUT/'stage5';groups=suites();qs=groups['tuning']+groups['mixed_validation'];all_cases={};features={}
    for offset in read(OUT/'design.json')['randomness_offsets']:
        d.mkdir(parents=True,exist_ok=True)
        with (d/f'build_rng_{offset}.log').open('x') as log:
            subprocess.run([sys.executable,'-B',__file__,'--build-rng',str(offset)],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=subprocess.STDOUT,check=True)
        cases={f'rng{offset}_seed{s}':dict(runtime=str((d/f'rng_{offset}/seed{s}').relative_to(ROOT)),
            synopsis='runs/team_research_2026-11-26/grids/fine') for s in (42,43,44)}
        features.update(extract(d/f'rng_{offset}/evaluation',cases,qs));all_cases.update(cases)
    # The same per-training-seed thresholds/risk models are held fixed across draws.
    policy=read(OUT/'stage3/policy.json')
    for case in all_cases:policy['cutoffs'][case]=copy.deepcopy(policy['cutoffs']['backoff_seed'+case.split('seed')[-1]])
    labels=read(OUT/'stage2/labels.json');c=contract()
    result={name:score_report(features,groups[name],labels,c,policy) for name in ('tuning','mixed_validation')}
    write(d/'report.json',dict(state='completed',suites=result,cases=all_cases,
        scope='Byte sampling variation under frozen weights and frozen Gate; no new calibration claims',new_training_runs=0,**FLAGS),True)


def points(rows,c,policy,case):
    from app.conditional_guard import answer,METHODS
    from app.refined_guard import project
    result=dict(raw_model=[r['model_estimate'] for r in rows],summary=[r['summary']['estimate'] for r in rows],
        projected_g2=[r['summary']['estimate'] if r['summary']['estimate'] is not None else
                      project(r['model_estimate'],r['summary']['interval']) if r['g2_decision']=='ANSWER' else None for r in rows])
    for method in METHODS:
        result[method]=[answer(r,c,method,policy['cutoffs'][case][method][r['query']['aggregate']['function']],
                              policy.get('models',{}).get(r['query']['aggregate']['function'])) for r in rows]
    return result


def stage6():
    import numpy as np
    groups=suites();labels=read(OUT/'stage2/labels.json');c=contract();policy=read(OUT/'stage3/policy.json')
    result={};stats=read(OUT/'stage2/archive_stats.json')
    for seed in (42,43,44):
        case=f'backoff_seed{seed}';rows=read(OUT/f'stage2/features/{case}.json')
        result[case]={}
        for name in ('conditional_validation','mixed_validation'):
            selected=[r for r in rows if r['query']['partition']==name];qs=[r['query'] for r in selected]
            support={r['query']['group']:labels[r['query']['id']] for r in selected if r['query']['aggregate']['function']=='count'}
            result[case][name]={}
            for method,values in points(selected,c,policy,case).items():
                tails={}
                for fn in ('count','sum'):
                    for stratum in ('all','nonzero','rare_1_to_99','zero'):
                        indices=[i for i,q in enumerate(qs) if q['aggregate']['function']==fn and values[i] is not None
                            and (stratum=='all' or stratum=='nonzero' and labels[q['id']]>0 or
                                 stratum=='rare_1_to_99' and 0<support[q['group']]<100 or stratum=='zero' and labels[q['id']]==0)]
                        errors=[abs(values[i]-labels[qs[i]['id']]) for i in indices]
                        denom=stats['rows'] if fn=='count' else stats['total_bytes']
                        tails[fn+'/'+stratum]=dict(answered=len(indices),mae=float(np.mean(errors)) if errors else None,
                            median=float(np.median(errors)) if errors else None,p95=float(np.quantile(errors,.95)) if errors else None,
                            normalized_mae=float(np.mean(errors))/denom if errors else None)
                result[case][name][method]=dict(tails=tails,relative_tolerance={str(t):metric(values,qs,labels,c,t) for t in (.10,.25,.50)})
    write(OUT/'stage6/report.json',dict(state='completed',cases=result,
        scope='Sensitivity diagnostics only; primary relative tolerance stays0.50 and original absolute floors are preserved',**FLAGS),True)


def cost(directory):
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for i,p in enumerate(sorted(directory.iterdir())):
            info=zipfile.ZipInfo(f'{i:02d}/{p.name}',date_time=(1980,1,1,0,0,0))
            z.writestr(info,p.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    return len(stream.getvalue())


def stage7():
    import pandas as pd
    from app.grid_synopsis import GridSynopsis
    from scripts.build_grid_synopsis import build,public_cuts
    d=OUT/'stage7';groups=suites();c=contract();fine=public_cuts('fine')
    # Only tuning definitions inform cuts. Preserve categorical partition and global joint construction.
    ranked=Counter((a['column'],a['value']) for q in groups['tuning'] if q['aggregate']['function']=='count'
        for a in q['predicates'] if a['column'] not in ('PROTOCOL','L4_DST_PORT','L4_SRC_PORT') and a['value'] not in fine[a['column']])
    additions=[key for key,n in sorted(ranked.items(),key=lambda v:(-v[1],v[0]))]
    source=ROOT/c['archive_path'];assert sha(source)==c['archive_sha256'];frame=pd.read_csv(source)
    ledger=[]
    for base in ('medium','fine'):
        for k in (0,2,4,8,12,16,24,32):
            cuts=copy.deepcopy(public_cuts(base))
            # All public categorical boundaries are retained, even in the medium numeric grid.
            for column in ('PROTOCOL','L4_DST_PORT','L4_SRC_PORT'):cuts[column]=fine[column]
            for col,value in additions[:k]:cuts[col]=sorted({*cuts[col],value,value+1})
            target=d/'candidates'/f'{base}_{k:02d}';build(frame,cuts,target,c['archive_sha256'])
            grid=GridSynopsis(target);answers=[grid.ask(q,c)['estimate'] for q in groups['tuning']]
            ledger.append(dict(name=f'{base}_{k:02d}',path=str(target.relative_to(ROOT)),bytes=cost(target),
                tuning_answered=sum(v is not None for v in answers),cells=grid.meta['observed_cells']))
    baseline=ROOT/'runs/team_research_2026-11-26/grids/fine';budget=cost(baseline)
    # Include original fine as an explicit feasible control; choose before validation execution.
    grid=GridSynopsis(baseline)
    ledger.append(dict(name='original_fine',path=str(baseline.relative_to(ROOT)),bytes=budget,
        tuning_answered=sum(grid.ask(q,c)['estimate'] is not None for q in groups['tuning']),cells=grid.meta['observed_cells']))
    chosen=max((r for r in ledger if r['bytes']<=budget),key=lambda r:(r['tuning_answered'],-r['bytes'],r['name']))
    write(d/'selection.json',dict(budget=budget,candidates=ledger,chosen=chosen,selection_used_query_answers=False,
        selection='Max tuning interval-certified coverage under same actual DEFLATE6 cost; original fine is feasible control'),True)
    predictions={}
    for name,spec in (('selected',chosen),('original_fine',ledger[-1])):
        grid=GridSynopsis(ROOT/spec['path']);predictions[name]={part:[grid.ask(q,c) for q in groups[part]]
            for part in ('conditional_validation','mixed_validation')}
    write(d/'predictions.json',predictions,True)
    write(d/'commitment.json',dict(predictions=item(d/'predictions.json'),before_truth_comparison=True,**FLAGS),True)
    labels=read(OUT/'stage2/labels.json')
    results={name:{part:metric([r['estimate'] for r in rows],groups[part],labels,c) for part,rows in parts.items()}
             for name,parts in predictions.items()}
    write(d/'report.json',dict(state='completed',selection=chosen,budget=budget,suites=results,
        scope='Global joint grid, workload definitions only; no answer table, no model-policy calibration carried to a changed abstention region',**FLAGS),True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--stage',type=int,choices=(4,5,6,7));p.add_argument('--build-rng',type=int);a=p.parse_args()
    if a.build_rng is not None:build_rng(a.build_rng)
    else:{4:stage4,5:stage5,6:stage6,7:stage7}[a.stage]()
