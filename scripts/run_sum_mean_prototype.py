"""Freeze then run one public invented-data prototype; no real-data input option."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import sysconfig
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from guardtel import sum_mean_prototype as m

CONFIG = ROOT/'configs/evaluation/sum_mean_prototype_v1'
SPEC = ROOT/'configs/evaluation/sum_mean_feasibility_v1/plan.json'
OUT = ROOT/'runs/sum_mean_prototype_v1'
ATTEMPT = ROOT/'runs/sum_mean_prototype_v1.attempt.json'
SOURCES = ('scripts/run_sum_mean_prototype.py', 'scripts/check_sum_mean_spec.py',
           'tests/test_sum_mean_prototype.py', *(f'src/guardtel/{p}.py' for p in
           ('__init__', 'sum_mean_prototype', 'sum_mean_worker', 'count_comparison_worker',
            'count_privacy_contract', 'query_spec', 'retained_evidence')))


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    with Path(path).open('x') as stream:json.dump(value, stream, indent=2, allow_nan=False);stream.write('\n')


def load_module(name, path):
    s = importlib.util.spec_from_file_location(name, path);v = importlib.util.module_from_spec(s);s.loader.exec_module(v);return v


def runtime():
    stdlib = Path(sysconfig.get_path('stdlib'))
    size = sum(p.stat().st_size for p in stdlib.rglob('*') if p.is_file()
               and not {'site-packages', '__pycache__'} & set(p.relative_to(stdlib).parts))
    return dict(python=sys.version, executable_sha256=digest(Path(sys.executable).resolve()),
                executable_bytes=Path(sys.executable).resolve().stat().st_size,
                stdlib_disk_bytes=size, no_site=bool(sys.flags.no_site),
                third_party_dependencies_invoked=False, complete_OS_image_closure=False)


def prepare():
    if CONFIG.exists():raise FileExistsError('Preserve the prepared protocol')
    checker = load_module('public_spec', ROOT/'scripts/check_sum_mean_spec.py')
    spec = json.loads(SPEC.read_text());checker.analyze(spec)
    soundness = load_module('exact_checks', ROOT/'tests/test_sum_mean_prototype.py').exhaustive()
    CONFIG.mkdir(parents=True)
    write(CONFIG/'catalogue.json', dict(cases=m.catalogue(), queries=[q for case in m.catalogue() for q in m.queries(case)]))
    write(CONFIG/'soundness.json', soundness)
    write(CONFIG/'study.json', dict(scope='invented_sum_mean_v1', source_spec=str(SPEC.relative_to(ROOT)),
        source_spec_sha256=digest(SPEC), real_records_allowed=False, private_sampler_allowed=False,
        simulation_seeds=list(m.SEEDS), axes={k:list(v) for k, v in m.AXES.items()},
        core_cases=84, extra_cases=8, policies=list(m.POLICIES), prototype_only=True,
        float_noise_is_private=False, historical_models_or_calibration_used=False,
        shape_noise_pairing='same exact vector and same noise for both shapes; not independent replicates',
        criteria=spec['prototype_advancement_criteria'], cost_caps=spec['cost_caps'], runtime=runtime()))
    print('Prepared public definitions and exact soundness evidence. No simulation draws.')


def freeze():
    names = [str(CONFIG.relative_to(ROOT)/p) for p in ('catalogue.json', 'study.json', 'soundness.json')]
    names += [str(SPEC.relative_to(ROOT)), 'docs/studies/21_sum_mean_prototype/PROTOCOL.md']
    write(CONFIG/'freeze.json', dict(stage='before_seeded_simulation', files={p:digest(ROOT/p) for p in names},
        sources={p:digest(ROOT/p) for p in SOURCES}, simulated_draws=0))
    print('Frozen definitions, criteria, soundness evidence and code; commit before simulation.')


def verify_freeze(commit):
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip() != commit or len(commit) != 40:
        raise ValueError('Exact committed scientific freeze required')
    freeze_name = str((CONFIG/'freeze.json').relative_to(ROOT))
    if (CONFIG/'freeze.json').read_bytes() != subprocess.check_output(['git', 'show', commit+':'+freeze_name], cwd=ROOT):
        raise ValueError('Freeze map differs from committed bytes')
    f = json.loads((CONFIG/'freeze.json').read_text())
    if f['stage'] != 'before_seeded_simulation' or f['simulated_draws'] != 0:raise ValueError('Wrong freeze stage')
    for p, h in {**f['files'], **f['sources']}.items():
        if digest(ROOT/p) != h or (ROOT/p).read_bytes() != subprocess.check_output(['git', 'show', commit+':'+p], cwd=ROOT):
            raise ValueError('Frozen bytes drift: '+p)
    study = json.loads((CONFIG/'study.json').read_text())
    if study['scope'] != 'invented_sum_mean_v1' or study['real_records_allowed'] is not False or study['private_sampler_allowed'] is not False:
        raise ValueError('Invented-only scope required')
    if study['runtime'] != runtime():raise ValueError('Frozen runtime drift')
    spec = json.loads(SPEC.read_text());check = load_module('spec_check', ROOT/'scripts/check_sum_mean_spec.py').analyze(spec)
    if study['simulation_seeds'] != list(m.SEEDS) or study['axes'] != {k:list(v) for k,v in m.AXES.items()} or study['criteria'] != spec['prototype_advancement_criteria']:
        raise ValueError('Fixed study settings differ')
    for axis, role in (('full', 'summary_only'), ('split', 'simple_summary')):
        if tuple(check['axes'][role]['radii'].values()) != m.AXES[axis]:raise ValueError('Inherited radii differ')
    catalogue = json.loads((CONFIG/'catalogue.json').read_text())
    if catalogue != dict(cases=m.catalogue(), queries=[q for case in m.catalogue() for q in m.queries(case)]):raise ValueError('Definition construction drift')
    return f, study, catalogue


def make_bundles(frozen):
    groups = {};cases = m.catalogue()
    for case in cases:
        exact = m.exact_vectors(m.invented_records(case));key = digest_bytes(exact)
        entry = groups.setdefault(key, dict(exact=exact, queries=[]))
        if entry['exact'] != exact:raise ValueError('State hash collision')
        entry['queries'].extend(m.queries(case))
    bundles = [];telemetry = {};retained_max = 0;tags = {}
    source_bytes = sum((ROOT/p).stat().st_size for p in frozen['sources'])
    for axis in m.AXES:
        for seed in m.SEEDS:
            name = axis+'_'+str(seed);bundle = OUT/f'batch_{len(bundles):02}';bundle.mkdir();states = [];tags[bundle.name] = name
            for i, (key, entry) in enumerate(groups.items()):
                vectors, noise = m.simulate(entry['exact'], axis, seed, key)
                state = dict(id=f'state_{i:03}', vectors=vectors, queries=entry['queries'])
                states.append(state);telemetry[(name, state['id'])] = noise
            write(bundle/'input.json', dict(axis=axis, states=states))
            manifest = dict(scope='invented_sum_mean_v1', input_sha256=digest(bundle/'input.json'), sources=frozen['sources'])
            write(bundle/'manifest.json', manifest)
            # Each state is a different archive. Charge its actual serialized input,
            # entire common source/manifest plus public runtime metadata, not many archives
            # as though they were one serving dataset. Batch storage is reported too.
            metadata_bytes = (CONFIG/'study.json').stat().st_size
            retained_max = max(retained_max, *(len(json.dumps(s, indent=2).encode())+source_bytes+(bundle/'manifest.json').stat().st_size+metadata_bytes for s in states))
            bundles.append(bundle)
    return bundles, telemetry, dict(max_per_archive_retained_input_and_source_bytes=retained_max,
        conservative_source_bytes=source_bytes, batch_tags=tags, scope='per-archive component closure, not a deployable full system image')


def digest_bytes(value):return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def collect(bundle):
    print('Retained-only invented predictions: '+bundle.name, flush=True)
    with (bundle/'worker.log').open('x') as stream:
        result = subprocess.run([sys.executable, '-B', '-S', str(ROOT/'src/guardtel/sum_mean_worker.py'), '--bundle', str(bundle)],
                                cwd=OUT, stdout=stream, stderr=subprocess.STDOUT, timeout=300)
    if result.returncode:raise RuntimeError('Worker failed; preserve attempt: '+bundle.name)
    return bundle.name, json.loads((bundle/'predictions.json').read_text())


def seal_decisions(bundles, payloads, frozen, catalogue, study, tags):
    expected = [q['id'] for q in catalogue['queries']]
    for bundle in bundles:
        payload = payloads[tags[bundle.name]];inputs = json.loads((bundle/'input.json').read_text())
        manifest = json.loads((bundle/'manifest.json').read_text())
        if payload['sources'] != frozen['sources'] or payload['input_sha256'] != digest(bundle/'input.json') or manifest['input_sha256'] != payload['input_sha256']:
            raise ValueError('Worker provenance mismatch')
        if payload['reference_labels_read'] is not False or payload['case_parameters_read'] is not False:raise ValueError('Worker boundary failed')
        if payload['peak_rss_bytes'] > study['cost_caps']['worker_peak_rss_bytes']:raise ValueError('Worker RSS cap exceeded')
        if sorted(d['id'] for d in payload['decisions']) != sorted(expected):raise ValueError('Missing/repeated decision')
        decisions = {d['id']:d for d in payload['decisions']}
        for state in inputs['states']:
            prepared = m.region(state['vectors'], m.N, m.CAPS, m.AXES[inputs['axis']])
            for q in state['queries']:
                bounds = m.query_bounds(prepared, m.membership(q['query']))
                expected_decision = dict(id=q['id'], state_id=state['id'], count_interval=list(bounds['count']) if bounds else None,
                                         policies={p:m.decide(bounds, q['target'], p) for p in m.POLICIES})
                if decisions[q['id']] != expected_decision:raise ValueError('Policy replay mismatch')
                if expected_decision['policies']['midpoint']['accepted'] and not expected_decision['policies']['adaptive']['accepted']:
                    raise ValueError('Adaptive containment failed')
        for a, b in zip(catalogue['cases'][:84:2], catalogue['cases'][1:84:2]):
            for target in m.TARGETS:
                if decisions[a['id']+'_'+target]['policies'] != decisions[b['id']+'_'+target]['policies']:
                    raise ValueError('Paired shape decisions differ before labels')
    for p, h in frozen['sources'].items():
        if digest(ROOT/p) != h:raise ValueError('Source drift during simulation')
    files = [str(p.relative_to(OUT)) for b in bundles for p in b.iterdir() if p.is_file() and p.suffix == '.json']
    write(OUT/'decision_seal.json', dict(stage='all_ten_batches_sealed_before_invented_labels',
        sources=frozen['sources'], files={p:digest(OUT/p) for p in files}))


def score(samples):
    answered = serious = misses = available = undefined_answered = 0;abs_errors = [];relative = [];reasons = {}
    for d, truth, bounded in samples:
        reasons[d['reason']] = reasons.get(d['reason'], 0)+1
        if d['interval'] is not None:
            available += 1
            misses += truth is None or not m.fraction(d['interval'][0]) <= truth <= m.fraction(d['interval'][1])
        if not d['accepted']:continue
        answered += 1
        if truth is None:serious += 1;undefined_answered += 1;continue
        e = abs(m.fraction(d['answer'])-truth);r = e/max(truth, 1)
        abs_errors.append(e);relative.append(r);serious += r > Fraction(1, 2)
    defined = sum(t is not None for _, t, _ in samples)
    return dict(total=len(samples), defined=defined, answered=answered, answered_defined=answered-undefined_answered,
        defined_coverage=(answered-undefined_answered)/defined if defined else None,
        serious=serious, undefined_answered=undefined_answered, within_tolerance=answered-serious,
        serious_rate=serious/answered if answered else None,
        answered_mae=float(sum(abs_errors)/len(abs_errors)) if abs_errors else None,
        answered_max_abs_error=float(max(abs_errors)) if abs_errors else None,
        answered_mean_stabilized_relative_error=float(sum(relative)/len(relative)) if relative else None,
        intervals_available=available, truth_interval_misses=misses, abstention_and_answer_reasons=reasons)


def report(payloads, catalogue, telemetry, costs, study, commit, elapsed):
    # First query-truth computation occurs after all predictions are sealed.
    seal = json.loads((OUT/'decision_seal.json').read_text())
    if seal['stage'] != 'all_ten_batches_sealed_before_invented_labels':raise ValueError('Wrong decision boundary')
    for p, h in seal['sources'].items():
        if digest(ROOT/p) != h:raise ValueError('Source drift after decisions')
    for p, h in seal['files'].items():
        if digest(OUT/p) != h:raise ValueError('Decision seal drift')
    write(OUT/'invented_labels_started.json', dict(stage='one_invented_reference_batch_after_seal'))
    labels = {};meta = {}
    for case in catalogue['cases']:
        records = m.invented_records(case)
        for q in m.queries(case):labels[q['id']] = m.invented_truth(records, q['query'], q['target']);meta[q['id']] = (case, q)
    write(OUT/'invented_labels.json', {key:m.rational(value) for key, value in labels.items()})
    summaries = {};strata = {};errors_on_bounded_event = 0;interval_misses_on_bounded_event = 0
    shape_equal = True;matched = {}
    for name, payload in payloads.items():
        for policy in m.POLICIES:
            entries = {d['id']:d for d in payload['decisions']}
            for target in m.TARGETS:
                selected = [];stratified = {}
                for qid, entry in entries.items():
                    case, q = meta[qid]
                    if q['target'] != target:continue
                    d = entry['policies'][policy];truth = labels[qid];bounded = telemetry[(name, entry['state_id'])]['bounded_noise_event']
                    row = (d, truth, bounded)
                    if bounded and d['interval'] is not None and (truth is None or not m.fraction(d['interval'][0]) <= truth <= m.fraction(d['interval'][1])):interval_misses_on_bounded_event += 1
                    if bounded and d['accepted'] and (truth is None or abs(m.fraction(d['answer'])-truth) > max(truth, 1)/2):errors_on_bounded_event += 1
                    if q['public_empty']:groups = ['public_domain_empty']
                    else:
                        groups = [case['variant'], 'support_'+str(case['support']), 'theta_'+case['theta'], 'shape_'+case['shape'],
                                  'truth_undefined' if truth is None else 'truth_zero' if truth == 0 else 'truth_nonzero']
                        if case['variant'] == 'aligned':selected.append(row)
                    for group in groups:stratified.setdefault(group, []).append(row)
                key = name+'_'+policy+'_'+target;summaries[key] = score(selected);strata[key] = {k:score(v) for k, v in stratified.items()}
                if policy == 'adaptive':
                    matched_samples = [(entries[qid]['policies']['adaptive'], labels[qid], True) for qid in entries if meta[qid][1]['target'] == target and not meta[qid][1]['public_empty'] and meta[qid][0]['variant'] == 'aligned' and entries[qid]['policies']['midpoint']['accepted'] and entries[qid]['policies']['adaptive']['accepted']]
                    matched[key] = dict(adaptive_on_both_answered=score(matched_samples), midpoint_on_both_answered=score([(entries[qid]['policies']['midpoint'], labels[qid], True) for qid in entries if meta[qid][1]['target'] == target and not meta[qid][1]['public_empty'] and meta[qid][0]['variant'] == 'aligned' and entries[qid]['policies']['midpoint']['accepted'] and entries[qid]['policies']['adaptive']['accepted']]))
            for a, b in zip(catalogue['cases'][:84:2], catalogue['cases'][1:84:2]):
                for target in m.TARGETS:
                    shape_equal &= entries[a['id']+'_'+target]['policies'][policy] == entries[b['id']+'_'+target]['policies'][policy]
    thresholds = {'sum_bytes':17, 'mean_duration':15};passes = {}
    for axis in m.AXES:
        passes[axis] = {t:sum(summaries[f'{axis}_{seed}_adaptive_{t}']['answered_defined'] >= thresholds[t] for seed in m.SEEDS) for t in m.TARGETS}
    caps = study['cost_caps'];max_rss = max(p['peak_rss_bytes'] for p in payloads.values())
    staged = costs['max_per_archive_retained_input_and_source_bytes']+study['runtime']['executable_bytes']+study['runtime']['stdlib_disk_bytes']
    cost_pass = costs['max_per_archive_retained_input_and_source_bytes'] <= caps['retained_bytes'] and staged <= caps['known_staged_disk_bytes'] and max_rss <= caps['worker_peak_rss_bytes']
    sound = not errors_on_bounded_event and not interval_misses_on_bounded_event and shape_equal
    criteria = dict(exact_soundness_passed=sound, shape_paired_decisions_match=shape_equal,
        bounded_event_false_certificates=errors_on_bounded_event, bounded_event_interval_misses=interval_misses_on_bounded_event,
        passing_replicates=passes, full_summary_feasible=all(n >= 4 for n in passes['full'].values()),
        split_summary_feasible=all(n >= 4 for n in passes['split'].values()), cost_caps_passed=cost_pass,
        real_execution_authorized=False, learned_or_generator_added_value_tested=False)
    criteria['prototype_advancement_hurdle_passed'] = sound and cost_pass and criteria['full_summary_feasible']
    return dict(scope='public_invented_SUM_MEAN_diagnostic_not_real_accuracy_or_DP_certification', frozen_git_commit=commit,
        criteria=criteria, core_metrics=summaries, strata=strata, matched_query_errors=matched,
        simulated_states=len(telemetry), simulated_states_outside_noise_envelope=sum(not t['bounded_noise_event'] for t in telemetry.values()),
        query_decisions_outside_noise_envelope={name:sum(not telemetry[(name, p['state_id'])]['bounded_noise_event'] for p in payloads[name]['decisions']) for name in payloads},
        exhaustive_soundness=json.loads((CONFIG/'soundness.json').read_text()), clipping_diagnostics=m.encoding_diagnostics(),
        resources={**costs, 'known_per_archive_staged_disk_bytes':staged, 'max_worker_rss_bytes':max_rss,
                   'workers':{k:{n:p[n] for n in ('elapsed_seconds', 'peak_rss_bytes')} for k,p in payloads.items()},
                   'runtime':study['runtime'], 'batch_input_disk_bytes':sum((OUT/name/'input.json').stat().st_size for name in costs['batch_tags'])},
        elapsed_seconds=elapsed, real_records_parsed=0, private_mechanisms_invoked=0, models_fitted=0,
        invented_reference_batches=1, all_predictions_sealed_before_invented_labels=True,
        limits=['Seeded float geometric simulation is not a secure or certified private sampler',
                'Paired shapes have identical sufficient statistics and shared noise; queries and cases are not independent',
                'Coverage hurdle is engineering feasibility, not significance or deployment-risk evidence',
                'No real archive, generator quality or learned-gate benefit was evaluated',
                'Per-archive component caps exclude complete OS image/deployment closure; batch experiment storage is separate'])


def execute(commit):
    if OUT.exists() or ATTEMPT.exists():raise FileExistsError('Preserve the completed/started prototype; no rerun')
    frozen, study, catalogue = verify_freeze(commit)
    write(ATTEMPT, dict(stage='invented_attempt_spent_before_simulation', frozen_git_commit=commit))
    OUT.mkdir();started = time.perf_counter()
    try:
        bundles, telemetry, costs = make_bundles(frozen)
        costs['construction_seconds'] = time.perf_counter()-started;collection_started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=2) as executor:collected = dict(executor.map(collect, bundles))
        payloads = {costs['batch_tags'][b.name]:collected[b.name] for b in bundles}
        costs['worker_collection_wall_seconds'] = time.perf_counter()-collection_started;validation_started = time.perf_counter()
        seal_decisions(bundles, payloads, frozen, catalogue, study, costs['batch_tags'])
        costs['validation_and_sealing_seconds'] = time.perf_counter()-validation_started
        print('All ten batches sealed; computing invented reference answers once.', flush=True)
        result = report(payloads, catalogue, telemetry, costs, study, commit, time.perf_counter()-started)
        result['elapsed_seconds'] = time.perf_counter()-started
        write(OUT/'completion.json', result)
        write(OUT/'completion_seal.json', dict(files={p:digest(OUT/p) for p in ('completion.json', 'decision_seal.json', 'invented_labels_started.json', 'invented_labels.json')}))
        print(json.dumps(result['criteria'], indent=2));return result
    except Exception as error:
        write(OUT/'failure.json', dict(stage='failed_preserve_all_outputs', error_type=type(error).__name__));raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__);parser.add_argument('--phase', choices=('prepare', 'freeze', 'run'), required=True);parser.add_argument('--frozen-commit')
    args = parser.parse_args()
    if args.phase == 'prepare':prepare()
    elif args.phase == 'freeze':freeze()
    elif not args.frozen_commit:parser.error('run requires --frozen-commit')
    else:execute(args.frozen_commit)
