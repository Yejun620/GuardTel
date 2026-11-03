"""Freeze schema-defined final query identities without reading data or computing answers."""
from datetime import datetime
from zoneinfo import ZoneInfo
import hashlib
import itertools
import json
from pathlib import Path
import random

ROOT = Path(__file__).resolve().parents[1]

def predicate(column,operator,value):
    return {'column':column,'operator':operator,'value':value}

def query(identifier,function,column,predicates):
    return {'id':identifier,'aggregate':{'function':function,'column':column},'predicates':predicates}

def canonical(q):
    return json.dumps({'aggregate':q['aggregate'],'predicates':sorted(q['predicates'],key=lambda p:(p['column'],p['operator'],p['value']))},sort_keys=True,separators=(',',':'))

def main():
    directory = ROOT/'configs/evaluation/query_split_v1'
    directory.mkdir(parents=True,exist_ok=False)
    p=predicate
    dev = [query('all_flows','count',None,[]),query('tcp','count',None,[p('PROTOCOL','eq',6)]),
           query('udp','count',None,[p('PROTOCOL','eq',17)]),query('destination_port_443','count',None,[p('L4_DST_PORT','eq',443)]),
           query('udp_destination_53','count',None,[p('PROTOCOL','eq',17),p('L4_DST_PORT','eq',53)]),
           query('tcp_destination_443','count',None,[p('PROTOCOL','eq',6),p('L4_DST_PORT','eq',443)]),
           query('udp_in_bytes_under_1024','count',None,[p('PROTOCOL','eq',17),p('IN_BYTES','lt',1024)]),
           query('sum_in_bytes','sum','IN_BYTES',[])]
    used={canonical(q) for q in dev}
    pool=[]
    for column,operator,values in [
        ('L4_DST_PORT','eq',[21,22,25,53,80,110,123,443,445,3389]),
        ('L4_SRC_PORT','eq',[0,53,443]),('PROTOCOL','eq',[1,6,17]),
        ('IN_PKTS','ge',[2,8,32]),('OUT_PKTS','ge',[1,4,16]),
        ('IN_BYTES','ge',[64,512,4096,65536]),('OUT_BYTES','ge',[64,512,4096]),
        ('FLOW_DURATION_MILLISECONDS','ge',[10,1000,60000])]:
        pool += [p(column,operator,v) for v in values]
    rng=random.Random(20261028);final=[]
    for complexity in (1,2,3):
        combinations=[list(c) for c in itertools.combinations(pool,complexity) if len({a['column'] for a in c})==complexity]
        for function,column,count in [('count',None,16),('sum','IN_BYTES',8),('mean','FLOW_DURATION_MILLISECONDS',8)]:
            candidates=combinations.copy();rng.shuffle(candidates);chosen=0
            for predicates in candidates:
                q=query(f'final_c{complexity}_{function}_{chosen+1:02}',function,column,predicates)
                key=canonical(q)
                # Marginal protocol/destination-port counts are already exposed by development diagnostics.
                if function=='count' and complexity==1 and predicates[0]['column'] in ('PROTOCOL','L4_DST_PORT'):
                    continue
                if key in used:continue
                used.add(key);final.append(q);chosen+=1
                if chosen==count:break
            if chosen!=count:raise RuntimeError('Insufficient distinct query identities')
    assert len(final)==96 and len({canonical(q) for q in final})==96
    assert not ({canonical(q) for q in dev}&{canonical(q) for q in final})
    primary=['tcp','udp','udp_destination_53','udp_in_bytes_under_1024','sum_in_bytes']
    payloads={'development.json':{'scope':'Previously inspected archive diagnostics; may be used for tuning.','primary_score_queries':primary,'queries':dev},
              'final_queries.json':{'scope':'Held-out query identities on an archive; not held-out rows. Do not evaluate while tuning.','evaluation_status':'not_evaluated','queries':final}}
    hashes={}
    for filename,payload in payloads.items():
        text=json.dumps(payload,indent=2)+'\n';path=directory/filename;path.write_text(text)
        hashes[filename]=hashlib.sha256(path.read_bytes()).hexdigest()
    manifest={'version':1,'created_at':datetime.now(ZoneInfo('Asia/Seoul')).isoformat(timespec='seconds'),
              'query_generation_seed':20261028,'generation_inputs':'Schema, fixed protocol/port values and fixed numeric thresholds only; no data reads or oracle answers.',
              'excluded_diagnostic_families':'All one-predicate COUNT(PROTOCOL=value) and COUNT(L4_DST_PORT=value) queries are excluded because marginal diagnostics expose those answers.',
              'development_count':8,'final_count':96,'final_by_complexity':{'1':32,'2':32,'3':32},
              'final_by_aggregation':{'count':48,'sum_IN_BYTES':24,'mean_FLOW_DURATION_MILLISECONDS':24},'sha256':hashes,
              'limitation':'Split created after earlier experiments. Query identities are disjoint but correlated queries may share predicates. Not a preregistered or statistically independent benchmark.',
              'policy':'Freeze model, seed aggregation, gate implementation/thresholds and metrics before evaluating final queries. Do not tune or regenerate this suite from its answers. Report zero/rare support separately offline.'}
    (directory/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print(json.dumps(manifest,indent=2))

if __name__=='__main__':
    main()
