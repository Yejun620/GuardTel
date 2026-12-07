"""GuardTel Phase 0 readiness checks R1-R7. CPU only; no training.

Offline checks may read the development truth file and the raw pilot archive.
Final-query definitions are hash/shape-checked only: they are never executed,
and no final-query answer is computed.

Usage: python scripts/readiness/readiness.py [--only R1,R3]
Results: runs/readiness/<UTC timestamp>/{R*.json, summary.json, SUMMARY.md}
"""
import argparse
import csv
import hashlib
import itertools
import json
import math
import os
import platform
import random
import resource
import statistics
import subprocess
import sys
import time
import traceback
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
ART = ROOT / 'runs/artifacts/native_nonprivate_seed42_v1'
COLUMNS = ['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES',
           'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS']
NUMERIC = COLUMNS[3:]
SPLIT = ROOT / 'configs/evaluation/query_split_v1'
EVAL_BUNDLE = ROOT / 'examples/development_evaluation'
RAW_DIR = ROOT / 'data/raw/nf_unsw_nb15_v2'
PILOT = ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'
ARCHIVE_ROWS = 20000
OPS = ('eq', 'ne', 'lt', 'le', 'gt', 'ge')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(2**20), b''):
            h.update(block)
    return h.hexdigest()


def peak_rss_mib():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def load_rows(path):
    with open(path, newline='') as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f'unexpected columns in {path}: {reader.fieldnames}')
        return [{k: int(v) for k, v in row.items()} for row in reader]


def generator(batch_size=512):
    from guardtel.generator import PrvTelGenerator
    return PrvTelGenerator(ART, 'cpu', batch_size)


def primary_score(rows, truth, queries):
    from guardtel.team_demo import execute_query
    errors = {}
    for qid in truth['primary_score_queries']:
        est = execute_query(rows, queries[qid], ARCHIVE_ROWS)['estimate']
        errors[qid] = abs(est - truth['answers'][qid]) / abs(truth['answers'][qid])
    return statistics.mean(errors.values()), errors


# ---------------------------------------------------------------- R1
def r1(out):
    """CPU generation throughput and memory; sizes the synthetic pool."""
    from guardtel.team_demo import execute_query
    t = time.perf_counter()
    g = generator(512)
    load_s = time.perf_counter() - t
    timings = []
    rows = None
    for bs in (512, 2048, 8192):
        g.batch_size = bs
        t = time.perf_counter()
        rows = g.sample(7000 + bs, ARCHIVE_ROWS)
        dt = time.perf_counter() - t
        assert len(rows) == ARCHIVE_ROWS and list(rows[0]) == COLUMNS
        timings.append(dict(batch_size=bs, seconds=round(dt, 3), rows_per_second=round(ARCHIVE_ROWS / dt)))
    best = min(timings, key=lambda x: x['seconds'])
    query = {'id': 'udp_destination_53', 'aggregate': {'function': 'count', 'column': None},
             'predicates': [{'column': 'PROTOCOL', 'operator': 'eq', 'value': 17},
                            {'column': 'L4_DST_PORT', 'operator': 'eq', 'value': 53}]}
    t = time.perf_counter()
    for _ in range(5):
        execute_query(rows, query, ARCHIVE_ROWS)
    per_query_ms = (time.perf_counter() - t) / 5 * 1000
    k = 20
    pool_minutes = k * best['seconds'] / 60
    rss = peak_rss_mib()
    passed = pool_minutes <= 15 and rss <= 4096
    return dict(status='pass' if passed else 'fail',
                criteria='K=20 x 20,000-row pool builds in <=15 min on CPU and peak RSS <=4 GiB',
                measured=dict(model_load_seconds=round(load_s, 2), generation=timings,
                              best_batch_size=best['batch_size'],
                              projected_pool_minutes_k20=round(pool_minutes, 2),
                              list_executor_ms_per_query_20k_rows=round(per_query_ms, 1),
                              peak_rss_mib=round(rss)))


# ---------------------------------------------------------------- R2
def r2(out):
    """Cross-process determinism of fresh generation."""
    d = out / 'R2_samples'
    d.mkdir()
    runs = [('a_seed42', 42), ('b_seed42', 42), ('c_seed43', 43)]
    hashes = {}
    for name, seed in runs:
        path = d / f'{name}.csv'
        subprocess.run([sys.executable, str(ROOT / 'scripts/sample_model.py'), '--seed', str(seed),
                        '--rows', '5000', '--out', str(path)], cwd=ROOT, check=True,
                       capture_output=True, text=True, timeout=900)
        hashes[name] = sha256(path)
    same = hashes['a_seed42'] == hashes['b_seed42']
    differ = hashes['a_seed42'] != hashes['c_seed43']
    return dict(status='pass' if same and differ else 'fail',
                criteria='two separate processes with seed 42 give identical CSV bytes; seed 43 differs',
                measured=dict(sha256=hashes, identical_same_seed=same, different_seed_differs=differ))


