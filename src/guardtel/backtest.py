"""Fresh, one-shot backend backtests. No fitting, model promotion, or old final scoring.

The controller freezes data-free queries and a Git source export, obtains sealed
predictions in an audited child, and only then opens the matching original archive.
Historical query definitions are exclusion inputs, never scoring inputs.
"""
from collections import Counter, defaultdict
import csv
from datetime import datetime, timezone
import hashlib
import html
import io
import json
import math
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import tarfile
import time

ROOT = Path(__file__).resolve().parents[2]
SOURCE_COMMIT = 'c011dcbb0b898eb29e8c1e4968e64af86a8b9345'
SEED = 20261201
POLICIES = ('generator_alone', 'hybrid', 'chat_hybrid', 'fine_summary')
LABELS = dict(generator_alone='Generator alone', hybrid='Frozen hybrid',
              chat_hybrid='Chat hybrid (zero-support rule)', fine_summary='Fine summary')
COLUMNS = ('L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES',
           'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS')
NUMERIC = COLUMNS[3:]
GRIDS = {
    'IN_BYTES': [64, 128, 256, 512, 1024, 2048, 4096, 8192, 16384, 65536, 262144, 1048576],
    'OUT_BYTES': [64, 128, 256, 512, 1024, 4096, 16384, 65536, 262144, 1048576],
    'IN_PKTS': [2, 4, 8, 16, 32, 64, 128, 256],
    'OUT_PKTS': [1, 2, 4, 8, 16, 32, 64, 256],
    'FLOW_DURATION_MILLISECONDS': [1, 5, 10, 50, 100, 500, 1000, 5000, 10000, 60000, 600000],
    'L4_DST_PORT': [21, 22, 23, 25, 53, 80, 110, 123, 139, 143, 161, 389, 443, 445, 993,
                    1433, 1900, 3306, 3389, 5353, 8080, 8443],
    'L4_SRC_PORT': [20, 53, 67, 80, 123, 137, 443, 1900, 5353, 8080],
    'PROTOCOL': [1, 6, 17],
}
EXPORT_PATHS = ('app', 'src', 'studio', 'artifacts/serving/final_demo_v1',
                'artifacts/research/guard_refinement_v1')
OPS = {'eq': '=', 'ne': '!=', 'lt': '<', 'le': '<=', 'gt': '>', 'ge': '>='}


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda: f.read(2**20), b''):
            h.update(b)
    return h.hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write_new(path, obj):
    path = Path(path)
    with path.open('x') as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write('\n')


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def canonical(predicates):
    atoms = []
    for p in predicates:
        c, op, v = p['column'], p['operator'], p['value']
        if c not in COLUMNS or op not in OPS or type(v) is not int or v < 0:
            raise ValueError('Invalid predicate')
        if op == 'le':
            op, v = 'lt', v + 1
        elif op == 'gt':
            op, v = 'ge', v + 1
        atoms.append((c, op, v))
    return tuple(sorted(atoms))


def siblings(atoms):
    opposite = {'eq': 'ne', 'ne': 'eq', 'lt': 'ge', 'ge': 'lt'}
    return {tuple(sorted(atoms[:i] + ((c, opposite[o], v),) + atoms[i+1:]))
            for i, (c, o, v) in enumerate(atoms)}


def query_objects(value):
    if isinstance(value, dict):
        if isinstance(value.get('aggregate'), dict) and isinstance(value.get('predicates'), list):
            yield value
        # Sunghyun's archived IR uses measure/filters rather than aggregate/predicates.
        if isinstance(value.get('measure'), dict) and isinstance(value.get('filters'), list):
            meas=value['measure']
            yield dict(aggregate=dict(function=meas.get('op'),column=meas.get('field')),
                       predicates=[dict(column=p.get('field'),operator=p.get('op'),value=p.get('value'))
                                   for p in value['filters'] if isinstance(p,dict)])
        for v in value.values():
            yield from query_objects(v)
    elif isinstance(value, list):
        for v in value:
            yield from query_objects(v)


def historical_exclusions():
    """Read tracked public definitions only, including reserved definitions, never truths."""
    blocked, inputs = set(), []
    for ref in ('HEAD', SOURCE_COMMIT):
        names = git('ls-tree', '-r', '--name-only', ref, 'configs', 'app', 'sunghyun_lab').decode().splitlines()
        for name in names:
            if not name.endswith('.json') or any(w in name.lower() for w in
                    ('truth', 'graded', 'labels', 'signals', 'frozen_knowledge', 'evidence_demo')):
                continue
            blob = git('show', f'{ref}:{name}')
            try:
                value = json.loads(blob)
            except (ValueError, UnicodeDecodeError):
                continue
            count = 0
            for q in query_objects(value):
                try:
                    atoms = canonical(q['predicates'])
                except (KeyError, TypeError, ValueError):
                    continue
                if atoms:
                    blocked.add(atoms)
                    blocked.update(siblings(atoms))
                    count += 1
            if count:
                inputs.append(dict(ref=ref if ref != 'HEAD' else git('rev-parse', 'HEAD').decode().strip(),
                                   path=name, sha256=hashlib.sha256(blob).hexdigest(), definitions=count))
    if not inputs:
        raise ValueError('Historical exclusion catalogue is empty')
    return blocked, inputs


