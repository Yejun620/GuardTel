"""Retained-only point decisions for stored integer-mechanism outputs."""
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
    if manifest['scope']!='invented_integer_noise_utility_v1':raise ValueError('Invented integer scope only')
    if out.exists():raise FileExistsError('Preserve prediction attempt')
    sys.pycache_prefix=str(bundle/'empty_cache');guard(ROOT,[bundle/'manifest.json',bundle/'input.json',*(ROOT/p for p in manifest['sources'])],out)
    for p,h in manifest['sources'].items():
        if hashlib.sha256((ROOT/p).read_bytes()).hexdigest()!=h:raise ValueError('Frozen source drift')
    if hashlib.sha256((bundle/'input.json').read_bytes()).hexdigest()!=manifest['input_sha256']:raise ValueError('Input drift')
    from guardtel import integer_utility as m
    data=json.loads((bundle/'input.json').read_text())
    if set(data)!={'axis','states'} or data['axis'] not in m.AXES:raise ValueError('Strict public/noisy inputs')
    started=time.perf_counter();results=[]
    for state in data['states']:
        if set(state)!={'id','vectors','queries'}:raise ValueError('Case labels/parameters forbidden')
        if len(state['vectors'])!=3 or any(len(v)!=4352 or any(type(x) is not int or not -2**63<=x<2**63 for x in v) for v in state['vectors']):raise ValueError('Full native i64 vectors required')
        prepared=m.controls.fixed.region(state['vectors'],20000,m.native.CAPS,m.controls.fixed.AXES[data['axis']])
        for item in state['queries']:
            if set(item)!={'id','target','query','public_empty'} or item['target'] not in m.controls.fixed.TARGETS:raise ValueError('Strict query')
            agg=dict(function='sum',column='IN_BYTES') if item['target']=='sum_bytes' else dict(function='mean',column='FLOW_DURATION_MILLISECONDS')
            if item['query']['aggregate']!=agg:raise ValueError('Aggregate mismatch')
            results.append(dict(id=item['id'],state_id=state['id'],policies=m.controls.decisions(prepared,item['query'],item['target'])))
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
    with out.open('x') as stream:json.dump(dict(decisions=results,sources=manifest['sources'],input_sha256=manifest['input_sha256'],
        peak_rss_bytes=peak,elapsed_seconds=time.perf_counter()-started,reference_labels_read=False,case_parameters_read=False,
        third_party_sampler_imported=False),stream,allow_nan=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--bundle',type=Path,required=True);run(p.parse_args().bundle)
