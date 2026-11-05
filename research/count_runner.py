"""Sealed count comparison state machine. No real run is frozen by importing it.

prepare -> freeze -> development -> validation -> select -> final.
Each phase is single-attempt, subprocess-bounded and append-only. Synthetic
mode exercises the same gates on invented records; it is not a final benchmark.
"""
import argparse
import copy
import hashlib
from importlib import metadata
import io
import itertools
import json
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import time
import uuid
import zipfile

import numpy as np
from research import count_adapters as counts
from research import generator_adapters as gen
from research import nf_ton_iot as source
from research import ton_workload as workload

ROOT = Path(__file__).resolve().parents[1]
ROLES = ('development', 'validation', 'final')
MAGIC = 'guardtel-retention-count-comparison-v1'
FILES = ['research/count_runner.py', 'research/count_runner_config.json',
         'research/count_adapters.py', 'research/generator_adapters.py',
         'research/nf_ton_iot.py', 'research/nf_ton_iot_source_config.json',
         'research/consistency.py', 'research/ton_workload.py',
         'research/upstream.py', 'research/requirements-lock.txt',
         'research/requirements-pgm-lock.txt', 'research/requirements-count-comparison-lock.txt',
         *['research/workloads/ton-count-v1/' + f for f in ('queries.json', 'compiled.json', 'manifest.json')]]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write_new(path, value):
    with Path(path).open('x') as stream:
        stream.write(gen.canonical(value).decode())


def runtime():
    direct = json.loads(metadata.distribution('mbi').read_text('direct_url.json') or '{}')
    return dict(python=sys.version, platform=platform.platform(),
                versions={d.metadata['Name'].lower().replace('_', '-'): d.version for d in metadata.distributions()},
                mbi_commit=direct.get('vcs_info', {}).get('commit_id'))


def validate_config(c):
    expected = set(read(ROOT / 'research/count_runner_config.json'))
    if set(c) != expected or c['version'] != 1 or c['mode'] not in ('real', 'synthetic'):
        raise ValueError('Unknown runner config/version/mode')
    if c['public_n'] != 50000:
        raise ValueError('Real blocks are fixed at public N50000')
    for key in ('synthetic_n', 'pgm_iterations'):
        if type(c[key]) is not int or c[key] < 1:
            raise ValueError('Positive integer setting required')
    for key in ('job_timeout_seconds', 'phase_timeout_seconds'):
        if type(c[key]) not in (int, float) or not np.isfinite(c[key]) or c[key] <= 0:
            raise ValueError('Positive finite runtime limit required')
    for key in ('seeds', 'caps', 'hidden_widths'):
        if not c[key] or len(set(c[key])) != len(c[key]) or any(type(x) is not int or x < (0 if key == 'seeds' else 1) for x in c[key]):
            raise ValueError('Invalid fixed integer grid')
    if not c['epsilons'] or len(set(c['epsilons'])) != len(c['epsilons']) or any(type(e) not in (int, float) or not np.isfinite(e) or e <= 0 for e in c['epsilons']):
        raise ValueError('Invalid epsilon grid')
    if not c['arms'] or len(set(c['arms'])) != len(c['arms']) or not set(c['arms']) <= {'flat', 'generator', 'hybrid', 'pgm_full', 'route', 'pgm_marginal'}:
        raise ValueError('Invalid comparison arm grid')
    if not c['hybrid_policies'] or len(set(c['hybrid_policies'])) != len(c['hybrid_policies']) or not set(c['hybrid_policies']) <= {'uniform', 'discrepancy'}:
        raise ValueError('Invalid selection policy grid')
    g = c['generator']
    if set(g) != {'latent', 'epochs', 'training_rows', 'batch_size', 'learning_rate', 'beta', 'serving_draws'}:
        raise ValueError('Unknown generator settings')
    for key in ('latent', 'epochs', 'training_rows', 'batch_size', 'serving_draws'):
        if type(g[key]) is not int or g[key] < 1:
            raise ValueError('Invalid generator integer')
    if not np.isfinite(g['learning_rate']) or g['learning_rate'] <= 0 or not np.isfinite(g['beta']) or g['beta'] < 0:
        raise ValueError('Invalid generator loss/optimizer settings')
    if c['mode'] == 'real' and Path(c['archive']).resolve() != (ROOT / 'research/runs/nf-ton-iot-v1-source/source.zip').resolve():
        raise ValueError('Only the checksum-bound new ToN-IoT source is permitted')


