"""Seal all paper-adapter predictions with raw and grading paths denied."""
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]


def boundary():
    denied=[]
    forbidden=[ROOT/'data',ROOT/'runs/oracle',ROOT/'runs/paper_benchmark_2026-12-02/evaluation',
               ROOT/'runs/paper_benchmark_2026-12-02/offline_labels']
    def audit(event,args):
        if event=='import' and args[0] in ('guardtel.oracle','guardtel.offline'):
            denied.append(args[0]); raise PermissionError('Offline imports denied')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if (any(path==p or p in path.parents for p in forbidden)
                    or any(word in path.name.lower() for word in ('truth','graded','final_queries'))):
                denied.append(str(path)); raise PermissionError('Offline labels/raw data denied')
    sys.addaudithook(audit)
    try: open(ROOT/'data/__paper_boundary_probe__')
    except PermissionError: pass
    else: raise AssertionError('Audit hook inactive')
    denied.clear(); return denied


def run():
    denied=boundary()
    import numpy as np
    import pandas as pd
    from app.paper_stats import Table,COLUMNS,BIN_STARTS,features,cutoff,hybrid,entropy
    from app.grid_synopsis import GridSynopsis
    from scripts.paper_common import ROOT,OUT,DEFS,FLAGS,SEEDS,read,write,sha
    from scripts.paper_upstream import count_sketch
    p=read(DEFS/'protocol.json');queries=read(DEFS/'queries.json')
    if sha(DEFS/'queries.json')!=p['queries_sha256']: raise ValueError('Query checksum changed')
    manifest=read(OUT/'stage7/completed.json')
    for path,expected in manifest['retained_files'].items():
        if sha(ROOT/path)!=expected: raise ValueError('Retained input changed: '+path)
    N=p['archive']['rows'];B=p['retained']['batches']
    native={};batch={};points={};supports={};spreads={}
    for seed in SEEDS:
        values=np.load(OUT/f'retained/seed{seed}/bank.npz',allow_pickle=False)['values']
        table=Table(values,N);native[seed]=table
        batch[seed]=[Table(a,N) for a in np.array_split(values,B)]
        points[seed]=[];supports[seed]=[];spreads[seed]=[]
        for q in queries:
            value,support=table.evaluate(q)
            draws=[t.evaluate(q) for t in batch[seed]]
            points[seed].append(value)
            supports[seed].append(float(np.mean([a[1] for a in draws])))
            spreads[seed].append([a[0] for a in draws])
        write(OUT/'serving/progress.json',dict(step='native statistics',seed=seed))
    synopsis=GridSynopsis(OUT/'summary')
    contract={'serious_error':{'tau_rel':0.5,'tau_abs':{'count':10,'sum:IN_BYTES':49368.737}}}
    summary=[]
    for q in queries:
        if q['family'] in ('count','sum'):
            query=dict(aggregate={'function':q['family']},predicates=q['predicates'])
            if q['family']=='sum': query['aggregate']['column']='IN_BYTES'
            answer=synopsis.ask(query,contract)
            summary.append(dict(id=q['id'],point=answer['estimate'],interval=answer['interval']))
        else: summary.append(dict(id=q['id'],point=None,interval=None,unsupported=True))
    output=dict(native={},copula={},summary=summary,sketch=[],sketch_upstream=[],cutoffs={},**FLAGS)
    coverages=p['protection']['coverage_grid']
    for seed in SEEDS:
        rows=[]; family_cutoffs={};evidence=[]
        for i,q in enumerate(queries):
            evidence.append(features(q,points[seed][i],supports[seed][i],spreads[seed][i],
                            [points[other][i] for other in SEEDS if other!=seed]))
        for family in sorted({q['family'] for q in queries}):
            ix=[i for i,q in enumerate(queries) if q['split']=='calibration' and q['family']==family]
            if not ix: raise ValueError('No calibration groups for '+family)
            family_cutoffs[family]={str(c):{score:cutoff([evidence[i][score] for i in ix],c)
                for score in ('gate_score','simple_score')} for c in coverages}
        for i,q in enumerate(queries):
            point=points[seed][i];f=evidence[i]
            decisions={'off':point};sources={'off':'MODEL'}
            for coverage in coverages:
                for name,score in (('guard','gate_score'),('simple','simple_score')):
                    accepted=f['support']>0 and f[score]<=family_cutoffs[q['family']][str(coverage)][score]
                    key=f'{name}@{coverage}'
                    decisions[key]=point if accepted else None
                    sources[key]='MODEL' if accepted else 'ABSTAIN'
                    if name=='guard' and coverage==p['protection']['primary_coverage']:
                        sy=summary[i];data=None if sy['interval'] is None else dict(interval=sy['interval'],estimate=sy['point'])
                        decisions['hybrid'],sources['hybrid']=hybrid(point,accepted,data,q)
            rows.append(dict(id=q['id'],point=point,evidence=f,decisions=decisions,sources=sources))
        output['native'][str(seed)]=rows;output['cutoffs'][str(seed)]=family_cutoffs
    for seed in SEEDS:
        values=np.load(OUT/f'copula/seed{seed}.npz',allow_pickle=False)['values']
        table=Table(values,N)
        output['copula'][str(seed)]=[dict(id=q['id'],point=table.evaluate(q)[0]) for q in queries]
    CS=count_sketch();metadata=read(OUT/'sketch/metadata.json')
    if sha(OUT/'sketch/sketches.npz')!=metadata['npz_sha256']: raise ValueError('Sketch changed')
    with np.load(OUT/'sketch/sketches.npz',allow_pickle=False) as arrays:
        for variant,suffix in (('sketch','_matrix'),('sketch_upstream','_upstream_matrix')):
            cache={}
            for name,spec in metadata['spec'].items():
                sketch=CS(spec['width'],spec['depth'],rho=None);sketch.C=arrays[name+suffix]
                vocab=arrays[name+'_vocab'];freq=np.maximum(sketch.batch_query(pd.Series(vocab)),0)
                freq=freq/freq.sum() if freq.sum()>0 else None
                cache[name]=(vocab,freq)
            for q in queries:
                family=q['family'];point=None
                if family in ('quantile','entropy'):
                    col=q['fields'][0];vocab,freq=cache['column_'+str(COLUMNS.index(col))]
                    if freq is not None and family=='quantile':
                        point=float(vocab[min(np.searchsorted(np.cumsum(freq),q['q']),len(vocab)-1)])
                    elif freq is not None:
                        codes=np.searchsorted(BIN_STARTS[col],vocab,side='right')-1
                        point=entropy(np.bincount(codes,weights=freq,minlength=9))
                elif family=='frequency':
                    i,j=[COLUMNS.index(c) for c in q['fields']];vocab,freq=cache[f'pair_{i}_{j}']
                    if freq is not None:point=float(freq[vocab==q['bins'][0]*9+q['bins'][1]].sum())
                output[variant].append(dict(id=q['id'],point=point,
                    unsupported=family not in ('quantile','entropy','frequency'),
                    unavailable=family in ('quantile','entropy','frequency') and point is None))
    if denied: raise PermissionError('Serving attempted offline access: '+str(denied))
    output['boundary']=dict(blocked_accesses=denied,raw_reads=0,label_reads=0,probe_passed=True)
    output['retained_manifest_sha256']=sha(OUT/'stage7/completed.json')
    write(OUT/'serving/predictions.json',output,exclusive=True)
    write(OUT/'serving/seal.json',dict(predictions_sha256=sha(OUT/'serving/predictions.json'),
        protocol_sha256=sha(DEFS/'protocol.json'),workload_sha256=sha(DEFS/'queries.json'),
        boundary=output['boundary'],**FLAGS),exclusive=True)
    print('Sealed retained-only predictions; forbidden reads = 0',flush=True)


if __name__=='__main__':run()
