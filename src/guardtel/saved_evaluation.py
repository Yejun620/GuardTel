"""Evaluate frozen synthetic outputs against inspected development answers.

This module is an offline evaluator. Its truth inputs must never be passed to
serving or a risk gate. It neither trains nor performs fresh VAE inference.
"""
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics

from .team_demo import execute_query


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _artifact(directory, filename):
    path = (directory / filename).resolve()
    if not path.is_relative_to(directory):
        raise ValueError('Evaluation artifact must remain inside its bundle.')
    return path


def evaluate_bundle(directory, workload_path):
    """Read only the supplied saved-output bundle and development workload."""
    directory = Path(directory).resolve()
    manifest = json.loads((directory / 'manifest.json').read_text())
    if manifest.get('mode') != 'saved_output_evaluation':
        raise ValueError('A saved-output evaluation manifest is required.')
    reference_rows = manifest['reference_rows']
    if type(reference_rows) is not int or reference_rows <= 0:
        raise ValueError('reference_rows must be a positive integer.')
    truth_path = _artifact(directory, manifest['truth_file'])
    if _digest(truth_path) != manifest['truth_sha256']:
        raise ValueError('Development truth checksum mismatch.')
    truth = json.loads(truth_path.read_text())
    if truth['reference_rows'] != reference_rows:
        raise ValueError('Reference row counts disagree.')
    workload_path = Path(workload_path)
    if manifest.get('workload_sha256') and _digest(workload_path) != manifest['workload_sha256']:
        raise ValueError('Development workload checksum mismatch; new queries require matching oracle answers.')
    workload = json.loads(workload_path.read_text())
    primary = truth['primary_score_queries']
    if not primary or len(primary) != len(set(primary)):
        raise ValueError('Primary development query IDs must be nonempty and unique.')
    if primary != workload['primary_score_queries']:
        raise ValueError('Primary development query identities disagree.')
    queries = {q['id']: q for q in workload['queries']}
    if len(queries) != len(workload['queries']) or any(q not in queries for q in primary):
        raise ValueError('Missing or duplicate development query identity.')
    for query_id in primary:
        value = truth['answers'][query_id]
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            raise ValueError('This frozen relative-error score requires positive finite primary truths.')

    reports = []
    run_ids = set()
    for run in manifest['runs']:
        if run['id'] in run_ids:
            raise ValueError('Duplicate saved run identity.')
        run_ids.add(run['id'])
        source = _artifact(directory, run['file'])
        if _digest(source) != run['sha256']:
            raise ValueError('Saved synthetic output checksum mismatch: ' + run['id'])
        with source.open(newline='') as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != manifest['columns']:
                raise ValueError('Saved synthetic output schema mismatch: ' + run['id'])
            rows = []
            for row in reader:
                if None in row or any(v is None for v in row.values()):
                    raise ValueError('Malformed synthetic CSV row: ' + run['id'])
                converted = {k: int(v) for k, v in row.items()}
                if any(v < 0 for v in converted.values()):
                    raise ValueError('Negative value in synthetic CSV: ' + run['id'])
                rows.append(converted)
        if type(run['rows']) is not int or not rows or len(rows) != run['rows']:
            raise ValueError('Saved synthetic output row count mismatch: ' + run['id'])
        metrics = []
        for query_id in primary:
            answer = execute_query(rows, queries[query_id], reference_rows)
            target = truth['answers'][query_id]
            if not answer['defined']:
                raise ValueError('Undefined primary query estimate: ' + query_id)
            error = abs(answer['estimate'] - target)
            metrics.append(dict(query_id=query_id, truth=target, estimate=answer['estimate'],
                                absolute_error=error, relative_error=error / abs(target),
                                synthetic_support=answer['synthetic_support']))
        reports.append(dict(id=run['id'], group=run['group'], seed=run['seed'], epochs=run['epochs'],
                            rows=len(rows), source_sha256=run['sha256'],
                            mean_relative_error=statistics.mean(m['relative_error'] for m in metrics),
                            query_metrics=metrics))
    if not reports:
        raise ValueError('Evaluation bundle has no saved outputs.')
    groups = {}
    for report in reports:
        groups.setdefault(report['group'], []).append(report)
    aggregate = {
        name: dict(runs=len(members), seeds=[r['seed'] for r in members],
                   mean_error=statistics.mean(r['mean_relative_error'] for r in members),
                   sample_std_error=(statistics.stdev(r['mean_relative_error'] for r in members)
                                     if len(members) > 1 else None))
        for name, members in groups.items()
    }
    return dict(mode='saved_output_evaluation', offline_truth_used=True,
                fresh_vae_inference=False, new_training_performed=False,
                final_queries_evaluated=False, privacy_guarantee_claimed=False,
                reference_rows=reference_rows, primary_score_queries=primary,
                runs=reports, groups=aggregate,
                scope='Previously inspected development queries on saved model outputs; truth is offline-only. '
                      'Different experimental groups do not isolate the effects of DP, architecture or epochs.')