def candidates(c):
    result = []
    for epsilon in c['epsilons']:
        for arm in c['arms']:
            widths = c['hidden_widths'] if arm in ('generator', 'hybrid') else [None]
            for width in widths:
                for policy in (c['hybrid_policies'] if arm == 'hybrid' else [None]):
                    for cap in (c['caps'] if arm == 'hybrid' else [None]):
                        spec = dict(arm=arm, epsilon=epsilon, hidden=width, policy=policy, target_cap=cap,
                                    axis='low_dimensional_strategy' if arm in ('route', 'pgm_marginal') else 'shared_full_grid')
                        spec['id'] = arm + '-' + hashlib.sha256(gen.canonical(spec)).hexdigest()[:16]
                        result.append(spec)
    return result


def prepare(c, out):
    validate_config(c)
    out = Path(out).resolve()
    if out.is_relative_to(ROOT) and not out.is_relative_to(ROOT / 'research/runs'):
        raise ValueError('Run outputs must be temporary or under ignored research/runs')
    out.mkdir(parents=True, exist_ok=False)
    plan = dict(protocol=MAGIC, run_id=uuid.uuid4().hex, config=copy.deepcopy(c), candidates=candidates(c),
                role_order=list(ROLES), scope='synthetic debugging only' if c['mode'] == 'synthetic' else 'new ToN-IoT experiment; prior CIDDS/team finals excluded',
                selection='all seeds, full public-schema coverage, finite outputs, actual archive cap; mean MAE/N; tie max complete bytes then ID',
                final_policy='once after validation selection seal; all predeclared comparators, never reselect on final')
    write_new(out / 'plan.json', plan)
    return out


def plan_at(out, frozen=True):
    p = read(out / 'plan.json')
    if p.get('protocol') != MAGIC:
        raise ValueError('Not a new count-comparison run')
    validate_config(p['config'])
    if p['candidates'] != candidates(p['config']):
        raise ValueError('Candidate grid drift')
    if frozen:
        seal = read(out / 'freeze.json')
        if (out / 'freeze.sha256').read_text().strip() != digest(out / 'freeze.json'):
            raise ValueError('Freeze seal changed')
        if seal['plan_sha256'] != digest(out / 'plan.json') or seal['runtime'] != runtime():
            raise ValueError('Frozen plan/runtime drift')
        for name, expected in seal['code_hashes'].items():
            if digest(ROOT / name) != expected:
                raise ValueError('Frozen implementation/workload drift: ' + name)
        upstream = ROOT / 'external/PrvTel'
        if subprocess.check_output(['git', '-C', str(upstream), 'rev-parse', 'HEAD'], text=True).strip() != seal['upstream_commit'] or subprocess.check_output(['git', '-C', str(upstream), 'status', '--porcelain']):
            raise ValueError('Pinned upstream changed')
    return p


def freeze(out):
    p = plan_at(out, frozen=False)
    if any((out / (r + '.attempt.json')).exists() for r in ROLES):
        raise ValueError('Cannot freeze a run after any phase attempt')
    workload.verify(ROOT / 'research/workloads/ton-count-v1')
    if runtime()['mbi_commit'] != '501b613142644e68eb2f80193dc034ea2d84045c':
        raise ValueError('Freeze requires the direct Git-pin comparison environment')
    if p['config']['mode'] == 'real':
        source.inspect_archive(ROOT / p['config']['archive'])  # opaque checks only
    write_new(out / 'freeze.json', dict(plan_sha256=digest(out / 'plan.json'),
              code_hashes={name: digest(ROOT / name) for name in FILES}, runtime=runtime(), upstream_commit=gen.UPSTREAM,
              source_identity=source.load_config()['archive_sha256'] if p['config']['mode'] == 'real' else 'invented per-role records'))
    with (out / 'freeze.sha256').open('x') as stream:
        stream.write(digest(out / 'freeze.json') + '\n')
    plan_at(out)  # also checks the actual pinned clean upstream before success


def tree_hashes(folder):
    return {str(f.relative_to(folder)): digest(f) for f in sorted(folder.rglob('*')) if f.is_file()}


