"""Hay-inspired hierarchical count synopsis, adapted to four fields and byte SUM.

The published hierarchical least-squares idea is reused; this is NOT an exact
paper reproduction. Adaptations: public fixed root total, 4D lexicographic
flattening/padding, real-leaf simplex projection, and a separately budgeted
bounded-byte-sum vector. All supports/bounds/order are public and fixed.
"""
from __future__ import annotations

import numpy as np
from research.consistency import project_simplex, feasibility


def hierarchy_levels(leaves, branching=4):
    """Return root-to-leaf exact counts, padding public zero leaves to b**L."""
    leaves=np.asarray(leaves,float)
    if (leaves.ndim!=1 or not len(leaves) or not np.isfinite(leaves).all()
            or type(branching) is not int or branching<2):
        raise ValueError('Finite nonempty leaves and integer branching>=2 required')
    size=1
    while size<len(leaves):size*=branching
    levels=[np.pad(leaves,(0,size-len(leaves)))]
    while len(levels[-1])>1:levels.append(levels[-1].reshape(-1,branching).sum(1))
    return list(reversed(levels))


def reconcile_hierarchy(noisy_levels, public_n, branching=4, variances=None):
    """Weighted-L2 tree reconciliation with exact public root, root→leaf arrays.

    Every nonroot node is an independent observation. ``variances`` gives one
    positive variance scalar per level (root entry ignored); defaults to1.
    Bottom-up inverse-variance fusion and top-down variance-weighted residual
    distribution yield the constrained weighted least-squares solution.
    Counts may still be negative; nonnegativity is a separate postprocessing.
    """
    if type(branching) is not int or branching<2 or not noisy_levels:
        raise ValueError('Require branching>=2 and nonempty hierarchy')
    if not np.isfinite(public_n) or public_n<0:raise ValueError('Invalid public N')
    obs=[np.asarray(a,float).copy() for a in noisy_levels]
    for depth,a in enumerate(obs):
        if a.ndim!=1 or len(a)!=branching**depth or not np.isfinite(a).all():
            raise ValueError('Invalid complete root-to-leaf tree')
    if variances is None:variances=[1.]*len(obs)
    if len(variances)!=len(obs) or any(not np.isfinite(v) or v<=0 for v in variances[1:]):
        raise ValueError('Positive nonroot observation variances required')
    estimates=[a.copy() for a in obs]
    variance=[np.full(len(a),float(variances[d])) for d,a in enumerate(obs)]
    for depth in range(len(obs)-2,0,-1):
        children=estimates[depth+1].reshape(-1,branching)
        childvar=variance[depth+1].reshape(-1,branching).sum(1)
        ownvar=float(variances[depth])
        fusedvar=1/(1/ownvar+1/childvar)
        estimates[depth]=fusedvar*(obs[depth]/ownvar+children.sum(1)/childvar)
        variance[depth]=fusedvar
    result=[np.array([float(public_n)])]
    for depth in range(1,len(obs)):
        child=estimates[depth].reshape(-1,branching)
        childvar=variance[depth].reshape(-1,branching)
        residual=result[-1]-child.sum(1)
        corrected=child+childvar/childvar.sum(1)[:,None]*residual[:,None]
        result.append(corrected.ravel())
    return result


