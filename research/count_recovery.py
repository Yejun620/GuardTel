"""Explicit amended continuation: reuse terminal jobs and execute only absent jobs.

The original frozen runner, attempt, claim and artifacts remain byte-identical.
Recovery outputs and the combined seal are separate and explicitly amended.
"""
import argparse
import collections
import os
from pathlib import Path
import re
import sys
import time
from unittest.mock import patch

from research import count_runner as runner

ROOT = runner.ROOT
CODE = ['research/count_recovery.py', 'research/COUNT_RECOVERY_PROTOCOL.md',
        'tests/test_retention_count_recovery.py']
CAP_ERROR = 'Generator plus hybrid metadata exceeds retention cap'


def benign_worker_log(log):
    allowed = [
        r'W\d{4} \d\d:\d\d:\d\d\.\d+ \d+ .*/torch/distributed/elastic/multiprocessing/redirects\.py:\d+\] NOTE: Redirects are currently not supported in MacOs\.',
        r'.*/torch/nn/modules/linear\.py:\d+: UserWarning: Initializing zero-element tensors is a no-op',
        r'  init\.kaiming_uniform_\(self\.weight, a=math\.sqrt\(5\)\)',
    ]
    return all(not line.strip() or any(re.fullmatch(pattern,line) for pattern in allowed)
               for line in log.splitlines())


def inventory(base, jobs):
    """Refuse ambiguous/partial attempts; never schedule a previously started job."""
    terminal, missing = [], []
    declared = {(cid, seed) for cid, seed in jobs}
    found = {(p.parent.name, int(p.name)) for p in (base/'jobs/final').glob('*/*') if p.is_dir()}
    if not found <= declared:
        raise ValueError('Unexpected original final job directory')
    for cid, seed in jobs:
        folder = base/'jobs/final'/cid/str(seed)
        if not folder.exists():
            missing.append([cid, seed])
            continue
        log, result = folder/'worker.log', folder/'result.json'
        if not log.is_file():
            raise ValueError('Partially started job cannot be rerun: '+str(folder))
        if result.exists():
            row = runner.read(result)
            if (row['candidate'], row['seed'], row['role'], row['status']) != (cid, seed, 'final', 'ok'):
                raise ValueError('Result identity/status mismatch')
            if not benign_worker_log(log.read_text()):
                raise ValueError('Successful original result has unexplained worker output')
            actual = sum(p.stat().st_size for p in (folder/'retained').rglob('*') if p.is_file())
            if actual != row['retained_bytes'] or not (folder/'offline_answers.json').is_file():
                raise ValueError('Original successful artifact incomplete')
            status = 'ok'
        elif sorted(p.name for p in folder.iterdir()) == ['worker.log'] and CAP_ERROR in log.read_text():
            status = 'failed'
        else:
            raise ValueError('Ambiguous original failure; do not retry it')
        terminal.append(dict(candidate=cid, seed=seed, status=status))
    return terminal, missing