def verify_phase(out, role):
    report = read(out / (role + '.json'))
    if read(out / (role + '_seal.json'))['report_sha256'] != digest(out / (role + '.json')):
        raise ValueError('Phase report seal changed')
    if report['plan_sha256'] != digest(out / 'plan.json') or report['attempt_sha256'] != digest(out / (role + '.attempt.json')):
        raise ValueError('Phase plan/attempt drift')
    if tree_hashes(out / 'jobs' / role) != report['job_hashes']:
        raise ValueError('Phase artifacts changed')
    if not report['complete_grid']:
        raise ValueError('Phase did not complete the declared grid')
    return report


def verify_selection(out):
    verify_phase(out, 'validation')
    s = read(out / 'selection.json')
    seal = read(out / 'selection_seal.json')
    if seal['selection_sha256'] != digest(out / 'selection.json') or s['validation_sha256'] != digest(out / 'validation.json') or s['plan_sha256'] != digest(out / 'plan.json'):
        raise ValueError('Validation selection seal changed')
    # Recompute from sealed validation outputs; a hand-edited choice is not accepted.
    if s['choices'] != selection_choices(plan_at(out), read(out / 'validation.json')):
        raise ValueError('Selection does not match frozen rule')
    return s


def final_claim_path(p):
    # Deliberately independent of hyperparameters, workload and run directory:
    # changing any of those cannot make the same real record block fresh again.
    key = hashlib.sha256(gen.canonical(dict(archive_sha256=source.load_config()['archive_sha256'],
                                           start_row=100000, stop_row=150000))).hexdigest()
    return ROOT / 'research/runs/ton-count-final-claims' / (key + '.json')


def reserve_final_claim(p, out):
    if p['config']['mode'] != 'real':
        return
    claim = final_claim_path(p)
    claim.parent.mkdir(parents=True, exist_ok=True)
    write_new(claim, dict(run_id=p['run_id'], plan_sha256=digest(out/'plan.json'),
                         scope='Real final block spent on first attempt, including failure; no cross-run retry'))


def guard(out, role, *, worker=False, candidate_id=None, seed=None):
    if role not in ROLES:
        raise ValueError('Unknown experiment role')
    p = plan_at(out)
    if role != 'development':
        verify_phase(out, 'development')
    if role == 'final':
        selected = verify_selection(out)
        if not any(selected['choices'].values()):
            raise ValueError('No eligible validation selection; final access is blocked')
        if p['config']['mode'] == 'real':
            claim = final_claim_path(p)
            if worker:
                reserved = read(claim)
                if reserved['run_id'] != p['run_id'] or reserved['plan_sha256'] != digest(out/'plan.json'):
                    raise ValueError('Real final block belongs to a different attempted run')
            elif claim.exists():
                raise FileExistsError('Real final block already attempted; changing run directories cannot reopen it')
    attempt = out / (role + '.attempt.json')
    if worker:
        if (out / (role + '.json')).exists():
            raise FileExistsError('Completed or budget-exhausted phase is closed to workers')
        intent = read(attempt)
        declared = [[s['id'], value] for s in p['candidates'] for value in p['config']['seeds']]
        if intent['plan_sha256'] != digest(out / 'plan.json') or intent['jobs'] != declared or [candidate_id, seed] not in declared:
            raise ValueError('Worker not in sealed phase attempt')
        try:
            os.kill(intent['controller_pid'], 0)
        except (ProcessLookupError, PermissionError) as error:
            raise ValueError('Phase controller is no longer active; attempts cannot be resumed') from error
    elif attempt.exists():
        raise FileExistsError('Phase already attempted; retries/overwrites are forbidden')
    return p


def load_records(out, role, candidate_id, seed):
    # The gate executes before any archive opening, row skipping or data generation.
    p = guard(out, role, worker=True, candidate_id=candidate_id, seed=seed)
    c = p['config']
    cfg = source.load_config()
    domain = dict(protocol=4, port=6, bytes=len(cfg['byte_edges']) - 1, packets=len(cfg['packet_edges']) - 1)
    if c['mode'] == 'synthetic':
        rng = np.random.default_rng(20261105 + ROLES.index(role))
        return np.column_stack([rng.integers(n, size=c['synthetic_n']) for n in domain.values()]), domain
    archive = ROOT / c['archive']
    if role == 'development':
        rows, _ = source.load_development(archive)
        return rows, domain
    source.inspect_archive(archive)
    start = ROLES.index(role) * 50000
    with zipfile.ZipFile(archive) as z, z.open(cfg['member']) as binary, io.TextIOWrapper(binary, encoding='utf-8-sig', newline='') as stream:
        header = stream.readline()
        for _ in range(start):
            if not stream.readline():
                raise ValueError('Source is short before requested block')
        # Reuse strict parser on a bounded stream with a synthetic header prefix.
        rows = source._read_development_records(itertools.chain([header], stream), cfg, 50000)
    return rows, domain