# ---------------------------------------------------------------- R3
def r3(out):
    """The bundled model behaves like the model behind the reported results."""
    from scipy.stats import ks_2samp
    truth = json.loads((EVAL_BUNDLE / 'development_truth.json').read_text())
    manifest = json.loads((EVAL_BUNDLE / 'manifest.json').read_text())
    queries = {q['id']: q for q in json.loads((SPLIT / 'development.json').read_text())['queries']}
    g = generator(512)
    fresh = {}
    rows42 = None
    for s in (42, 1001, 1002):
        rows = g.sample(s, ARCHIVE_ROWS)
        fresh[s] = primary_score(rows, truth, queries)
        if s == 42:
            rows42 = rows
    saved = {}
    for run in manifest['runs']:
        rows = load_rows(EVAL_BUNDLE / run['file'])
        saved[run['id']] = dict(group=run['group'], score=primary_score(rows, truth, queries)[0])
        if run['id'] == 'native_nonprivate_seed42':
            saved42_rows = rows
    ks = {c: ks_2samp([r[c] for r in rows42], [r[c] for r in saved42_rows]).statistic for c in COLUMNS}
    fresh_mean = statistics.mean(v[0] for v in fresh.values())
    gap = abs(fresh_mean - saved['native_nonprivate_seed42']['score'])
    max_ks = max(ks.values())
    passed = gap <= 0.05 and max_ks <= 0.05
    return dict(status='pass' if passed else 'fail',
                criteria='|mean fresh dev score - saved seed42 score| <= 0.05 and max per-column KS (fresh vs saved seed42) <= 0.05',
                measured=dict(fresh_scores={str(k): round(v[0], 4) for k, v in fresh.items()},
                              fresh_per_query_seed42={k: round(v, 4) for k, v in fresh[42][1].items()},
                              fresh_mean=round(fresh_mean, 4),
                              saved_scores={k: dict(group=v['group'], score=round(v['score'], 4)) for k, v in saved.items()},
                              gap_vs_saved_seed42=round(gap, 4),
                              ks_statistic={k: round(v, 4) for k, v in ks.items()}, max_ks=round(max_ks, 4)),
                note='Uses only the five already-inspected development truths (offline).')


# ---------------------------------------------------------------- R4
def r4(out):
    """Official dataset acquisition and oracle reproduction of development truths."""
    from guardtel.team_demo import execute_query
    log = out / 'R4_acquire.log'
    with log.open('w') as f:
        proc = subprocess.run([sys.executable, str(ROOT / 'scripts/acquire_nf_unsw.py'),
                               '--sample-rows', '20000', '--seed', '42'], cwd=ROOT,
                              stdout=f, stderr=subprocess.STDOUT, text=True, timeout=3600)
    if proc.returncode != 0:
        return dict(status='fail', criteria='acquisition script succeeds',
                    measured=dict(exit_code=proc.returncode, log=str(log.relative_to(ROOT))))
    raw_manifest = json.loads((RAW_DIR / 'manifest.json').read_text())
    rows = load_rows(PILOT)
    truth = json.loads((EVAL_BUNDLE / 'development_truth.json').read_text())
    queries = {q['id']: q for q in json.loads((SPLIT / 'development.json').read_text())['queries']}
    oracle = {qid: execute_query(rows, q, ARCHIVE_ROWS)['estimate'] for qid, q in queries.items()}
    primary_match = {qid: oracle[qid] == truth['answers'][qid] for qid in truth['primary_score_queries']}
    training_sha = json.loads((EVAL_BUNDLE / 'manifest.json').read_text())['runs'][0]['training_source_sha256']
    checks = dict(archive_bytes=raw_manifest.get('archive_bytes') == 33877423,
                  csv_sha256=raw_manifest.get('csv_sha256') == '05019e3ac8d55b3f074f9f042623bbbb1af2527b8b78558c69353ccb2ccefa3f',
                  pilot_rows=len(rows) == ARCHIVE_ROWS,
                  primary_truths_exact=all(primary_match.values()))
    return dict(status='pass' if all(checks.values()) else 'fail',
                criteria='archive size and CSV SHA-256 match the documented values; 20,000-row pilot; oracle reproduces all five development truths exactly',
                measured=dict(checks=checks, primary_match=primary_match,
                              oracle_development_answers=oracle,
                              pilot_sha256=sha256(PILOT),
                              pilot_matches_training_source_sha256=sha256(PILOT) == training_sha,
                              acquire_log=str(log.relative_to(ROOT))),
                note='pilot_matches_training_source_sha256 is informational: the training input file may differ in formatting from pilot_selected.csv.')


