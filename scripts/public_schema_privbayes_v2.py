"""Public-domain PrivBayes research variant v2; never a certified DP release.

Changes from v1: grouped protocol domains, fixed per-field caps, a derived
fixed-n replace-one MI bound, and DP-only marginal reconciliation of joint tables.
"""
from __future__ import annotations
import json
import math
from pathlib import Path
import numpy as np
import pandas as pd

MECHANISM = 'public_schema_privbayes_replace_one_v2'


def mi_sensitivity(n):
    if n < 2: raise ValueError('A fixed public n >= 2 is required.')
    # H = ln(n) - sum_c c ln(c)/n. One replacement changes H by at
    # most [n ln(n)-(n-1)ln(n-1)]/n. Apply the triangle inequality to
    # I(X;Y)=H(X)+H(Y)-H(X,Y). ln(n) remains a second valid bound.
    entropy_bound = (math.log(n)-(n-1)*math.log1p(-1/n))/n
    return min(math.log(n),3*entropy_bound)


def edges(schema,column):
    spec=schema['columns'][column]
    if spec['kind']=='grouped_protocol': return np.arange(len(spec['exact_values'])+2,dtype='int64')
    if spec['kind']=='port': return np.array(schema['port_edges'],dtype='int64')
    return np.array(spec['edges'],dtype='int64')


def validate(schema):
    if schema['adjacency']!='fixed_size_replace_one_record' or schema['bayesian_degree']!=1:
        raise ValueError('Only reviewed fixed-n replacement and degree-one trees are supported.')
    if schema['rows']<2: raise ValueError('Public size must be >=2.')
    split=schema['epsilon_split']
    if set(split)!={'marginals','network','conditionals'} or any(not math.isfinite(v) or v<=0 for v in split.values()):
        raise ValueError('Invalid privacy allocations.')
    if not math.isclose(sum(split.values()),schema['epsilon_total']): raise ValueError('Budget mismatch.')
    for c,spec in schema['columns'].items():
        e=edges(schema,c)
        if len(e)<2 or e[0]!=0 or not np.all(np.diff(e)>0): raise ValueError('Invalid public bin edges.')
        if spec['kind']=='grouped_protocol':
            exact=spec['exact_values']
            if len(set(exact))!=len(exact) or not all(0<=v<256 for v in exact): raise ValueError('Invalid protocol domain.')
    if not 0<schema['marginal_tail_alpha']<1: raise ValueError('Invalid postprocessing threshold.')


def encode(frame,schema):
    result=pd.DataFrame(index=frame.index)
    for c,spec in schema['columns'].items():
        x=pd.to_numeric(frame[c],errors='coerce').to_numpy(dtype=float)
        if spec['kind']=='grouped_protocol':
            x=np.clip(np.nan_to_num(np.floor(x),nan=0,posinf=255,neginf=0),0,255)
            result[c]=pd.Series(x,index=frame.index).map({v:i for i,v in enumerate(spec['exact_values'])}).fillna(len(spec['exact_values'])).astype('int64')
        else:
            e=edges(schema,c)
            x=np.clip(np.nan_to_num(np.floor(x),nan=0,posinf=float(e[-1]-1),neginf=0),0,e[-1]-1)
            result[c]=np.searchsorted(e,x,side='right')-1
    return result.astype('int64')


def decode(encoded,schema,seed=42):
    rng=np.random.default_rng(seed);result=pd.DataFrame(index=encoded.index)
    for c,spec in schema['columns'].items():
        ids=encoded[c].to_numpy(dtype=int);e=edges(schema,c)
        if (ids<0).any() or (ids>=len(e)-1).any(): raise ValueError('Out-of-domain encoded state.')
        if spec['kind']=='grouped_protocol':
            exact=np.array(spec['exact_values'],dtype='int64')
            other=np.array([v for v in range(256) if v not in exact],dtype='int64')
            values=np.empty(len(ids),dtype='int64');mask=ids<len(exact)
            values[mask]=exact[ids[mask]];values[~mask]=rng.choice(other,size=int((~mask).sum()))
            result[c]=values
        else: result[c]=rng.integers(e[ids],e[ids+1])
    return result.astype('int64')


def normalize(values):
    v=np.maximum(np.asarray(values,dtype=float),0);total=v.sum()
    return v/total if total>0 else np.full(len(v),1/len(v))


def sparse_marginal(probabilities,n,noise_count_scale,alpha):
    """Threshold only a DP vector; alpha controls utility, not privacy delta."""
    p=np.asarray(probabilities,dtype=float)
    threshold=noise_count_scale*math.log(len(p)/alpha)
    keep=p*n>=threshold
    if not keep.any(): keep[np.argmax(p)]=True
    return normalize(np.where(keep,p,0)),threshold


def reconcile(matrix,parent,child,prior_strength,iterations=400):
    """IPF to DP marginals. All inputs to this function are already sanitized."""
    p=np.asarray(parent);q=np.asarray(child)
    m=np.maximum(matrix,0)*(p>0)[:,None]*(q>0)[None,:]
    m=m+max(prior_strength,1e-9)*np.outer(p,q)
    for _ in range(iterations):
        row=m.sum(axis=1);m*=np.divide(p,row,out=np.zeros_like(p),where=row>0)[:,None]
        col=m.sum(axis=0);m*=np.divide(q,col,out=np.zeros_like(q),where=col>0)[None,:]
        if max(np.max(np.abs(m.sum(axis=1)-p)),np.max(np.abs(m.sum(axis=0)-q)))<1e-9:
            return m,False
    if max(np.max(np.abs(m.sum(axis=1)-p)),np.max(np.abs(m.sum(axis=0)-q)))>1e-6:
        return np.outer(p,q),True
    return m,False


