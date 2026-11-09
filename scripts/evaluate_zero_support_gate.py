"""One frozen calibration ablation; reuse saved samples without refitting."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts'))
from analyze_gate_failures import load_calibration_inputs
from guardtel.calibration import index_inputs, metrics
from guardtel.calibration_workload import digest, write_new
from guardtel.gate_policy import apply_saved_policy
from guardtel.gating import decide
from guardtel.zero_support_gate import (
    BASE_KEY, BASE_POLICY, RULE, apply_zero_support_policy, decide_zero_support, make_parameters,
)

PROTOCOL = 'docs/ZERO_SUPPORT_GATE_V2_PROTOCOL.md'
SOURCES = (PROTOCOL, 'src/guardtel/zero_support_gate.py',
           'src/guardtel/gate_policy.py', 'scripts/analyze_gate_failures.py',
           'scripts/evaluate_zero_support_gate.py')


def compare(queries, features, labels, policy, reference_rows):
    """Evaluate one fixed extra abstention, keeping native v1 error semantics."""
    f, t = index_inputs(queries, features, labels)
    baseline = {i for i, row in f.items() if decide(row, policy)['answer']}
    revised = {i for i, row in f.items() if decide_zero_support(row, policy)['answer']}
    removed = baseline - revised
    if not revised <= baseline:
        raise ValueError('An abstention-only rule cannot introduce answers')
    baseline_metrics = metrics(queries, features, labels, baseline, reference_rows)
    revised_metrics = metrics(queries, features, labels, revised, reference_rows)
    removed_metrics = metrics(queries, features, labels, removed, reference_rows)
    serious = removed_metrics['serious_answered']
    if baseline_metrics['serious_answered'] != revised_metrics['serious_answered'] + serious:
        raise ValueError('Serious-error counts do not conserve')
    exact_zeros = sum(t[i]['truth_defined'] and t[i]['truth'] == 0 and f[i]['estimate'] == 0
                      for i in removed)
    return dict(
        role='calibration', rule=RULE, post_hoc=True, calibration_labels_previously_inspected=True,
        base_policy=policy, threshold_refitting=False, validation_evaluated=False,
        final_queries_evaluated=False, new_sampling=False, privacy_guarantee_claimed=False,
        answer_all=metrics(queries, features, labels,
                           [i for i, row in f.items() if row['defined']], reference_rows),
        baseline=baseline_metrics, zero_support_v2=revised_metrics,
        removed_answers=dict(total=len(removed), serious=serious,
                             within_tolerance=len(removed) - serious,
                             exact_correct_zeros=exact_zeros, metrics=removed_metrics),
        changes=dict(
            coverage_percentage_points=100 * (revised_metrics['coverage'] - baseline_metrics['coverage']),
            serious_error_rate_percentage_points=(
                100 * (revised_metrics['serious_error_rate'] - baseline_metrics['serious_error_rate'])
                if revised_metrics['serious_error_rate'] is not None
                and baseline_metrics['serious_error_rate'] is not None else None),
            serious_errors_avoided=serious,
            within_tolerance_answers_lost=len(removed) - serious),
        reaches_original_50_percent_calibration_target=revised_metrics['coverage'] >= .5)


def pct(value):
    return 'undefined' if value is None else f'{100*value:.1f}%'


def render(summary):
    base = summary['baseline']; v2 = summary['zero_support_v2']; removed = summary['removed_answers']
    lines = ['# Zero synthetic support gate v2: calibration ablation', '',
             '**Post hoc calibration only. The original final queries remain unscored.**', '',
             'One fixed additional rule abstains on zero total synthetic support. The original minimum batch support0 and relative SE threshold0.02 are unchanged. Estimates for retained answers are unchanged. This reuses the existing seed42 model samples; there is no new inference or fitting.', '',
             '| Rule | Answered / all | Coverage | Serious / answered | Serious-error rate | Within tolerance |',
             '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name, row in [('Answer-all (defined estimates)', summary['answer_all']),
                      ('Frozen v1 combined', base), ('Zero-support v2', v2)]:
        lines.append(f"| {name} | {row['answered']}/{row['total_queries']} | {pct(row['coverage'])} | {row['serious_answered']}/{row['answered']} | {pct(row['serious_error_rate'])} | {row['answered']-row['serious_answered']} |")
    lines += ['',
              f"V2 removes {removed['total']} formerly accepted answers: {removed['serious']} serious errors and {removed['within_tolerance']} answers within the original tolerance. Of the removed answers, {removed['exact_correct_zeros']} are exact correct zeros. These lost correct answers are part of the coverage cost.",
              f"Coverage changes by {summary['changes']['coverage_percentage_points']:.1f} percentage points. V2 reaches the original50% calibration target: **{summary['reaches_original_50_percent_calibration_target']}**. That target was not enforced by refitting this ablation.", '',
              'Serious error means stabilized relative error >50% with floor1 in each aggregate’s units, or an answered undefined truth. Within tolerance does not generally mean exact. Coverage includes all queries; undefined estimates remain abstentions. No-answer serious-error rate is undefined.', '',
              '## Aggregate and reference-support strata', '',
              '| Stratum | All queries | v1 answers | v1 serious | v2 answers | v2 serious | Newly abstained | Serious avoided | Within tolerance lost |',
              '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    keys = ('count', 'sum', 'mean', 'support_0', 'support_1-9', 'support_10-99', 'support_100+')
    for key in keys:
        if key not in base['strata']:
            continue
        b = base['strata'][key]; v = v2['strata'][key]; r = removed['metrics']['strata'][key]
        lines.append(f"| {key} | {b['total']} | {b['answered']} | {b['serious']} | {v['answered']} | {v['serious']} | {r['answered']} | {r['serious']} | {r['answered']-r['serious']} |")
    lines += ['', '## Interpretation', '',
              'Abstaining on zero synthetic support removes the known repeated-zero failure mechanism, including correct empty-group answers that the same features cannot distinguish from missed groups. This is a limited coverage-versus-error tradeoff. It does not recover missing probability mass, correct the generator, or make low-variance nonzero answers reliable.',
              f"There are still {v2['serious_answered']} accepted serious errors. The lower answered error rate cannot establish superiority at equal coverage. This version is an opt-in experiment and does not replace the frozen v1 gate or its recorded results.",
              'A coverage-constrained release needs a stronger reliability signal or another answer source for the abstained queries. Further development should keep this result sealed, state the coverage requirement before another comparison, and avoid searching the original final. Cross-checkpoint inference still requires compatible seed43/44 weights; saved CSVs are insufficient.', '',
              '## Scope and reproducibility', '',
              'Calibration labels had already informed the preceding failure analysis. This experiment is adaptive development evidence, not an independent test or a new validation result. One nonprivate seed42 checkpoint, correlated query outcomes, and a20k retention reference limit the claim. No privacy or statistical accuracy guarantee is established. Raw reference support appears only in offline report strata.',
              'The private plan binds the new protocol, implementation and baseline input hashes before this comparison. Baseline calibration metrics are checked against the sealed fit; saved policy application validates the original model, workload, seed and record-budget contract. Per-query decisions and versioned parameters remain in ignored runs; public exports contain aggregates and provenance hashes only.', '',
              'With the preserved baseline run and oracle present, choose absent output paths:', '', '```bash',
              'python3 -B -S scripts/evaluate_zero_support_gate.py \\',
              '  --run runs/guardtel_calibration/fresh_v1 \\',
              '  --oracle runs/guardtel_calibration/oracle_v1 \\',
              '  --out runs/guardtel_calibration/zero_support_v2 \\',
              '  --public-out docs/results/zero_support_gate_v2 \\',
              '  --report docs/ZERO_SUPPORT_GATE_V2_RESULTS.md', '```', '',
              'The named outputs now exist; the command documents provenance, not a request to overwrite or rerun. The script verifies the baseline seal and source hashes, parses calibration values only, and hashes other sealed artifacts without parsing validation results. It never executes final queries, training, sampling or threshold fitting.', '',
              'Protocol: [ZERO_SUPPORT_GATE_V2_PROTOCOL.md](ZERO_SUPPORT_GATE_V2_PROTOCOL.md). Machine-readable aggregate metrics: [summary.json](results/zero_support_gate_v2/summary.json).', '']
    return '\n'.join(lines)


def export(run, oracle, out, public_out, report):
    run, oracle, out, public_out, report = [Path(p).resolve() for p in (run, oracle, out, public_out, report)]
    if not all(p.is_relative_to(ROOT / 'runs') for p in (run, oracle, out)):
        raise ValueError('Private inputs/outputs must remain under ignored runs/')
    if not public_out.is_relative_to(ROOT / 'docs/results') or not report.is_relative_to(ROOT / 'docs'):
        raise ValueError('Public exports must remain under docs/')
    if (any(p.exists() for p in (out, public_out, report))
            or report.is_relative_to(public_out) or report.is_relative_to(out)):
        raise FileExistsError('Preserve existing artifacts; use separate absent output paths')
    sources = [ROOT / name for name in SOURCES] + [
        run / name for name in ('plan.json', 'seal.json', 'fitted.json', 'gate_parameters.json', 'calibration_features.json')
    ] + [oracle / 'manifest.json', oracle / 'calibration_truth.json',
         ROOT / 'configs/evaluation/calibration_v1/calibration.json']
    plan = dict(version=2, rule=RULE, scope='Post hoc calibration-only ablation',
                base_policy=BASE_POLICY, change='Abstain on zero total synthetic support',
                calibration_labels_previously_inspected=True,
                threshold_refitting=False, validation_evaluated=False, final_queries_evaluated=False,
                source_hashes={str(p.relative_to(ROOT)): digest(p) for p in sources})
    out.mkdir(parents=True, mode=0o700)
    write_new(out / 'plan.json', plan)
    baseline_plan, payload, truth, fitted, queries = load_calibration_inputs(run, oracle)
    base_parameters = json.loads((run / 'gate_parameters.json').read_text())
    parameters = make_parameters(base_parameters)
    choice = fitted['selected'][BASE_KEY]
    if choice is None or choice['policy'] != BASE_POLICY:
        raise ValueError('Unexpected sealed base policy')
    baseline_decisions = apply_saved_policy(payload, base_parameters, name='combined', target=.5)
    revised_decisions = apply_zero_support_policy(payload, parameters)
    summary = compare(queries, payload['features'], truth['labels'], BASE_POLICY, baseline_plan['reference_rows'])
    if summary['baseline'] != choice['calibration_metrics']:
        raise ValueError('Comparison differs from sealed baseline metrics')
    for decisions, name in ((baseline_decisions, 'baseline'), (revised_decisions, 'zero_support_v2')):
        if sum(d['answer'] for d in decisions) != summary[name]['answered']:
            raise ValueError('Saved-policy adapter decision mismatch')
    for path, sha in plan['source_hashes'].items():
        if digest(ROOT / path) != sha:
            raise ValueError('Input drift during comparison: ' + path)
    summary['model_artifact_version'] = payload['model_artifact_version']
    summary['source_hashes'] = plan['source_hashes']
    write_new(out / 'gate_parameters_v2.json', parameters)
    write_new(out / 'decisions.json', dict(role='calibration', baseline=baseline_decisions, zero_support_v2=revised_decisions))
    write_new(out / 'comparison.json', summary)
    write_new(out / 'seal.json', dict(sha256={p.name: digest(p) for p in out.iterdir() if p.is_file()}))
    for path in out.iterdir():
        path.chmod(0o600)
    public_out.mkdir(parents=True)
    with report.open('x') as stream:
        stream.write(render(summary))
    public_summary = dict(summary, run_seal_sha256=digest(out / 'seal.json'),
                          outputs={str(report.relative_to(ROOT)): digest(report)})
    write_new(public_out / 'summary.json', public_summary)
    print('Exported fixed calibration ablation:', report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('run', 'oracle', 'out', 'public-out', 'report'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    export(args.run, args.oracle, args.out, args.public_out, args.report)