def queries_for(role):
    qs = read(ROOT / 'research/workloads/ton-count-v1/queries.json')
    return [q for q in qs if q['split'] == role]


def measurement_hash(measured):
    info = {k: measured[k] for k in ('domain', 'public_n', 'cliques', 'stddev', 'ledger')}
    payload = gen.canonical(dict(fields=list(measured['domain']), **info))
    return hashlib.sha256(payload + b''.join(np.asarray(x, dtype='<f8').tobytes() for x in measured['values'])).hexdigest()


def worker(out, role, candidate_id, seed):
    p = guard(out, role, worker=True, candidate_id=candidate_id, seed=seed)
    c = p['config']
    spec = next(x for x in p['candidates'] if x['id'] == candidate_id)
    folder = out / 'jobs' / role / candidate_id / str(seed)
    folder.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()  # process launch/import overhead is recorded by parent too
    rows, domain = load_records(out, role, candidate_id, seed)
    encoding = source.serving_encoding()
    full = spec['axis'] == 'shared_full_grid'
    cliques = [list(domain)] if full else [list(t) for t in itertools.combinations(domain, 3)]
    measured = counts.measure(rows, domain, cliques, public_n=len(rows), epsilon=spec['epsilon'], seed=seed)
    if full:
        common = gen.common_input(measured, encoding=encoding)
        if spec['arm'] == 'flat':
            state = common
        elif spec['arm'] == 'pgm_full':
            state = gen.fit_pgm_shared(measured, common, iterations=c['pgm_iterations'])
        else:
            model = gen.fit_generator(common, **c['generator'], hidden=spec['hidden'], seed=seed, serving_seed=seed + 1000)
            state = model if spec['arm'] == 'generator' else gen.fit_hybrid(common, model, queries_for('development'), byte_cap=spec['target_cap'], strategy=spec['policy'], seed=seed)
    else:
        state = counts.fit_route(measured) if spec['arm'] == 'route' else counts.fit_pgm(measured, iterations=c['pgm_iterations'])
        state.update(encoding=encoding, private_input=dict(measurement_sha256=measurement_hash(measured),
                     ledger=measured['ledger'], downstream_epsilon=0., scope='independent low-dimensional strategy; seeded offline only'))
    retained = folder / 'retained'
    nbytes = counts.save(state, retained, encoding=encoding)
    loaded = counts.load(retained)
    allq = read(ROOT / 'research/workloads/ton-count-v1/queries.json')
    schema_coverage = all(any({v['field'] for v in q['predicates']} <= set(cl) for cl in loaded['cliques']) for q in allq) if spec['arm'] == 'route' else True
    qs = queries_for(role)
    build_seconds = time.monotonic()-started
    truth, predictions, serving_latencies = [], [], []
    query_start = time.monotonic()
    for q in qs:
        conditions = workload.compile_query(q)['conditions']
        mask = np.ones(len(rows), bool)
        for field, options in conditions.items():
            mask &= np.isin(rows[:, list(domain).index(field)], options)
        truth.append(int(mask.sum()))
        before_answer = time.monotonic()
        value = counts.answer(loaded, conditions)
        serving_latencies.append(time.monotonic()-before_answer)
        if value is not None and not np.isfinite(value):
            raise ValueError('Nonfinite serving output')
        predictions.append(value)
    # These are offline diagnostics, never inside retained/ or read by adapters.
    write_new(folder / 'offline_answers.json', dict(query_ids=[q['id'] for q in qs], truth=truth, predictions=predictions))
    errors = [abs(a - b) for a, b in zip(truth, predictions) if b is not None]
    metrics = dict(covered=len(errors), total=len(qs), count_mae=float(np.mean(errors)) if errors else None,
                   stabilized_relative_mae=float(np.mean([abs(a-b)/max(a, 1) for a,b in zip(truth,predictions) if b is not None])) if errors else None,
                   p95_absolute_error=float(np.quantile(errors, .95)) if errors else None)
    # Explicit strata and arity metrics without treating unsupported as zero.
    metrics['strata'] = {}
    for label, ids in [('zero', [i for i,t in enumerate(truth) if t == 0]),
                       ('rare', [i for i,t in enumerate(truth) if 0 < t <= 50]),
                       ('common', [i for i,t in enumerate(truth) if t > 50]),
                       *[('arity'+str(n), [i for i,q in enumerate(qs) if len(q['predicates']) == n]) for n in range(5)]]:
        ee = [abs(truth[i]-predictions[i]) for i in ids if predictions[i] is not None]
        metrics['strata'][label] = dict(total=len(ids), covered=len(ee), count_mae=float(np.mean(ee)) if ee else None)
    write_new(folder / 'result.json', dict(candidate=candidate_id, seed=seed, role=role, status='ok',
              public_n=len(rows), retained_bytes=nbytes, public_schema_full_coverage=schema_coverage,
              metrics=metrics, measurement_sha256=state['private_input']['measurement_sha256'],
              encoded_sha256=hashlib.sha256(rows.astype('<i8').tobytes()).hexdigest(),
              block=dict(start_row=ROLES.index(role)*50000, stop_row=(ROLES.index(role)+1)*50000) if c['mode']=='real' else dict(synthetic_seed=20261105+ROLES.index(role)),
              ledger=state['private_input'], seconds_build_reload_query=time.monotonic()-started,
              seconds_build_reload_after_worker_start=build_seconds,
              seconds_offline_query_loop=time.monotonic()-query_start,
              serving_latency=dict(total_seconds=sum(serving_latencies), first_seconds=serving_latencies[0],
                                   mean_seconds=float(np.mean(serving_latencies)),
                                   steady_mean_seconds=float(np.mean(serving_latencies[1:])) if len(serving_latencies)>1 else None)))


