"""One fixed-policy, known-query diagnostic on source rows outside training."""
import argparse
import importlib.util
import json
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.calibration_workload import digest
from guardtel.calibration import metrics
from guardtel.cutoff_workload import load
from guardtel.offline_oracle import labels
from guardtel.record_transfer import (load_source_indices, reserve_indices,
    read_projected_reference, require_absent, seal_files, verify_seal, write_private_new)

DIRECTORY = ROOT / 'configs/evaluation/mean_record_transfer_v1'
OUT = ROOT / 'runs/guardtel_calibration/mean_record_transfer_v1'
ATTEMPT = OUT.with_suffix('.attempt.json')
PUBLIC = ROOT / 'docs/results/mean_record_transfer_v1'
REPORT = ROOT / 'docs/MEAN_RECORD_TRANSFER_RESULTS.md'
SEAL_NAMES = ('plan.json', 'reserved_source_indices.json', 'cached_predictions.json', 'parameters.json')


def read(path):
    return json.loads(Path(path).read_text())


def check_hashes(hashes):
    for name, expected in hashes.items():
        if digest(ROOT / name) != expected:
            raise ValueError('Frozen record-transfer input drift: ' + name)


def cached_predictions(study):
    """Verify the existing feature-only seal chain; never open old oracle labels."""
    spec = importlib.util.spec_from_file_location('sealed_cutoff_reader', ROOT / 'scripts/run_cutoff_transfer.py')
    prior = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    _, old_rule, queries, _ = load(enforce_exclusions=True)
    run = ROOT / study['cached_run']
    prior.verify_bindings(read(run / 'plan.json'))
    payload = prior.read_sealed(run, queries, read(ROOT / 'configs/evaluation/mean_cutoff_v1/study.json'), old_rule)
    params = read(run / 'parameters.json')
    if params['fixed_model_sha256'] != study['fixed_model_sha256']:
        raise ValueError('Wrong fixed score model')
    if params['new_rule']['cutoff']['value'] != study['fixed_cutoff']:
        raise ValueError('Wrong fixed cutoff')
    if {k: len(v) for k, v in payload['frozen']['fixed_sets'].items()} != study['fixed_answer_counts']:
        raise ValueError('Existing answer sets changed')
    return queries['cutoff_test'], payload, params


def evaluate(queries, payload, truth, reference_rows):
    result = {}
    defined = payload['frozen']['defined_estimates']
    for name, ids in payload['frozen']['fixed_sets'].items():
        m = metrics(queries, payload['features'], truth, ids, reference_rows)
        m['within_tolerance'] = m['answered'] - m['serious_answered']
        m['coverage_among_defined_estimates'] = len(ids) / defined if defined else None
        result[name] = m
    return result