def noisy_joint(encoded,parent,child,cardinalities,scale,rng):
    shape=(cardinalities[parent],cardinalities[child])
    flat=encoded[parent].to_numpy(dtype=int)*shape[1]+encoded[child].to_numpy(dtype=int)
    counts=np.bincount(flat,minlength=shape[0]*shape[1]).reshape(shape)
    return counts+rng.laplace(0,scale,size=shape)


def run_variant(frame,schema,output,runtime_loader):
    validate(schema)
    if len(frame)!=schema['rows'] or list(frame.columns)!=list(schema['columns']): raise ValueError('Fixed public input shape mismatch.')
    _,provenance=runtime_loader(workers=1)
    from DataSynthesizer.DataDescriber import DataDescriber
    from DataSynthesizer.DataGenerator import DataGenerator
    import DataSynthesizer.lib.PrivBayes as lib
    encoded=encode(frame,schema);columns=list(schema['columns']);n=len(frame);d=len(columns)
    cards={c:len(edges(schema,c))-1 for c in columns};budget=schema['epsilon_split']
    private=output.parent/'private';private.mkdir(exist_ok=True)
    encoded.to_csv(private/'encoded_raw.csv',index=False)
    domain=output/'public_domains.json'
    domain.write_text(json.dumps({c:list(range(k)) for c,k in cards.items()},indent=2)+'\n')
    describer=DataDescriber()
    describer.describe_dataset_in_independent_attribute_mode(str(private/'encoded_raw.csv'),
       epsilon=budget['marginals'],attribute_to_datatype={c:'Integer' for c in columns},
       attribute_to_is_categorical={c:True for c in columns},attribute_to_is_candidate_key={c:False for c in columns},
       categorical_attribute_domain_file=str(domain),seed=None)
    marginals={};thresholds={};scale_m=2*d/budget['marginals']
    for c,record in describer.data_description['attribute_description'].items():
        marginals[c],thresholds[c]=sparse_marginal(record['distribution_probabilities'],n,scale_m,schema['marginal_tail_alpha'])
        record['distribution_probabilities']=marginals[c].tolist()
    old=lib.calculate_sensitivity;lib.calculate_sensitivity=lambda *a,**kw:mi_sensitivity(n)
    try: bn=lib.greedy_bayes(encoded,k=1,epsilon=budget['network'],seed=None)
    finally:lib.calculate_sensitivity=old
    rng=np.random.default_rng();scale_c=2*(d-1)/budget['conditionals'];root=bn[0][1][0]
    conditional={root:marginals[root].tolist()};fallbacks=0
    for child,parents in bn:
        parent=parents[0]
        noisy=noisy_joint(encoded,parent,child,cards,scale_c,rng)
        weights=np.maximum(noisy-schema['joint_threshold_scales']*scale_c,0)
        matrix,fallback=reconcile(weights,marginals[parent],marginals[child],2*scale_c)
        fallbacks+=int(fallback);conditional[child]={}
        for i,row in enumerate(matrix):
            conditional[child][str([i])]=(normalize(row) if row.sum()>0 else marginals[child]).tolist()
    describer.data_description['bayesian_network']=bn
    describer.data_description['conditional_probabilities']=conditional
    description=output/'description.json';describer.save_dataset_description_to_file(str(description))
    generator=DataGenerator();generator.generate_dataset_in_correlated_attribute_mode(n,str(description),seed=42)
    synthetic=decode(generator.synthetic_dataset,schema);synthetic.to_csv(output/'synthetic.csv',index=False)
    meta=describer.data_description['meta']
    if meta['num_tuples']!=n or meta['candidate_keys']:raise RuntimeError('Unexpected private metadata.')
    for c,record in describer.data_description['attribute_description'].items():
        if record['distribution_bins']!=list(range(cards[c])) or record['missing_rate']!=0 or record['min']!=0 or record['max']!=cards[c]-1:
            raise RuntimeError('Unexpected domain metadata.')
    ledger=dict(mechanism=MECHANISM,adjacency=schema['adjacency'],protected_unit='one fixed-table flow record',
      public_rows=n,epsilon_total=schema['epsilon_total'],epsilon_split=budget,delta_analytical=0,
      mi_sensitivity_bound=mi_sensitivity(n),mi_bound_derivation='3 times fixed-n entropy sensitivity; triangle inequality; capped by ln(n)',
      network_steps=d-1,network_epsilon_per_step=budget['network']/(d-1),
      marginal_histogram_sensitivity=2/n,marginal_noise_count_scale=scale_m,
      conditional_tables=d-1,conditional_count_sensitivity=2,conditional_laplace_scale=scale_c,
      public_cardinalities=cards,marginal_threshold_counts=thresholds,ipf_independence_fallbacks=fallbacks,
      mechanism_rng='fresh OS entropy; never persist mechanism seeds',postprocess_seed=42,
      privacy_guarantee_claimed=False,implementation_independently_certified=False,runtime=provenance,
      coarsening='OTHER protocols are uniformly resampled over public IDs excluding exact TCP/UDP; rare-protocol fidelity is not preserved',
      limitations=['Research variant, not unchanged PrvTel or a certified release',
                   'Raw oracle-based configuration selection is outside the DP-only postprocessing claim',
                   'Repeated preprocessing and prior releases require composition; VAE seeds reuse one sanitized table'])
    return synthetic,ledger
