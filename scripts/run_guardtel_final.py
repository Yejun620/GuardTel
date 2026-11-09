"""Freeze, then execute one branch-local final. Existing attempts can never restart."""
import argparse
from datetime import datetime, timezone
from importlib import metadata
import json
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.calibration_workload import digest, write_new
from guardtel.final_protocol import BASE_KEY, BASE_POLICY, load_final_queries, validate_choices
from guardtel.serving_artifacts import verify_bundle

CONFIG = 'configs/evaluation/guardtel_final_v1.json'
RUN = ROOT / 'runs/guardtel_final/consensus_96_v1'
ATTEMPT = ROOT / 'runs/guardtel_final/consensus_96_v1.attempt.json'
PUBLIC = ROOT / 'docs/results/guardtel_final_v1'
COMPLETION = PUBLIC / 'completion.json'
SOURCES = (CONFIG, 'docs/GUARDTEL_FINAL_PROTOCOL.md', 'src/guardtel/final_protocol.py',
           'src/guardtel/calibration.py', 'src/guardtel/offline_oracle.py',
           'src/guardtel/query_spec.py', 'src/guardtel/gate_features.py', 'src/guardtel/gating.py',
           'scripts/collect_guardtel_final.py', 'scripts/run_guardtel_final.py',
           'docs/datasets/nf_unsw_nb15_v2_profile.json',
           'configs/evaluation/query_split_v1/manifest.json', 'configs/evaluation/query_split_v1/final_queries.json')


def read_json(path): return json.loads(Path(path).read_text())
def timestamp(): return datetime.now(timezone.utc).isoformat()
def git(*args): return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def runtime():
    return dict(executable=sys.executable, python=sys.version, platform=platform.platform(),
                packages=dict(sorted((d.metadata['Name'], d.version) for d in metadata.distributions())))


def require_unattempted(attempt=ATTEMPT, completion=COMPLETION):
    if Path(attempt).exists() or Path(completion).exists():
        raise FileExistsError('This final has already started/completed; no rerun or resume is allowed')


def verify_sources(bindings):
    for name, sha in bindings.items():
        if digest(ROOT / name) != sha: raise ValueError('Frozen final input/code drift: ' + name)


def public_freeze(plan):
    return dict(study=plan['choices']['study'], status='frozen_before_scoring',
                source_revision=plan['source_revision'], branch=plan['branch'], choices=plan['choices'],
                plan_sha256=digest(RUN / 'plan.json'), source_hashes=plan['source_hashes'],
                bundle_manifest_sha256=plan['bundle_manifest_sha256'],
                runtime=plan['runtime'], saved_policies=plan['saved_policies'])


def freeze():
    require_unattempted()
    if RUN.exists() or (PUBLIC / 'freeze.json').exists(): raise FileExistsError('Preserve the original freeze')
    if git('status', '--porcelain'): raise ValueError('Commit the final implementation before freezing')
    branch = git('branch', '--show-current')
    if branch != 'codex/bilol-guardtel-calibration': raise ValueError('Use the authorized personal branch')
    choices = validate_choices(read_json(ROOT / CONFIG))
    queries = load_final_queries(ROOT / 'configs/evaluation/query_split_v1/final_queries.json')
    if len(queries) != choices['query_count']: raise ValueError('Wrong final query count')
    if digest(ROOT / 'configs/evaluation/query_split_v1/manifest.json') != choices['suite_manifest_sha256']:
        raise ValueError('Original split manifest changed')
    bundle = ROOT / 'runs/serving/consensus_v1'; verified = verify_bundle(bundle)
    if verified['manifest']['artifact_version'] != choices['bundle_artifact_version']:
        raise ValueError('Wrong retained bundle')
    candidate = ROOT / 'runs/guardtel_calibration/saved_zero_consensus_v1/parameters.json'
    if digest(candidate) != choices['source_parameters_sha256']: raise ValueError('Candidate parameters changed')
    if read_json(candidate)['base_policy'] != BASE_POLICY: raise ValueError('Wrong frozen combined threshold')
    parameters = ROOT / 'runs/guardtel_calibration/fresh_v1/gate_parameters.json'
    base_seal = read_json(ROOT / 'runs/guardtel_calibration/fresh_v1/seal.json')
    if digest(parameters) != base_seal['sha256']['gate_parameters.json']: raise ValueError('Original policies changed')
    saved = read_json(parameters)
    if saved['policies'][BASE_KEY] != BASE_POLICY: raise ValueError('Wrong prior combined policy')
    reference = ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'
    if digest(reference) != choices['reference_sha256']: raise ValueError('Wrong reference archive identity')
    paths = [ROOT / name for name in SOURCES] + [candidate, parameters, bundle / 'manifest.json']
    plan = dict(choices=choices, branch=branch, source_revision=git('rev-parse', 'HEAD'),
                queries='configs/evaluation/query_split_v1/final_queries.json',
                reference=str(reference.relative_to(ROOT)), bundle=str(bundle.relative_to(ROOT)),
                bundle_manifest_sha256=digest(bundle / 'manifest.json'), saved_policies=saved['policies'],
                runtime=runtime(), source_hashes={str(p.relative_to(ROOT)): digest(p) for p in paths},
                frozen_at=timestamp())
    RUN.mkdir(parents=True, mode=0o700); write_new(RUN / 'plan.json', plan); (RUN / 'plan.json').chmod(0o600)
    PUBLIC.mkdir(parents=True, exist_ok=True); write_new(PUBLIC / 'freeze.json', public_freeze(plan))
    print('Final freeze saved. Commit the public freeze before the one execution; no final answers computed.')


