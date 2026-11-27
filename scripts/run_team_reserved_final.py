#!/usr/bin/env python3
"""Explicit, one-shot CPU evaluation of the new team reserved144 benchmark.

This is separate from legacy P5/FINAL96. Prepare pins all inputs before any
reserved query is parsed. Serving decisions for every seed are saved before
the offline evaluator opens the raw archive. No training or recalibration.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'src'))

OUT = ROOT / 'runs/team_final_2026-11-22'
CONTRACT = ROOT / 'configs/integration/team_scale_v2_2026-11-21/contract.json'
SEEDS = (42, 43, 44)
POLICIES = ('answer_all', 'g2', 'summary_only', 'hybrid')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)


def exclusive_json(path, value):
    """Never overwrite the freeze or the one-shot consumption marker."""
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def verify_pins(pins):
    for relative, expected in pins.items():
        if digest(ROOT / relative) != expected:
            raise ValueError('Frozen final input changed: ' + relative)


def prepare():
    if (OUT / 'freeze.json').exists() or (OUT / 'consumed.json').exists():
        raise FileExistsError('Final freeze already exists; cannot replace it')
    from guardtel.contract import load_contract
    load_contract(require_frozen=True)
    contract = json.loads(CONTRACT.read_text())
    if contract['training_seeds'] != list(SEEDS) or contract['archive_rows'] != 100000:
        raise ValueError('Unexpected final evaluation population')
    pins = {}

    def pin(path):
        path = Path(path)
        if not path.is_absolute():
            path = ROOT / path
        pins[str(path.relative_to(ROOT))] = digest(path)

    # Pin all local serving dependencies, even modules imported transitively.
    for directory in ('app', 'studio', 'src/guardtel'):
        for path in (ROOT / directory).glob('*.py'):
            pin(path)
    for relative in ('scripts/run_team_reserved_final.py',
                     'scripts/team_scale_postflight.py',
                     'scripts/check_team_integration.py',
                     'scripts/analyze_team_uncertainty.py',
                     'configs/evaluation/contract_v1.json',
                     'configs/evaluation/contract_v1.json.sha256',
                     'configs/release/release_v1.json'):
        pin(relative)
    pin(CONTRACT)
    # Hashing verifies the reserved file identity; do not parse its queries yet.
    for specification in contract['suites'].values():
        path = ROOT / specification['path']
        if digest(path) != specification['sha256']:
            raise ValueError('Suite identity changed')
        pin(path)
    archive = ROOT / contract['archive_path']
    if digest(archive) != contract['archive_sha256']:
        raise ValueError('Archive identity changed')
    pin(archive)
    runtimes = {}
    for seed in SEEDS:
        original = ROOT / f'runs/team_seed_stability_2026-11-21/100k/seed{seed}/serving_index.json'
        index = json.loads(original.read_text())
        if index['contract'] != contract or not math.isfinite(index['threshold']):
            raise ValueError('Original frozen runtime contract/cutoff differs')
        pin(original)
        for evidence in [index['pools'], index['summary'], *index['references'].values()]:
            if digest(ROOT / evidence['path']) != evidence['sha256']:
                raise ValueError('Retained evidence identity changed')
            pin(evidence['path'])
        # Provenance only: no model inference/training is needed for this replay.
        model = ROOT / f'runs/team_seed_stability_2026-11-21/100k/models/seed{seed}'
        manifest = json.loads((model / 'manifest.json').read_text())
        pin(model / 'manifest.json')
        for name, specification in manifest['files'].items():
            if digest(model / name) != specification['sha256']:
                raise ValueError('Model provenance changed')
            pin(model / name)
        runtime = OUT / 'runtime' / f'seed{seed}'
        runtime.mkdir(parents=True, exist_ok=True)
        copy = runtime / 'serving_index.json'
        with copy.open('xb') as stream:
            stream.write(original.read_bytes())
        pin(copy)
        runtimes[str(seed)] = dict(path=str(runtime.relative_to(ROOT)),
                                  threshold=index['threshold'])
    release = json.loads((ROOT / 'configs/release/release_v1.json').read_text())
    missing, changed = [], []
    for name, expected in release['files'].items():
        path = ROOT / name
        if not path.is_file():
            missing.append(name)
        elif digest(path) != expected:
            changed.append(name)
    if changed:
        raise ValueError('Legacy release-pinned files changed: ' + repr(changed))
    freeze = dict(
        version='team-reserved144-final-v1', created_utc=utc_now(),
        authorization='User explicitly requested immediate CPU evaluation on 2026-11-22 after final-evaluation proposal.',
        benchmark='New reserved144 only; legacy shared FINAL96 and personal FINAL144 are excluded.',
        final_scoring_enabled=True, original_automatic_final_flag_unchanged=True,
        primary_candidate='Unmodified 100k native G2 + non-private tail summary, precision rule',
        excluded_heads=['context_byte_head', 'category_head', 'field_nn'],
        seeds=list(SEEDS), seed_selection='All three fixed seeds, equal weight; no best-seed selection',
        policies=list(POLICIES), runtimes=runtimes,
        suites=contract['suites'], serious_error=contract['serious_error'],
        primary_metrics=['coverage', 'serious_rate_among_answers'],
        secondary_metrics=['acceptable_answer_rate', 'answered-only COUNT/SUM normalized absolute error',
                           'operator/general and COUNT/SUM strata'],
        aggregation='Report mean per-seed rates and pooled counts separately',
        bootstrap=dict(resamples=10000, seed=20261122, contrast='hybrid minus g2',
                       unit='COUNT/SUM predicate group, stratified operator/general; fixed training seeds',
                       estimand='Pooled risk difference conditional on the three fixed models'),
        recalibration_allowed=False, post_final_retuning_allowed=False,
        legacy_release=dict(total_files=len(release['files']), missing=missing, changed=changed,
                            full_legacy_release_valid=not missing and not changed),
        limitations=contract['limitations'] + [
            'Risk comparisons use each fixed policy at its own coverage; no matched-coverage dominance claim.',
            'Three seeds are not independent query datasets; bootstrap resamples shared query groups.',
            'This holdout is exhausted after scoring; revisions require another new test set.'],
        privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False,
        files=pins)
    exclusive_json(OUT / 'freeze.json', freeze)
    exclusive_json(OUT / 'freeze.sha256.json', dict(sha256=digest(OUT / 'freeze.json')))
    print(json.dumps(dict(state='prepared', pinned_files=len(pins),
                          thresholds={s: r['threshold'] for s, r in runtimes.items()},
                          final_queries_executed=0), indent=2))


def policy_estimate(row, policy):
    if policy == 'answer_all':
        return row['model_estimate']
    if policy == 'g2':
        return row['model_estimate'] if row['g2_decision'] == 'ANSWER' else None
    if policy == 'summary_only':
        return row['summary_estimate']
    if policy == 'hybrid':
        return row['estimate']
    raise ValueError('Unknown policy: ' + policy)


def measure(rows, truths, contract, sum_total):
    from guardtel.metrics import serious
    results = {}
    for policy in POLICIES:
        errors = dict(count=[], sum=[])
        bad = answered = 0
        for row in rows:
            query = row['query']
            estimate = policy_estimate(row, policy)
            if estimate is None:
                continue
            if not math.isfinite(estimate):
                raise ValueError('Non-finite policy estimate')
            truth = truths[query['id']]['truth']
            answered += 1
            bad += bool(serious(estimate, truth, query, contract))
            function = query['aggregate']['function']
            denominator = contract['archive_rows'] if function == 'count' else sum_total
            errors[function].append(abs(estimate - truth) / denominator)
        total = len(rows)
        results[policy] = dict(
            queries=total, answered=answered, coverage=answered / total if total else None,
            serious_errors=bad, serious_rate_among_answers=bad / answered if answered else None,
            acceptable_answer_rate=(answered - bad) / total if total else None,
            answered_only_normalized_absolute_error={
                function: dict(answered=len(values), mean=float(np.mean(values)) if values else None)
                for function, values in errors.items()})
    results['hybrid_routes'] = dict(Counter(row['decision'] for row in rows))
    return results


def summarize_predictions(freeze):
    from guardtel.executor import ColumnarTable
    from guardtel.metrics import serious
    from scripts.analyze_team_uncertainty import paired_bootstrap

    verify_pins(freeze['files'])
    predictions = {}
    commitment = json.loads((OUT / 'predictions_commitment.json').read_text())
    for seed in SEEDS:
        path = OUT / f'seed{seed}_predictions.json'
        if digest(path) != commitment['files'][str(path.relative_to(ROOT))]:
            raise ValueError('Serving predictions changed before offline evaluation')
        predictions[seed] = json.loads(path.read_text())
    # First raw-record parse occurs only after every serving decision is saved.
    contract = json.loads(CONTRACT.read_text())
    table = ColumnarTable.from_csv(ROOT / contract['archive_path'])
    if table.rows != contract['archive_rows']:
        raise ValueError('Unexpected raw row count')
    queries = [row['query'] for row in predictions[42]]
    for records in predictions.values():
        if [row['query'] for row in records] != queries:
            raise ValueError('Seeds were not evaluated on identical queries')
    truths = {q['id']: dict(truth=table.execute(q, table.rows)['estimate']) for q in queries}
    write(OUT / 'offline_truth.json', truths)
    sum_total = float(table.arrays['IN_BYTES'].sum())
    reports, pooled_groups, group_strata = {}, defaultdict(lambda: np.zeros(4, int)), {}
    for seed, rows in predictions.items():
        overall = measure(rows, truths, contract, sum_total)
        strata = {name: measure([r for r in rows if r['query']['stratum'] == name],
                               truths, contract, sum_total) for name in ('operator', 'general')}
        aggregates = {name: measure([r for r in rows if r['query']['aggregate']['function'] == name],
                                   truths, contract, sum_total) for name in ('count', 'sum')}
        groups = defaultdict(lambda: np.zeros(4, int))
        labeled = []
        for row in rows:
            q = row['query']
            a = policy_estimate(row, 'g2')
            b = policy_estimate(row, 'hybrid')
            g2_bad = bool(serious(a, truths[q['id']]['truth'], q, contract)) if a is not None else False
            hybrid_bad = bool(serious(b, truths[q['id']]['truth'], q, contract)) if b is not None else False
            counts = np.array([a is not None, g2_bad, b is not None, hybrid_bad], int)
            groups[q['group']] += counts
            pooled_groups[q['group']] += counts
            group_strata[q['group']] = q['stratum']
            labeled.append(dict(query=q, truth=truths[q['id']]['truth'],
                                estimates={p: policy_estimate(row, p) for p in POLICIES},
                                serious={p: serious(policy_estimate(row, p), truths[q['id']]['truth'], q, contract)
                                         for p in POLICIES}, hybrid_route=row['decision']))
        boot = paired_bootstrap(list(groups.values()), [group_strata[g] for g in groups],
                                freeze['bootstrap']['resamples'], freeze['bootstrap']['seed'])
        reports[str(seed)] = dict(threshold=freeze['runtimes'][str(seed)]['threshold'],
                                  overall=overall, strata=strata, aggregates=aggregates,
                                  paired_group_bootstrap=boot)
        write(OUT / f'seed{seed}_offline_labeled.json', labeled)
    all_rows = [row for records in predictions.values() for row in records]
    pooled = measure(all_rows, truths, contract, sum_total)
    mean_seed = {}
    for policy in POLICIES:
        mean_seed[policy] = {}
        for key in ('answered', 'serious_errors', 'coverage', 'serious_rate_among_answers',
                    'acceptable_answer_rate'):
            values = [r['overall'][policy][key] for r in reports.values()]
            valid = [v for v in values if v is not None]
            mean_seed[policy][key] = dict(mean=float(np.mean(valid)) if valid else None,
                                        defined_seeds=len(valid),
                                        seed_sample_sd=float(np.std(valid, ddof=1)) if len(valid) > 1 else None)
    bootstrap = paired_bootstrap(list(pooled_groups.values()),
                                [group_strata[g] for g in pooled_groups],
                                freeze['bootstrap']['resamples'], freeze['bootstrap']['seed'])
    verify_pins(freeze['files'])
    report = dict(
        scope='One-shot new reserved144 benchmark; 100k archive; all three fixed training seeds',
        completed_utc=utc_now(), final_unique_queries=len(queries),
        serving_query_executions=len(all_rows), seeds=list(SEEDS), mean_per_seed=mean_seed,
        pooled_across_fixed_seeds=pooled, per_seed=reports,
        paired_group_bootstrap_pooled=bootstrap,
        freeze_sha256=digest(OUT / 'freeze.json'), predictions_commitment=commitment,
        boundary=dict(passed=True, forbidden_attempts=[], offline_modules_imported=[],
                      raw_parsed_after_all_serving_predictions_saved=True,
                      mechanism='Python audit hooks and separate processes; not an OS sandbox'),
        no_recalibration=True, no_training=True, no_best_seed_selection=True,
        final_is_now_exhausted=True, automatically_promoted=False,
        legacy_release=freeze['legacy_release'], limitations=freeze['limitations'],
        privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False)
    write(OUT / 'report.json', report)
    write(OUT / 'state.json', dict(state='completed', completed_utc=utc_now(),
                                  final_unique_queries=len(queries), serving_query_executions=len(all_rows),
                                  final_is_now_exhausted=True, no_recalibration=True))
    print(json.dumps(dict(state='completed', final_unique_queries=len(queries),
                          mean_per_seed=mean_seed, paired_bootstrap=bootstrap), indent=2))


def run_once():
    freeze_path = OUT / 'freeze.json'
    freeze_hash = json.loads((OUT / 'freeze.sha256.json').read_text())['sha256']
    if digest(freeze_path) != freeze_hash:
        raise ValueError('Final freeze changed')
    freeze = json.loads(freeze_path.read_text())
    verify_pins(freeze['files'])
    # Exclusive marker is created before parsing or executing any final query.
    exclusive_json(OUT / 'consumed.json', dict(started_utc=utc_now(), freeze_sha256=freeze_hash))
    try:
        write(OUT / 'state.json', dict(state='serving', final_unique_queries=0, seeds_completed=[]))
        spec = freeze['suites']['reserved_final']
        queries = json.loads((ROOT / spec['path']).read_text())['queries']
        groups = defaultdict(list)
        for query in queries:
            if query['partition'] != 'reserved_final':
                raise ValueError('Wrong final partition')
            groups[query['group']].append(query)
        if len(queries) != spec['queries'] or len({q['id'] for q in queries}) != len(queries):
            raise ValueError('Final query count or identity mismatch')
        if len(groups) != 72 or any(Counter(q['aggregate']['function'] for q in qs) !=
                                    Counter({'count': 1, 'sum': 1}) for qs in groups.values()):
            raise ValueError('Final predicate pairing mismatch')
        if Counter(q['stratum'] for q in queries) != Counter(operator=72, general=72):
            raise ValueError('Final stratum mixture mismatch')
        from scripts.team_scale_postflight import audited
        commitments = {}
        for seed in SEEDS:
            verify_pins(freeze['files'])
            runtime = ROOT / freeze['runtimes'][str(seed)]['path']
            rows = audited(runtime, queries)
            if [row['query'] for row in rows] != queries:
                raise ValueError('Serving did not preserve query identities')
            path = OUT / f'seed{seed}_predictions.json'
            exclusive_json(path, rows)
            commitments[str(path.relative_to(ROOT))] = digest(path)
            write(OUT / 'state.json', dict(state='serving', final_unique_queries=len(queries),
                                          seeds_completed=[s for s in SEEDS if s <= seed]))
            print('Serving completed for seed', seed, flush=True)
        exclusive_json(OUT / 'predictions_commitment.json', dict(
            created_utc=utc_now(), all_serving_completed_before_raw_parse=True, files=commitments))
        write(OUT / 'state.json', dict(state='offline_scoring', final_unique_queries=len(queries)))
        summarize_predictions(freeze)
    except BaseException as error:
        write(OUT / 'state.json', dict(state='failed_after_one_shot_marker', error=f'{type(error).__name__}: {error}',
                                      final_must_not_be_reexecuted=True))
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--prepare', action='store_true')
    action.add_argument('--run-once', action='store_true')
    args = parser.parse_args()
    if args.prepare:
        prepare()
    else:
        run_once()


if __name__ == '__main__':
    main()
