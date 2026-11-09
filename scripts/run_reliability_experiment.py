"""One fixed development-score fit/comparison. Never samples or reads final data."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
sys.path.insert(0, str(ROOT/'scripts'))
from analyze_gate_failures import load_calibration_inputs
from evaluate_saved_zero_consensus import verify_seal
from validate_saved_zero_consensus import load_validation_features, load_validation_truth
from guardtel.calibration import metrics
from guardtel.calibration_workload import digest, write_new
from guardtel.reliability_fit import fit_models
from guardtel.reliability_score import FEATURES, FUNCTIONS

CONFIG = 'configs/evaluation/reliability_score_v1.json'
SOURCES = (CONFIG, 'docs/RELIABILITY_SCORE_PROTOCOL.md',
           'src/guardtel/reliability_score.py', 'src/guardtel/reliability_fit.py',
           'src/guardtel/reliability_experiment.py', 'scripts/collect_reliability_decisions.py',
           'scripts/run_reliability_experiment.py', 'scripts/analyze_gate_failures.py',
           'scripts/evaluate_saved_zero_consensus.py', 'scripts/validate_saved_zero_consensus.py',
           'src/guardtel/calibration.py', 'src/guardtel/gate_features.py', 'src/guardtel/gating.py',
           'src/guardtel/saved_zero_consensus.py', 'src/guardtel/zero_support_gate.py',
           'src/guardtel/query_spec.py', 'src/guardtel/calibration_workload.py')
OUT = ROOT/'runs/guardtel_calibration/reliability_score_v1'
PUBLIC = ROOT/'docs/results/reliability_score_v1'
REPORT = ROOT/'docs/RELIABILITY_SCORE_RESULTS.md'
ATTEMPT = OUT.with_suffix('.attempt.json')
SEALED = ('plan.json', 'parameters.json', 'fit_diagnostics.json', 'frozen_decisions.json')


def read(path):
    return json.loads(Path(path).read_text())


def verify_bindings(bindings):
    for name, expected in bindings.items():
        if digest(ROOT/name) != expected:
            raise ValueError('Input/source drift: '+name)


def read_frozen(out):
    seal = read(out/'decision_seal.json')
    if seal['validation_labels_parsed'] is not False or set(seal['sha256']) != set(SEALED):
        raise ValueError('Complete pre-validation-label seal required')
    for name, expected in seal['sha256'].items():
        if digest(out/name) != expected:
            raise ValueError('Frozen decision drift: '+name)
    return read(out/'frozen_decisions.json')


def evaluate(queries, features, labels, frozen):
    def comparison(point):
        result = {method: metrics(queries, features, labels, ids, 20000)
                  for method, ids in point['answer_sets'].items()}
        for metric in result.values():
            if any(metric['strata'][fn]['answered'] != point['quotas'][fn] for fn in FUNCTIONS):
                raise ValueError('Matched coverage or aggregate composition differs')
        return dict(quotas=point['quotas'], metrics=result,
                    boundary_tie_group_sizes=point['boundary_tie_group_sizes'])

    return dict(primary=comparison(frozen['primary']),
                secondary=[dict(target=p['target'], requested_quotas=p['requested_quotas'],
                                quota_limited=p['quota_limited'], **comparison(p)) for p in frozen['secondary']],
                fixed_threshold={mode: metrics(queries, features, labels, ids, 20000)
                                 for mode, ids in frozen['fixed_threshold_sets'].items()})


def pct(value):
    return 'undefined' if value is None else f'{value*100:.1f}%'


def render(summary):
    val = summary['roles']['validation']
    base = val['primary']['metrics']['exact_consensus']
    candidate = val['primary']['metrics']['per_aggregate']
    delta = candidate['serious_answered'] - base['serious_answered']
    lines = ['# Reliability-score development results v1', '',
             '**Adaptive development experiment. The completed96-query final was not accessed or rerun.**', '',
             'Three fixed regularized logistic scores were fitted on calibration labels only. A pooled score was a prespecified ablation. All validation scores, quotas and answer sets were sealed before validation label values were parsed. No new synthetic samples or generator training were needed; all point estimates remain unchanged.', '',
             f"At the primary matched-coverage validation comparison, the aggregate-specific score makes **{candidate['serious_answered']} serious errors versus {base['serious_answered']}** for frozen consensus, at exactly **{base['answered']}/180 answers** and the same COUNT/SUM/MEAN composition. Difference (candidate minus consensus): **{delta:+d}** serious errors. This is a descriptive result on previously inspected development queries, not new final evidence.", '',
             '## Primary matched coverage', '',
             '| Role | Ranking / rule | Answered /180 | Serious | Serious-error rate | Within tolerance |',
             '| --- | --- | ---: | ---: | ---: | ---: |']
    for role in ('calibration', 'validation'):
        for method, m in summary['roles'][role]['primary']['metrics'].items():
            lines.append(f"| {role} | {method} | {m['answered']}/180 | {m['serious_answered']} | {pct(m['serious_error_rate'])} | {m['answered']-m['serious_answered']} |")
    lines += ['', 'Calibration is in-sample. Learned scores may replace consensus-abstained answers. Quotas are determined using synthetic features only. Support/variance and consensus-priority ranks are comparator diagnostics; the exact-consensus row is the original fixed decision set.', '',
              '## Validation by aggregate at identical quotas', '',
              '| Aggregate | Answers each | Consensus serious | Score serious | Consensus MAE | Score MAE |',
              '| --- | ---: | ---: | ---: | ---: | ---: |']
    for fn in FUNCTIONS:
        b, c = base['strata'][fn], candidate['strata'][fn]
        lines.append(f"| {fn} | {b['answered']} | {b['serious']} | {c['serious']} | {base['mae_by_aggregate'][fn]} | {candidate['mae_by_aggregate'][fn]} |")
    lines += ['', 'COUNT MAE is in flows, SUM in bytes and MEAN in milliseconds; they are not pooled. The original serious-error definition is stabilized relative error>0.5 with floor1, including answered undefined truths. Undefined estimates remain in coverage denominators and always abstain.', '',
              '## Prespecified secondary coverage points', '',
              '| Requested per-aggregate coverage | Actual answers | Quota limited | Method | Serious | Rate |',
              '| --- | ---: | --- | --- | ---: | ---: |']
    for point in val['secondary']:
        for method, m in point['metrics'].items():
            lines.append(f"| {pct(point['target'])} | {m['answered']} | {point['quota_limited']} | {method} | {m['serious_answered']} | {pct(m['serious_error_rate'])} |")
    lines += ['', '## Frozen single-query thresholds', '',
              'Thresholds target50% calibration coverage separately per aggregate; all cutoff ties are included. They do not impose validation quotas, so achieved validation coverage can differ. This separate operating point must not be presented as the matched-coverage result.', '',
              '| Role | Model | Answers /180 | Serious | Rate |',
              '| --- | --- | ---: | ---: | ---: |']
    for role in ('calibration', 'validation'):
        for mode, m in summary['roles'][role]['fixed_threshold'].items():
            lines.append(f"| {role} | {mode} | {m['answered']}/180 | {m['serious_answered']} | {pct(m['serious_error_rate'])} |")
    lines += ['', '## Fit and tie diagnostics', '',
              '| Model | Component | Defined calibration queries | Serious labels | Final gradient L2 |',
              '| --- | --- | ---: | ---: | ---: |']
    for mode, parts in summary['fit_diagnostics'].items():
        for key, detail in parts.items():
            lines.append(f"| {mode} | {key} | {detail['training_queries']} | {detail['serious_labels']} | {detail['gradient_l2']:.6g} |")
    lines += ['', 'Boundary tie-group sizes for the primary validation comparison:', '',
              '```json', json.dumps(val['primary']['boundary_tie_group_sizes'], indent=2), '```', '',
              'Equal feature scores are ordered by canonical public query definition, never by labels. Large tied groups, especially shared zeros, make exact-quota findings dependent on this arbitrary declared ordering. Query IDs are not predictive inputs. Fitted coefficient tables, scaling values, thresholds, native errors and every reported comparison are in [summary.json](results/reliability_score_v1/summary.json).', '',
              '## Interpretation and limits', '',
              'Both workloads were already inspected before this new experiment. Fitting used only calibration labels, but the broader feature/design choices are adaptive. Shared records, model family and correlated queries prevent treating query counts as independent replications. No confidence interval, probability calibration, risk guarantee, privacy guarantee or improvement on a new final is claimed.',
              'There are only60 calibration queries per aggregate, with fewer defined MEAN estimates. Separate models can overfit; pooled and simple-feature comparators are reported without selecting a winner after validation. These scores cannot distinguish queries with identical input features, nor create information about a group absent from all synthetic outputs. Formal risk calibration would require additional design and assumptions.',
              'This implementation is an offline development candidate with a synthetic-only score/decision function. It has not been added to the HTTP API, promoted, resource-benchmarked or included in the completed submission archive. The current API, final results, research report and archive remain unchanged. No final-specific metric was used by this runner.', '',
              '## Provenance and stopping', '',
              f"Frozen source revision: `{summary['source_revision']}`. Decision seal SHA256: `{summary['decision_seal_sha256']}`. The new plan binds source and sealed development input identities; a truth/raw/final-denying worker creates decisions before scoring. Public exports contain aggregate evidence and learned parameters only; per-query scores/labels remain ignored.", '',
              'Run once after committing the fixed protocol and implementation:', '',
              '```bash', 'python3 -B -S scripts/run_reliability_experiment.py', '```', '',
              'The permanent attempt marker and existing outputs now forbid repeating this run. Read the aggregate record to inspect the completed comparison. Preserve a negative outcome without retuning. Any subsequent experiment needs a separate development protocol; the completed final stays closed.', '',
              'Methods: [protocol](RELIABILITY_SCORE_PROTOCOL.md).', '']
    return '\n'.join(lines)


def run():
    if any(p.exists() for p in (OUT, PUBLIC, REPORT, ATTEMPT)):
        raise FileExistsError('Preserve this development attempt and its outputs')
    if subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT).strip():
        raise ValueError('Commit the fixed experiment before running it')
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    run = ROOT/'runs/guardtel_calibration/fresh_v1'
    oracle = ROOT/'runs/guardtel_calibration/oracle_v1'
    cal = ROOT/'runs/guardtel_calibration/saved_zero_consensus_v1'
    val = ROOT/'runs/guardtel_calibration/saved_consensus_validation_v1'
    for folder in (run, cal, val):
        verify_seal(folder)
    config = read(ROOT/CONFIG)
    if (config['scope'] != 'adaptive_development_only' or config['training_role'] != 'calibration'
            or config['comparison_role'] != 'validation' or config['final_queries_evaluated']
            or config['privacy_guarantee_claimed'] or config['reference_rows'] != 20000):
        raise ValueError('Only the declared development scope is admitted')
    feature_paths = [f'runs/guardtel_calibration/fresh_v1/{role}_features.json' for role in ('calibration', 'validation')]
    feature_paths += [f'runs/guardtel_calibration/{folder}/auxiliary_features.json'
                      for folder in ('saved_zero_consensus_v1', 'saved_consensus_validation_v1')]
    feature_paths += [f'configs/evaluation/calibration_v1/{name}.json'
                      for name in ('manifest', 'calibration', 'validation')]
    inputs = feature_paths + [f'runs/guardtel_calibration/{folder}/{name}'
                             for folder in ('fresh_v1', 'saved_zero_consensus_v1', 'saved_consensus_validation_v1')
                             for name in ('plan.json', 'seal.json')]
    inputs += ['runs/guardtel_calibration/oracle_v1/manifest.json']
    plan = dict(scope=config['scope'], source_revision=revision,
                source_hashes={name: digest(ROOT/name) for name in SOURCES},
                input_hashes={name: digest(ROOT/name) for name in inputs},
                synthetic_input_hashes={name: digest(ROOT/name) for name in feature_paths},
                expected_truth_sha256=read(oracle/'manifest.json')['sha256'],
                validation_previously_inspected=True, final_queries_evaluated=False)
    write_new(ATTEMPT, dict(status='started_do_not_repeat', source_revision=revision))
    ATTEMPT.chmod(0o600)
    OUT.mkdir(mode=0o700)
    write_new(OUT/'plan.json', plan)
    _, primary_cal, truth_cal, _, queries_cal = load_calibration_inputs(run, oracle)
    manifest, primary_val, queries_val = load_validation_features(run, oracle)
    auxiliary_cal = read(cal/'auxiliary_features.json')
    if auxiliary_cal['role'] != 'calibration':
        raise ValueError('Wrong auxiliary calibration role')
    models, diagnostics = fit_models(queries_cal, primary_cal['features'], auxiliary_cal['features'],
                                     truth_cal['labels'], config, role='calibration')
    write_new(OUT/'parameters.json', models)
    write_new(OUT/'fit_diagnostics.json', diagnostics)
    with (OUT/'worker.log').open('x') as log:
        subprocess.run([sys.executable, '-B', '-S', str(ROOT/'scripts/collect_reliability_decisions.py'),
                        '--out', str(OUT)], stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
    write_new(OUT/'decision_seal.json', dict(validation_labels_parsed=False,
              sha256={name: digest(OUT/name) for name in SEALED}))
    frozen = read_frozen(OUT)  # Must pass before the first validation label parse.
    verify_bindings(plan['source_hashes'])
    verify_bindings(plan['input_hashes'])
    truth_val = load_validation_truth(oracle, manifest, primary_val)
    roles = {role: evaluate(queries, primary['features'], truth['labels'], frozen['roles'][role])
             for role, queries, primary, truth in (
                 ('calibration', queries_cal, primary_cal, truth_cal),
                 ('validation', queries_val, primary_val, truth_val))}
    for role, folder in (('calibration', cal), ('validation', val)):
        if roles[role]['primary']['metrics']['exact_consensus'] != read(folder/'comparison.json')['candidate']:
            raise ValueError('Frozen consensus metrics differ from archived results')
    summary = dict(scope='adaptive_development_only', source_revision=revision, primary_candidate='per_aggregate',
                   roles=roles, fit_diagnostics=diagnostics, models=models, feature_names=list(FEATURES),
                   thresholds=frozen['thresholds'], source_hashes=plan['source_hashes'],
                   decision_seal_sha256=digest(OUT/'decision_seal.json'),
                   oracle_truth_sha256=manifest['sha256'], validation_previously_inspected=True,
                   validation_labels_used_for_fitting=False, validation_labels_used_for_ranking=False,
                   truth_reads_blocked_in_worker=True, final_queries_evaluated=False,
                   new_synthetic_inference=False, point_estimates_changed=False,
                   api_promoted=False, privacy_guarantee_claimed=False)
    write_new(OUT/'comparison.json', summary)
    read_frozen(OUT)
    verify_bindings(plan['source_hashes'])
    verify_bindings(plan['input_hashes'])
    write_new(OUT/'seal.json', dict(sha256={p.name: digest(p) for p in OUT.iterdir() if p.is_file()}))
    for p in OUT.iterdir():
        p.chmod(0o600)
    PUBLIC.mkdir()
    with REPORT.open('x') as stream:
        stream.write(render(summary))
    write_new(PUBLIC/'summary.json', dict(summary, run_seal_sha256=digest(OUT/'seal.json'),
                                         outputs={str(REPORT.relative_to(ROOT)): digest(REPORT)}))
    print(json.dumps(roles['validation']['primary']['metrics'], indent=2))


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    run()
