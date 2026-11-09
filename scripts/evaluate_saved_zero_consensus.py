"""Single calibration-only saved-output consensus probe; never fit thresholds."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'scripts'))
from analyze_gate_failures import load_calibration_inputs
from guardtel.calibration import index_inputs, metrics
from guardtel.calibration_workload import digest, write_new
from guardtel.gate_policy import apply_saved_policy
from guardtel.saved_zero_consensus import RULE, decide_consensus, index_auxiliary, validate_payload
from guardtel.zero_support_gate import BASE_KEY, BASE_POLICY

CONFIG = 'configs/evaluation/saved_zero_consensus_v1.json'
SOURCES = (CONFIG, 'docs/SAVED_ZERO_CONSENSUS_PROTOCOL.md',
           'src/guardtel/saved_zero_consensus.py', 'src/guardtel/zero_support_gate.py',
           'src/guardtel/gate_policy.py', 'scripts/collect_saved_zero_support.py',
           'scripts/evaluate_saved_zero_consensus.py', 'scripts/analyze_gate_failures.py')


def read_json(path):
    return json.loads(Path(path).read_text())


def verify_seal(run):
    for name, sha in read_json(run / 'seal.json')['sha256'].items():
        if digest(run / name) != sha:
            raise ValueError('Sealed run drift: ' + name)


def compare(queries, primary, labels, auxiliary, reference_rows):
    f, t = index_inputs(queries, primary, labels)
    aux = index_auxiliary(auxiliary, f)
    decisions = [dict(query_id=i, **decide_consensus(row, aux[i])) for i, row in f.items()]
    accepted = {d['query_id'] for d in decisions if d['answer']}
    # The baseline policy is fixed; no calls to fit or label-based ranking.
    from guardtel.gating import decide
    baseline = {i for i, row in f.items() if decide(row, BASE_POLICY)['answer']}
    if not accepted <= baseline:
        raise ValueError('Candidate introduced a formerly abstained answer')
    zeros = {i for i in baseline if f[i]['support_total'] == 0}
    rescued = zeros & accepted; rejected = baseline - accepted
    if rejected != zeros - rescued:
        raise ValueError('Only primary zero-support answers may change')

    def score(ids):
        return metrics(queries, primary, labels, ids, reference_rows)

    def partition(ids):
        m = score(ids)
        return dict(queries=len(ids), serious=m['serious_answered'],
                    within_tolerance=len(ids) - m['serious_answered'],
                    exact_correct_zeros=sum(t[i]['truth_defined'] and t[i]['truth'] == f[i]['estimate'] == 0 for i in ids))

    base_metrics = score(baseline); candidate = score(accepted)
    risk = candidate['serious_error_rate']; baseline_risk = base_metrics['serious_error_rate']
    return dict(rule=RULE, role='calibration', post_hoc=True,
                calibration_labels_previously_inspected=True, threshold_refitting=False,
                fresh_vae_inference=False, validation_evaluated=False,
                final_queries_evaluated=False, privacy_guarantee_claimed=False,
                minimum_coverage=.5, base_policy=BASE_POLICY,
                baseline=base_metrics, candidate=candidate,
                primary_zero_partition=dict(total=partition(zeros),
                    auxiliary_consensus=partition(rescued), auxiliary_disagreement=partition(rejected)),
                positive_support_retained=score(accepted - zeros),
                observed_coverage_target_met=candidate['coverage'] >= .5,
                observed_risk_below_v1=(risk is not None and baseline_risk is not None and risk < baseline_risk),
                observed_joint_criterion_met=(candidate['coverage'] >= .5 and risk is not None
                    and baseline_risk is not None and risk < baseline_risk)), decisions


def pct(value):
    return 'undefined' if value is None else f'{100*value:.1f}%'


def render(s):
    candidate = s['candidate']; p = s['primary_zero_partition']; cost = s['auxiliary_cost']
    lines = ['# Saved-output zero-consensus probe: calibration results', '',
             '**Adaptive development only; no validation or final scoring.**', '',
             'The fixed candidate starts with v1 and accepts primary zero-support answers only when both saved seed43/44 outputs also have zero matching records. Every retained primary estimate and both original thresholds stay unchanged.', '',
             '| Rule | Answered / all | Coverage | Serious / answered | Serious-error rate | Within tolerance |',
             '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name, m in [('Answer-all', s['answer_all']), ('Frozen v1', s['baseline']),
                    ('Sealed zero-support v2', s['zero_support_v2']), ('Saved-output consensus', candidate)]:
        lines.append(f"| {name} | {m['answered']}/{m['total_queries']} | {pct(m['coverage'])} | {m['serious_answered']}/{m['answered']} | {pct(m['serious_error_rate'])} | {m['answered']-m['serious_answered']} |")
    lines += ['', f"Observed >=50% coverage: **{s['observed_coverage_target_met']}**. Lower answered serious-error rate than v1: **{s['observed_risk_below_v1']}**. Both fixed development criteria met: **{s['observed_joint_criterion_met']}**.", '',
              '## Primary-zero signal separation', '',
              '| Partition of formerly accepted primary-zero answers | Queries | Serious | Within tolerance | Exact correct zeros |',
              '| --- | ---: | ---: | ---: | ---: |']
    for key, name in [('total', 'All primary zeros'), ('auxiliary_consensus', 'Both auxiliary outputs zero: retained'),
                      ('auxiliary_disagreement', 'At least one auxiliary match: abstained')]:
        row = p[key]
        lines.append(f"| {name} | {row['queries']} | {row['serious']} | {row['within_tolerance']} | {row['exact_correct_zeros']} |")
    lines += ['',
              f"Compared with v2, consensus recovers {p['auxiliary_consensus']['queries']} answers, including {p['auxiliary_consensus']['serious']} serious errors. Compared with v1, it removes {p['auxiliary_disagreement']['serious']} serious errors and {p['auxiliary_disagreement']['exact_correct_zeros']} exact correct zero answers.",
              'Repeated absence across these synthetic outputs remains compatible with a shared model-family omission. Consensus is not proof of a true zero; shared misses directly test the limit of this signal.', '',
              '## Aggregate-specific behavior', '',
              '| Aggregate | All queries | v1 answers | v1 serious | Candidate answers | Candidate serious |',
              '| --- | ---: | ---: | ---: | ---: | ---: |']
    for key in ('count', 'sum', 'mean'):
        if key not in candidate['strata']:
            continue
        b = s['baseline']['strata'][key]; c = candidate['strata'][key]
        lines.append(f"| {key} | {b['total']} | {b['answered']} | {b['serious']} | {c['answered']} | {c['serious']} |")
    lines += ['', '## Cost, scope and interpretation', '',
              f"Auxiliary input: {cost['extra_synthetic_records']:,} fixed synthetic records, {cost['extra_csv_bytes']:,} CSV bytes; measured support extraction {cost['extraction_seconds']:.3f}s on this machine. These are additional artifacts beyond the original model/features, so this is not a storage- or latency-matched comparison.",
              'The source files are full saved outputs from nonprivate200epoch training seeds43/44. They are read without resampling; no corresponding weights are installed and no fresh inference was performed. Training data and model family are shared, so these results are not independent replications, confidence estimates or a cross-checkpoint fresh-inference study.',
              'The calibration labels were already inspected. The fixed criterion is descriptive development evidence and does not authorize promotion or demonstrate generalization. Serious error retains >50% stabilized relative error with floor1; undefined truth answered is serious. Within tolerance does not imply exact, all queries remain in the coverage denominator, and no-answer risk is undefined. Aggregate errors are not pooled in native units.',
              'Keep v1/v2 and this probe sealed. If consensus retains serious primary-zero errors, another evidence source is needed to distinguish shared omissions from true zeros. Do not respond by changing thresholds on the current results. The original96-query final remains closed until a separate complete release freeze.', '',
              '## Provenance and reproduction', '',
              'The protocol, public source allowlist and implementation were hash-bound in the new run plan before auxiliary extraction. A separate Python process blocks raw and offline-truth reads, including the truth file beside the synthetic CSVs. Its feature payload contains synthetic support only. The offline evaluator alone joins the existing calibration labels. These guards are engineering checks, not an OS sandbox or DP proof.', '',
              'The runner verifies baseline source hashes and both existing run seals, checks that v1 metrics match the frozen fit and that positive-primary-support decisions match v2, and refuses existing output paths. Per-query features and decisions remain ignored. Public export contains aggregate metrics and provenance hashes only.', '',
              'To reproduce from preserved inputs, choose absent output names:', '', '```bash',
              'python3 -B -S scripts/evaluate_saved_zero_consensus.py \\',
              '  --run runs/guardtel_calibration/fresh_v1 \\',
              '  --oracle runs/guardtel_calibration/oracle_v1 \\',
              '  --v2 runs/guardtel_calibration/zero_support_v2 \\',
              '  --out runs/guardtel_calibration/saved_zero_consensus_v1 \\',
              '  --public-out docs/results/saved_zero_consensus_v1 \\',
              '  --report docs/SAVED_ZERO_CONSENSUS_RESULTS.md', '```', '',
              'The named outputs now exist; these commands document provenance. Verification hashes sealed validation artifacts without parsing their values; no validation labels/results are analyzed.', '',
              'Protocol: [SAVED_ZERO_CONSENSUS_PROTOCOL.md](SAVED_ZERO_CONSENSUS_PROTOCOL.md). Aggregate data: [summary.json](results/saved_zero_consensus_v1/summary.json).', '']
    return '\n'.join(lines)


def export(run, oracle, v2, out, public_out, report):
    run, oracle, v2, out, public_out, report = [Path(p).resolve() for p in (run, oracle, v2, out, public_out, report)]
    if not all(p.is_relative_to(ROOT / 'runs') for p in (run, oracle, v2, out)):
        raise ValueError('Private inputs/outputs must remain under ignored runs/')
    if (not public_out.is_relative_to(ROOT / 'docs/results') or not report.is_relative_to(ROOT / 'docs')
            or report.is_relative_to(public_out)):
        raise ValueError('Separate public exports must remain under docs/')
    if any(p.exists() for p in (out, public_out, report)):
        raise FileExistsError('Preserve existing plans/results; choose absent outputs')
    verify_seal(run); verify_seal(v2)
    baseline_plan = read_json(run / 'plan.json')
    for name, sha in baseline_plan['code_hashes'].items():
        if digest(ROOT / name) != sha:
            raise ValueError('Baseline implementation drift: ' + name)
    for name, sha in read_json(v2 / 'plan.json')['source_hashes'].items():
        if digest(ROOT / name) != sha:
            raise ValueError('Completed v2 input/code drift: ' + name)
    config = read_json(ROOT / CONFIG)
    paths = [ROOT / name for name in (*SOURCES, *baseline_plan['code_hashes'])]
    paths += [run / name for name in ('plan.json', 'seal.json', 'fitted.json', 'gate_parameters.json', 'calibration_features.json')]
    paths += [oracle / 'manifest.json', oracle / 'calibration_truth.json', v2 / 'seal.json', v2 / 'comparison.json']
    paths += [ROOT / 'examples/development_evaluation' / o['file'] for o in config['outputs']]
    plan = dict(rule=RULE, role='calibration', minimum_coverage=.5,
                selection='One fixed consensus rule; no search or fitting',
                calibration_labels_previously_inspected=True, final_queries_evaluated=False,
                source_hashes={str(p.relative_to(ROOT)): digest(p) for p in paths})
    out.mkdir(parents=True, mode=0o700); write_new(out / 'plan.json', plan)
    with (out / 'worker.log').open('x') as log:
        subprocess.run([sys.executable, '-B', '-S', str(ROOT / 'scripts/collect_saved_zero_support.py'),
                        '--out', str(out / 'auxiliary_features.json')],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
    _, payload, truth, fitted, queries = load_calibration_inputs(run, oracle)
    if config['source_training_reference_sha256'] != truth['reference_sha256']:
        raise ValueError('Auxiliary and primary training reference identities differ')
    auxiliary = read_json(out / 'auxiliary_features.json')
    validate_payload(auxiliary, config, digest(ROOT / CONFIG), payload['workload_sha256'], [q['id'] for q in queries])
    params = read_json(run / 'gate_parameters.json')
    if params['policies'].get(BASE_KEY) != BASE_POLICY:
        raise ValueError('Fixed base policy changed')
    baseline_decisions = apply_saved_policy(payload, params, name='combined', target=.5)
    summary, decisions = compare(queries, payload['features'], truth['labels'], auxiliary['features'], payload['reference_rows'])
    saved_v2 = read_json(v2 / 'comparison.json')
    if (summary['baseline'] != fitted['selected'][BASE_KEY]['calibration_metrics']
            or summary['baseline'] != saved_v2['baseline']
            or summary['positive_support_retained'] != saved_v2['zero_support_v2']
            or sum(d['answer'] for d in baseline_decisions) != summary['baseline']['answered']):
        raise ValueError('Previously sealed comparator mismatch')
    summary.update(zero_support_v2=saved_v2['zero_support_v2'], answer_all=saved_v2['answer_all'],
                   model_artifact_version=payload['model_artifact_version'],
                   auxiliary_cost={key: auxiliary[key] for key in ('extra_synthetic_records', 'extra_csv_bytes', 'extraction_seconds')},
                   source_hashes=plan['source_hashes'])
    for name, sha in plan['source_hashes'].items():
        if digest(ROOT / name) != sha:
            raise ValueError('Probe source drift: ' + name)
    write_new(out / 'decisions.json', dict(role='calibration', decisions=decisions))
    write_new(out / 'parameters.json', dict(rule=RULE, base_policy=BASE_POLICY, config=config))
    write_new(out / 'comparison.json', summary)
    write_new(out / 'seal.json', dict(sha256={p.name: digest(p) for p in out.iterdir() if p.is_file()}))
    for p in out.iterdir(): p.chmod(0o600)
    public_out.mkdir(parents=True)
    with report.open('x') as stream: stream.write(render(summary))
    write_new(public_out / 'summary.json', dict(summary, run_seal_sha256=digest(out / 'seal.json'),
              outputs={str(report.relative_to(ROOT)): digest(report)}))
    print('Exported calibration-only saved-output consensus probe:', report)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('run', 'oracle', 'v2', 'out', 'public-out', 'report'):
        p.add_argument('--' + name, type=Path, required=True)
    a = p.parse_args(); export(a.run, a.oracle, a.v2, a.out, a.public_out, a.report)