def prepare(base, out):
    p = runner.plan_at(base)
    for role in ('development', 'validation'):
        runner.verify_phase(base, role)
    runner.verify_selection(base)
    if (base/'final.json').exists() or (base/'final_seal.json').exists():
        raise ValueError('Original final already closed with a report')
    intent = runner.read(base/'final.attempt.json')
    try:
        os.kill(intent['controller_pid'], 0)
    except ProcessLookupError:
        pass
    else:
        raise ValueError('Original controller may still be alive')
    jobs = [[s['id'], seed] for s in p['candidates'] for seed in p['config']['seeds']]
    if intent['plan_sha256'] != runner.digest(base/'plan.json') or intent['jobs'] != jobs:
        raise ValueError('Original attempt drift')
    terminal, missing = inventory(base, jobs)
    if not terminal or not missing:
        raise ValueError('Requires an interrupted run with both terminal and absent jobs')
    claim = runner.final_claim_path(p) if p['config']['mode']=='real' else None
    if claim and runner.read(claim) != dict(run_id=p['run_id'], plan_sha256=runner.digest(base/'plan.json'),
                    scope='Real final block spent on first attempt, including failure; no cross-run retry'):
        raise ValueError('Original real final claim changed')
    if out.is_relative_to(ROOT) and not out.is_relative_to(ROOT/'research/runs'):
        raise ValueError('Use ignored or temporary recovery directory')
    out.mkdir(parents=True, exist_ok=False)
    amendment = dict(version=1, scope='Explicit user-authorized interrupted-final continuation; not an untouched new final',
                     authorization='User: restart it - finish it as needed (November 5, 2026)',
                     base_run=str(base), plan_sha256=runner.digest(base/'plan.json'),
                     selection_sha256=runner.digest(base/'selection.json'),
                     original_claim_sha256=runner.digest(claim) if claim else None,
                     original_tree_hashes=runner.tree_hashes(base), terminal=terminal, remaining_jobs=missing,
                     code_hashes={name:runner.digest(ROOT/name) for name in CODE},
                     policy='Never rerun any started job; no tuning/reselection; preserve terminal failures; original artifacts immutable',
                     limits=dict(job_seconds=p['config']['job_timeout_seconds'], continuation_seconds=p['config']['phase_timeout_seconds']),
                     timing='Original controller elapsed/process timings were lost; never reconstruct or pretend continuous original-phase elapsed time')
    runner.write_new(out/'amendment.json', amendment)
    runner.write_new(out/'amendment_seal.json', dict(amendment_sha256=runner.digest(out/'amendment.json')))
    return amendment


def verify(out):
    a = runner.read(out/'amendment.json')
    if runner.read(out/'amendment_seal.json')['amendment_sha256'] != runner.digest(out/'amendment.json'):
        raise ValueError('Recovery amendment changed')
    for name, expected in a['code_hashes'].items():
        if runner.digest(ROOT/name) != expected:
            raise ValueError('Recovery implementation/protocol drift: '+name)
    base = Path(a['base_run'])
    p = runner.plan_at(base)
    for role in ('development', 'validation'):
        runner.verify_phase(base, role)
    runner.verify_selection(base)
    if runner.digest(base/'plan.json') != a['plan_sha256'] or runner.digest(base/'selection.json') != a['selection_sha256']:
        raise ValueError('Original frozen plan/choice changed')
    if runner.tree_hashes(base) != a['original_tree_hashes']:
        raise ValueError('Original run tree changed')
    if p['config']['mode']=='real' and runner.digest(runner.final_claim_path(p)) != a['original_claim_sha256']:
        raise ValueError('Original final claim changed')
    jobs = [[s['id'], seed] for s in p['candidates'] for seed in p['config']['seeds']]
    terminal, missing = inventory(base, jobs)
    if terminal != a['terminal'] or missing != a['remaining_jobs']:
        raise ValueError('Original attempt inventory changed')
    return p, a


def recovery_guard(out, role, *, worker=False, candidate_id=None, seed=None):
    if role != 'final' or not worker:
        raise ValueError('Recovery permits declared final workers only')
    p, a = verify(out)
    if [candidate_id, seed] not in a['remaining_jobs']:
        raise ValueError('Cannot rerun a previously started or undeclared job')
    if (out/'recovered_final.json').exists() or (out/'recovery_stopped.json').exists():
        raise ValueError('Recovery is closed')
    intent = runner.read(out/'recovery.attempt.json')
    if (intent['amendment_sha256'] != runner.digest(out/'amendment.json')
            or intent['jobs'] != a['remaining_jobs'] or intent['controller_pid'] != os.getppid()):
        raise ValueError('Worker is not a child of this recovery controller')
    os.kill(intent['controller_pid'], 0)
    return p