def validate_queries(queries):
    ids, pairs = set(), defaultdict(list)
    for q in queries:
        if q['id'] in ids:
            raise ValueError('Duplicate query id')
        ids.add(q['id'])
        atoms = canonical(q['predicates'])
        if not 2 <= len(atoms) <= 3 or len({p[0] for p in atoms}) != len(atoms):
            raise ValueError('Expected two or three distinct predicate columns')
        if q['aggregate'] not in ({'function': 'count', 'column': None},
                                  {'function': 'sum', 'column': 'IN_BYTES'}):
            raise ValueError('COUNT and SUM(IN_BYTES) only')
        pairs[q['pair']].append((atoms, q['aggregate']['function']))
    for members in pairs.values():
        if len(members) != 2 or members[0][0] != members[1][0] or sorted(v[1] for v in members) != ['count', 'sum']:
            raise ValueError('COUNT/SUM pairs must share identical conditions')


def make_queries(count, blocked, seed=SEED):
    if count < 8 or count % 2:
        raise ValueError('Query count must be even and at least eight (COUNT/SUM pairs)')
    rng, selected, queries = random.Random(seed), set(), []
    base,remainder=divmod(count//2,4)
    stratum=0
    for grid in ('public_literals', 'midpoint_literals'):
        for scope in ('operator', 'general'):
            quota=base+(stratum<remainder)
            stratum+=1
            for i in range(quota):
                k = 2 + i % 2
                for attempt in range(100000):
                    if scope == 'operator':
                        cols = rng.sample([c for c in COLUMNS if c != 'L4_DST_PORT'], k - 1) + ['L4_DST_PORT']
                    else:
                        cols = rng.sample(list(COLUMNS), k)
                        if not any(c in NUMERIC for c in cols):
                            continue
                    # Midpoint cases must actually contain a midpoint numeric comparison.
                    if grid == 'midpoint_literals' and not any(c in NUMERIC for c in cols):
                        continue
                    predicates = []
                    for c in sorted(cols):
                        values = GRIDS[c]
                        if c in NUMERIC:
                            if grid == 'midpoint_literals':
                                values = [(a+b)//2 for a,b in zip(values, values[1:]) if b-a > 1]
                            p = dict(column=c, operator=rng.choice(['lt', 'ge']), value=rng.choice(values))
                        else:
                            p = dict(column=c, operator='eq' if rng.random() < .8 else 'ne', value=rng.choice(values))
                        predicates.append(p)
                    atoms = canonical(predicates)
                    if atoms not in blocked and atoms not in selected and not (siblings(atoms) & selected):
                        break
                else:
                    raise RuntimeError('Fresh query space exhausted; no truth-driven substitution is allowed')
                selected.add(atoms)
                pair = f'b{len(queries)//2+1:03d}'
                for fn in ('count', 'sum'):
                    queries.append(dict(id=pair+'_'+fn, pair=pair, grid=grid, scope=scope,
                                        aggregate=dict(function=fn, column='IN_BYTES' if fn == 'sum' else None),
                                        predicates=predicates))
    validate_queries(queries)
    return queries


def export_snapshot(out):
    source = Path(out) / 'source'
    source.mkdir()
    payload = git('archive', SOURCE_COMMIT, *EXPORT_PATHS)
    with tarfile.open(fileobj=io.BytesIO(payload)) as archive:
        for entry in archive.getmembers():
            if entry.issym() or entry.islnk() or not (source / entry.name).resolve().is_relative_to(source.resolve()):
                raise ValueError('Unsafe Git archive member')
        archive.extractall(source, filter='data')
    # Deliberately exclude all historical query suites and reports from the serving snapshot.
    return source


def inventory(directory):
    return {str(p.relative_to(directory)): sha(p) for p in sorted(Path(directory).rglob('*')) if p.is_file()}


def protected_inventory():
    return {n: sha(ROOT/n) for n in git('ls-files', '-z').decode().split('\0') if n and (ROOT/n).is_file()}


def verify_inventory(directory, items):
    for name, expected in items.items():
        if not (Path(directory)/name).is_file() or sha(Path(directory)/name) != expected:
            raise ValueError('Protected input changed: '+name)


def freeze(out, count=200, archive=None):
    out = Path(out).resolve()
    if not out.is_relative_to(ROOT/'runs'):
        raise ValueError('Private attempt directories must be under ignored runs/')
    if out.exists():
        raise FileExistsError('Attempt already exists; report it without rerunning or overwriting')
    archive = Path(archive or ROOT/'data/processed/nf_unsw_nb15_v2/overnight_100k/selected.csv').resolve()
    index = json.loads(git('show', SOURCE_COMMIT+':artifacts/serving/final_demo_v1/serving_index.json'))
    if sha(archive) != index['contract']['archive_sha256']:
        raise ValueError('Original archive does not match the backend; do not substitute a different cohort')
    blocked, exclusions = historical_exclusions()
    queries = make_queries(count, blocked)
    if len(queries) != count or any(canonical(q['predicates']) in blocked for q in queries):
        raise AssertionError('Workload size or historical exclusion audit failed')
    out.mkdir(parents=True)
    source = export_snapshot(out)
    write_new(out/'queries.json', dict(seed=SEED, queries=queries))
    manifest = dict(version='backend-backtest-v1', status='frozen', created_at=datetime.now(timezone.utc).isoformat(),
        branch=git('branch', '--show-current').decode().strip(),
        workspace_commit=git('rev-parse', 'HEAD').decode().strip(), source_commit=SOURCE_COMMIT,
        policies=list(POLICIES), queries=count, predicate_pairs=count//2,
        archive=dict(path=str(archive), sha256=index['contract']['archive_sha256'], rows=index['contract']['archive_rows']),
        contract=index['contract']['serious_error'],
        query_sha256=sha(out/'queries.json'), source_files=inventory(source),
        exclusion_inputs=exclusions, excluded_predicate_sets_and_siblings=len(blocked),
        protected_files=protected_inventory(),
        controller_files={p: sha(ROOT/p) for p in ('src/guardtel/backtest.py','scripts/run_backend_backtest.py',
                                                   'scripts/backend_backtest_worker.py')},
        protocol=dict(selection='100 public-schema predicate sets; paired COUNT/SUM; fixed seed; no records or predictions used',
            strata='Equal public/midpoint literals and operator/general strata; two/three distinct columns',
            endpoint='Coverage and serious-error rate among answered; exact answers reported separately',
            serious='abs(estimate-truth) > max(0.5*abs(truth), floor); COUNT floor 10; SUM floor 49368.737',
            bootstrap='2000 paired condition-cluster resamples stratified by grid/scope; descriptive query-mix uncertainty only',
            exclusions='All recognized tracked query predicates and one-atom complement siblings from both pinned source trees',
            primary='Frozen hybrid; chat zero-support override and fine synopsis are separate frozen controls',
            success='Descriptive comparison, no pass/fail selection, tuning, or automatic promotion',
            scope='Fresh-query same-training-archive backtest; not independent traffic, new final, privacy, or generalization evidence'),
        privacy_guarantee_claimed=False, old_final_queries_scored=0)
    write_new(out/'manifest.json', manifest)
    return manifest


def seal_predictions(out):
    out = Path(out)
    m = read(out/'manifest.json')
    if (out/'prediction_seal.json').exists() or (out/'predictions.json').exists():
        raise FileExistsError('Prediction attempt is write-once')
    verify_inventory(out/'source', m['source_files'])
    verify_inventory(ROOT, m['controller_files'])
    if sha(out/'queries.json') != m['query_sha256']:
        raise ValueError('Frozen workload changed')
    write_new(out/'prediction_started.json', dict(created_at=datetime.now(timezone.utc).isoformat()))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', CUDA_VISIBLE_DEVICES='',
               OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
    env.pop('PYTHONPATH', None)
    req = dict(queries=read(out/'queries.json')['queries'], source=str(out/'source'), repository=str(ROOT))
    started = time.perf_counter()
    r = subprocess.run([sys.executable, '-I', '-B', str(ROOT/'scripts/backend_backtest_worker.py')],
        input=json.dumps(req), cwd=out/'source', env=env, capture_output=True, text=True, timeout=600)
    (out/'worker.stderr').write_text(r.stderr)
    if r.returncode:
        raise RuntimeError('Serving child failed; see '+str(out/'worker.stderr'))
    result = json.loads(r.stdout)
    if result['forbidden_attempts'] or result['offline_modules_imported'] or result['scored']:
        raise ValueError('Serving boundary violation; do not score')
    if result['archive_sha256'] != m['archive']['sha256'] or len(result['rows']) != m['queries']:
        raise ValueError('Incomplete predictions or archive identity mismatch')
    if [q['id'] for q in req['queries']] != [x['query']['id'] for x in result['rows']]:
        raise ValueError('Prediction identity/order mismatch')
    write_new(out/'predictions.json', result)
    write_new(out/'prediction_seal.json', dict(predictions_sha256=sha(out/'predictions.json'),
        workload_sha256=m['query_sha256'], manifest_sha256=sha(out/'manifest.json'),
        created_at=datetime.now(timezone.utc).isoformat(), elapsed_seconds=time.perf_counter()-started,
        truth_values_computed_by_controller=False, scored=False))
    return result


def oracle(archive, queries, expected_rows):
    """Two independent exact executions: NumPy masks/Python-int sums versus SQLite."""
    import numpy as np
    with Path(archive).open(newline='') as f:
        reader = csv.DictReader(f)
        if tuple(reader.fieldnames) != COLUMNS:
            raise ValueError('Archive schema mismatch')
        rows = [tuple(int(row[c]) for c in COLUMNS) for row in reader]
    if len(rows) != expected_rows or any(v < 0 for row in rows for v in row):
        raise ValueError('Archive row count/domain mismatch')
    a = np.array(rows, dtype=np.int64)
    db = sqlite3.connect(':memory:')
    db.execute('CREATE TABLE flows ('+', '.join(c+' INTEGER' for c in COLUMNS)+')')
    db.executemany('INSERT INTO flows VALUES ('+','.join('?' for _ in COLUMNS)+')', rows)
    ops = dict(eq=np.equal, ne=np.not_equal, lt=np.less, le=np.less_equal, gt=np.greater, ge=np.greater_equal)
    labels = {}
    for q in queries:
        keep = np.ones(len(a), dtype=bool)
        for p in q['predicates']:
            keep &= ops[p['operator']](a[:, COLUMNS.index(p['column'])], p['value'])
        support = int(keep.sum())
        value = support if q['aggregate']['function'] == 'count' else sum(map(int, a[keep, COLUMNS.index('IN_BYTES')]))
        sql = 'SELECT COUNT(*), COALESCE(SUM(IN_BYTES),0) FROM flows WHERE '
        sql += ' AND '.join(p['column']+' '+OPS[p['operator']]+' ?' for p in q['predicates'])
        check = db.execute(sql, [p['value'] for p in q['predicates']]).fetchone()
        if support != check[0] or value != check[0 if q['aggregate']['function'] == 'count' else 1]:
            raise AssertionError('Independent oracle mismatch: '+q['id'])
        labels[q['id']] = dict(truth=value, true_support=support)
    db.close()
    return labels


def grade(record, truth, aggregate, contract):
    status = record.get('status', 'ok')
    if status != 'ok':
        if status not in ('unsupported', 'runtime_failure'):
            raise ValueError('Unknown execution status')
        return dict(outcome=status, exact=None, serious=None, absolute_error=None, normalized_error=None)
    if record['decision'] == 'ABSTAIN':
        if record['estimate'] is not None:
            raise ValueError('Abstention must not expose an accepted estimate')
        return dict(outcome='abstained', exact=None, serious=None, absolute_error=None, normalized_error=None)
    e = record['estimate']
    if record['decision'] not in ('ANSWER', 'SUMMARY') or e is None or not math.isfinite(e) or e < 0:
        raise ValueError('Invalid accepted estimate')
    floor = contract['tau_abs']['count' if aggregate == 'count' else 'sum:IN_BYTES']
    tol = max(contract['tau_rel']*abs(truth), floor)
    err = abs(e-truth)
    serious = err > tol
    return dict(outcome='incorrect' if serious else 'acceptable', exact=e == truth, serious=serious,
                absolute_error=err, normalized_error=err/max(abs(truth), floor), allowed_error=tol)


def counters(rows):
    n = len(rows)
    answered = [r for r in rows if r['outcome'] in ('acceptable', 'incorrect')]
    accepted = sum(r['outcome'] == 'acceptable' for r in rows)
    wrong = len(answered)-accepted
    return dict(queries=n, answered=len(answered), acceptable=accepted, serious_errors=wrong,
        exact=sum(r['exact'] is True for r in rows),
        abstained=sum(r['outcome'] == 'abstained' for r in rows),
        unsupported=sum(r['outcome'] == 'unsupported' for r in rows),
        runtime_failures=sum(r['outcome'] == 'runtime_failure' for r in rows),
        coverage=len(answered)/n if n else None, useful_coverage=accepted/n if n else None,
        serious_error_rate=wrong/len(answered) if answered else None,
        decisions=dict(Counter(r['decision'] for r in rows)))


def paired_intervals(rows, seed=SEED, repetitions=2000):
    import numpy as np
    pairs = defaultdict(list)
    for r in rows:
        if r['policy'] == 'generator_alone':
            pairs[(r['grid'], r['scope'])].append(r['pair'])
    strata = [sorted(set(v)) for v in pairs.values()]
    indexed = {(r['pair'], r['aggregate'], r['policy']):r for r in rows}
    rng = np.random.default_rng(seed)
    results = {}
    for policy in POLICIES[1:]:
        values = defaultdict(list)
        for _ in range(repetitions):
            chosen = [p for s in strata for p in rng.choice(s, size=len(s), replace=True)]
            aa, bb = [], []
            for pair in chosen:
                for agg in ('count', 'sum'):
                    aa.append(indexed[(pair, agg, policy)])
                    bb.append(indexed[(pair, agg, 'generator_alone')])
            ma, mb = counters(aa), counters(bb)
            for key in ('coverage', 'useful_coverage', 'serious_error_rate'):
                if ma[key] is not None and mb[key] is not None:
                    values[key].append(ma[key]-mb[key])
        results[policy] = {key:list(map(float, np.percentile(v,[2.5,97.5]))) for key,v in values.items()}
    return results


def score_once(out):
    out = Path(out)
    if (out/'scoring_started.json').exists():
        raise FileExistsError('Scoring is single-attempt; reuse saved results without resampling or rescoring')
    m, seal = read(out/'manifest.json'), read(out/'prediction_seal.json')
    for filename, key in [('predictions.json','predictions_sha256'),('queries.json','workload_sha256'),('manifest.json','manifest_sha256')]:
        if sha(out/filename) != seal[key]:
            raise ValueError('Sealed artifact changed: '+filename)
    verify_inventory(ROOT, m['protected_files'])
    verify_inventory(out/'source', m['source_files'])
    verify_inventory(ROOT, m['controller_files'])
    archive = Path(m['archive']['path'])
    if sha(archive) != m['archive']['sha256']:
        raise ValueError('Archive checksum changed')
    write_new(out/'scoring_started.json', dict(prediction_seal_sha256=sha(out/'prediction_seal.json'),
                                            created_at=datetime.now(timezone.utc).isoformat()))
    queries = read(out/'queries.json')['queries']
    labels = oracle(archive, queries, m['archive']['rows'])
    write_new(out/'offline_labels.json', labels)
    rows = []
    for item in read(out/'predictions.json')['rows']:
        q = item['query']
        if set(item['records']) != set(POLICIES):
            raise ValueError('Missing policy records')
        for policy, record in item['records'].items():
            label = labels[q['id']]
            rows.append(dict(query_id=q['id'], pair=q['pair'], grid=q['grid'], scope=q['scope'],
                aggregate=q['aggregate']['function'], policy=policy, query_text=query_text(q),
                truth=label['truth'], true_support=label['true_support'], **record,
                **grade(record,label['truth'],q['aggregate']['function'],m['contract'])))
    write_new(out/'scored_rows.json', rows)
    with (out/'results.csv').open('x',newline='') as f:
        fields=['query_id','pair','grid','scope','aggregate','policy','query_text','decision','source','estimate',
                'truth','true_support','outcome','exact','serious','absolute_error','normalized_error','reason']
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)
    summary = dict(version='backend-backtest-v1', source_commit=SOURCE_COMMIT,
        queries=len(queries), predicate_pairs=len(queries)//2, archive_rows=m['archive']['rows'],
        archive_sha256=m['archive']['sha256'], policies={p:counters([r for r in rows if r['policy']==p]) for p in POLICIES},
        by_aggregate={a:{p:counters([r for r in rows if r['policy']==p and r['aggregate']==a]) for p in POLICIES}
                      for a in ('count','sum')},
        by_grid={g:{p:counters([r for r in rows if r['policy']==p and r['grid']==g]) for p in POLICIES}
                 for g in ('public_literals','midpoint_literals')},
        by_truth={t:{p:counters([r for r in rows if r['policy']==p and (r['truth']==0)==(t=='zero')]) for p in POLICIES}
                  for t in ('zero','nonzero')},
        paired_bootstrap_95pct_difference_from_generator=paired_intervals(rows),
        query_sha256=m['query_sha256'], prediction_sha256=seal['predictions_sha256'],
        tolerance=m['contract'], privacy_guarantee_claimed=False,
        limitations=['One training archive and seed42 candidate; no independent traffic or privacy claim.',
            'Queries are schema-designed, not measured user traffic; identity disjointness is not statistical independence.',
            'Frozen hybrid and chat override are distinct policies; structured backend queries bypass natural-language parsing.',
            'Acceptable means within the original 50%/absolute-floor tolerance, not necessarily exact.',
            'Fine synopsis has additional raw-derived retained information; storage costs are reported separately.',
            'Bootstrap describes the fixed query mix with COUNT/SUM pairs clustered; not future-error assurance.'])
    write_new(out/'summary.json', summary)
    verify_inventory(ROOT, m['protected_files'])
    verify_inventory(out/'source', m['source_files'])
    write_new(out/'verification.json', dict(oracle_parity_queries=len(queries), oracle_implementations=['NumPy masks with Python integer sums','SQLite aggregate queries'],
        source_files_verified=len(m['source_files']), protected_files_verified=len(m['protected_files']),
        predictions_sealed_before_truth=True, previous_final_queries_scored=0, workload_overlap=0,
        forbidden_worker_accesses=[], rows=len(rows), model_training_jobs=0,
        prior_files_unchanged=True, privacy_guarantee_claimed=False))
    render_report(out)
    write_new(out/'completed.json', dict(status='complete', created_at=datetime.now(timezone.utc).isoformat(),
        files={p:sha(out/p) for p in ('summary.json','results.csv','scored_rows.json','verification.json','report.html')}))
    return summary


def query_text(q):
    agg=q['aggregate']
    head='COUNT(*)' if agg['function']=='count' else 'SUM(IN_BYTES)'
    return head+' WHERE '+' AND '.join(f"{p['column']} {OPS[p['operator']]} {p['value']}" for p in q['predicates'])


def render_report(out):
    """Reporting reads saved scored outputs only; safe to rebuild without evaluation."""
    out=Path(out)
    s,m,rows=read(out/'summary.json'),read(out/'manifest.json'),read(out/'scored_rows.json')
    pct=lambda x:'—' if x is None else f'{100*x:.1f}%'
    esc=html.escape
    body=[]
    for p,c in s['policies'].items():
        body.append('<tr>'+''.join(f'<td>{v}</td>' for v in [esc(LABELS[p]),c['answered'],c['acceptable'],c['serious_errors'],c['exact'],c['abstained'],pct(c['coverage']),pct(c['serious_error_rate'])])+'</tr>')
    bars=''
    for p,c in s['policies'].items():
        n=c['queries']
        bars+=f'<div class="barlabel">{esc(LABELS[p])}</div><div class="bar">'
        for name,key in [('acceptable','acceptable'),('wrong','serious_errors'),('withheld','abstained')]:
            bars+=f'<span class="{name}" style="width:{100*c[key]/n}%" title="{name}: {c[key]}">{c[key] if c[key] else ""}</span>'
        bars+='</div>'
    split=''
    for a,policies in s['by_aggregate'].items():
        split+=f'<h3>{a.upper()} · {next(iter(policies.values()))["queries"]} queries</h3><div class="tablewrap"><table><thead><tr><th>Method</th><th>Answered</th><th>Within tolerance</th><th>Wrong</th><th>Withheld</th></tr></thead><tbody>'
        for p,c in policies.items():
            split+='<tr>'+''.join(f'<td>{v}</td>' for v in [esc(LABELS[p]),c['answered'],c['acceptable'],c['serious_errors'],c['abstained']])+'</tr>'
        split+='</tbody></table></div>'
    data=json.dumps(rows,allow_nan=False).replace('<','\\u003c')
    labels=json.dumps(LABELS)
    source_bytes=sum((out/'source'/p).stat().st_size for p in m['source_files'] if p.startswith('artifacts/serving/final_demo_v1/'))
    fine_bytes=sum((out/'source'/p).stat().st_size for p in m['source_files'] if p.startswith('artifacts/research/guard_refinement_v1/synopsis/'))
    doc='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GuardTel · @@N@@-query backtest</title><style>
:root{font-family:system-ui,sans-serif;color:#182c42;background:#f0f4f8}body{max-width:1240px;margin:auto;padding:32px}h1{font-size:38px;letter-spacing:-1px;margin-bottom:8px}h2{margin-top:0}p{line-height:1.65}section{background:white;border:1px solid #dbe3ed;border-radius:16px;padding:26px;margin:22px 0}.eyebrow{font-size:12px;letter-spacing:2px;color:#17636b;text-transform:uppercase}.badge{display:inline-block;background:#e7edf5;border-radius:20px;padding:7px 12px;margin:3px;font-size:13px}.notice{border-left:4px solid #d39a24;background:#fff8e9;padding:14px}.tablewrap{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;padding:12px;border-bottom:1px solid #e1e8ef}th{background:#f4f7fa;white-space:nowrap}.bar{height:35px;display:flex;background:#eef2f5;border-radius:7px;overflow:hidden;margin:6px 0 17px}.bar span{display:flex;align-items:center;justify-content:center;font-size:12px;min-width:0}.acceptable{background:#287d6d;color:white}.wrong{background:#c9514c;color:white}.withheld{background:#dce3eb;color:#293f53}.barlabel{font-size:14px;font-weight:600}.legend span{padding:5px 9px;border-radius:4px;margin-right:8px;font-size:12px}select,input{font:inherit;padding:10px;border:1px solid #c4d0de;border-radius:7px;margin:4px}input{min-width:230px}code{font-size:12px;overflow-wrap:anywhere}details{margin:14px 0}summary{cursor:pointer;font-weight:600}.status{font-size:12px;font-weight:650}.acceptable-text{color:#216956}.incorrect-text{color:#b73330}a{color:#185d94}.small{color:#586b7c;font-size:13px}.query{min-width:300px;max-width:460px}.num{font-variant-numeric:tabular-nums}button{padding:8px 14px;border:1px solid #bbcbdc;border-radius:6px;background:white;cursor:pointer}@media(max-width:700px){body{padding:12px}h1{font-size:29px}section{padding:16px}}@media print{input,select,button{display:none}body{background:white}section{break-inside:avoid}#ledger{break-inside:auto}}
</style><header><div class="eyebrow">A frozen backend backtest · exploratory research</div><h1>When does GuardTel answer well?</h1>
<p>We sent <b>@@N@@ structured questions</b> to four fixed methods. Then we checked their saved answers against the exact original <b>100,000-flow archive</b>.</p>
<span class="badge">@@PAIRS@@ conditions × COUNT and SUM</span><span class="badge">Predictions sealed before scoring</span><span class="badge">Original finals untouched</span>
<p class="notice"><b>“Within tolerance” does not mean exact.</b> An answer is wrong here if its absolute error exceeds the larger of 50% of the true value and the fixed floor: 10 flows for COUNT or 49,368.737 bytes for SUM. This is a test on the models’ training archive, not a guarantee on future traffic.</p></header>
<section><h2>The results at a glance</h2><p>Green answers meet the tolerance, red answers miss it, and grey questions were deliberately withheld. Each bar includes all @@N@@ questions.</p><div class="legend"><span class="acceptable">Within tolerance</span><span class="wrong">Incorrect</span><span class="withheld">Withheld</span></div>@@BARS@@
<div class="tablewrap"><table><thead><tr><th>Method</th><th>Answered</th><th>Within tolerance</th><th>Wrong</th><th>Exactly right</th><th>Withheld</th><th>Coverage</th><th>Wrong / answered</th></tr></thead><tbody>@@BODY@@</tbody></table></div><p class="small">Errors or unsupported inputs are counted separately in the downloadable data. Abstention is a decision, not a wrong numerical answer. More abstention alone does not establish improvement.</p></section>
<section><h2>Counts and traffic totals can behave differently</h2>@@SPLIT@@</section>
<section><h2>What was tested?</h2><p><b>Generator alone:</b> always returns its retained synthetic-pool estimate. <b>Frozen hybrid:</b> the seed42 team backend, with its saved gate threshold and legacy summary. <b>Chat hybrid:</b> the same backend plus the chat’s unchanged zero-support override. <b>Fine summary:</b> the published joint-grid synopsis, used alone.</p>
<p>Half the condition sets use public numeric literals; half use numeric midpoints between them. Half require a destination-port condition; half sample general field combinations. Each has two or three conditions. Selection used only public schema rules and historical query identities, with no truth or prediction inspection.</p>
<p>The serving child used saved synthetic outputs and retained summaries. It did not train a model, call Gemini, access original records, or receive labels. Ground truth was calculated afterward and independently checked using both NumPy/Python and SQLite for every query. Natural-language interpretation is outside this backtest.</p>
<details><summary>Costs, provenance and limitations</summary><p>Snapshot: <a href="https://github.com/Yejun620/GuardTel/tree/@@SHA@@"><code>@@SHA@@</code></a>. Archive SHA-256: <code>@@ARCHIVE@@</code>. Workload SHA-256: <code>@@QUERYHASH@@</code>.</p><p>Hybrid serving bundle files: <b>@@SERVEBYTES@@ bytes</b>. Fine-summary cell/metadata files: <b>@@FINEBYTES@@ bytes</b>. These are separate uncompressed component scopes, not matched storage budgets or total deployment sizes; Python/NumPy/pandas and memory costs are additional. The hybrid already includes a legacy raw-derived summary. None of the methods is claimed to be differentially private.</p><p>These schema-designed queries share one training archive and are not independent traffic samples. Exclusion of previous identities and complement siblings does not establish statistical independence. No policy was selected or retuned after scoring. Paired bootstrap intervals in summary.json describe query-mix sensitivity only.</p></details></section>
<section id="ledger"><h2>Inspect every answer</h2><p>Filter the methods and outcomes, or search a condition. “Wrong” means outside the tolerance above.</p>
<select id="policy" aria-label="Method"><option value="">All methods</option></select><select id="outcome" aria-label="Outcome"><option value="">All outcomes</option><option value="acceptable">Within tolerance</option><option value="incorrect">Incorrect</option><option value="abstained">Withheld</option><option value="runtime_failure">Runtime failure</option><option value="unsupported">Unsupported</option></select><select id="aggregate" aria-label="Aggregate"><option value="">COUNT and SUM</option><option value="count">COUNT</option><option value="sum">SUM</option></select><input id="search" placeholder="Search port, field, query ID…" aria-label="Search queries"><p id="counter" aria-live="polite"></p>
<div class="tablewrap"><table><thead><tr><th>Query / condition</th><th>Method / decision</th><th>Estimate</th><th>True answer</th><th>Outcome</th><th>Absolute error</th></tr></thead><tbody id="rows"></tbody></table></div><p><button id="previous">Previous</button> <span id="page"></span> <button id="next">Next</button></p></section>
<section><h2>Saved evidence</h2><p><a href="results.csv" download>Download all results (CSV)</a> · <a href="summary.json">Aggregate results and paired intervals</a> · <a href="verification.json">Verification</a> · <a href="manifest.json">Frozen protocol and provenance</a></p><p class="small">This report reads saved outcomes. Refreshing or rebuilding it does not rerun inference or scoring. Full local evidence contains aggregate query answers; raw records are not embedded.</p></section>
<script>const DATA=@@DATA@@;const LABELS=@@LABELS@@;
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=x=>x===null||x===undefined?'—':Number(x).toLocaleString('en-US',{maximumFractionDigits:3});
const p=document.querySelector('#policy');for(const [k,v]of Object.entries(LABELS)){const o=document.createElement('option');o.value=k;o.textContent=v;p.append(o)}
let page=0;const size=30;function draw(){const outcome=document.querySelector('#outcome').value,aggregate=document.querySelector('#aggregate').value,search=document.querySelector('#search').value.toLowerCase();const filtered=DATA.filter(r=>(!p.value||r.policy===p.value)&&(!outcome||r.outcome===outcome)&&(!aggregate||r.aggregate===aggregate)&&(!search||(r.query_text+' '+r.query_id+' '+r.reason).toLowerCase().includes(search)));const max=Math.max(1,Math.ceil(filtered.length/size));page=Math.max(0,Math.min(page,max-1));document.querySelector('#counter').textContent=filtered.length+' matching method/query results';document.querySelector('#page').textContent=(page+1)+' / '+max;document.querySelector('#previous').disabled=page===0;document.querySelector('#next').disabled=page+1>=max;document.querySelector('#rows').innerHTML=filtered.slice(page*size,(page+1)*size).map(r=>'<tr><td class="query"><b>'+esc(r.query_id)+'</b><br><code>'+esc(r.query_text)+'</code><br><span class="small">'+esc(r.grid+' · '+r.scope)+'</span></td><td>'+esc(LABELS[r.policy])+'<br><span class="small">'+esc(r.decision+' · '+(r.source||'none'))+'</span><details><summary>Why?</summary>'+esc(r.reason)+'</details></td><td class="num">'+fmt(r.estimate)+'</td><td class="num">'+fmt(r.truth)+'</td><td class="status '+r.outcome+'-text">'+esc(r.outcome==='acceptable'?(r.exact?'Exactly right':'Within tolerance'):r.outcome==='abstained'?'Withheld':r.outcome)+'</td><td class="num">'+fmt(r.absolute_error)+'</td></tr>').join('')||'<tr><td colspan="6">No matching results.</td></tr>'};for(const id of ['policy','outcome','aggregate','search'])document.querySelector('#'+id).addEventListener('input',()=>{page=0;draw()});document.querySelector('#previous').onclick=()=>{page--;draw()};document.querySelector('#next').onclick=()=>{page++;draw()};draw();</script></html>'''
    replacements={'N':str(s['queries']),'PAIRS':str(s['predicate_pairs']),'BARS':bars,'BODY':''.join(body),'SPLIT':split,
        'SHA':s['source_commit'],'ARCHIVE':s['archive_sha256'],'QUERYHASH':s['query_sha256'],
        'SERVEBYTES':f'{source_bytes:,}','FINEBYTES':f'{fine_bytes:,}','DATA':data,'LABELS':labels}
    for key,value in replacements.items():
        doc=doc.replace('@@'+key+'@@',value)
    if '@@' in doc:
        raise ValueError('Unresolved report placeholder')
    (out/'report.html').write_text(doc)
    return out/'report.html'