def bounded_process(command, timeout):
    process = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    try:
        output, _ = process.communicate(timeout=timeout)
        return process.returncode, output.decode(errors='replace'), False
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        output, _ = process.communicate()
        return process.returncode, output.decode(errors='replace'), True


def run_phase(out, role):
    p = guard(out, role)
    c = p['config']
    jobs = [[s['id'], seed] for s in p['candidates'] for seed in c['seeds']]
    # Reserve before opening rows/spawning any worker. Failed/interrupted final is spent.
    if role == 'final':
        reserve_final_claim(p, out)
    write_new(out / (role + '.attempt.json'), dict(plan_sha256=digest(out/'plan.json'), jobs=jobs, controller_pid=os.getpid()))
    phase_start = time.monotonic()
    records = []
    for candidate_id, seed in jobs:
        remaining = c['phase_timeout_seconds'] - (time.monotonic()-phase_start)
        if remaining <= 0:
            break
        command = [sys.executable, '-m', 'research.count_runner', '_worker', '--run', str(out), '--role', role, '--candidate', candidate_id, '--seed', str(seed)]
        began = time.monotonic()
        code, log, timed_out = bounded_process(command, min(c['job_timeout_seconds'], remaining))
        folder = out / 'jobs' / role / candidate_id / str(seed)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'worker.log').write_text(log)
        result = folder / 'result.json'
        if code == 0 and not timed_out and result.exists():
            record = read(result)
        else:
            record = dict(candidate=candidate_id, seed=seed, role=role, status='timeout' if timed_out else 'failed')
        record['seconds_process_total'] = time.monotonic()-began
        records.append(record)
    report = dict(plan_sha256=digest(out/'plan.json'), attempt_sha256=digest(out/(role+'.attempt.json')),
                  role=role, complete_grid=len(records)==len(jobs), declared_jobs=len(jobs), records=records,
                  job_hashes=tree_hashes(out/'jobs'/role), elapsed_seconds=time.monotonic()-phase_start,
                  mode=c['mode'], final_reselection=False)
    if role == 'final':
        report['selection_sha256'] = digest(out / 'selection.json')
        report['selected_choices'] = read(out / 'selection.json')['choices']
    report['cap_eligibility'] = eligibility_grid(p, records)
    if role == 'final':
        report['selected_final_eligible'] = {k: bool(v and not report['cap_eligibility'][k][v['candidate']])
                                             for k,v in report['selected_choices'].items()}
    # Successful paired arms must agree on measurement identity for each axis/epsilon/seed.
    paired = {}
    by_id = {s['id']: s for s in p['candidates']}
    for r in records:
        if r['status'] != 'ok':
            continue
        s = by_id[r['candidate']]
        key = (s['axis'], s['epsilon'], r['seed'])
        identity = (r['measurement_sha256'], r['encoded_sha256'])
        if key in paired and paired[key] != identity:
            raise ValueError('Shared-measurement fingerprint mismatch')
        paired[key] = identity
    write_new(out / (role + '.json'), report)
    write_new(out / (role + '_seal.json'), dict(report_sha256=digest(out / (role + '.json'))))
    return report