def release_hierarchical(rows, edges, seed, public_n, eps_count=1., eps_sum=1.,
                         byte_cap=1048576, branching=4):
    """Return (4D count/sum release, diagnostics) from a fresh budgeted mechanism.

    Count budget: release ALL nonroot hierarchy levels once with joint-vector
    replace-one L1 sensitivity <=2L, noise scale2L/eps_count. Root is public N.
    SUM budget: one real-leaf clipped-byte-sum vector, sensitivity<=2*byte_cap.
    Composition gives eps_count+eps_sum in the ideal Laplace model. A fixed seed
    is for repeatable offline experiments, not a production private release.
    This baseline makes fresh raw measurements; it is NOT free postprocessing
    of another method's noisy leaf counts.
    """
    data=np.asarray(rows,float)
    if data.ndim!=2 or data.shape[1]!=4 or not np.isfinite(data).all():
        raise ValueError('Require finite numeric rows with four columns')
    if not np.isfinite(public_n) or public_n<0 or len(data)!=public_n:
        raise ValueError('Rows must match the explicitly public fixed archive N')
    if any(not np.isfinite(x) or x<=0 for x in (eps_count,eps_sum,byte_cap)):
        raise ValueError('Positive finite budgets and byte cap required')
    if not np.all(data[:,:2]==np.rint(data[:,:2])) or np.any(data[:,:2]<0) or np.any(data[:,0]>3) or np.any(data[:,1]>5):
        raise ValueError('Invalid public categorical code')
    ee={}
    for field in ('bytes','packets'):
        e=np.asarray(edges[field])
        if e.ndim!=1 or len(e)<2 or not np.isfinite(e).all() or np.any(np.diff(e)<=0) or np.any(e!=np.rint(e)) or e[0]!=0:
            raise ValueError('Public edges must be increasing nonnegative integers starting0')
        ee[field]=e.astype(int)
    if ee['bytes'][-1]!=byte_cap+1:raise ValueError('Byte edges must end at byte_cap+1')
    shape=(4,6,len(ee['bytes'])-1,len(ee['packets'])-1)
    indices=[data[:,0].astype(int),data[:,1].astype(int)]
    values=np.clip(data[:,2],0,byte_cap)
    if np.any(data[:,2:]!=np.rint(data[:,2:])):raise ValueError('Integer counts/bytes required')
    for i,f in ((2,'bytes'),(3,'packets')):
        v=np.clip(data[:,i],0,ee[f][-1]-1)
        indices.append(np.searchsorted(ee[f],v,side='right')-1)
    flat=np.ravel_multi_index(indices,shape);real_size=int(np.prod(shape))
    true_leaves=np.bincount(flat,minlength=real_size).astype(float)
    levels=hierarchy_levels(true_leaves,branching);depth=len(levels)-1
    count_seed,sum_seed=np.random.SeedSequence(seed).spawn(2)
    count_rng=np.random.default_rng(count_seed);sum_rng=np.random.default_rng(sum_seed)
    count_scale=2*depth/eps_count
    noisy=[np.array([float(public_n)])]+[a+count_rng.laplace(0,count_scale,len(a)) for a in levels[1:]]
    reconciled=reconcile_hierarchy(noisy,public_n,branching)
    real_signed=reconciled[-1][:real_size]
    counts=project_simplex(real_signed,public_n).reshape(shape)
    signed_sums=np.bincount(flat,weights=values,minlength=real_size)+sum_rng.laplace(0,2*byte_cap/eps_sum,real_size)
    lo=ee['bytes'][:-1][None,None,:,None]
    hi=(ee['bytes'][1:]-1)[None,None,:,None]
    sums=np.clip(signed_sums.reshape(shape),lo*counts,hi*counts)
    release=dict(counts=counts,sums=sums,byte_edges=ee['bytes'].copy(),packet_edges=ee['packets'].copy())
    diagnostics=feasibility(release,public_n)
    diagnostics.update(method='hay_inspired_fixedroot_hierarchy',branching=branching,
        nonroot_levels=depth,real_leaves=real_size,padded_leaves=len(levels[-1]),
        released_count_nodes=sum(len(a) for a in levels[1:]),
        count_l1_sensitivity=2*depth,count_noise_scale=count_scale,epsilon_count=eps_count,
        sum_l1_sensitivity=2*byte_cap,sum_noise_scale=2*byte_cap/eps_sum,epsilon_sum=eps_sum,
        epsilon_total=eps_count+eps_sum,
        root_measurement='none; N explicitly public',
        signed_padding_mass_before_discard=float(reconciled[-1][real_size:].sum()),
        signed_real_mass_before_simplex=float(real_signed.sum()),
        postprocessing='inverse-variance WLS; fixed root; discard public padding; real-leaf simplex; per-bin byte-sum bounds',
        privacy_status='ideal Laplace accounting only; fixed-seed offline experiment')
    return release,diagnostics