# ---------------------------------------------------------------- R5
def _random_queries(rows, n, rng):
    values = {c: [r[c] for r in rows] for c in COLUMNS}
    qs = []
    for i in range(n):
        preds = []
        for c in rng.sample(COLUMNS, rng.choice([0, 1, 2, 3])):
            v = rng.choice(values[c]) + rng.choice([-1, 0, 0, 0, 1])
            preds.append({'column': c, 'operator': rng.choice(OPS), 'value': int(v)})
        fn = rng.choice(['count', 'sum', 'mean'])
        qs.append({'id': f'fuzz_{i:03d}', 'aggregate': {'function': fn, 'column': None if fn == 'count' else rng.choice(NUMERIC)},
                   'predicates': preds})
    return qs


def _reference(arrays, q, archive_rows):
    import numpy as np
    ops = {'eq': np.equal, 'ne': np.not_equal, 'lt': np.less, 'le': np.less_equal, 'gt': np.greater, 'ge': np.greater_equal}
    n_rows = len(arrays[COLUMNS[0]])
    mask = np.ones(n_rows, dtype=bool)
    for p in q['predicates']:
        mask &= ops[p['operator']](arrays[p['column']], p['value'])
    n = int(mask.sum())
    scale = archive_rows / n_rows
    fn, col = q['aggregate']['function'], q['aggregate']['column']
    if fn == 'count':
        return n * scale, n
    if fn == 'sum':
        return int(arrays[col][mask].sum()) * scale, n
    return (int(arrays[col][mask].sum()) / n if n else None), n


def r5(out):
    """Executor cross-check against an independent numpy implementation."""
    import numpy as np
    from guardtel.team_demo import execute_query
    rng = random.Random(310)
    datasets = [('fresh_synthetic_seed2026', generator(2048).sample(2026, ARCHIVE_ROWS))]
    if PILOT.exists():
        datasets.append(('raw_pilot_offline', load_rows(PILOT)))
    results, mismatches = {}, []
    timing = {}
    for name, rows in datasets:
        arrays = {c: np.array([r[c] for r in rows], dtype=np.int64) for c in COLUMNS}
        queries = _random_queries(rows, 200, rng)
        t_list = t_np = 0.0
        empty = 0
        for archive_rows in (ARCHIVE_ROWS, 2 * ARCHIVE_ROWS):
            for q in queries:
                t = time.perf_counter(); a = execute_query(rows, q, archive_rows); t_list += time.perf_counter() - t
                t = time.perf_counter(); est, n = _reference(arrays, q, archive_rows); t_np += time.perf_counter() - t
                empty += n == 0
                ok = a['synthetic_support'] == n and a['defined'] == (est is not None) and (
                    est is None or (math.isclose(a['estimate'], est, rel_tol=1e-12, abs_tol=1e-9)
                                    if q['aggregate']['function'] == 'mean' else a['estimate'] == est))
                if not ok:
                    mismatches.append(dict(dataset=name, archive_rows=archive_rows, query=q, executor=a['estimate'], reference=est))
        results[name] = dict(queries=len(queries) * 2, empty_selections=empty)
        timing[name] = dict(list_executor_ms=round(t_list / (2 * len(queries)) * 1000, 2),
                            numpy_ms=round(t_np / (2 * len(queries)) * 1000, 3))
    (out / 'R5_fuzz_queries_sample.json').write_text(json.dumps(_random_queries(datasets[0][1], 5, random.Random(310)), indent=1))
    return dict(status='pass' if not mismatches else 'fail',
                criteria='0 mismatches over 200 fuzzed queries x 2 archive scales per dataset (support, defined flag, estimate)',
                measured=dict(datasets=results, mismatches=len(mismatches), first_mismatches=mismatches[:5],
                              mean_query_time=timing, raw_pilot_included=PILOT.exists()))


# ---------------------------------------------------------------- R6
def _canonical(q):
    preds = sorted((p['column'], p['operator'], p['value']) for p in q['predicates'])
    return json.dumps({'aggregate': q['aggregate'], 'predicates': preds}, sort_keys=True)