def score_sets(queries, synthetic, truth):
    from guardtel.calibration import index_inputs, metrics
    f, t = index_inputs(queries, synthetic['features'], truth['labels'])
    sets = synthetic['answer_sets']
    def score(ids):
        if len(set(ids)) != len(ids): raise ValueError('Duplicate frozen answer identity')
        return metrics(queries, synthetic['features'], truth['labels'], ids, truth['reference_rows'])
    fixed = {key: (dict(policy=row['policy'], metrics=score(row['answered'])) if row is not None else None)
             for key, row in sets['fixed_policies'].items()}
    consensus = score(sets['consensus']); base = fixed[BASE_KEY]['metrics']
    base_ids = set(sets['fixed_policies'][BASE_KEY]['answered']); candidate_ids = set(sets['consensus'])
    if not candidate_ids <= base_ids: raise ValueError('Consensus introduced a v1-abstained answer')
    zero = {i for i in base_ids if f[i]['support_total'] == 0}
    removed = base_ids - candidate_ids
    if not removed <= zero: raise ValueError('A positive-support v1 answer changed')
    def partition(ids):
        m = score(list(ids))
        return dict(queries=len(ids), serious=m['serious_answered'], within_tolerance=len(ids)-m['serious_answered'],
                    exact_correct_zeros=sum(t[i]['truth_defined'] and t[i]['truth'] == f[i]['estimate'] == 0 for i in ids))
    coverage_ok = consensus['coverage'] >= .5
    risk = consensus['serious_error_rate']; base_risk = base['serious_error_rate']
    risk_ok = risk is not None and base_risk is not None and risk < base_risk
    return dict(answer_all=score(sets['answer_all']), candidate=consensus, v1=base,
                zero_support_v2=score(sets['zero_support_v2']), fixed_policies=fixed,
                matched_coverage=[dict(name=row['name'], target_coverage=row['target_coverage'],
                    quota_limited=row['quota_limited'], requested=row['requested'], metrics=score(row['answered']))
                    for row in sets['matched_coverage']],
                primary_zero_partition=dict(total=partition(zero), auxiliary_consensus=partition(zero & candidate_ids),
                                            auxiliary_disagreement=partition(removed)),
                coverage_criterion_met=coverage_ok, risk_criterion_met=risk_ok,
                joint_descriptive_criterion_met=coverage_ok and risk_ok)


