"""Public, source-independent query definitions and strict synopsis coverage."""
import hashlib, itertools, json
from pathlib import Path
import numpy as np

CAP=1048576
RANGES={'bytes':[(0,64),(64,1024),(1024,16384),(16384,CAP+1),(0,16),(0,10486),(100,10000)],
        'packets':[(0,2),(2,16),(16,256),(256,65537)]}
FAMILIES={
 'development':[(),('protocol',),('port',),('bytes',),('packets',),('protocol','port')],
 'validation':[('protocol','bytes'),('port','bytes'),('protocol','packets'),('port','packets'),('bytes','packets')],
 'final_test':[('protocol','port','bytes'),('protocol','port','packets'),('protocol','bytes','packets'),('port','bytes','packets')]}


def build_workload():
    queries=[]
    for split,families in FAMILIES.items():
        for family in families:
            values=[range(4) if f=='protocol' else range(6) if f=='port' else RANGES[f] for f in family]
            for combination in itertools.product(*values):
                predicates=[{'field':f,'op':'eq' if f in ('protocol','port') else 'range','value':v} for f,v in zip(family,combination)]
                for aggregate in ('count','sum_bytes'):
                    q=dict(split=split,family='+'.join(family) or 'all',aggregate=aggregate,predicates=predicates)
                    q['id']=hashlib.sha256(json.dumps(q,sort_keys=True).encode()).hexdigest()[:16]
                    queries.append(q)
    return queries


def coverage(query, arrays):
    fields={p['field'] for p in query['predicates']}
    if 'packets' in fields: return 'unsupported_missing_packets'
    byte_pred=next((p for p in query['predicates'] if p['field']=='bytes'),None)
    if byte_pred:
        if 'edges' not in arrays: return 'unsupported_missing_byte_bins'
        if not all(v in arrays['edges'] for v in byte_pred['value']): return 'unsupported_partial_bin'
        if query['aggregate']=='sum_bytes' and 'sums' in arrays: return 'unsupported_group_sum_not_conditionable'
    if query['aggregate']=='count': return 'covered_count'
    if 'sums' in arrays: return 'covered_stored_sum'
    return 'covered_reconstructed_sum'


def answer_synopsis(query, arrays):
    status=coverage(query,arrays)
    if status.startswith('unsupported'): return {'status':status,'value':None}
    mask=np.ones((4,6),bool)
    for p in query['predicates']:
        if p['field']=='protocol':mask &= np.arange(4)[:,None]==p['value']
        if p['field']=='port':mask &= np.arange(6)[None,:]==p['value']
    groups=mask.ravel()
    if 'edges' in arrays:
        edges=arrays['edges']; selected=np.ones(len(edges)-1,bool)
        for p in query['predicates']:
            if p['field']=='bytes':
                lo,hi=p['value'];selected &= (edges[:-1]>=lo)&(edges[1:]<=hi)
        hist=arrays['counts'].reshape(24,-1)[groups][:,selected]
        if query['aggregate']=='count': value=hist.sum()
        elif 'sums' in arrays: value=arrays['sums'][groups].sum()
        else:value=(hist*((edges[:-1]+edges[1:]-1)/2)[selected]).sum()
    else:value=arrays['counts' if query['aggregate']=='count' else 'sums'][groups].sum()
    return {'status':status,'value':float(value)}


def freeze(destination):
    directory=Path(destination);directory.mkdir(parents=True,exist_ok=False)
    queries=build_workload(); payload=(json.dumps(queries,indent=2)+'\n').encode()
    (directory/'queries.json').write_bytes(payload)
    manifest=dict(version=1,queries_sha256=hashlib.sha256(payload).hexdigest(),
        counts={s:sum(q['split']==s for q in queries) for s in FAMILIES},
        families={s:[list(f) for f in fs] for s,fs in FAMILIES.items()},
        byte_cap=CAP,packet_cap=65536,count_relative_floor=1,sum_relative_floor=CAP,
        strata={'zero':'oracle count == 0','rare':'0 < oracle count <= 50','common':'oracle count > 50'},
        query_weighting='uniform within split, report COUNT and SUM separately',
        semantics='predicates apply after public clipping; ranges half-open; port is a category, never a raw port',
        final_test_policy='definitions only until model, allocation, encoding and metric choices frozen; do not score now',
        caveat='template-held-out on same archive; not independent data and related queries can imply aggregates')
    (directory/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return manifest

if __name__=='__main__':
    import sys
    print(json.dumps(freeze(sys.argv[1]),indent=2))
