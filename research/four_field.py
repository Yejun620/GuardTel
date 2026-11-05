"""Four-field fixed-support count/sum release and exact covered-cell answering."""
import numpy as np
from research.representations import public_edges

FIELDS=['protocol','port','bytes','packets']


def edges_for(layout,cfg,queries):
    edges={}
    for field,cap in [('bytes',cfg['byte_cap']),('packets',cfg['packet_cap'])]:
        base=public_edges(layout,cap,cfg['base_bins'],cfg['unit_bins'])
        endpoints=[v for q in queries for p in q['predicates'] if p['field']==field for v in p['value']]
        edges[field]=np.unique(np.r_[base,endpoints]).astype(int)
    return edges


def build_release(data,edges,rng,cfg):
    shape=(4,6,len(edges['bytes'])-1,len(edges['packets'])-1)
    indices=[data[:,0].astype(int),data[:,1].astype(int)]
    for i,f in enumerate(FIELDS[2:],2):
        values=data[:,i]
        if not np.isfinite(values).all() or np.any(values<0) or np.any(values>edges[f][-1]-1):raise ValueError('Invalid clipped input')
        indices.append(np.searchsorted(edges[f],values,side='right')-1)
    flat=np.ravel_multi_index(indices,shape); cells=int(np.prod(shape))
    counts=np.maximum(0,np.bincount(flat,minlength=cells)+rng.laplace(0,2/cfg['epsilon_count'],cells))
    sums=np.clip(np.bincount(flat,weights=data[:,2],minlength=cells)+rng.laplace(0,2*cfg['byte_cap']/cfg['epsilon_sum'],cells),0,cfg['byte_cap']*counts)
    return dict(counts=counts.reshape(shape),sums=sums.reshape(shape),byte_edges=edges['bytes'],packet_edges=edges['packets'])


def sample_release(release,n,rng):
    c=release['counts']; chosen=rng.choice(c.size,n,p=c.ravel()/c.sum())
    coords=np.array(np.unravel_index(chosen,c.shape)).T.astype(float)
    for i,key in [(2,'byte_edges'),(3,'packet_edges')]:
        e=release[key];bi=coords[:,i].astype(int)
        # Draw integer values in each cell; source records are never used here.
        coords[:,i]=rng.integers(e[bi],e[bi+1])
    return coords


def answer_cells(release,query,reconstructed=False):
    masks=[np.ones(n,bool) for n in release['counts'].shape]
    for p in query['predicates']:
        i=FIELDS.index(p['field'])
        if i<2:masks[i]=np.arange(len(masks[i]))==p['value']
        else:
            edges=release['byte_edges' if i==2 else 'packet_edges'];lo,hi=p['value']
            if lo not in edges or hi not in edges:return None
            masks[i]=(edges[:-1]>=lo)&(edges[1:]<=hi)
    pick=np.ix_(*masks)
    if query['aggregate']=='count':return float(release['counts'][pick].sum())
    if not reconstructed:return float(release['sums'][pick].sum())
    centers=(release['byte_edges'][:-1]+release['byte_edges'][1:]-1)/2
    return float((release['counts']*centers[None,None,:,None])[pick].sum())


def answer_rows(rows,query,n):
    mask=np.ones(len(rows),bool)
    for p in query['predicates']:
        col=rows[:,FIELDS.index(p['field'])];v=p['value']
        mask &= col==v if p['op']=='eq' else (col>=v[0])&(col<v[1])
    return float((mask.sum() if query['aggregate']=='count' else rows[mask,2].sum())*n/len(rows))
