#!/usr/bin/env python3
"""Offline public-cut box aggregation; no query definitions or labels are read."""
import hashlib
import heapq
import json
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/'src')]
from guardtel.query import COLUMNS
from scripts.build_grid_synopsis import public_cuts, build as build_grid


def augmented_cuts():
    result = public_cuts('fine')
    for column in COLUMNS:
        values = result[column]
        if column not in ('PROTOCOL','L4_SRC_PORT','L4_DST_PORT'):
            mids = [(a+b)//2 for a,b in zip(values[:-1],values[1:]) if b-a>2]
            values = sorted(set(values+mids+[v+1 for v in mids]+[2**k for k in range(41)]))
        result[column] = values
    return result


def build_boxes(frame, directory, source_sha256, minimum=32, checkpoints=(1,32,64,128,256,512,1024)):
    directory = Path(directory)
    if directory.exists():
        raise FileExistsError('Preserve adaptive construction')
    directory.mkdir(parents=True)
    columns = list(COLUMNS)
    data = frame[columns].to_numpy(dtype=np.int64)
    if len(data)==0 or np.any(data<0):
        raise ValueError('Nonempty nonnegative archive required')
    cuts = augmented_cuts()
    bins = np.column_stack([np.searchsorted(cuts[c],data[:,i],side='right')-1 for i,c in enumerate(columns)])
    byte = data[:,columns.index('IN_BYTES')]
    byte_total = int(sum(map(int,byte)))
    weight = .5/len(data)+.5*byte/max(1,byte_total)
    endpoints = {c:np.asarray(cuts[c][1:]+[np.iinfo(np.int64).max+1],dtype=object)-1 for c in columns}
    scales = np.array([np.log1p(max(1,cuts[c][-1])) for c in columns])
    def box(ids):
        lo,hi = bins[ids].min(axis=0),bins[ids].max(axis=0)
        low = np.array([cuts[c][lo[i]] for i,c in enumerate(columns)],float)
        high = np.array([endpoints[c][hi[i]] for i,c in enumerate(columns)],float)
        uncertainty = float(weight[ids].sum()*((np.log1p(high)-np.log1p(low))/scales).sum())
        return lo,hi,uncertainty
    def split(ids):
        _,_,parent = box(ids)
        best = None
        for j,c in enumerate(columns):
            order = np.argsort(data[ids,j],kind='stable'); ordered = ids[order]
            cumulative = np.cumsum(weight[ordered]); med = min(len(ids)-1,int(np.searchsorted(cumulative,cumulative[-1]/2)))
            values = (int(data[ordered[med],j]),int(data[ordered[len(ids)//2],j]))
            thresholds = set()
            for v in values:
                k = int(np.searchsorted(cuts[c],v))
                thresholds.update(cuts[c][max(0,k-1):min(len(cuts[c]),k+2)])
            for threshold in sorted(thresholds):
                mask = data[ids,j]<threshold
                if int(mask.sum())<minimum or len(ids)-int(mask.sum())<minimum:
                    continue
                left,right = ids[mask],ids[~mask]
                gain = parent-box(left)[2]-box(right)[2]
                key = (gain,-j,-threshold)
                if best is None or key>best[0]:
                    best = (key,left,right)
        return best
    leaves,heap = {0:np.arange(len(data))},[]
    serial = 1
    def push(key,ids):
        candidate = split(ids)
        if candidate is not None and candidate[0][0]>1e-14:
            heapq.heappush(heap,(-candidate[0][0],key,candidate[1],candidate[2]))
    push(0,leaves[0])
    snapshots = []
    def save():
        target = directory/f'leaves_{len(leaves):04d}'
        target.mkdir()
        groups = [leaves[k] for k in sorted(leaves)]
        bounds = [box(ids) for ids in groups]
        counts = np.array([len(ids) for ids in groups],np.int32)
        sums = np.array([sum(map(int,byte[ids])) for ids in groups],np.int64)
        assert int(sum(map(int,sums)))==byte_total
        np.savez(target/'cells.npz',lower_codes=np.array([v[0] for v in bounds],np.uint16),
                 upper_codes=np.array([v[1] for v in bounds],np.uint16),counts=counts,sums=sums)
        meta = dict(version='nonprivate-public-box-v1',kind='adaptive_boxes',columns=columns,cuts=cuts,
                    archive_rows=len(data),archive_sha256=source_sha256,observed_cells=len(groups),minimum_leaf_rows=minimum,
                    cells_sha256=hashlib.sha256((target/'cells.npz').read_bytes()).hexdigest(),
                    constructor='Aggregate counts and byte sums in data-adaptive groups; bounds rounded outward to public cuts; no row IDs or saved answers',
                    split_rule='Largest blended count/byte mass-weighted log-box-width reduction; fixed public candidate cuts; minimum leaf size',
                    privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
        (target/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
        snapshots.append(target)
        print('Constructed adaptive cells:',len(groups),flush=True)
    save()
    while heap and len(leaves)<max(checkpoints):
        _,key,left,right = heapq.heappop(heap)
        del leaves[key]
        for ids in (left,right):
            leaves[serial] = ids;push(serial,ids);serial += 1
        if len(leaves) in checkpoints:
            save()
    if int(snapshots[-1].name.split('_')[1])!=len(leaves):
        save()
    return snapshots


def build_augmented_grids(frame, directory, source_sha256):
    directory = Path(directory)
    directory.mkdir(parents=True,exist_ok=False)
    full = augmented_cuts()
    result = []
    for stride in (1,2,4,8,16,32):
        cuts = {c:sorted(set([0]+v[::stride]+v[-1:])) for c,v in full.items()}
        path = directory/f'stride_{stride:02d}'
        meta = build_grid(frame,cuts,path,source_sha256)
        meta['grid_source'] = 'Augmented public cuts: old fine cuts, numeric midpoints and fixed powers of two; deterministic stride'
        (path/'metadata.json').write_text(json.dumps(meta,indent=2)+'\n')
        result.append(path)
        print('Constructed augmented grid:',stride,'cells:',meta['observed_cells'],flush=True)
    return result
