"""Public development-only catalogue. Never reads records, truth or model output."""
import hashlib
import itertools
import json
from pathlib import Path
import random

from .query_spec import canonical

ROOT=Path(__file__).resolve().parents[2]
DIRECTORY=ROOT/'configs/evaluation/calibration_v1'
RESERVED=ROOT/'configs/evaluation/query_split_v1'
ROLES=('calibration','validation')


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write_new(path,value):
    with Path(path).open('x') as f:json.dump(value,f,indent=2,allow_nan=False);f.write('\n')


def build(reserved):
    atoms=[]
    for col,ops,values in [
        ('PROTOCOL',['eq'],[0,1,2,6,17,47,50,58,89,132]),
        ('L4_SRC_PORT',['eq'],[0,20,21,22,25,53,80,110,123,443,445,1024,3389,8080,49152,65535]),
        ('L4_DST_PORT',['eq'],[0,21,22,25,53,80,110,123,443,445,3389,8080]),
        ('IN_BYTES',['lt','ge'],[0,1,64,512,1024,4096,65536,1048576]),
        ('OUT_BYTES',['lt','ge'],[0,1,64,512,1024,4096,65536,1048576]),
        ('IN_PKTS',['lt','ge'],[0,1,2,4,8,16,32,128]),('OUT_PKTS',['lt','ge'],[0,1,2,4,8,16,32,128]),
        ('FLOW_DURATION_MILLISECONDS',['lt','ge'],[0,1,10,100,1000,10000,60000,3600000])]:
        atoms.extend(dict(column=col,operator=op,value=v) for op in ops for v in values)
    rng=random.Random(20261109);by_arity={};family_role={}
    for arity in (1,2,3):
        choices=[list(c) for c in itertools.combinations(atoms,arity) if len({p['column'] for p in c})==arity]
        families=sorted({tuple(sorted(p['column'] for p in c)) for c in choices});rng.shuffle(families)
        family_role.update({f:ROLES[i%2] for i,f in enumerate(families)})
        by_arity[arity]=choices
    output={r:[] for r in ROLES};used=set(reserved)
    for role in ROLES:
        for arity in (1,2,3):
            for fn,col in [('count',None),('sum','IN_BYTES'),('mean','FLOW_DURATION_MILLISECONDS')]:
                choices=[c for c in by_arity[arity] if family_role[tuple(sorted(p['column'] for p in c))]==role]
                rng.shuffle(choices);n=0
                for predicates in choices:
                    q=dict(id=f'{role}_c{arity}_{fn}_{n+1:02}',aggregate=dict(function=fn,column=col),predicates=predicates)
                    key=canonical(q)
                    if key in used:continue
                    used.add(key);output[role].append(q);n+=1
                    if n==20:break
                if n!=20:raise ValueError('Insufficient unreserved public query definitions')
    return output


def reserved_definitions():
    manifest=json.loads((RESERVED/'manifest.json').read_text());reserved=set()
    for name in ('development.json','final_queries.json'):
        if digest(RESERVED/name)!=manifest['sha256'][name]:raise ValueError('Original query catalogue changed')
        reserved.update(canonical(q) for q in json.loads((RESERVED/name).read_text())['queries'])
    return reserved


def prepare(directory=DIRECTORY):
    queries=build(reserved_definitions());directory=Path(directory);directory.mkdir(parents=True,exist_ok=False)
    for role,qs in queries.items():write_new(directory/f'{role}.json',dict(role=role,queries=qs))
    write_new(directory/'manifest.json',dict(version=1,scope='Development-only query-family split; never a final evaluation',
              construction='Public schema/constants and seed20261109 only; original8 development and96 final identities excluded',
              excluded_catalogue_sha256=digest(RESERVED/'manifest.json'),
              counts={r:len(qs) for r,qs in queries.items()},
              sha256={r+'.json':digest(directory/(r+'.json')) for r in ROLES},
              limitation='Held-out predicate-field families within development, not independent records or a new preregistered final'))
    return load(directory,enforce_reserved=True)


def load(directory=DIRECTORY,*,enforce_reserved=False):
    directory=Path(directory);m=json.loads((directory/'manifest.json').read_text())
    if m['version']!=1 or m['counts']!={'calibration':180,'validation':180}:raise ValueError('Unexpected development workload')
    result={};families={};allkeys=set()
    for role in ROLES:
        path=directory/(role+'.json')
        if digest(path)!=m['sha256'][role+'.json']:raise ValueError('Workload checksum mismatch')
        payload=json.loads(path.read_text());qs=payload['queries']
        if payload['role']!=role or len(qs)!=180:raise ValueError('Wrong role/query count')
        keys={canonical(q) for q in qs};ids={q['id'] for q in qs}
        if len(keys)!=len(qs) or len(ids)!=len(qs) or keys&allkeys:raise ValueError('Duplicate development query')
        if any(not q['id'].startswith(role+'_') for q in qs):raise ValueError('Wrong query identity role')
        allkeys.update(keys);result[role]=qs
        families[role]={tuple(sorted(p['column'] for p in q['predicates'])) for q in qs}
    if families['calibration']&families['validation']:raise ValueError('Predicate family crosses development roles')
    if enforce_reserved:
        if m['excluded_catalogue_sha256']!=digest(RESERVED/'manifest.json'):raise ValueError('Reserved manifest changed')
        reserved=reserved_definitions()
        if allkeys&reserved or result!=build(reserved):raise ValueError('Workload differs from public unreserved construction')
    return result
