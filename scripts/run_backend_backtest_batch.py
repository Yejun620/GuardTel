#!/usr/bin/env python3
"""Run a fresh, disjoint batch without modifying the completed 200-query harness.

Only public definitions from earlier batches are exclusion inputs. Saved answers
are hashed for integrity, never used to choose queries. The original serving,
scoring and reporting functions remain byte-identical.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import backtest as B

DEFAULT_OUT=ROOT/'runs/backend_backtest_500_v1'
DEFAULT_SEED=20261202


def prior_exclusions(directories):
    blocked,inputs,protected=set(),[],{}
    for directory in directories:
        directory=Path(directory).resolve()
        if not directory.is_relative_to(ROOT/'runs'):
            raise ValueError('Earlier attempts must be under local runs/')
        manifest=B.read(directory/'manifest.json')
        completed=B.read(directory/'completed.json')
        if completed.get('status')!='complete':
            raise ValueError('Earlier batch is not complete')
        query_path=directory/'queries.json'
        if B.sha(query_path)!=manifest['query_sha256']:
            raise ValueError('Earlier frozen workload changed')
        B.verify_inventory(directory,completed['files'])
        queries=B.read(query_path)['queries']
        B.validate_queries(queries)
        for q in queries:
            atoms=B.canonical(q['predicates'])
            blocked.add(atoms)
            blocked.update(B.siblings(atoms))
        inputs.append(dict(path=str(query_path.relative_to(ROOT)),sha256=B.sha(query_path),
                           definitions=len(queries),predicate_pairs=len({q['pair'] for q in queries}),
                           use='Predicate definitions only; no answers or outcomes used for selection'))
        protected.update({str((directory/name).relative_to(ROOT)):h
                          for name,h in B.inventory(directory).items()})
    return blocked,inputs,protected


def namespace_queries(queries,prefix):
    """Query IDs are also distinct between batches; conditions determine novelty."""
    for q in queries:
        q['pair']=prefix+'_'+q['pair']
        q['id']=q['pair']+'_'+q['aggregate']['function']
    B.validate_queries(queries)
    return queries


def freeze_batch(out,count,seed,previous):
    out=Path(out).resolve()
    if not out.is_relative_to(ROOT/'runs'):
        raise ValueError('The attempt must stay under ignored runs/')
    if out.exists():
        raise FileExistsError('Attempt exists; do not rerun or overwrite it')
    archive=ROOT/'data/processed/nf_unsw_nb15_v2/overnight_100k/selected.csv'
    index=json.loads(B.git('show',B.SOURCE_COMMIT+':artifacts/serving/final_demo_v1/serving_index.json'))
    if B.sha(archive)!=index['contract']['archive_sha256']:
        raise ValueError('Ground-truth archive differs from the frozen backend')
    old_blocked,old_inputs,old_files=prior_exclusions(previous)
    blocked,history=B.historical_exclusions()
    blocked.update(old_blocked)
    queries=namespace_queries(B.make_queries(count,blocked,seed=seed),f'n{count}_{seed}')
    identities={B.canonical(q['predicates']) for q in queries}
    if len(queries)!=count or identities & blocked:
        raise AssertionError('Fresh batch overlaps excluded conditions')
    if any(B.siblings(a) & (identities-{a}) for a in identities):
        raise AssertionError('Complement-sibling pair inside the new batch')
    out.mkdir(parents=True)
    source=B.export_snapshot(out)
    B.write_new(out/'queries.json',dict(seed=seed,queries=queries))
    protected=B.protected_inventory()
    # Preserve all existing uncommitted source/docs as well as completed attempts.
    for name in B.git('ls-files','--others','--exclude-standard','-z').decode().split('\0'):
        if name and (ROOT/name).is_file():
            protected[name]=B.sha(ROOT/name)
    protected.update(old_files)
    controllers=('src/guardtel/backtest.py','scripts/run_backend_backtest.py',
                 'scripts/backend_backtest_worker.py','scripts/run_backend_backtest_batch.py')
    manifest=dict(version='backend-backtest-v1',batch='fresh-disjoint-batch-v1',status='frozen',
        created_at=datetime.now(timezone.utc).isoformat(),
        branch=B.git('branch','--show-current').decode().strip(),
        workspace_commit=B.git('rev-parse','HEAD').decode().strip(),source_commit=B.SOURCE_COMMIT,
        policies=list(B.POLICIES),queries=count,predicate_pairs=count//2,seed=seed,
        archive=dict(path=str(archive.resolve()),sha256=index['contract']['archive_sha256'],rows=index['contract']['archive_rows']),
        contract=index['contract']['serious_error'],query_sha256=B.sha(out/'queries.json'),
        source_files=B.inventory(source),exclusion_inputs=history,previous_batch_exclusions=old_inputs,
        excluded_predicate_sets_and_siblings=len(blocked),prior_batch_overlap=0,
        protected_files=protected,controller_files={p:B.sha(ROOT/p) for p in controllers},
        protocol=dict(selection=f'{count//2} schema-designed conditions paired as COUNT/SUM; seed {seed}; no answer-driven selection',
            strata='Approximately equal public/midpoint numeric literals crossed with destination-port/general conditions; 2 or 3 predicates',
            endpoint='Coverage, serious-error rate among returned answers, useful coverage and exact matches',
            serious='Unchanged: absolute error > max(50% of truth, floor); COUNT floor 10; SUM floor 49368.737 bytes',
            bootstrap=f'2000 paired condition-cluster resamples, four strata, unchanged bootstrap seed {B.SEED}; descriptive query-mix uncertainty only',
            exclusions='Tracked historical definitions from both pinned source trees plus prior completed batch conditions and one-atom complement siblings',
            primary='Frozen hybrid; generator-only, unchanged chat override and fine summary remain separate fixed controls',
            success='Descriptive replication; no post-score selection, threshold changes, model promotion or final reruns',
            scope='Fresh-query same-training-archive backtest; not independent record or future-traffic validation'),
        privacy_guarantee_claimed=False,old_final_queries_scored=0)
    B.write_new(out/'manifest.json',manifest)
    return manifest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=DEFAULT_OUT)
    parser.add_argument('--queries',type=int,default=500)
    parser.add_argument('--seed',type=int,default=DEFAULT_SEED)
    parser.add_argument('--report-only',action='store_true')
    args=parser.parse_args()
    if args.report_only:
        print(B.render_report(args.out))
        return
    previous=sorted(p.parent for p in (ROOT/'runs').glob('backend_backtest_*/queries.json'))
    if not previous:
        raise ValueError('Expected the previous frozen backtest for explicit exclusion')
    m=freeze_batch(args.out,args.queries,args.seed,previous)
    print(f"Frozen {m['queries']} new queries; excluded {len(previous)} completed batch(es).",flush=True)
    B.seal_predictions(args.out)
    print('Predictions sealed. Starting one offline scoring pass.',flush=True)
    summary=B.score_once(args.out)
    print(json.dumps(summary['policies'],indent=2))
    print('Report:',args.out/'report.html')


if __name__=='__main__':
    main()
