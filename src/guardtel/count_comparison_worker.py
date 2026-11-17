"""Fresh-process retained-only worker for the invented COUNT infrastructure check."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import resource
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'src'))


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def guard(project,readable,writable):
    project=Path(project).resolve();readable={Path(p).resolve() for p in readable};writable=Path(writable).resolve()
    def hook(event,args):
        if event=='subprocess.Popen':raise PermissionError('Worker cannot spawn another process')
        if event!='open' or not args or not isinstance(args[0],(str,bytes,os.PathLike)):return
        path=Path(os.fsdecode(args[0])).resolve()
        mode=args[1] if len(args)>1 else None
        flags=args[2] if len(args)>2 and type(args[2]) is int else 0
        writing=(isinstance(mode,str) and any(c in mode for c in 'wax+')) or bool(flags&(os.O_WRONLY|os.O_RDWR|os.O_CREAT))
        if writing:
            if path!=writable:raise PermissionError('Only the worker result may be written')
        elif path.is_relative_to(project) and path not in readable:
            raise PermissionError('Unallowlisted project/source/oracle file denied')
    sys.addaudithook(hook)


def run(bundle):
    bundle=Path(bundle).resolve()
    manifest=json.loads((bundle/'manifest.json').read_text())
    if manifest['scope']!='invented_COUNT_infrastructure_only':raise ValueError('Real execution unavailable')
    role=manifest['role'];result_path=bundle/'decisions.json'
    if result_path.exists():raise FileExistsError('Preserve worker result')
    reads=[bundle/'manifest.json',*(bundle/name for name in manifest['artifacts']),*(ROOT/name for name in manifest['source_hashes'])]
    # Prevent loading an unreviewed existing project bytecode cache.
    sys.pycache_prefix=str(bundle/'empty_bytecode_cache')
    guard(ROOT,reads,result_path)
    for name,expected in manifest['artifacts'].items():
        if digest(bundle/name)!=expected:raise ValueError('Retained artifact drift')
    for name,expected in manifest['source_hashes'].items():
        if digest(ROOT/name)!=expected:raise ValueError('Worker source drift')
    from guardtel import count_comparison as comparison
    from guardtel.gate_features import features_from_batches
    queries=json.loads((bundle/'queries.json').read_text())
    plan=json.loads((bundle/'plan.json').read_text());comparison.validate_plan(plan)
    for q in queries:comparison.validate_count_query(q)
    started=time.perf_counter();features={};batch_hashes=[]
    if role in ('generator_only','simple_summary','learned_summary'):
        model=comparison.load_release(bundle/'generator.bin')
        batches=[comparison.sample_star(model,seed,plan['rows_per_seed']) for seed in plan['sampling_seeds']]
        batch_hashes=[hashlib.sha256(json.dumps(b,sort_keys=True,separators=(',',':')).encode()).hexdigest() for b in batches]
        features={f['query_id']:f for f in features_from_batches(batches,queries,plan['public_rows'])}
    summary=None
    if role!='generator_only':summary=comparison.prepare_summary(comparison.load_release(bundle/'summary.bin'))
    prior=None;aux={}
    if role=='learned_summary':
        from guardtel.saved_zero_consensus import counts_from_rows
        from guardtel.reliability_score import validate_model
        prior=json.loads((bundle/'public_rule.json').read_text());validate_model(prior['model'])
        support={}
        for seed in ('43','44'):
            with (bundle/('public_aux_'+seed+'.csv')).open(newline='') as stream:
                reader=csv.DictReader(stream)
                if reader.fieldnames!=list(comparison.FIELDS):raise ValueError('Public prior schema drift')
                rows=[{k:int(v) for k,v in row.items()} for row in reader]
            if len(rows)!=20000:raise ValueError('Public prior sample count drift')
            support[seed]=counts_from_rows(rows,queries)
        aux={q['id']:dict(query_id=q['id'],support_by_training_seed={s:counts[q['id']] for s,counts in support.items()}) for q in queries}
    decisions=[]
    for query in queries:
        if role=='generator_only':d=comparison.generator_decision(query,features[query['id']],plan['public_rows'])
        elif role in ('summary_only','summary_hybrid_adaptive'):
            d=comparison.summary_decision(query,summary,adaptive=role=='summary_hybrid_adaptive')
        else:
            d=comparison.hybrid_decision(query,features[query['id']],summary,plan['public_rows'],
                learned_rule=prior,auxiliary=aux.get(query['id']))
        decisions.append(d)
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
    if rss>plan['worker_peak_rss_cap_bytes']:raise ValueError('Common worker RSS cap exceeded')
    payload=dict(role=role,decisions=decisions,batch_sha256=batch_hashes,
        source_hashes=manifest['source_hashes'],artifact_hashes=manifest['artifacts'],
        offline_oracle_accessed=False,real_cohort_accessed=False,
        worker_seconds=time.perf_counter()-started,peak_rss_bytes=rss,
        boundary='Fresh -S process plus Python file audit; not an OS security sandbox')
    with result_path.open('x') as stream:json.dump(payload,stream,sort_keys=True,allow_nan=False);stream.write('\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--bundle',type=Path,required=True)
    run(parser.parse_args().bundle)