def execute():
    require_unattempted()
    plan = read_json(RUN / 'plan.json'); validate_choices(plan['choices'])
    if read_json(PUBLIC / 'freeze.json') != public_freeze(plan): raise ValueError('Public/private final freeze mismatch')
    if git('status', '--porcelain') or git('branch', '--show-current') != plan['branch']:
        raise ValueError('Commit the freeze and keep the personal branch clean before execution')
    verify_sources(plan['source_hashes'])
    if runtime() != plan['runtime']: raise ValueError('Frozen Python runtime changed')
    verify_bundle(ROOT / plan['bundle'])
    reference = ROOT / plan['reference']
    if digest(reference) != plan['choices']['reference_sha256']: raise ValueError('Reference identity changed')
    write_new(ATTEMPT, dict(state='started', plan_sha256=digest(RUN / 'plan.json'),
                            execution_revision=git('rev-parse', 'HEAD'), started_at=timestamp()))
    ATTEMPT.chmod(0o600)
    try:
        with (RUN / 'feature_worker.log').open('x') as log:
            subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/collect_guardtel_final.py'),
                            '--plan', str(RUN / 'plan.json'), '--out', str(RUN / 'synthetic.json')],
                           cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=900)
        synthetic = read_json(RUN / 'synthetic.json'); c = plan['choices']
        if (synthetic['role'] != 'final' or synthetic['inference_seeds'] != c['inference_seeds']
                or synthetic['rows_per_seed'] != c['rows_per_seed'] or synthetic['reference_rows'] != c['reference_rows']
                or not synthetic['fresh_primary_inference'] or not synthetic['feature_read_guard']
                or synthetic['workload_sha256'] != c['suite_sha256']
                or synthetic['bundle_artifact_version'] != c['bundle_artifact_version']):
            raise ValueError('Wrong final synthetic feature contract')
        verify_sources(plan['source_hashes'])
        write_new(RUN / 'decision_seal.json', dict(final_labels_read=False,
                  sha256={name: digest(RUN / name) for name in ('plan.json', 'synthetic.json')}))
        (RUN / 'decision_seal.json').chmod(0o600)
        print('All final synthetic decisions sealed; computing the offline reference labels once.', flush=True)
        from guardtel.offline_oracle import read_reference, labels
        queries = load_final_queries(ROOT / plan['queries'])
        rows, identity = read_reference(reference)
        if len(rows) != c['reference_rows'] or identity != c['reference_sha256']:
            raise ValueError('Final oracle returned the wrong archive identity/size')
        truth = dict(role='final', reference_rows=len(rows), reference_sha256=identity,
                     workload_sha256=c['suite_sha256'], labels=labels(rows, queries))
        write_new(RUN / 'final_truth.json', truth); (RUN / 'final_truth.json').chmod(0o600)
        report = score_sets(queries, synthetic, truth)
        report.update(scope=c['scope'], phase='final', final_queries_evaluated=True, query_count=96,
                      threshold_refitting=False, privacy_guarantee_claimed=False,
                      primary_training_seed=42, auxiliary_training_seeds=[43,44],
                      training_seed_repetition=False, fresh_primary_inference=True, auxiliary_fresh_inference=False,
                      bundle_artifact_version=c['bundle_artifact_version'], inference_seeds=c['inference_seeds'],
                      rows_per_seed=c['rows_per_seed'], plan_sha256=digest(RUN / 'plan.json'),
                      decision_seal_sha256=digest(RUN / 'decision_seal.json'), completed_at=timestamp())
        verify_sources(plan['source_hashes'])
        for name, sha in read_json(RUN / 'decision_seal.json')['sha256'].items():
            if digest(RUN / name) != sha: raise ValueError('Sealed final decision drift')
        write_new(RUN / 'results.json', report)
        write_new(RUN / 'completed.json', dict(state='completed', completed_at=report['completed_at']))
        for path in RUN.iterdir(): path.chmod(0o600)
        write_new(RUN / 'seal.json', dict(sha256={p.name: digest(p) for p in RUN.iterdir() if p.is_file()}))
        (RUN / 'seal.json').chmod(0o600)
        write_new(COMPLETION, dict(study=c['study'], status='completed_final_do_not_rerun',
                  final_queries_evaluated=True, query_count=96, suite_sha256=c['suite_sha256'],
                  plan_sha256=report['plan_sha256'], result_seal_sha256=digest(RUN / 'seal.json'),
                  completed_at=report['completed_at']))
        print('The one final attempt is complete and sealed. Export reports from stored metrics only.', flush=True)
    except BaseException as exc:
        if not (RUN / 'completed.json').exists() and not (RUN / 'failed.json').exists():
            write_new(RUN / 'failed.json', dict(state='failed_or_interrupted_do_not_restart',
                                               exception_type=type(exc).__name__, recorded_at=timestamp()))
            (RUN / 'failed.json').chmod(0o600)
        raise


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('action', choices=('freeze', 'execute'))
    if p.parse_args().action == 'freeze': freeze()
    else: execute()
