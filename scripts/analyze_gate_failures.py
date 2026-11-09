"""Diagnose saved calibration errors only; no fitting, inference or validation scoring."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.calibration_workload import digest, write_new
from guardtel.failure_analysis import diagnose


def read_json(path):
    return json.loads(Path(path).read_text())


def load_calibration_inputs(run, oracle, root=ROOT):
    """Verify sealed provenance; parse calibration values only."""
    run = Path(run); oracle = Path(oracle); root = Path(root)
    seal = read_json(run / 'seal.json')
    for name, sha in seal['sha256'].items():
        if digest(run / name) != sha:
            raise ValueError('Sealed run drift: ' + name)
    plan = read_json(run / 'plan.json')
    for name, sha in plan['code_hashes'].items():
        if digest(root / name) != sha:
            raise ValueError('Implementation/workload drift: ' + name)
    if (plan['mode'] != 'development_only' or plan['final_queries_evaluated']
            or plan['privacy_guarantee_claimed']):
        raise ValueError('Development-only run required')
    if digest(oracle / 'manifest.json') != plan['oracle_manifest_sha256']:
        raise ValueError('Oracle manifest drift')
    manifest = read_json(oracle / 'manifest.json')
    if (manifest['final_queries_evaluated'] or manifest['privacy_guarantee_claimed']
            or manifest['workload_manifest_sha256'] != plan['workload_manifest_sha256']):
        raise ValueError('Oracle scope/workload mismatch')
    if digest(oracle / 'calibration_truth.json') != manifest['sha256']['calibration']:
        raise ValueError('Calibration oracle drift')
    queries_path = root / 'configs/evaluation/calibration_v1/calibration.json'
    features = read_json(run / 'calibration_features.json')
    truth = read_json(oracle / 'calibration_truth.json')
    fitted = read_json(run / 'fitted.json')
    if (features['role'] != 'calibration' or truth['role'] != 'calibration'
            or fitted['selection_role'] != 'calibration' or fitted['serious_error_threshold'] != .5
            or features['final_queries_evaluated']
            or features['workload_sha256'] != digest(queries_path)
            or truth['workload_sha256'] != digest(queries_path)
            or truth['reference_rows'] != plan['reference_rows']
            or features['reference_rows'] != plan['reference_rows']
            or truth['reference_sha256'] != manifest['reference_sha256']):
        raise ValueError('Calibration input identity mismatch')
    query_payload = read_json(queries_path)
    if query_payload['role'] != 'calibration':
        raise ValueError('Calibration catalogue required')
    return plan, features, truth, fitted, query_payload['queries']


def fraction(numerator, denominator):
    return f'{numerator}/{denominator} ({100*numerator/denominator:.1f}%)' if denominator else '0/0 (undefined)'


def render(summary):
    all_rows = summary['overall']; policy = summary['policy']
    lines = ['# Calibration failure analysis', '',
             'Post hoc diagnosis of the existing calibration run only. No threshold search, new inference, validation-label analysis or final scoring.', '',
             f"The recorded `combined;target=0.5` policy is unchanged: minimum batch support {policy['min_support']}, maximum relative SE {policy['max_relative_se']}.",
             f"It answers {fraction(all_rows['accepted'], all_rows['total'])}; serious errors among its answers are {fraction(all_rows['serious_accepted'], all_rows['accepted'])}.",
             f"Answer-all defines {all_rows['defined']}/{all_rows['total']} estimates, with {fraction(all_rows['serious_defined'], all_rows['defined'])} serious errors. Undefined estimates remain coverage failures.", '',
             'These are calibration diagnostics on the same labels used in the earlier fit, not new generalization evidence. Serious error retains the original >50% stabilized relative-error definition with floor1; an answered undefined truth is serious.', '']
    for key, title in [('aggregate', 'Aggregate'), ('support_bin', 'Reference support'),
                       ('uncertainty_bin', 'Relative sampling SE'), ('arity', 'Predicate count'),
                       ('mechanism', 'Descriptive outcome'), ('family', 'Predicate-field family')]:
        lines += [f'## {title}', '',
                  '| Group | All queries | Defined estimates | Serious / defined | Fixed gate answers | Serious / accepted |',
                  '| --- | ---: | ---: | ---: | ---: | ---: |']
        for name, row in summary['groups'][key].items():
            lines.append(f"| {name} | {row['total']} | {row['defined']} | {fraction(row['serious_defined'], row['defined'])} | {row['accepted']} | {fraction(row['serious_accepted'], row['accepted'])} |")
        lines.append('')
    zero = summary['groups']['uncertainty_bin'].get('0', dict(defined=0, accepted=0, serious_accepted=0))
    missed = summary['missed_nonempty_reference']
    missed_count = summary['groups']['mechanism'].get('missed_nonzero_group', {}).get('serious_accepted', 0)
    miss_range = (f"{missed['ideal_miss_probability_min']:.3g} to {missed['ideal_miss_probability_max']:.3g}"
                  if missed['total'] else 'unavailable (no such queries)')
    lines += ['## Interpretation and next development step', '',
              f"Zero estimated sampling SE occurs in {zero['defined']} defined estimates. The fixed gate accepts {zero['accepted']} of these, including {zero['serious_accepted']} serious errors. Of all {all_rows['serious_accepted']} accepted serious errors, {missed_count} are COUNT/SUM answers that miss a nonzero group in every synthetic batch.",
              'Repeated zero COUNT/SUM estimates have zero observed dispersion. A threshold on dispersion alone therefore cannot distinguish a correct zero from missing probability mass. Rejecting every zero would also discard correct empty-group answers; this analysis does not select or evaluate a replacement rule.',
              f"There are {missed['total']} queries with nonempty reference support and zero matches in all sampled records (including undefined MEAN estimates). Their ideal-reference zero-match probabilities range from {miss_range}.",
              'For context only, this calculation is `(1 - k/20000)^20480`: iid sampling with replacement from the empirical reference with k matching rows. A singleton would be missed about35.9% of the time. Rare-group misses alone do not prove generator bias; a reference group with many rows but no synthetic matches is stronger evidence of a distribution mismatch. This is not a calibrated significance test, accuracy bound, or serving input. A floating-point result of0 can reflect numerical underflow.',
              '', '| Reference support | Queries with no synthetic matches | Accepted serious COUNT/SUM misses |',
              '| --- | ---: | ---: |']
    for name, row in missed['by_support_bin'].items():
        lines.append(f"| {name} | {row['total']} | {row['serious_accepted']} |")
    lines += ['',
              'Next, design a separately versioned development rule that treats all-zero support as unknown reliability and reports its coverage cost, using calibration only. Keep this baseline and its thresholds sealed. Any later changes use the already inspected validation set only as development evidence; the original96-query final stays closed until a complete release freeze.', '',
              '## Checkpoint availability and limits', '',
              'Only `native_nonprivate_seed42_v1` has locally installed trained weights. The available seed43/44 CSVs are saved outputs, so they cannot supply fresh inference for a cross-checkpoint stability study. Obtain corresponding trained checkpoints and compatible manifests before that study; no additional training or checkpoint acquisition was performed here.',
              'Queries share fields and can have equivalent outcomes on this data. Counts describe this catalogue, not independent trials; no confidence intervals or causal bias estimates are claimed. Raw reference support is an offline diagnostic only. Public exports contain aggregate counts and hashes; per-query details stay in ignored runs. COUNT/SUM/MEAN native absolute errors are not pooled.', '',
              '## Reproduce the diagnosis', '',
              'With the preserved ignored run and oracle present, choose absent output paths:', '', '```bash',
              'python3 -B -S scripts/analyze_gate_failures.py \\',
              '  --run runs/guardtel_calibration/fresh_v1 \\',
              '  --oracle runs/guardtel_calibration/oracle_v1 \\',
              '  --private-out runs/guardtel_calibration/failure_analysis_v1 \\',
              '  --out docs/results/gate_failure_analysis_v1 \\',
              '  --report docs/GATE_FAILURE_ANALYSIS.md', '```', '',
              'The command verifies source hashes and sealed run hashes, parses calibration features and labels only, and checks the diagnostic totals against the already recorded calibration metrics. It never calls fitting, model sampling, or query execution against raw records. Verification hashes other sealed artifacts without parsing validation results.', '',
              'Baseline: [GATE_CALIBRATION.md](GATE_CALIBRATION.md). Aggregate machine-readable counts and source/output hashes: [summary.json](results/gate_failure_analysis_v1/summary.json).', '']
    return '\n'.join(lines)


def export(run, oracle, private_out, out, report):
    run = Path(run).resolve(); oracle = Path(oracle).resolve()
    private_out = Path(private_out).resolve(); out = Path(out).resolve(); report = Path(report).resolve()
    if not private_out.is_relative_to(ROOT / 'runs'):
        raise ValueError('Per-query diagnostics must remain under ignored runs/')
    if any(p.exists() for p in (private_out, out, report)):
        raise FileExistsError('Preserve prior diagnostics; choose absent output paths')
    plan, features, truth, fitted, queries = load_calibration_inputs(run, oracle)
    if (plan['reference_rows'] != 20000 or features['rows_per_seed'] != 4096
            or len(features['inference_seeds']) != 5):
        raise ValueError('This report documents the recorded 20k/5x4096 development budget only')
    choice = fitted['selected']['combined;target=0.5']
    if choice is None:
        raise ValueError('Recorded fixed policy is unavailable')
    summary, details = diagnose(queries, features['features'], truth['labels'],
                                choice['policy'], plan['reference_rows'])
    if summary['fixed_policy_metrics'] != choice['calibration_metrics']:
        raise ValueError('Diagnostic metrics differ from sealed calibration fit')
    summary['model_artifact_version'] = features['model_artifact_version']
    summary['source_hashes'] = {str(p.relative_to(ROOT)): digest(p) for p in (
        run / 'seal.json', run / 'plan.json', run / 'calibration_features.json', run / 'fitted.json',
        oracle / 'manifest.json', oracle / 'calibration_truth.json',
        ROOT / 'configs/evaluation/calibration_v1/calibration.json',
        Path(__file__), ROOT / 'src/guardtel/failure_analysis.py')}
    private_out.mkdir(parents=True, mode=0o700); out.mkdir(parents=True)
    detail_path = private_out / 'calibration_diagnostics.json'
    write_new(detail_path, dict(role='calibration', details=details)); detail_path.chmod(0o600)
    report.write_text(render(summary))
    summary['outputs'] = {str(report.relative_to(ROOT)): digest(report)}
    write_new(out / 'summary.json', summary)
    print('Exported calibration-only diagnostic:', report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('run', 'oracle', 'private-out', 'out', 'report'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    export(args.run, args.oracle, args.private_out, args.out, args.report)