def worker(out, cid, seed):
    recovery_guard(out, 'final', worker=True, candidate_id=cid, seed=seed)
    # Both the original runner.worker and its bounded loader call this amended
    # guard. All fitting, encoding, data block, queries and metric code is frozen.
    if (out/'jobs/final'/cid/str(seed)).exists():
        raise FileExistsError('Started recovery job is never retried')
    with patch.object(runner, 'guard', recovery_guard):
        runner.worker(out, 'final', cid, seed)


def combined_records(base, out, amendment, new_records):
    rows = []
    for item in amendment['terminal']:
        cid, seed = item['candidate'], item['seed']
        row = (runner.read(base/'jobs/final'/cid/str(seed)/'result.json') if item['status']=='ok'
               else dict(candidate=cid, seed=seed, role='final', status=item['status']))
        row.update(seconds_process_total=None, provenance='reused_original_terminal')
        rows.append(row)
    return rows + new_records


def validate_records(p, rows):
    expected = {(s['id'], seed) for s in p['candidates'] for seed in p['config']['seeds']}
    if len(rows) != len(expected) or {(r['candidate'],r['seed']) for r in rows} != expected:
        raise ValueError('Combined grid incomplete or duplicated')
    by_id = {s['id']:s for s in p['candidates']}
    paired = {}; encoded = set()
    for row in rows:
        if row['status'] != 'ok':
            continue
        if row['role'] != 'final' or row['metrics']['total'] != len(runner.queries_for('final')):
            raise ValueError('Wrong final role/query count')
        if p['config']['mode']=='real' and (row['public_n'] != 50000 or row['block'] != dict(start_row=100000,stop_row=150000)):
            raise ValueError('Wrong source block/public N')
        if not 0 <= row['metrics']['covered'] <= row['metrics']['total']:
            raise ValueError('Invalid coverage')
        spec=by_id[row['candidate']];key=(spec['axis'],spec['epsilon'],row['seed'])
        identity=(row['measurement_sha256'],row['encoded_sha256'])
        if key in paired and paired[key]!=identity:
            raise ValueError('Shared private-measurement fingerprint mismatch')
        paired[key]=identity;encoded.add(row['encoded_sha256'])
    if len(encoded)!=1:
        raise ValueError('Final encoded-record fingerprint differs across jobs')


def run(out):
    p,a=verify(out)
    if (out/'recovery.attempt.json').exists():
        raise FileExistsError('Recovery already attempted; no automatic retry')
    runner.write_new(out/'recovery.attempt.json', dict(controller_pid=os.getpid(),
                     amendment_sha256=runner.digest(out/'amendment.json'), jobs=a['remaining_jobs']))
    started=time.monotonic();rows=[]
    for cid,seed in a['remaining_jobs']:
        remaining=a['limits']['continuation_seconds']-(time.monotonic()-started)
        if remaining<=0:
            raise TimeoutError('Amended continuation wall budget exhausted')
        command=[sys.executable,'-m','research.count_recovery','_worker','--out',str(out),'--candidate',cid,'--seed',str(seed)]
        began=time.monotonic()
        code,log,timed_out=runner.bounded_process(command,min(a['limits']['job_seconds'],remaining))
        folder=out/'jobs/final'/cid/str(seed);folder.mkdir(parents=True,exist_ok=True)
        with (folder/'worker.log').open('x') as stream:
            stream.write(log)
        result=folder/'result.json'
        row=runner.read(result) if code==0 and not timed_out and result.exists() else dict(candidate=cid,seed=seed,role='final',status='timeout' if timed_out else 'failed')
        row.update(seconds_process_total=time.monotonic()-began, provenance='new_previously_unstarted')
        rows.append(row)
        runner.write_new(out/f'progress-{len(rows):03}.json',dict(completed=len(rows),total=len(a['remaining_jobs']),candidate=cid,seed=seed,status=row['status']))
        print(f"{len(rows)}/{len(a['remaining_jobs'])}: {cid} seed={seed} {row['status']}",flush=True)
    verify(out)
    base=Path(a['base_run']);all_rows=combined_records(base,out,a,rows)
    validate_records(p,all_rows)
    eligibility=runner.eligibility_grid(p,all_rows)
    choices=runner.read(base/'selection.json')['choices']
    report=dict(role='final',mode=p['config']['mode'],complete_grid=True,declared_jobs=len(all_rows),
                records=all_rows,amended_recovery=True,fresh_untouched_final=False,final_reselection=False,
                original_plan_sha256=a['plan_sha256'],selection_sha256=a['selection_sha256'],selected_choices=choices,
                selected_final_eligible={k:bool(v and not eligibility[k][v['candidate']]) for k,v in choices.items()},
                cap_eligibility=eligibility,reused_jobs=len(a['terminal']),new_jobs=len(rows),
                original_elapsed_seconds=None,continuation_elapsed_seconds=time.monotonic()-started,
                amendment_sha256=runner.digest(out/'amendment.json'),
                attempt_sha256=runner.digest(out/'recovery.attempt.json'),job_hashes=runner.tree_hashes(out/'jobs/final'))
    runner.write_new(out/'recovered_final.json',report)
    runner.write_new(out/'recovered_final_seal.json',dict(report_sha256=runner.digest(out/'recovered_final.json')))
    print('Combined final complete: '+str(dict(collections.Counter(r['status'] for r in all_rows))),flush=True)
    return report


