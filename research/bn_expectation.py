"""Exact finite-state BN enumeration for the small diagnostic schema."""
import ast
import numpy as np


def rounded_uniform_mean(lo, hi):
    """Expectation after rounding Uniform(lo,hi) to nearest integer (ties null)."""
    lo, hi = np.asarray(lo,float), np.asarray(hi,float)
    if np.any(hi <= lo): raise ValueError('Bin width must be positive')
    def integral(x):
        t=x+.5; k=np.floor(t)
        return k*t-k*(k+1)/2
    return (integral(hi)-integral(lo))/(hi-lo)


def enumerate_bn(description, max_cells=1000000):
    attrs=description['attribute_description']; names=list(attrs)
    sizes=[len(attrs[n]['distribution_bins']) for n in names]
    if np.prod(sizes)>max_cells: raise ValueError('Exact enumeration exceeds diagnostic cap')
    grid=np.indices(sizes).reshape(len(names),-1).T
    pos={n:i for i,n in enumerate(names)}
    bn=description['bayesian_network']; root=bn[0][1][0]
    cp=description['conditional_probabilities']
    def lookup(dist, indices):
        a=np.asarray(dist,float)
        return np.where(indices<len(a),np.take(a,np.minimum(indices,len(a)-1)),0)
    prob=lookup(cp[root],grid[:,pos[root]])
    for child,parents in bn:
        ci=grid[:,pos[child]]
        factor=lookup(attrs[child]['distribution_probabilities'],ci)
        for key,dist in cp[child].items():
            states=ast.literal_eval(key)
            mask=np.ones(len(grid),bool)
            for parent,state in zip(parents,states): mask &= grid[:,pos[parent]]==state
            factor[mask]=lookup(dist,ci[mask])
        prob *= factor
    if not np.isfinite(prob).all() or np.any(prob<0) or not np.isclose(prob.sum(),1,atol=1e-8):
        raise ValueError('BN probability mass invalid')
    values={}
    for name in names:
        attr=attrs[name]; edges=np.asarray(attr['distribution_bins'],float)
        if attr['is_categorical']: representatives=edges
        else:
            upper=np.r_[edges[1:],attr['max']]
            representatives=rounded_uniform_mean(edges,upper) if attr['data_type']=='Integer' else (edges+upper)/2
        values[name]=representatives[grid[:,pos[name]]]
    return prob, values


def query_expectations(description, archive_rows):
    prob,values=enumerate_bn(description)
    result=[]
    for pr in range(4):
        for po in range(6):
            mask=(values['protocol']==pr)&(values['port']==po)
            result.append([float(archive_rows*prob[mask].sum()),float(archive_rows*np.dot(prob[mask],values['bytes'][mask]))])
    return np.asarray(result)