def r6(out):
    """Final-suite integrity and shape (never executed) + calibration template space."""
    manifest = json.loads((SPLIT / 'manifest.json').read_text())
    hashes = {name: sha256(SPLIT / name) == h for name, h in manifest['sha256'].items()}
    unchanged = subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', str(SPLIT)], cwd=ROOT).returncode == 0
    final = json.loads((SPLIT / 'final_queries.json').read_text())['queries']
    dev = json.loads((SPLIT / 'development.json').read_text())['queries']
    problems = []
    ids = [q['id'] for q in final]
    if len(ids) != len(set(ids)):
        problems.append('duplicate ids')
    for q in final:
        fn, col = q['aggregate']['function'], q['aggregate'].get('column')
        if fn not in ('count', 'sum', 'mean') or (fn == 'count') != (col is None) or (col is not None and col not in COLUMNS):
            problems.append(f"{q['id']}: aggregate")
        for p in q['predicates']:
            if p['column'] not in COLUMNS or p['operator'] not in OPS or type(p['value']) is not int:
                problems.append(f"{q['id']}: predicate")
    overlap = {_canonical(q) for q in final} & {_canonical(q) for q in dev}
    used = {tuple(sorted({p['column'] for p in q['predicates']})) for q in final}
    space = [tuple(c) for k in (1, 2, 3) for c in itertools.combinations(sorted(COLUMNS), k)]
    unused = [c for c in space if c not in used]
    (out / 'R6_calibration_template_space.json').write_text(json.dumps(dict(
        note='Column sets (complexity 1-3) NOT used by any final query. Calibration queries drawn only from these are template-disjoint from the final suite.',
        unused_column_sets=unused), indent=1))
    passed = all(hashes.values()) and unchanged and not problems and not overlap
    return dict(status='pass' if passed else 'fail',
                criteria='manifest hashes match, split files unchanged vs HEAD, all 96 final queries valid for the executor, no canonical overlap with development',
                measured=dict(hash_match=hashes, unchanged_vs_head=unchanged, final_queries=len(final),
                              shape_problems=problems, dev_final_overlap=len(overlap),
                              column_sets_total=len(space), column_sets_used_by_final=len(used),
                              column_sets_free_for_calibration=len(unused),
                              free_by_complexity={k: sum(len(c) == k for c in unused) for k in (1, 2, 3)}),
                note='Final queries were parsed only; none was executed and no final answer was computed.')


# ---------------------------------------------------------------- R7
_HOOK_CHILD = r'''
import json, os, sys
from pathlib import Path
root = Path(os.environ["GT_ROOT"]); sys.path.insert(0, str(root / "src"))
forbidden = [str(root / "data"), str(root / "examples"), str(root / "configs/evaluation"), str(root / "runs/readiness")]
opened, blocked = set(), []
def hook(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)):
        p = os.path.abspath(os.fsdecode(args[0]))
        if any(p == f or p.startswith(f + os.sep) for f in forbidden):
            blocked.append(p); raise PermissionError("serving boundary: " + p)
        opened.add(str(Path(p).parent))
sys.addaudithook(hook)
from guardtel.generator import PrvTelGenerator
from guardtel.team_demo import execute_query
g = PrvTelGenerator(root / "runs/artifacts/native_nonprivate_seed42_v1")
rows = g.sample(7, 2000)
q = {"id": "udp", "aggregate": {"function": "count", "column": None}, "predicates": [{"column": "PROTOCOL", "operator": "eq", "value": 17}]}
r = execute_query(rows, q, 20000)
repo_dirs = sorted({d.replace(str(root), "<repo>") for d in opened if d.startswith(str(root))})
print(json.dumps({"rows": len(rows), "estimate_defined": r["defined"], "blocked": blocked, "repo_dirs_opened": repo_dirs}))
'''

_NS_CHILD = r'''
import json, os, sys
from pathlib import Path
root = Path(os.environ["GT_ROOT"]); sys.path.insert(0, str(root / "src"))
data = root / "data"
visible = (data / "raw/nf_unsw_nb15_v2/manifest.json").exists() or (data / "processed/nf_unsw_nb15_v2/pilot_selected.csv").exists()
from guardtel.generator import PrvTelGenerator
rows = PrvTelGenerator(root / "runs/artifacts/native_nonprivate_seed42_v1").sample(11, 500)
print(json.dumps({"data_entries_visible": sorted(os.listdir(data)), "raw_files_visible": visible, "rows": len(rows)}))
'''