def render(summary):
    lines = ['# Fixed MEAN policy: record-disjoint transfer results', '',
        'A one-shot development diagnostic on a different sample of the same source. '
        'The previously inspected 180 queries, synthetic estimates, model, cutoff and decisions are unchanged.', '',
        '| Fixed rule | Answers /180 | Serious errors | Within tolerance | Answered undefined truth | MEAN MAE (ms) |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name, m in summary['operating_points'].items():
        mae = m['mae_by_aggregate']['mean']
        lines.append(f"| {name} | {m['answered']} | {m['serious_answered']} | {m['within_tolerance']} | {m['answered_undefined_truth']} | {'undefined' if mae is None else f'{mae:,.2f}'} |")
    p = summary['reference_provenance']
    lines += ['', '## What this measures', '',
        'The generator was trained on the original 20,000-row archive. This comparison asks '
        'whether its existing predictions transfer to a different 20,000-row sample; it does not '
        'correct answers for the original archive. MEAN remains in milliseconds with no archive-size rescaling. '
        'Coverage is fixed by the cached decisions, so this study can change only measured error and usefulness.', '',
        'Serious error means absolute error / max(abs(truth), 1) > 0.5, including any answer '
        'whose new reference truth is undefined. Within tolerance does not mean exact correctness. '
        'All 180 queries remain in the coverage denominator; undefined truths are not silently dropped.', '',
        '## Reservation and limits', '',
        'The cohort was selected uniformly using a fixed seed over source row IDs, excluding the '
        '20,000 training IDs. No query support, feature value or outcome selected or replaced a row. '
        'The complete source checksum, row count, schema and original training projection were verified. '
        'Source-ID overlap is zero. Content overlap, if any, is reported without filtering:', '',
        '```json', json.dumps(p, indent=2), '```', '',
        'The source was globally profiled earlier; queries and the earlier study outcome were already inspected. '
        'This is known-query, same-source, record-disjoint transfer development, not an unseen-dataset test, '
        'independent trials, chronological holdout, fresh final, statistical significance claim or privacy guarantee. '
        'Other historical explorations may have used some nonpilot rows. Distinct source IDs do not guarantee '
        'distinct values, users, hosts or independent traffic.', '',
        '## Freeze and stopping', '',
        f"Source revision: `{summary['source_revision']}`. Decision seal: `{summary['decision_seal_sha256']}`.", '',
        'The source, sampling rule and cached decisions were bound before cohort values were parsed. '
        'The original training projection was reconstructed and matched to its pinned checksum. '
        'The oracle was computed once after the new decision seal. No inference, fitting, cutoff changes, '
        'API promotion, submission replacement or scored-final execution occurred. Preserve this result '
        'and its permanent attempt marker without rerunning or tuning it.', '',
        '[Protocol](MEAN_RECORD_TRANSFER_PROTOCOL.md) · [Data audit](MEAN_RECORD_TRANSFER_DATA_AUDIT.md) · '
        '[Aggregate evidence](results/mean_record_transfer_v1/summary.json)', '']
    return '\n'.join(lines)


def run():
    # Refuse scientific repetition before any source, prediction or record reads.
    require_absent((OUT, ATTEMPT, PUBLIC, REPORT))
    if subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT).strip():
        raise ValueError('Commit the separate record-transfer study before execution')
    study = read(DIRECTORY / 'study.json')
    check_hashes(study['frozen_inputs'])
    training_ids = load_source_indices(ROOT / study['training_indices'],
        study['training_indices_sha256'], study['training_rows'])
    indices = reserve_indices(study['source_rows'], training_ids, study['reference_rows'], study['reservation_seed'])
    import hashlib
    index_sha = hashlib.sha256(json.dumps(indices, separators=(',', ':')).encode()).hexdigest()
    if index_sha != study['reserved_indices_sha256']:
        raise ValueError('Reserved source index identity changed')
    queries, payload, params = cached_predictions(study)
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    plan = dict(source_revision=revision, study_sha256=digest(DIRECTORY / 'study.json'),
        source_hashes=study['frozen_inputs'], runtime=dict(python=sys.version, platform=platform.platform()),
        source_csv_sha256=study['source_sha256'], reserved_indices_sha256=index_sha,
        fixed_model_sha256=study['fixed_model_sha256'], fixed_cutoff=study['fixed_cutoff'],
        scope=study['scope'], final_queries_evaluated=False)
    write_private_new(ATTEMPT, dict(status='started_do_not_repeat', source_revision=revision))
    OUT.mkdir(mode=0o700)
    write_private_new(OUT / 'plan.json', plan)
    write_private_new(OUT / 'reserved_source_indices.json', dict(source_indices=indices, training_indices=training_ids))
    write_private_new(OUT / 'cached_predictions.json', payload)
    write_private_new(OUT / 'parameters.json', params)
    seal = seal_files(OUT, SEAL_NAMES, 'reference_opened')
    write_private_new(OUT / 'decision_seal.json', seal)
    verify_seal(OUT, seal, SEAL_NAMES, 'reference_opened')
    check_hashes(study['frozen_inputs'])
    print('Cached decisions sealed; opening reserved nontraining records once.', flush=True)
    rows, provenance = read_projected_reference(ROOT / study['source_csv'], indices,
        expected_sha256=study['source_sha256'], expected_total_rows=study['source_rows'],
        expected_columns=study['source_columns'], training_indices=training_ids,
        expected_training_selected_sha256=study['training_selected_sha256'])
    truth = labels(rows, queries)
    write_private_new(OUT / 'record_transfer_truth.json', dict(reference_rows=len(rows), labels=truth))
    points = evaluate(queries, payload, truth, len(rows))
    verify_seal(OUT, read(OUT / 'decision_seal.json'), SEAL_NAMES, 'reference_opened')
    check_hashes(study['frozen_inputs'])
    if digest(DIRECTORY / 'study.json') != plan['study_sha256']:
        raise ValueError('Study configuration changed during execution')
    summary = dict(scope=study['scope'], source_revision=revision,
        fixed_model_sha256=study['fixed_model_sha256'], fixed_cutoff=study['fixed_cutoff'],
        decisions_unchanged=True, inference_rerun=False, reference_rows=len(rows),
        reference_provenance=provenance, reserved_indices_sha256=index_sha,
        operating_points=points, decision_seal_sha256=digest(OUT / 'decision_seal.json'),
        final_queries_evaluated=False, api_promoted=False, privacy_guarantee_claimed=False,
        study_sha256=plan['study_sha256'], source_hashes=plan['source_hashes'], runtime=plan['runtime'])
    write_private_new(OUT / 'comparison.json', summary)
    write_private_new(OUT / 'completed.json', dict(status='completed_development_do_not_repeat'))
    write_private_new(OUT / 'seal.json', seal_files(OUT,
        tuple(sorted(p.name for p in OUT.iterdir() if p.is_file())), 'further_execution_allowed'))
    PUBLIC.mkdir(parents=True)
    with REPORT.open('x') as stream:
        stream.write(render(summary))
    public = dict(summary, run_seal_sha256=digest(OUT / 'seal.json'),
        report_sha256=digest(REPORT))
    # Public output contains aggregate statistics and hashes, never rows/IDs/truths.
    with (PUBLIC / 'summary.json').open('x') as stream:
        json.dump(public, stream, indent=2, allow_nan=False)
        stream.write('\n')
    print('Record-disjoint same-source transfer completed once; prior studies unchanged.', flush=True)


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    run()
