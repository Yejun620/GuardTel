"""Offline source-row-disjoint nested archive preparation, never serving code."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_followup_common import *


def select_indices(total,excluded,n,seed):
    import numpy as np
    excluded=np.asarray(excluded,dtype='int64')
    if len(np.unique(excluded))!=len(excluded) or np.any(excluded<0) or np.any(excluded>=total):
        raise ValueError('Invalid exclusion indices')
    choices=np.setdiff1d(np.arange(total,dtype='int64'),excluded,assume_unique=False)
    if n>len(choices):raise ValueError('Insufficient disjoint rows')
    return np.random.default_rng(seed).choice(choices,n,replace=False)


def prepare():
    import numpy as np
    import pandas as pd
    from app.paper_stats import COLUMNS
    p=read(DEFS/'protocol.json');verify(p)
    ready=OUT/'data_ready.json'
    if ready.exists():
        for a in read(ready)['archives'].values():
            if sha(ROOT/a['path'])!=a['sha256']:raise ValueError('Prepared archive changed')
        return
    raw=ROOT/p['archive']['raw_path']
    if sha(raw)!=p['archive']['raw_sha256']:raise ValueError('Raw trace changed')
    excluded=np.load(ROOT/p['archive']['exclude_source_rows'],allow_pickle=False)
    total=sum(len(c) for c in pd.read_csv(raw,usecols=[COLUMNS[0]],chunksize=200000))
    chosen=select_indices(total,excluded,p['archive']['parent_rows'],p['archive']['sampling_seed'])
    # Random prefix gives nested uniform subsets. Output order follows source row order.
    memberships={n:np.sort(chosen[:n]) for n in p['archive']['nested_sizes']}
    chunks={n:[] for n in memberships};offset=0
    for frame in pd.read_csv(raw,usecols=list(COLUMNS),chunksize=200000):
        for n,indices in memberships.items():
            sub=indices[(indices>=offset)&(indices<offset+len(frame))]-offset
            if len(sub):chunks[n].append(frame.iloc[sub][list(COLUMNS)])
        offset+=len(frame)
    archives={}
    for n,parts in chunks.items():
        dest=DATA/str(n);dest.mkdir(parents=True,exist_ok=True)
        frame=pd.concat(parts,ignore_index=True);values=frame.to_numpy(dtype=float)
        if len(frame)!=n or not np.isfinite(values).all() or np.any(values<0):raise ValueError('Invalid archive')
        path=dest/'selected.csv';frame.to_csv(path,index=False)
        np.save(dest/'source_rows.npy',memberships[n])
        archives[str(n)]=dict(path=str(path.relative_to(ROOT)),sha256=sha(path),rows=n,columns=list(COLUMNS),
            source_rows=str((dest/'source_rows.npy').relative_to(ROOT)),source_rows_sha256=sha(dest/'source_rows.npy'))
    if np.intersect1d(chosen,excluded).size:raise AssertionError('Row leakage')
    write(ready,dict(status='completed',raw_rows=total,old_rows_excluded=len(excluded),
        old_source_overlap=0,nested=True,same_trace=True,archives=archives,**FLAGS),exclusive=True)


if __name__=='__main__':prepare()