def verify_report(out):
    p,a=verify(out);report=runner.read(out/'recovered_final.json')
    if runner.read(out/'recovered_final_seal.json')['report_sha256']!=runner.digest(out/'recovered_final.json'):
        raise ValueError('Combined report seal changed')
    if (report['amendment_sha256']!=runner.digest(out/'amendment.json') or
        report['attempt_sha256']!=runner.digest(out/'recovery.attempt.json') or
        report['job_hashes']!=runner.tree_hashes(out/'jobs/final')):
        raise ValueError('Recovery artifacts changed')
    validate_records(p,report['records'])
    new_rows=[r for r in report['records'] if r['provenance']=='new_previously_unstarted']
    if len(new_rows)!=len(a['remaining_jobs']):
        raise ValueError('Wrong number of new jobs')
    for row in new_rows:
        if row['status']=='ok':
            saved=runner.read(out/'jobs/final'/row['candidate']/str(row['seed'])/'result.json')
            if saved!={k:v for k,v in row.items() if k not in ('seconds_process_total','provenance')}:
                raise ValueError('New report metric drift')
    if combined_records(Path(a['base_run']),out,a,new_rows)!=report['records']:
        raise ValueError('Original reused record drift')
    choices=runner.read(Path(a['base_run'])/'selection.json')['choices']
    eligible=runner.eligibility_grid(p,report['records'])
    if report['selected_choices']!=choices or report['selection_sha256']!=a['selection_sha256'] or report['cap_eligibility']!=eligible:
        raise ValueError('Selection or eligibility drift')
    if report['selected_final_eligible']!={k:bool(v and not eligible[k][v['candidate']]) for k,v in choices.items()}:
        raise ValueError('Selected eligibility drift')
    if not report['complete_grid'] or not report['amended_recovery'] or report['fresh_untouched_final'] or report['final_reselection']:
        raise ValueError('Recovery disposition drift')
    return p,a,report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['prepare','run','verify','_worker'])
    parser.add_argument('--base',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--candidate');parser.add_argument('--seed',type=int)
    args=parser.parse_args();out=args.out.resolve()
    if args.command=='prepare':
        a=prepare(args.base.resolve(),out);print(f"Amended continuation frozen: {len(a['terminal'])} reused, {len(a['remaining_jobs'])} never-started jobs")
    elif args.command=='run':
        try:
            run(out)
        except BaseException as error:
            if not (out/'recovery_stopped.json').exists():
                runner.write_new(out/'recovery_stopped.json',dict(error_type=type(error).__name__,message=str(error)))
            raise
    elif args.command=='verify':
        _,_,report=verify_report(out);print('Verified amended complete final grid: '+str(len(report['records'])))
    else:
        worker(out,args.candidate,args.seed)
