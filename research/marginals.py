"""Reusable private marginals, with deterministic single-summary routing."""
import numpy as np
from research.four_field import FIELDS


def build_marginals(data,edges,families,rng,epsilon=2,cap=1048576):
    if epsilon<=0 or not families:raise ValueError('Positive budget and nonempty families required')
    per_vector=epsilon/(2*len(families));out={}
    for fields in families:
        shape=[];indices=[]
        for f in fields:
            col=data[:,FIELDS.index(f)]
            if f in ('protocol','port'):
                shape.append(4 if f=='protocol' else 6);indices.append(col.astype(int))
            else:
                e=edges[f];shape.append(len(e)-1);indices.append(np.searchsorted(e,col,side='right')-1)
        flat=np.ravel_multi_index(indices,shape);size=int(np.prod(shape))
        counts=np.maximum(0,np.bincount(flat,minlength=size)+rng.laplace(0,2/per_vector,size))
        sums=np.clip(np.bincount(flat,weights=data[:,2],minlength=size)+rng.laplace(0,2*cap/per_vector,size),0,cap*counts)
        out['+'.join(fields)]={'fields':list(fields),'counts':counts.reshape(shape),'sums':sums.reshape(shape)}
    return out


def project_marginals(full,families):
    out={}
    for fields in families:
        axes=tuple(i for i,f in enumerate(FIELDS) if f not in fields)
        if list(fields)!=[f for f in FIELDS if f in fields]:raise ValueError('Use canonical field order')
        out['+'.join(fields)]={'fields':list(fields),'counts':full['counts'].sum(axis=axes),'sums':full['sums'].sum(axis=axes)}
    return out


def route(marginals,edges,query):
    required={p['field'] for p in query['predicates']}
    eligible=[]
    for key,m in marginals.items():
        if not required.issubset(m['fields']):continue
        if any(p['field'] in edges and not all(v in edges[p['field']] for v in p['value']) for p in query['predicates']):continue
        eligible.append((m['counts'].size,key))
    return min(eligible)[1] if eligible else None


def answer_marginals(marginals,edges,query):
    key=route(marginals,edges,query)
    if key is None:return {'value':None,'status':'unsupported','summary':None}
    m=marginals[key];masks=[np.ones(n,bool) for n in m['counts'].shape]
    for p in query['predicates']:
        f=p['field'];i=m['fields'].index(f)
        if f in edges:
            lo,hi=p['value'];e=edges[f];masks[i]=(e[:-1]>=lo)&(e[1:]<=hi)
        else:masks[i]=np.arange(len(masks[i]))==p['value']
    a=m['counts' if query['aggregate']=='count' else 'sums']
    return {'value':float(a[np.ix_(*masks)].sum()),'status':'covered','summary':key}
