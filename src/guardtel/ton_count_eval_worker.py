"""Frozen ToN retained-only inference worker; never opens the reference cohort."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))
from guardtel.count_comparison_worker import guard


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(bundle):
    bundle=Path(bundle).resolve();manifest=json.loads((bundle/'manifest.json').read_text())
    if manifest['scope']!='frozen_public_benchmark_ton_COUNT_v1':raise ValueError('Frozen real inference scope required')
    role=manifest['role'];destination=bundle/'predictions.json'
    if destination.exists():raise FileExistsError('Prediction attempt already completed')
    reads=[bundle/'manifest.json',*(bundle/name for name in manifest['artifacts']),*(ROOT/name for name in manifest['source_hashes'])]
    sys.pycache_prefix=str(bundle/'empty_bytecode_cache');guard(ROOT,reads,destination)
    for name,expected in manifest['artifacts'].items():
        if digest(bundle/name)!=expected:raise ValueError('Frozen retained input drift')
    for name,expected in manifest['source_hashes'].items():
        if digest(ROOT/name)!=expected:raise ValueError('Frozen worker source drift')
    from guardtel import count_comparison as c
    from guardtel.ton_count_evaluation import ROLES
    from guardtel.gate_features import features_from_batches
    if role not in ROLES:raise ValueError('Unknown frozen role')
    records=json.loads((bundle/'queries.json').read_text())['records']
    queries=[r['query'] for r in records]
    method=json.loads((bundle/'method.json').read_text());c.validate_plan(method)
    started=time.perf_counter();features=[];auxiliary=[];batch_hashes=[]
    if role in ('generator_only','simple_summary','learned_summary'):
        model=c.load_release(bundle/'generator.bin')
        batches=[c.sample_star(model,seed,method['rows_per_seed']) for seed in method['sampling_seeds']]
        batch_hashes=[hashlib.sha256(json.dumps(b,sort_keys=True,separators=(',',':')).encode()).hexdigest() for b in batches]
        features=features_from_batches(batches,queries,method['public_rows'])
    primary={f['query_id']:f for f in features}
    summary=c.prepare_summary(c.load_release(bundle/'summary.bin')) if role!='generator_only' else None
    rule=None;aux={}
    if role=='learned_summary':
        from guardtel.saved_zero_consensus import counts_from_rows
        from guardtel.reliability_score import validate_model
        rule=json.loads((bundle/'public_rule.json').read_text());validate_model(rule['model'])
        supports={}
        for seed in ('43','44'):
            with (bundle/('public_aux_'+seed+'.csv')).open(newline='') as stream:
                reader=csv.DictReader(stream)
                if reader.fieldnames!=list(c.FIELDS):raise ValueError('Public prior schema drift')
                rows=[{k:int(v) for k,v in r.items()} for r in reader]
            if len(rows)!=20000:raise ValueError('Public prior row budget changed')
            supports[seed]=counts_from_rows(rows,queries)
        auxiliary=[dict(query_id=q['id'],support_by_training_seed={s:counts[q['id']] for s,counts in supports.items()}) for q in queries]
        aux={a['query_id']:a for a in auxiliary}
    decisions=[]
    for q in queries:
        if role=='generator_only':d=c.generator_decision(q,primary[q['id']],method['public_rows'])
        elif role in ('summary_only','summary_hybrid_adaptive','summary_full_adaptive'):
            d=c.summary_decision(q,summary,adaptive=role!='summary_only')
        else:d=c.hybrid_decision(q,primary[q['id']],summary,method['public_rows'],
            learned_rule=rule,auxiliary=aux.get(q['id']))
        decisions.append(d)
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
    if peak>method['worker_peak_rss_cap_bytes']:raise ValueError('Frozen serving RSS cap exceeded')
    result=dict(role=role,decisions=decisions,features=features,auxiliary=auxiliary,batch_sha256=batch_hashes,
        source_hashes=manifest['source_hashes'],artifact_hashes=manifest['artifacts'],
        offline_oracle_accessed=False,real_cohort_accessed=False,
        worker_seconds=time.perf_counter()-started,peak_rss_bytes=peak,
        boundary='Retained-only fresh -B -S process plus Python file audit; not OS security isolation')
    with destination.open('x') as stream:json.dump(result,stream,allow_nan=False);stream.write('\n')
    destination.chmod(0o600)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--bundle',type=Path,required=True)
    run(parser.parse_args().bundle)
