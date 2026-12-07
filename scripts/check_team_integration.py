#!/usr/bin/env python3
"""Offline development check for the new hybrid; never runs a final suite.

Serving runs in separate processes before this evaluator opens the raw archive.
The audited process is denied raw/truth/final reads and oracle/offline imports.
Results are development observations, not an independent generalization test.
"""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'src'))

CHILD = r'''
import json, os, sys
from pathlib import Path
root = Path(os.environ['GT_ROOT']).resolve()
sys.path.insert(0, str(root))
sys.path.insert(0, str(root / 'src'))
payload = json.load(sys.stdin)
attempts = []
forbidden = [root / p for p in ('data', 'runs/oracle',
    'examples/development_evaluation/development_truth.json',
    'configs/evaluation/query_split_v1/final_queries.json')]
def hook(event, args):
    if event == 'import' and args[0] in ('guardtel.oracle', 'guardtel.offline'):
        attempts.append(args[0])
        raise PermissionError('offline import denied')
    if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
        path = Path(os.fsdecode(args[0])).resolve()
        if (any(path == f or f in path.parents for f in forbidden)
                or 'truth' in path.name.lower() or 'graded' in path.name.lower()):
            attempts.append(str(path))
            raise PermissionError('raw/truth/final read denied')
if payload['audited']:
    sys.addaudithook(hook)
    try:
        open(root / 'data/__boundary_probe__')
        raise AssertionError('raw-read boundary probe was not blocked')
    except PermissionError:
        pass
    try:
        __import__('guardtel.oracle')
        raise AssertionError('oracle-import boundary probe was not blocked')
    except PermissionError:
        pass
    attempts.clear()
from app.team_hybrid import TeamHybrid
service = TeamHybrid(Path(payload['runtime']))
results = [service.ask(q) for q in payload['queries']]
for row in results:
    row.pop('elapsed_ms')
offline = [m for m in ('guardtel.oracle', 'guardtel.offline') if m in sys.modules]
print(json.dumps(dict(results=results, forbidden_attempts=attempts,
                     offline_modules_imported=offline), allow_nan=False))
'''


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def serving(queries, runtime, audited):
    proc = subprocess.run([sys.executable, '-B', '-c', CHILD], cwd=ROOT,
        input=json.dumps(dict(queries=queries, runtime=str(runtime), audited=audited)),
        capture_output=True, text=True, check=True,
        env={**os.environ, 'GT_ROOT': str(ROOT), 'PYTHONDONTWRITEBYTECODE': '1'})
    return json.loads(proc.stdout)


def summarize(rows, truths, contract):
    from guardtel.metrics import serious
    policies = ('answer_all', 'g2', 'summary_only', 'hybrid')
    report = {}
    for policy in policies:
        answers = []
        for row in rows:
            if policy == 'answer_all':
                estimate = row['model_estimate']
            elif policy == 'g2':
                estimate = row['model_estimate'] if row['g2_decision'] == 'ANSWER' else None
            elif policy == 'summary_only':
                estimate = row['summary_estimate']
            else:
                estimate = row['estimate']
            if estimate is not None:
                answers.append(bool(serious(estimate, truths[row['query']['id']]['truth'],
                                             row['query'], contract)))
        report[policy] = dict(queries=len(rows), answered=len(answers),
            coverage=len(answers) / len(rows), serious_errors=sum(answers),
            serious_rate_among_answers=sum(answers) / len(answers) if answers else None)
    report['hybrid_routes'] = dict(Counter(r['decision'] for r in rows))
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, default=ROOT / 'runs/team_integration_2026-11-21')
    parser.add_argument('--out', type=Path, default=ROOT / 'docs/results/team_resume_2026-11-21/validation.json')
    args = parser.parse_args()
    from guardtel.contract import load_contract
    from guardtel.final_guard import ReleaseError, verify_release
    contract = load_contract(require_frozen=True)
    development = json.loads((ROOT / 'app/team_demo_queries.json').read_text())['queries']
    calibration_path = ROOT / contract['suites']['calibration']['path']
    if digest(calibration_path) != contract['suites']['calibration']['sha256']:
        raise ValueError('Public calibration suite checksum mismatch')
    calibration = [q for q in json.loads(calibration_path.read_text())['queries']
                   if q['aggregate']['function'] in ('count', 'sum')]
    queries = development + calibration
    ordinary = serving(queries, args.runtime.resolve(), audited=False)
    audited = serving(queries, args.runtime.resolve(), audited=True)
    if ordinary != audited or audited['forbidden_attempts'] or audited['offline_modules_imported']:
        raise AssertionError('Serving boundary/determinism check failed')

    # Truths are opened only in this offline parent, after both serving runs finish.
    from guardtel.oracle import truths
    labels = truths(queries, contract)
    release = json.loads((ROOT / 'configs/release/release_v1.json').read_text())
    missing, changed = [], []
    for name, expected in release['files'].items():
        path = ROOT / name
        if not path.is_file():
            missing.append(name)
        elif digest(path) != expected:
            changed.append(name)
    try:
        verify_release(ROOT / 'configs/release/release_v1.json')
        release_passed = True
    except ReleaseError:
        release_passed = False
    pinned = ['app/team_hybrid.py', 'app/team_demo_queries.json', 'studio/guard3.py',
              'sunghyun_lab/guard3/artifacts/summary_table.json', 'configs/release/gate_v1.json',
              'scripts/check_team_integration.py']
    split = len(development)
    report = dict(date='2026-11-21', candidate='team-hybrid-development-v1',
        scope='Public development/calibration observations; no retuning, no independent final claim',
        privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False,
        contract_frozen=True, final_queries_executed=0,
        serious_error_definition='abs(estimate-truth) > max(0.5*abs(truth), aggregate floor)',
        supported_aggregates=['COUNT(*)', 'SUM(IN_BYTES)'],
        boundary=dict(passed=True, queries=len(queries), forbidden_attempts=[],
                      offline_modules_imported=[], identical_without_audit=True,
                      mechanism='Python audit hook; API smoke, not an OS sandbox'),
        development=summarize(audited['results'][:split], labels, contract),
        calibration=summarize(audited['results'][split:], labels, contract),
        original_release=dict(passed=release_passed, files=len(release['files']),
                              missing=missing, changed=changed),
        source_sha256={p: digest(ROOT / p) for p in pinned},
        pool_sha256=digest(args.runtime / 'pools.npz'),
        limitation='The frozen G2 cutoff was selected on this calibration suite. Hybrid was composed from previously developed rules. Summary SUM includes clipping bias and noise; not a safety guarantee.')
    args.runtime.mkdir(parents=True, exist_ok=True)
    (args.runtime / 'development_calibration_predictions.json').write_text(
        json.dumps(audited['results'], indent=2, allow_nan=False) + '\n')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
