"""Fresh retained-only process for the invented point comparison."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'src'))
from guardtel.count_comparison_worker import guard


def run(bundle):
    bundle=Path(bundle).resolve();manifest=json.loads((bundle/'manifest.json').read_text());out=bundle/'predictions.json'
    if manifest['scope']!='fresh_invented_point_comparison_v1':raise ValueError('Invented scope only')
    if out.exists():raise FileExistsError('Preserve payload')
    sys.pycache_prefix=str(bundle/'empty_cache');guard(ROOT,[bundle/'manifest.json',bundle/'input.json',*(ROOT/p for p in manifest['sources'])],out)
    for p,h in manifest['sources'].items():
        if hashlib.sha256((ROOT/p).read_bytes()).hexdigest()!=h:raise ValueError('Source drift')
    if hashlib.sha256((bundle/'input.json').read_bytes()).hexdigest()!=manifest['input_sha256']:raise ValueError('Input drift')
    from guardtel import point_comparison as m
    data=json.loads((bundle/'input.json').read_text())
    if set(data)!={'axis','states'} or data['axis'] not in m.fixed.AXES:raise ValueError('Strict inputs')
    started=time.perf_counter();result=[]
    for state in data['states']:
        if set(state)!={'id','vectors','queries'}:raise ValueError('No case parameters or truths')
        if len(state['vectors'])!=3 or any(len(v)!=m.fixed.CELLS or any(type(x) is not int or not -2**63<=x<2**63 for x in v) for v in state['vectors']):raise ValueError('Full i64 state')
        prepared=m.fixed.region(state['vectors'],m.fixed.N,m.fixed.CAPS,m.fixed.AXES[data['axis']])
        for q in state['queries']:
            if set(q)!={'id','target','query','public_empty'} or q['target'] not in m.fixed.TARGETS:raise ValueError('Strict public query')
            expected=dict(function='sum',column='IN_BYTES') if q['target']=='sum_bytes' else dict(function='mean',column='FLOW_DURATION_MILLISECONDS')
            if q['query']['aggregate']!=expected:raise ValueError('Target/aggregate mismatch')
            result.append(dict(id=q['id'],state_id=state['id'],policies=m.decisions(prepared,q['query'],q['target'])))
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
    with out.open('x') as stream:json.dump(dict(decisions=result,sources=manifest['sources'],input_sha256=manifest['input_sha256'],
        peak_rss_bytes=peak,elapsed_seconds=time.perf_counter()-started,reference_labels_read=False,case_parameters_read=False),stream,allow_nan=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--bundle',type=Path,required=True);run(parser.parse_args().bundle)
