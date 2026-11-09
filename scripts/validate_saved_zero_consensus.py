"""One fixed development-validation comparison, with decisions sealed before labels."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'scripts'))
from evaluate_saved_zero_consensus import verify_seal
from guardtel.calibration import index_inputs, metrics
from guardtel.calibration_workload import digest, write_new
from guardtel.consensus_validation import apply_validation_policy
from guardtel.saved_zero_consensus import RULE
from guardtel.zero_support_gate import BASE_KEY, BASE_POLICY

CONFIG = 'configs/evaluation/saved_zero_consensus_v1.json'
SOURCES = (CONFIG, 'docs/SAVED_CONSENSUS_VALIDATION_PROTOCOL.md',
           'src/guardtel/consensus_validation.py', 'scripts/collect_consensus_validation.py',
           'scripts/validate_saved_zero_consensus.py')
DECISION_INPUTS = {'plan.json', 'parameters.json', 'auxiliary_features.json', 'decisions.json'}


def read_json(path):
    return json.loads(Path(path).read_text())


def load_validation_features(run, oracle, root=ROOT):
    """Load definitions/features and manifest only, never any oracle label values."""
    run = Path(run); oracle = Path(oracle); root = Path(root)
    plan = read_json(run / 'plan.json')
    if (plan['mode'] != 'development_only' or plan['final_queries_evaluated']
            or plan['privacy_guarantee_claimed'] or plan['reference_rows'] != 20000
            or digest(oracle / 'manifest.json') != plan['oracle_manifest_sha256']):
        raise ValueError('Wrong development run/oracle identity')
    manifest = read_json(oracle / 'manifest.json')
    directory = root / 'configs/evaluation/calibration_v1'
    if (manifest['workload_manifest_sha256'] != plan['workload_manifest_sha256']
            or digest(directory / 'manifest.json') != plan['workload_manifest_sha256']
            or manifest['reference_rows'] != 20000 or manifest['final_queries_evaluated']
            or manifest['privacy_guarantee_claimed']):
        raise ValueError('Oracle scope/workload mismatch')
    catalogue = read_json(directory / 'manifest.json')
    path = directory / 'validation.json'
    if digest(path) != catalogue['sha256']['validation.json']:
        raise ValueError('Validation catalogue checksum mismatch')
    definitions = read_json(path); payload = read_json(run / 'validation_features.json')
    if (definitions['role'] != 'validation' or len(definitions['queries']) != 180
            or payload['role'] != 'validation' or payload['final_queries_evaluated']
            or payload['reference_rows'] != 20000 or payload['workload_sha256'] != digest(path)):
        raise ValueError('Only complete development-validation inputs are admitted')
    ids = [q['id'] for q in definitions['queries']]
    feature_ids = [f['query_id'] for f in payload['features']]
    if len(set(ids)) != 180 or len(feature_ids) != 180 or set(feature_ids) != set(ids):
        raise ValueError('Missing/duplicate validation identity')
    return manifest, payload, definitions['queries']


def load_validation_truth(oracle, manifest, primary):
    path = Path(oracle) / 'validation_truth.json'
    if digest(path) != manifest['sha256']['validation']:
        raise ValueError('Validation oracle checksum mismatch')
    truth = read_json(path)
    if (truth['role'] != 'validation' or truth['reference_rows'] != primary['reference_rows']
            or truth['reference_sha256'] != manifest['reference_sha256']
            or truth['workload_sha256'] != primary['workload_sha256']):
        raise ValueError('Validation oracle identity mismatch')
    return truth


def read_sealed_decisions(out):
    out = Path(out); seal = read_json(out / 'decision_seal.json')
    if seal['label_values_parsed'] is not False or set(seal['sha256']) != DECISION_INPUTS:
        raise ValueError('A complete pre-label decision seal is required')
    for name, sha in seal['sha256'].items():
        if digest(out / name) != sha:
            raise ValueError('Pre-label decision drift: ' + name)
    if digest(out / 'parameters.json') != read_json(out / 'plan.json')['candidate_parameters_sha256']:
        raise ValueError('Parameters differ from the frozen calibration candidate')
    frozen = read_json(out / 'decisions.json')
    if frozen['role'] != 'validation':
        raise ValueError('Wrong sealed decision role')
    return frozen


def compare_frozen(queries, features, labels, frozen, recorded, reference_rows):
    """Score only the already frozen answer sets; there is no fitting/ranking."""
    f, t = index_inputs(queries, features, labels)
    maps = {}
    for name in ('baseline', 'candidate'):
        rows = frozen[name]; indexed = {r['query_id']: r for r in rows}
        if len(indexed) != len(rows) or set(indexed) != set(f):
            raise ValueError('Incomplete/duplicate frozen decisions')
        for i, row in indexed.items():
            if (set(row) != {'query_id', 'answer', 'reason', 'estimate'}
                    or type(row['answer']) is not bool
                    or row['estimate'] != (f[i]['estimate'] if row['answer'] else None)
                    or (row['answer'] and not f[i]['defined'])):
                raise ValueError('Frozen point estimate changed or is undefined')
        maps[name] = indexed
    base = {i for i, row in maps['baseline'].items() if row['answer']}
    candidate = {i for i, row in maps['candidate'].items() if row['answer']}
    if not candidate <= base:
        raise ValueError('Consensus cannot introduce a v1-abstained answer')
    removed = base - candidate
    for i in removed:
        if f[i]['support_total'] != 0 or maps['candidate'][i]['reason'] != 'saved_output_support_disagreement':
            raise ValueError('Only primary zero-support answers may be removed')
    for i in set(f) - removed:
        if maps['candidate'][i] != maps['baseline'][i]:
            raise ValueError('An unaffected decision changed')

    def score(ids):
        return metrics(queries, features, labels, ids, reference_rows)

    baseline = score(base); result = score(candidate)
    if baseline != recorded:
        raise ValueError('Validation v1 metrics differ from the archived result')

    def partition(ids):
        m = score(ids)
        return dict(queries=len(ids), serious=m['serious_answered'],
                    within_tolerance=len(ids)-m['serious_answered'],
                    exact_correct_zeros=sum(t[i]['truth_defined'] and t[i]['truth'] == f[i]['estimate'] == 0 for i in ids))

    zero = {i for i in base if f[i]['support_total'] == 0}
    risk = result['serious_error_rate']; base_risk = baseline['serious_error_rate']
    coverage_met = result['coverage'] >= .5
    risk_met = risk is not None and base_risk is not None and risk < base_risk
    return dict(rule=RULE, role='validation', development_only=True,
                validation_queries_previously_inspected=True, validation_evaluated=True,
                validation_used_for_selection=False, threshold_refitting=False,
                new_fresh_inference=False, final_queries_evaluated=False,
                privacy_guarantee_claimed=False, release_promoted=False,
                minimum_coverage=.5, base_policy=BASE_POLICY, baseline=baseline, candidate=result,
                observed_coverage_target_met=coverage_met, observed_risk_below_v1=risk_met,
                observed_joint_criterion_met=coverage_met and risk_met,
                primary_zero_partition=dict(total=partition(zero),
                    auxiliary_consensus=partition(zero & candidate),
                    auxiliary_disagreement=partition(removed)))


def score_validation(out, oracle, manifest, primary, queries, recorded):
    frozen = read_sealed_decisions(out)  # Must pass before the first label parse.
    truth = load_validation_truth(oracle, manifest, primary)
    return compare_frozen(queries, primary['features'], truth['labels'], frozen,
                           recorded, primary['reference_rows'])


def pct(value):
    return 'undefined' if value is None else f'{100*value:.1f}%'


def render(s):
    result = s['candidate']; parts = s['primary_zero_partition']; cost = s['auxiliary_cost']
    lines = ['# Frozen consensus: development-validation results', '',
             '**Previously inspected development-validation; the original 96 final queries remain unscored.**', '',
             'The exact calibration candidate was fixed before this comparison. It keeps v1’s minimum batch support 0 and relative SE threshold 0.02, then abstains on a primary-zero answer if either saved seed43/44 output has matching records. Every retained estimate is unchanged. Decisions were saved and hash-sealed before validation label values were parsed.', '',
             '| Rule | Answered / all | Coverage | Serious / answered | Serious-error rate | Within tolerance |',
             '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name, m in [('Recorded v1 (exact metric check)', s['baseline']), ('Frozen consensus candidate', result)]:
        lines.append(f"| {name} | {m['answered']}/{m['total_queries']} | {pct(m['coverage'])} | {m['serious_answered']}/{m['answered']} | {pct(m['serious_error_rate'])} | {m['answered']-m['serious_answered']} |")
    lines += ['', f"At least 50% coverage: **{s['observed_coverage_target_met']}**. Serious-error rate strictly below recorded v1: **{s['observed_risk_below_v1']}**. Both fixed criteria met: **{s['observed_joint_criterion_met']}**.", '',
              '## Remaining primary-zero failures and lost answers', '',
              '| Formerly accepted primary-zero partition | Queries | Serious | Within tolerance | Exact correct zeros |',
              '| --- | ---: | ---: | ---: | ---: |']
    for key, name in [('total', 'All v1 accepted primary zeros'), ('auxiliary_consensus', 'Both auxiliary outputs zero: retained'),
                      ('auxiliary_disagreement', 'At least one auxiliary match: abstained')]:
        p = parts[key]
        lines.append(f"| {name} | {p['queries']} | {p['serious']} | {p['within_tolerance']} | {p['exact_correct_zeros']} |")
    removed = parts['auxiliary_disagreement']; shared = parts['auxiliary_consensus']
    lines += ['', f"The rule avoids {removed['serious']} serious errors and loses {removed['exact_correct_zeros']} exact correct zero answers. It retains {shared['serious']} serious primary-zero answers despite agreement across all three models. These shared omissions remain a failure of this signal.", '',
              '## Aggregate, arity and reference-support strata', '',
              '| Stratum | All queries | v1 answers | v1 serious | Candidate answers | Candidate serious |',
              '| --- | ---: | ---: | ---: | ---: | ---: |']
    for key in ('count', 'sum', 'mean', 'arity1', 'arity2', 'arity3', 'support_0', 'support_1-9', 'support_10-99', 'support_100+'):
        if key not in result['strata']: continue
        b = s['baseline']['strata'][key]; c = result['strata'][key]
        lines.append(f"| {key} | {b['total']} | {b['answered']} | {b['serious']} | {c['answered']} | {c['serious']} |")
    lines += ['', '## Interpretation and limits', '',
              'These are achieved coverage/risk comparisons, not comparisons at equal coverage or artifact cost. A lower error rate can partly reflect the change in answered queries. Passing the two descriptive criteria does not authorize deployment or establish independent generalization. No thresholds were relaxed and no alternative candidate was selected from validation.',
              'The validation queries were already inspected in prior development. They remain development evidence, not a new untouched test. One retained seed42 model and fixed saved seed43/44 outputs share training data/model family. No new VAE inference, training, resampling, confidence interval or cross-checkpoint fresh-inference claim is made. Consensus does not certify true zeros or correct shared model bias.',
              f"Extra auxiliary input: {cost['extra_synthetic_records']:,} fixed synthetic records, {cost['extra_csv_bytes']:,} CSV bytes; measured extraction {cost['extraction_seconds']:.3f}s on this machine. This timing excludes training and original output generation.",
              'Serious error retains absolute error/max(abs(truth),1) >0.5, with an answered undefined truth counted as serious. All queries remain in the coverage denominator; no-answer risk is undefined. Within tolerance does not imply exact. Reference support is an offline diagnostic only; native COUNT/SUM/MEAN absolute errors are not pooled.',
              'Keep this result and the candidate sealed. Any later release decision needs integration, artifact/accounting review and an explicit complete release freeze. The original 96-query final stays closed. No private-system guarantee or default-policy promotion is claimed.', '',
              '## Provenance and execution', '',
              'A separate validation protocol authorizes this extension; the earlier calibration-only protocol and its run remain unchanged. The source allowlist and its historical calibration role tag were preserved. The new worker truthfully emits validation-role features and calls only the original synthetic CSV support collector.',
              'The plan binds the original candidate parameters, gate implementation, workload and source identities before extraction. A separate guarded process reads synthetic CSVs and public definitions, blocking raw/offline-truth access. The decision seal binds parameters, plan, auxiliary features and all decisions before offline scoring. These Python guards are not an OS sandbox or DP proof.',
              'The archived v1 validation metrics match exactly. Public exports contain aggregate metrics/hashes; per-query features, decisions and labels remain ignored. No old result, final catalogue, or completed retention-study evaluation was modified.', '',
              'Executed once under the new plan:', '', '```bash',
              'python3 -B -S scripts/validate_saved_zero_consensus.py \\',
              '  --run runs/guardtel_calibration/fresh_v1 \\',
              '  --oracle runs/guardtel_calibration/oracle_v1 \\',
              '  --calibration runs/guardtel_calibration/saved_zero_consensus_v1 \\',
              '  --out runs/guardtel_calibration/saved_consensus_validation_v1 \\',
              '  --public-out docs/results/saved_consensus_validation_v1 \\',
              '  --report docs/SAVED_CONSENSUS_VALIDATION_RESULTS.md', '```', '',
              'This completed command documents provenance; existing outputs are refused. Do not repeat or retune the comparison after reading these results.', '',
              'Protocol: [SAVED_CONSENSUS_VALIDATION_PROTOCOL.md](SAVED_CONSENSUS_VALIDATION_PROTOCOL.md). Aggregate data: [summary.json](results/saved_consensus_validation_v1/summary.json).', '']
    return '\n'.join(lines)


def export(run, oracle, calibration, out, public_out, report):
    run, oracle, calibration, out, public_out, report = [Path(p).resolve() for p in (run, oracle, calibration, out, public_out, report)]
    if not all(p.is_relative_to(ROOT / 'runs') for p in (run, oracle, calibration, out)):
        raise ValueError('Private inputs/outputs must remain under ignored runs/')
    if (not public_out.is_relative_to(ROOT / 'docs/results') or not report.is_relative_to(ROOT / 'docs')
            or report.is_relative_to(public_out)):
        raise ValueError('Separate public exports must remain under docs/')
    if any(p.exists() for p in (out, public_out, report)):
        raise FileExistsError('Preserve the existing validation attempt and outputs')
    verify_seal(run); verify_seal(calibration)
    old_plan = read_json(run / 'plan.json'); cal_plan = read_json(calibration / 'plan.json')
    for bindings in (old_plan['code_hashes'], cal_plan['source_hashes']):
        for name, sha in bindings.items():
            if digest(ROOT / name) != sha: raise ValueError('Frozen source/input drift: ' + name)
    config = read_json(ROOT / CONFIG); parameters = read_json(calibration / 'parameters.json')
    if parameters != dict(rule=RULE, base_policy=BASE_POLICY, config=config):
        raise ValueError('Candidate differs from the sealed calibration parameters')
    manifest, primary, queries = load_validation_features(run, oracle)
    if config['source_training_reference_sha256'] != manifest['reference_sha256']:
        raise ValueError('Auxiliary and primary training references differ')
    paths = [ROOT / name for name in (*SOURCES, *old_plan['code_hashes'], *cal_plan['source_hashes'])]
    paths += [run / name for name in ('plan.json', 'seal.json', 'gate_parameters.json', 'validation_features.json', 'validation_report.json')]
    paths += [calibration / 'seal.json', calibration / 'parameters.json', oracle / 'manifest.json']
    plan = dict(rule=RULE, role='validation', minimum_coverage=.5,
                risk_criterion='Strictly below recorded v1 combined;target=0.5 validation risk',
                validation_queries_previously_inspected=True, threshold_refitting=False,
                final_queries_evaluated=False, candidate_parameters_sha256=digest(calibration / 'parameters.json'),
                expected_validation_truth_sha256=manifest['sha256']['validation'],
                source_hashes={str(p.relative_to(ROOT)): digest(p) for p in paths})
    out.mkdir(parents=True, mode=0o700); write_new(out / 'plan.json', plan)
    with (out / 'parameters.json').open('xb') as stream:
        stream.write((calibration / 'parameters.json').read_bytes())
    with (out / 'worker.log').open('x') as log:
        subprocess.run([sys.executable, '-B', '-S', str(ROOT / 'scripts/collect_consensus_validation.py'),
                        '--out', str(out / 'auxiliary_features.json')], stdout=log,
                       stderr=subprocess.STDOUT, check=True, timeout=120)
    auxiliary = read_json(out / 'auxiliary_features.json'); base_parameters = read_json(run / 'gate_parameters.json')
    frozen = apply_validation_policy(primary, auxiliary, base_parameters, config, digest(ROOT / CONFIG))
    write_new(out / 'decisions.json', frozen)
    write_new(out / 'decision_seal.json', dict(label_values_parsed=False,
              sha256={name: digest(out / name) for name in sorted(DECISION_INPUTS)}))
    recorded_report = read_json(run / 'validation_report.json')
    choice = recorded_report['fixed_policies'][BASE_KEY]
    if (recorded_report['final_queries_evaluated'] or recorded_report['validation_reselection']
            or recorded_report['selection_role'] != 'calibration' or choice['policy'] != BASE_POLICY):
        raise ValueError('Wrong recorded validation comparator')
    summary = score_validation(out, oracle, manifest, primary, queries, choice['metrics'])
    summary.update(auxiliary_cost={key: auxiliary[key] for key in ('extra_synthetic_records', 'extra_csv_bytes', 'extraction_seconds')},
                   source_hashes=plan['source_hashes'], candidate_parameters_sha256=plan['candidate_parameters_sha256'],
                   validation_truth_sha256=manifest['sha256']['validation'],
                   decision_seal_sha256=digest(out / 'decision_seal.json'),
                   model_artifact_version=primary['model_artifact_version'])
    for name, sha in plan['source_hashes'].items():
        if digest(ROOT / name) != sha: raise ValueError('Source drift during validation: ' + name)
    read_sealed_decisions(out)
    write_new(out / 'comparison.json', summary)
    write_new(out / 'seal.json', dict(sha256={p.name: digest(p) for p in out.iterdir() if p.is_file()}))
    for p in out.iterdir(): p.chmod(0o600)
    public_out.mkdir(parents=True)
    with report.open('x') as stream: stream.write(render(summary))
    write_new(public_out / 'summary.json', dict(summary, run_seal_sha256=digest(out / 'seal.json'),
              outputs={str(report.relative_to(ROOT)): digest(report)}))
    print('Exported one frozen development-validation comparison:', report)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('run', 'oracle', 'calibration', 'out', 'public-out', 'report'):
        p.add_argument('--' + name, type=Path, required=True)
    a = p.parse_args(); export(a.run, a.oracle, a.calibration, a.out, a.public_out, a.report)
