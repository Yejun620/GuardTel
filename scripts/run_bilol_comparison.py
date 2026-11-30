#!/usr/bin/env python3
"""Fixed opt-in policy comparison on previously examined exploratory queries only.

Six retained banks, identical queries, six predeclared policies. Audited children
seal decisions before this offline parent opens labels. No training or finals.
Existing attempts are preserved; use --output for a separate attempt if needed.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]
OUT = ROOT/'runs/bilol_integration_2026-11-30'
SUITES = {name: ROOT/f'configs/integration/guard_automation_2026-11-27/{name}.json'
          for name in ('tuning','mixed_validation')}
LABELS = ROOT/'runs/guard_automation_2026-11-27/stage2/labels.json'
CASES = {f'{arm}_seed{seed}': ROOT/path/f'seed{seed}'
         for arm, path in (
             ('native','runs/team_seed_stability_2026-11-21/100k'),
             ('backoff','runs/team_strengthening_2026-11-27/context_backoff'))
         for seed in (42,43,44)}
CPU_ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', CUDA_VISIBLE_DEVICES='',
               OMP_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2')


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open('x') as stream:
        stream.write(json.dumps(value, indent=2, allow_nan=False)+'\n')


def bad(point, truth, query, contract):
    key = 'count' if query['aggregate']['function']=='count' else 'sum:IN_BYTES'
    tolerance = contract['serious_error']
    return abs(point-truth) > max(tolerance['tau_rel']*abs(truth), tolerance['tau_abs'][key])


def metrics(rows, policy, labels, contract):
    values = [(r['records'][policy]['estimate'], r['query']) for r in rows]
    errors = [bad(p, labels[q['id']], q, contract) for p, q in values if p is not None]
    return dict(queries=len(rows), answered=len(errors), serious_errors=sum(errors),
                acceptable_answers=len(errors)-sum(errors), coverage=len(errors)/len(rows),
                risk=sum(errors)/len(errors) if errors else None)


def invoke(case, runtime, queries, output):
    started = time.perf_counter()
    process = subprocess.run([sys.executable,'-B','scripts/bilol_backend.py',
                              '--policy','bilol_fine','--runtime',str(runtime),'--batch'],
                             cwd=ROOT, env=CPU_ENV, input=json.dumps(dict(queries=queries)),
                             capture_output=True, text=True)
    if process.returncode:
        (output/f'{case}.stderr').write_text(process.stderr)
        raise RuntimeError(f'{case}: '+process.stderr[-3000:])
    result = json.loads(process.stdout)
    if result['forbidden_attempts'] or result['offline_modules_imported'] or result['scored']:
        raise AssertionError('Worker boundary violation')
    path = output/f'{case}.json'
    write(path, result)
    return dict(path=str(path.relative_to(ROOT)), sha256=sha(path),
                elapsed_seconds=time.perf_counter()-started,
                forbidden_attempts=[], offline_modules_imported=[])


def run(output):
    from app.bilol_backend import POLICIES, verify_sources
    from scripts.guard_automation_common import protected_files, verify
    protected = protected_files()
    release = read(ROOT/'configs/release/release_v1.json')['files']
    missing = []
    for name, expected in release.items():
        if (ROOT/name).exists():
            protected[name] = expected
        else:
            missing.append(name)
    verify(protected)
    verify_sources()
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    suites = {name: read(path)['queries'] for name, path in SUITES.items()}
    queries = [q for suite in suites.values() for q in suite]
    if len({q['id'] for q in queries}) != len(queries):
        raise ValueError('Duplicate exploratory query identities')
    inputs = list(SUITES.values())+[LABELS]
    inputs += list((ROOT/'app/bilol_vendor').rglob('*.py'))
    inputs += [ROOT/'app/bilol_vendor/UPSTREAM.json', ROOT/'app/bilol_backend.py',
               ROOT/'scripts/bilol_backend.py', ROOT/'scripts/build_bilol_bundle.py',
               Path(__file__), ROOT/'tests/test_bilol_integration.py']
    inputs += list((ROOT/'artifacts/integration/bilol_v1').iterdir())
    inputs += list((ROOT/'artifacts/research/guard_refinement_v1/synopsis').iterdir())
    for runtime in CASES.values():
        index = read(runtime/'serving_index.json')
        inputs.append(runtime/'serving_index.json')
        inputs += [ROOT/spec['path'] for spec in
                   [index['pools'], index['summary'], *index['references'].values()]]
    manifest = dict(version='bilol-integration-comparison-v1',
                    created_at=datetime.now(timezone.utc).isoformat(),
                    files={str(p.relative_to(ROOT)): sha(p) for p in inputs if p.is_file()},
                    protected_files=protected, preexisting_missing_release_files=missing,
                    suites={name: len(qs) for name, qs in suites.items()},
                    cases=list(CASES), policies=list(POLICIES),
                    transferred_policy=dict(name='combined', min_support=0, max_relative_se=.02),
                    rule_selection='Pinned upstream rules plus predeclared fine-summary-first composition; no fitting',
                    final_queries_executed=0, exploratory_only=True, automatic_promotion=False,
                    gpu_training_jobs=0, model_weights_modified=False,
                    privacy_guarantee_claimed=False,
                    limitations=['Previously examined tuning and mixed-validation queries; not a new test.',
                                 'Six bank cases share queries and archive, not six independent datasets.',
                                 'Transferred .02 RSE rule uses 20x20000 samples, unlike upstream 5x4096.',
                                 'Same team serious-error contract: relative50%, COUNT10, SUM49368.737.',
                                 'Timing includes shared feature computation and all policies, not policy-only latency.'])
    write(output/'manifest.json', manifest)
    write(output/'started.json', dict(status='running', decisions_sealed_before_labels=True))
    sealed = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = {pool.submit(invoke, case, runtime, queries, output): case for case, runtime in CASES.items()}
        for future in as_completed(futures):
            case = futures[future]; sealed[case] = future.result()
            print(f'Sealed {case}: {len(queries)} exploratory queries', flush=True)
    write(output/'sealed.json', sealed)
    # Evaluation-only inputs are opened only after all serving outputs are sealed.
    labels = read(LABELS)
    report = dict(schema_version='bilol-integration-evidence-v1', cases={},
                  scope='Exploratory matched current-bank transfer; not original-branch final results',
                  manifest_sha256=sha(output/'manifest.json'), final_queries_executed=0,
                  automatic_promotion=False, privacy_guarantee_claimed=False,
                  threshold_refitted=False, model_weights_modified=False)
    offset = 0
    suite_ranges = {}
    for name, qs in suites.items():
        suite_ranges[name] = (offset, offset+len(qs)); offset += len(qs)
    for case in CASES:
        result = read(ROOT/sealed[case]['path'])
        if sha(ROOT/sealed[case]['path']) != sealed[case]['sha256']:
            raise ValueError('Sealed output changed')
        contract = read(CASES[case]/'serving_index.json')['contract']
        item = dict(versions=result['versions'], suites={})
        for name, (start, stop) in suite_ranges.items():
            rows = result['rows'][start:stop]
            item['suites'][name] = {p: metrics(rows,p,labels,contract) for p in POLICIES}
            added = [r for r in rows if r['records']['fine']['estimate'] is None and
                     r['records']['bilol_fine']['estimate'] is not None]
            consensus_changed = [r for r in rows if r['records']['bilol_variance']['estimate'] !=
                                 r['records']['bilol_consensus']['estimate']]
            item['suites'][name]['fine_extension'] = dict(
                added_answers=len(added),
                added_serious_errors=sum(bad(r['records']['bilol_fine']['estimate'],
                                            labels[r['query']['id']],r['query'],contract) for r in added),
                consensus_changed_decisions=len(consensus_changed))
        report['cases'][case] = item
    verify(protected); verify(manifest['files'])
    write(output/'report.json', report)
    write(output/'completed.json', dict(status='completed', cases=len(CASES),
                                        query_case_pairs=len(queries)*len(CASES),
                                        policy_decisions=len(queries)*len(CASES)*len(POLICIES),
                                        protected_files_verified=len(protected),
                                        final_queries_executed=0, gpu_training_jobs=0))
    print(json.dumps(read(output/'completed.json')), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=OUT)
    run(parser.parse_args().output)