def r7(out):
    """Serving boundary: in-process audit hook + OS mount namespace hiding data/."""
    env = dict(os.environ, GT_ROOT=str(ROOT))
    hook = subprocess.run([sys.executable, '-c', _HOOK_CHILD], cwd='/', env=env, capture_output=True, text=True, timeout=600)
    hook_res = json.loads(hook.stdout.strip().splitlines()[-1]) if hook.returncode == 0 else dict(error=hook.stderr[-2000:])
    hook_ok = hook.returncode == 0 and not hook_res['blocked'] and hook_res['rows'] == 2000
    raw_exists_outside = PILOT.exists() and (RAW_DIR / 'manifest.json').exists()
    script = 'mount -t tmpfs tmpfs "$GT_ROOT/data" && exec "$GT_PY" -c "$GT_CODE"'
    ns = subprocess.run(['unshare', '--user', '--map-root-user', '--mount', 'bash', '-c', script], cwd='/',
                        env=dict(env, GT_PY=sys.executable, GT_CODE=_NS_CHILD), capture_output=True, text=True, timeout=600)
    if ns.returncode == 0:
        ns_res = json.loads(ns.stdout.strip().splitlines()[-1])
        ns_status = 'pass' if raw_exists_outside and not ns_res['raw_files_visible'] and not ns_res['data_entries_visible'] and ns_res['rows'] == 500 else 'fail'
    else:
        ns_res, ns_status = dict(error=ns.stderr[-1500:]), 'unavailable'
    status = 'pass' if hook_ok and ns_status == 'pass' else ('fail' if not hook_ok or ns_status == 'fail' else 'partial')
    return dict(status=status,
                criteria='(a) sampling + query succeed with data/, examples/, configs/evaluation/ blocked by an audit hook; '
                         '(b) inside a mount namespace with data/ hidden, raw files that exist outside are invisible and sampling still works',
                measured=dict(audit_hook=dict(passed=hook_ok, **hook_res),
                              mount_namespace=dict(status=ns_status, raw_exists_outside=raw_exists_outside, **ns_res)),
                note='Docker Desktop WSL integration is disabled on this machine; container isolation for the demo is a separate later step.')


CHECKS = dict(R1=('CPU throughput and memory', r1), R2=('Cross-process determinism', r2),
              R3=('Model identity vs reported results', r3), R4=('Dataset acquisition and oracle', r4),
              R5=('Executor cross-check', r5), R6=('Final-suite integrity and calibration space', r6),
              R7=('Serving raw-access boundary', r7))


def environment():
    import torch
    git = lambda *a: subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    return dict(utc=datetime.now(timezone.utc).isoformat(timespec='seconds'), git_commit=git('rev-parse', 'HEAD'),
                git_branch=git('branch', '--show-current'), git_dirty=bool(git('status', '--porcelain', '--untracked-files=no')),
                python=platform.python_version(), torch=torch.__version__, platform=platform.platform(),
                cpu_count=os.cpu_count(), artifact=ART.name)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--only', help='comma-separated subset, e.g. R1,R6')
    args = ap.parse_args()
    selected = args.only.split(',') if args.only else list(CHECKS)
    out = ROOT / 'runs/readiness' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out.mkdir(parents=True)
    env = environment()
    summary = dict(environment=env, results={})
    for cid in selected:
        title, fn = CHECKS[cid]
        print(f'[{cid}] {title} ...', flush=True)
        t = time.perf_counter()
        try:
            res = fn(out)
        except Exception:
            res = dict(status='error', traceback=traceback.format_exc()[-3000:])
        res = dict(id=cid, title=title, seconds=round(time.perf_counter() - t, 1), **res)
        (out / f'{cid}.json').write_text(json.dumps(res, indent=2, default=str) + '\n')
        summary['results'][cid] = {k: res[k] for k in ('title', 'status', 'seconds')}
        print(f'[{cid}] {res["status"]} ({res["seconds"]}s)', flush=True)
    (out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    lines = ['# Readiness summary', '', f"- UTC: {env['utc']}", f"- Commit: {env['git_commit'][:12]} ({env['git_branch']})",
             f"- Python {env['python']}, torch {env['torch']}, {env['cpu_count']} CPUs", '',
             '| ID | Check | Status | Seconds |', '|---|---|---|---|']
    lines += [f"| {cid} | {r['title']} | {r['status']} | {r['seconds']} |" for cid, r in summary['results'].items()]
    (out / 'SUMMARY.md').write_text('\n'.join(lines) + '\n')
    print(f'Results: {out}')
    return 0 if all(r['status'] == 'pass' for r in summary['results'].values()) else 1


if __name__ == '__main__':
    sys.exit(main())
