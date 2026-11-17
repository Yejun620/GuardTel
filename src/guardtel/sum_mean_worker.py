"""Fresh retained-only worker for the invented SUM/MEAN prototype."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'src'))
from guardtel.count_comparison_worker import guard


def run(bundle):
    bundle = Path(bundle).resolve();manifest = json.loads((bundle/'manifest.json').read_text())
    if manifest['scope'] != 'invented_sum_mean_v1':raise ValueError('Invented scope only')
    output = bundle/'predictions.json'
    if output.exists():raise FileExistsError('Preserve existing payload')
    readable = [bundle/'manifest.json', bundle/'input.json', *(ROOT/p for p in manifest['sources'])]
    sys.pycache_prefix = str(bundle/'empty_cache');guard(ROOT, readable, output)
    for name, expected in manifest['sources'].items():
        if hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != expected:raise ValueError('Source drift')
    if hashlib.sha256((bundle/'input.json').read_bytes()).hexdigest() != manifest['input_sha256']:raise ValueError('Input drift')
    from guardtel import sum_mean_prototype as m
    inputs = json.loads((bundle/'input.json').read_text());axis = inputs['axis']
    if set(inputs) != {'axis', 'states'} or axis not in m.AXES:raise ValueError('Strict retained-only batch')
    started = time.perf_counter();results = []
    for state in inputs['states']:
        if set(state) != {'id', 'vectors', 'queries'}:raise ValueError('No case parameters or truths in worker inputs')
        if len(state['vectors']) != 3 or any(len(v) != m.CELLS or any(type(x) is not int or not -2**63 <= x < 2**63 for x in v) for v in state['vectors']):raise ValueError('Fixed full i64 state')
        prepared = m.region(state['vectors'], m.N, m.CAPS, m.AXES[axis])
        for item in state['queries']:
            if set(item) != {'id', 'target', 'query', 'public_empty'}:raise ValueError('No label metadata')
            expected = dict(function='sum', column='IN_BYTES') if item['target'] == 'sum_bytes' else dict(function='mean', column='FLOW_DURATION_MILLISECONDS')
            if item['target'] not in m.TARGETS or item['query']['aggregate'] != expected:raise ValueError('Target semantics mismatch')
            bounds = m.query_bounds(prepared, m.membership(item['query']))
            results.append(dict(id=item['id'], state_id=state['id'], count_interval=list(bounds['count']) if bounds else None,
                                policies={p:m.decide(bounds, item['target'], p) for p in m.POLICIES}))
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform == 'darwin' else 1024)
    payload = dict(scope=manifest['scope'], decisions=results, input_sha256=manifest['input_sha256'],
                   sources=manifest['sources'], elapsed_seconds=time.perf_counter()-started, peak_rss_bytes=peak,
                   case_parameters_read=False, reference_labels_read=False,
                   boundary='trusted-code Python project-file audit, not OS isolation or cryptographic blindness')
    with output.open('x') as stream:json.dump(payload, stream, allow_nan=False);stream.write('\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__);parser.add_argument('--bundle', type=Path, required=True)
    run(parser.parse_args().bundle)
