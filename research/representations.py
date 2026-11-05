"""Fixed public histogram mechanisms for a bounded development workload.

Experimental seeded randomness: not a deployable private-release implementation.
"""
import numpy as np


def public_edges(kind, cap=1048576, bins=100, unit_bins=16):
    if kind=='uniform': edges=np.rint(np.linspace(0,cap+1,bins+1)).astype(int)
    elif kind=='log':
        edges=np.r_[np.arange(unit_bins+1),np.rint(np.geomspace(unit_bins,cap+1,bins-unit_bins+1)[1:]).astype(int)]
    else: raise ValueError('Unknown bin layout')
    if len(edges)!=bins+1 or np.any(np.diff(edges)<=0): raise ValueError('Invalid public bins')
    return edges


def encode_bytes(values, edges):
    values=np.asarray(values,float)
    if not np.isfinite(values).all() or np.any(values!=np.rint(values)): raise ValueError('Require integer byte counts')
    values=np.clip(values,0,edges[-1]-1)
    return np.searchsorted(edges,values,side='right')-1,values


def release(proto,port,values,method,rng,config,sum_rng=None):
    cap=config['byte_cap']; eps=config['epsilon_total']; b=config['bin_count']
    group=np.asarray(proto,int)*6+np.asarray(port,int)
    if np.any(group<0) or np.any(group>=24): raise ValueError('Invalid group')
    grouped=method=='group_counts_sums'; has_sums=method.endswith('sums')
    kind='log' if method.startswith('log') else 'uniform'
    edges=public_edges(kind,cap,b,config['log_unit_bins'])
    bi,values=encode_bytes(values,edges)
    count_epsilon=eps/2 if has_sums else eps
    counts=np.bincount(group if grouped else group*b+bi,minlength=24 if grouped else 24*b).astype(float)
    # Replace-one can remove and add a unit in different cells: L1 <= 2.
    counts=np.maximum(0,counts+rng.laplace(0,2/count_epsilon,len(counts)))
    arrays={'counts':counts}
    if not grouped: arrays['edges']=edges
    if has_sums:
        sums=np.bincount(group,weights=values,minlength=24)
        # Conservative global sensitivity 2*cap under replace-one adjacency.
        sums=np.maximum(0,sums+(rng if sum_rng is None else sum_rng).laplace(0,2*cap/(eps/2),24))
        group_counts=counts if grouped else counts.reshape(24,b).sum(1)
        arrays['sums']=np.minimum(sums,cap*group_counts)
    return arrays


def answer(arrays):
    counts=arrays['counts']
    if 'edges' in arrays:
        edges=arrays['edges']; hist=counts.reshape(24,len(edges)-1)
        # Mean of integer values lo,...,hi-1, not a continuous-bin midpoint.
        reconstructed=hist@((edges[:-1]+edges[1:]-1)/2)
        totals=hist.sum(1)
    else: totals=counts; reconstructed=None
    sums=arrays['sums'] if 'sums' in arrays else reconstructed
    return np.column_stack([totals,sums])
