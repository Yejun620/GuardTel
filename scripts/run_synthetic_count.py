"""Run fixed PUBLIC invented COUNT diagnostics; no dataset/model input option."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from guardtel import synthetic_count as count
from guardtel.privacy_feasibility import validate_ledger

PLAN = ROOT/'configs/evaluation/synthetic_count_prototype_v1/plan.json'


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def validate_plan(plan):
    if (plan['status'] != 'public_synthetic_diagnostic_not_scientific_final'
            or plan['real_data_access_allowed'] is not False
            or plan['public_rows'] != 20000 or plan['public_cells'] != count.CELLS
            or plan['measurement_confidence_beta'] != .05 or plan['count_beta_fraction'] != 1/3
            or plan['serious_error_tolerance'] != .5):
        raise ValueError('Fixed public-only COUNT diagnostic contract required')
    seeds = plan['simulation_seeds']
    if not seeds or any(type(s) is not int for s in seeds) or len(set(seeds)) != len(seeds):
        raise ValueError('Explicit unique public simulation seeds required')
    if not plan['fixtures'] or len(set(plan['fixtures'])) != len(plan['fixtures']):
        raise ValueError('Unique named public fixtures required')
    for axis in plan['axes'].values():
        validate_ledger(axis['future_total_epsilon'], axis['future_ledger'])
        if axis['future_ledger'].get('counts') != axis['simulated_count_epsilon']:
            raise ValueError('Simulated COUNT allocation must match future ledger')


def evaluate_after_seal(directory, expected_sha, fixtures, queries, releases):
    """Verify the complete decision artifact BEFORE computing any query truths."""
    raw = (directory/'decisions.json').read_bytes()
    if digest(raw) != expected_sha:
        raise ValueError('Decision seal mismatch; refuse invented oracle')
    decisions = json.loads(raw)
    truths = {name: {q['query']['id']: count.fabricated_truth(rows, q['query']) for q in queries}
              for name, rows in fixtures.items()}
    slices = {q['query']['id']: q['slice'] for q in queries}
    groups = {}
    bound_misses = event_bound_misses = event_serious = 0
    release_events = {(r['axis'], r['fixture'], r['seed']): r['bounded_noise_event'] for r in releases}
    for d in decisions:
        truth = truths[d['fixture']][d['query_id']]
        bounded = release_events[d['axis'], d['fixture'], d['seed']]
        covered = d['lower'] is not None and d['lower'] <= truth <= d['upper']
        bound_misses += not covered
        event_bound_misses += bounded and not covered
        error = abs(d['point']-truth)/max(truth, 1) if d['point'] is not None else None
        for arm in count.ARMS:
            for slice_name in ('all', slices[d['query_id']]):
                key = (d['axis'], d['fixture'], arm, slice_name)
                group = groups.setdefault(key, dict(questions=0, answered=0, serious_errors=0,
                    zero_questions=0, zero_answered=0, zero_serious_errors=0,
                    nonzero_questions=0, nonzero_answered=0, nonzero_serious_errors=0,
                    interval_misses=0))
                group['questions'] += 1
                category = 'nonzero' if truth else 'zero'
                group[category+'_questions'] += 1
                group['interval_misses'] += not covered
                if d['accepted'][arm]:
                    serious = error > .5
                    group['answered'] += 1
                    group['serious_errors'] += serious
                    group[category+'_answered'] += 1
                    group[category+'_serious_errors'] += serious
                    if arm == 'all_truth_certificate' and bounded and slice_name == 'all':
                        event_serious += serious
    metrics = []
    for (axis, fixture, arm, slice_name), group in sorted(groups.items()):
        group['coverage'] = group['answered']/group['questions']
        group['answered_serious_error_rate'] = group['serious_errors']/group['answered'] if group['answered'] else None
        metrics.append(dict(axis=axis, fixture=fixture, arm=arm, slice=slice_name, **group))
    return dict(metrics=metrics, bound_misses=bound_misses,
                bounded_event_interval_misses=event_bound_misses,
                bounded_event_certified_serious_errors=event_serious,
                invented_oracle_batches=1, invented_query_truths=sum(map(len, truths.values())))


def run(plan, directory):
    validate_plan(plan)
    source_hashes = {name: digest((ROOT/name).read_bytes()) for name in (
        'src/guardtel/synthetic_count.py', 'scripts/run_synthetic_count.py',
        'src/guardtel/privacy_feasibility.py', 'src/guardtel/query_spec.py',
        'src/guardtel/retained_evidence.py')}
    available = count.public_fixtures()
    fixtures = {name: available[name] for name in plan['fixtures']}
    if any(len(rows) != plan['public_rows'] for rows in fixtures.values()):
        raise ValueError('Invented fixture N does not match public contract')
    queries = count.public_queries()
    directory.mkdir(parents=True, exist_ok=False)
    decisions, releases = [], []
    count_beta = plan['measurement_confidence_beta']*plan['count_beta_fraction']
    # Build full histograms of fabricated records; no query-specific truth calls.
    histograms = {name: count.fabricated_histogram(rows) for name, rows in fixtures.items()}
    for axis_name, axis in sorted(plan['axes'].items()):
        for name, histogram in histograms.items():
            for seed in plan['simulation_seeds']:
                synopsis = count.simulate_fabricated_release(histogram, plan['public_rows'],
                    axis['simulated_count_epsilon'], count_beta, seed)
                prepared = count.prepare(synopsis)
                releases.append(dict(axis=axis_name, fixture=name, seed=seed,
                    bounded_noise_event=max(abs(y-x) for x, y in zip(histogram, synopsis.noisy_counts)) <= prepared['radius'],
                    feasible_noise_region=prepared['consistent'], radius=prepared['radius'],
                    serialized_synopsis_bytes=len(encoded(synopsis.retained_dict())),
                    raw_numeric_payload_bytes=8*count.CELLS))
                for q in queries:
                    decisions.append(dict(axis=axis_name, fixture=name, seed=seed,
                                          **count.decide(prepared, q['query'])))
    raw = encoded(decisions)
    with (directory/'decisions.json').open('xb') as stream:
        stream.write(raw)
    seal = digest(raw)
    with (directory/'seal.json').open('xb') as stream:
        stream.write(encoded(dict(decisions_sha256=seal, decision_count=len(decisions),
                                 plan_sha256=digest(encoded(plan)), source_hashes=source_hashes,
                                 invented_oracle_opened=False)))
    evaluation = evaluate_after_seal(directory, seal, fixtures, queries, releases)
    result = dict(scope='public_synthetic_COUNT_prototype_not_private_experiment',
        real_record_values_read=False, real_oracle_batches=0, models_trained=0,
        dp_implementation_certified=False, scientific_final_reopened=False,
        plan_sha256=digest(encoded(plan)), decisions_sha256=seal,
        source_hashes=source_hashes,
        full_public_support_cells=count.CELLS, public_rows=plan['public_rows'],
        count_beta=count_beta, releases=len(releases), decisions=len(decisions),
        unique_public_noise_seeds=len(plan['simulation_seeds']),
        noise_event_failures=sum(not r['bounded_noise_event'] for r in releases),
        infeasible_noise_regions=sum(not r['feasible_noise_region'] for r in releases),
        synopsis_json_bytes_range=[min(r['serialized_synopsis_bytes'] for r in releases), max(r['serialized_synopsis_bytes'] for r in releases)],
        raw_numeric_payload_bytes=8*count.CELLS,
        axes={k: dict(v, simultaneous_count_radius=next(r['radius'] for r in releases if r['axis'] == k)) for k,v in plan['axes'].items()},
        limitations=[
            'Seeded float noise is a public simulation, not a vetted DP sampler',
            'Analytical confidence applies to ideal continuous Laplace noise; simulation is not certification',
            'No generator, learned gate, full private pipeline or matched-storage comparison constructed',
            'Other ledger allocations are reserved only, not simulated or spent',
            'Noise is paired across fixtures/axes; releases are not independent Monte Carlo replications',
            'Point estimates assume uniform within-cell membership, without a correctness claim',
            'Decision sealing is an in-process development boundary, not OS process isolation',
            'Serialized synopsis size excludes code, runtime and derived working arrays',
            'Invented fixtures and seeds do not establish real-traffic generalization'],
        **evaluation)
    with (directory/'summary.json').open('xb') as stream:
        stream.write(json.dumps(result, indent=2, sort_keys=True, allow_nan=False).encode()+b'\n')
    if evaluation['bounded_event_interval_misses'] or evaluation['bounded_event_certified_serious_errors']:
        raise RuntimeError('Synthetic conditional-bound invariant failed; preserve outputs')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='New output directory; existing output is preserved')
    args = parser.parse_args()
    result = run(json.loads(PLAN.read_text()), args.out)
    print(json.dumps({k: result[k] for k in ('scope', 'releases', 'decisions', 'noise_event_failures',
        'bounded_event_interval_misses', 'bounded_event_certified_serious_errors')}, indent=2))
