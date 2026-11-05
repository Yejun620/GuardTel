"""Public workload-aware allocation of a fixed privacy budget across marginals.

Allocations are fixed from public query definitions, not data or true errors.
Frequency/surface rules are hypotheses, not an optimality or novelty claim.
Each marginal is independently measured, so overlapping summaries need not agree.
"""
import numpy as np
from research.four_field import FIELDS
from research.consistency import project_simplex
from research.marginals import route


def _catalog(edges, families):
    result={}
    for fields in families:
        if list(fields)!=[f for f in FIELDS if f in fields] or len(set(fields))!=len(fields):
            raise ValueError('Use nonempty canonical field combinations')
        shape=tuple(4 if f=='protocol' else 6 if f=='port' else len(edges[f])-1 for f in fields)
        if not shape or any(n<1 for n in shape):raise ValueError('Invalid marginal dimensions')
        result['+'.join(fields)]=dict(fields=list(fields),counts=np.zeros(shape))
    if not result:raise ValueError('Nonempty catalog required')
    return result


def public_weights(queries, edges, families, policy='uniform'):
    """Return positive normalized per-marginal weights using public workload only.

    Queries route to the covering marginal with fewest cells, then lexical key.
    A pseudocount of one prevents zero-budget marginals. 'frequency' uses
    sqrt(assigned_queries+1); 'cell_weighted' uses cbrt((queries+1)*cells), a
    variance-motivated heuristic, not the exact optimum for overlapping queries.
    """
    catalog=_catalog(edges,families);assigned={key:0 for key in catalog}
    for q in queries:
        key=route(catalog,edges,q)
        if key is None:raise ValueError('Public query is unsupported by catalog')
        assigned[key]+=1
    if policy=='uniform':raw={k:1. for k in catalog}
    elif policy=='frequency':raw={k:np.sqrt(assigned[k]+1) for k in catalog}
    elif policy=='cell_weighted':raw={k:np.cbrt((assigned[k]+1)*catalog[k]['counts'].size) for k in catalog}
    else:raise ValueError('Unknown allocation policy')
    total=sum(raw.values())
    return {key:float(raw[key]/total) for key in sorted(raw)}


def release_marginals(rows, edges, families, weights, eps_total=2., seed=7,
                      byte_cap=1048576, public_n=50000):
    """Measure count/sum vectors with epsilon_total/2 each across all marginals.

    Replace-one sensitivities are 2 and 2*byte_cap respectively. The independent
    count and sum vectors of marginal j each receive epsilon_total*w_j/2.
    A public-N count simplex and cell-specific byte bounds are postprocessing.
    Seeded NumPy randomness is an offline experiment, not hardened private output.
    """
    catalog=_catalog(edges,families);rows=np.asarray(rows,float)
    if rows.ndim!=2 or rows.shape[1]!=4 or len(rows)!=public_n or not np.isfinite(rows).all():
        raise ValueError('Require finite fixed-public-size four-field input')
    if not np.isfinite(eps_total) or eps_total<=0 or byte_cap<=0:raise ValueError('Invalid budget/cap')
    if set(weights)!=set(catalog) or any(not np.isfinite(v) or v<=0 for v in weights.values()) or not np.isclose(sum(weights.values()),1,rtol=0,atol=1e-12):
        raise ValueError('Weights must be positive and sum to one')
    if np.any(rows[:,2]<0) or np.any(rows[:,2]>byte_cap):raise ValueError('Input bytes must already be clipped')
    result={};diagnostics={}
    # Sorted stable catalog means the same standard draws are shared across policies.
    streams=np.random.SeedSequence(seed).spawn(len(catalog))
    for (key,m),stream in zip(sorted(catalog.items()),streams):
        fields=m['fields'];shape=m['counts'].shape;indices=[]
        for f in fields:
            values=rows[:,FIELDS.index(f)]
            if f in ('protocol','port'):
                if np.any(values!=np.rint(values)) or np.any(values<0) or np.any(values>=(4 if f=='protocol' else 6)):
                    raise ValueError('Invalid public categorical code')
                indices.append(values.astype(int))
            else:
                e=np.asarray(edges[f]);idx=np.searchsorted(e,values,side='right')-1
                if np.any(idx<0) or np.any(idx>=len(e)-1):raise ValueError('Numeric input outside public bins')
                indices.append(idx)
        flat=np.ravel_multi_index(indices,shape);size=int(np.prod(shape));budget=eps_total*weights[key]/2
        rng=np.random.default_rng(stream)
        c0=np.bincount(flat,minlength=size)+rng.laplace(0,2/budget,size)
        s0=np.bincount(flat,weights=rows[:,2],minlength=size)+rng.laplace(0,2*byte_cap/budget,size)
        counts=project_simplex(c0,public_n).reshape(shape)
        if 'bytes' in fields:
            axis=fields.index('bytes');broadcast=[1]*len(shape);broadcast[axis]=shape[axis]
            lo=np.asarray(edges['bytes'][:-1]).reshape(broadcast)
            hi=(np.asarray(edges['bytes'][1:])-1).reshape(broadcast)
        else:lo,hi=0,byte_cap
        sums=np.clip(s0.reshape(shape),lo*counts,hi*counts)
        result[key]=dict(fields=fields,counts=counts,sums=sums)
        diagnostics[key]=dict(weight=weights[key],count_epsilon=budget,sum_epsilon=budget,
            count_scale=2/budget,sum_scale=2*byte_cap/budget,cells=size,
            count_total=float(counts.sum()),max_lower_violation=float(max(0,np.max(lo*counts-sums))),
            max_upper_violation=float(max(0,np.max(sums-hi*counts))))
    return result,diagnostics