def ineligibility(p, spec, rows, cap):
    reasons = []
    if spec['target_cap'] not in (None, cap):
        reasons.append('different_hybrid_target_cap')
    if sorted(r['seed'] for r in rows) != sorted(p['config']['seeds']):
        reasons.append('missing_or_duplicate_seeds')
    for r in rows:
        if r['status'] != 'ok':
            reasons.append('failed_or_timed_out')
            continue
        if not r['public_schema_full_coverage']:
            reasons.append('incomplete_public_schema_coverage')
        if r['retained_bytes'] > cap:
            reasons.append('over_cap')
        if r['metrics']['covered'] != r['metrics']['total']:
            reasons.append('unsupported_query')
        if r['metrics']['count_mae'] is None or not np.isfinite(r['metrics']['count_mae']) or r['public_n'] <= 0:
            reasons.append('invalid_metric_or_public_n')
    return sorted(set(reasons))


def eligibility_grid(p, records):
    result = {}
    for epsilon in p['config']['epsilons']:
        for cap in p['config']['caps']:
            result[f'epsilon={epsilon};cap={cap}'] = {
                s['id']: ineligibility(p, s, [r for r in records if r['candidate']==s['id']], cap)
                for s in p['candidates'] if s['epsilon']==epsilon}
    return result


def selection_choices(p, report):
    c = p['config']
    choices = {}
    for epsilon in c['epsilons']:
        for cap in c['caps']:
            eligible = []
            for spec in p['candidates']:
                if spec['epsilon'] != epsilon or spec['target_cap'] not in (None, cap):
                    continue
                rows = [r for r in report['records'] if r['candidate'] == spec['id']]
                if ineligibility(p, spec, rows, cap):
                    continue
                score = float(np.mean([r['metrics']['count_mae']/r['public_n'] for r in rows]))
                eligible.append((score, max(r['retained_bytes'] for r in rows), spec['id']))
            key = f'epsilon={epsilon};cap={cap}'
            choices[key] = dict(candidate=min(eligible)[2], score=min(eligible)[0], max_bytes=min(eligible)[1]) if eligible else None
    return choices


def select(out):
    p = plan_at(out)
    validation = verify_phase(out, 'validation')
    choices = selection_choices(p, validation)
    write_new(out / 'selection.json', dict(plan_sha256=digest(out/'plan.json'), validation_sha256=digest(out/'validation.json'), choices=choices))
    write_new(out / 'selection_seal.json', dict(selection_sha256=digest(out/'selection.json')))
    return choices


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['prepare', 'freeze', 'development', 'validation', 'select', 'final', '_worker'])
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--config', type=Path, default=ROOT/'research/count_runner_config.json')
    parser.add_argument('--role', choices=ROLES)
    parser.add_argument('--candidate')
    parser.add_argument('--seed', type=int)
    args = parser.parse_args()
    out = args.run.resolve()
    if args.phase == 'prepare':
        prepare(read(args.config), out)
    elif args.phase == 'freeze':
        freeze(out)
    elif args.phase == 'select':
        print(json.dumps(select(out), indent=2))
    elif args.phase == '_worker':
        worker(out, args.role, args.candidate, args.seed)
    else:
        result = run_phase(out, args.phase)
        print(json.dumps(dict(role=args.phase, complete_grid=result['complete_grid'], statuses=[r['status'] for r in result['records']]), indent=2))
