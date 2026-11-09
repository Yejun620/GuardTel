"""Validation extension of the unchanged, synthetic-only consensus decision."""
import math

from .gate_policy import apply_saved_policy
from .saved_zero_consensus import decide_consensus, index_auxiliary
from .zero_support_gate import BASE_KEY, BASE_POLICY


def validate_auxiliary_validation(payload, config, config_sha, workload_sha, query_ids):
    expected = {'role', 'backend', 'fresh_vae_inference', 'feature_read_guard',
                'final_queries_evaluated', 'source_config_sha256', 'workload_sha256',
                'auxiliary_outputs', 'features', 'extra_synthetic_records',
                'extra_csv_bytes', 'extraction_seconds'}
    if set(payload) != expected:
        raise ValueError('Unexpected validation auxiliary fields; oracle inputs forbidden')
    if (payload['role'] != 'validation' or payload['backend'] != 'saved_synthetic_outputs'
            or payload['fresh_vae_inference'] is not False or payload['feature_read_guard'] is not True
            or payload['final_queries_evaluated'] is not False
            or payload['source_config_sha256'] != config_sha
            or payload['workload_sha256'] != workload_sha
            or payload['auxiliary_outputs'] != config['outputs']
            or type(payload['extra_synthetic_records']) is not int
            or payload['extra_synthetic_records'] != 40000
            or type(payload['extra_csv_bytes']) is not int or payload['extra_csv_bytes'] <= 0
            or type(payload['extraction_seconds']) not in (int, float)
            or not math.isfinite(payload['extraction_seconds']) or payload['extraction_seconds'] < 0):
        raise ValueError('Wrong validation source, workload, scope or budget')
    return index_auxiliary(payload['features'], query_ids)


def apply_validation_policy(primary, auxiliary, base_parameters, config, config_sha):
    """No truth inputs; use the exact frozen calibration decision function."""
    if primary['role'] != 'validation':
        raise ValueError('Only development-validation features are admitted')
    if base_parameters['policies'].get(BASE_KEY) != BASE_POLICY:
        raise ValueError('Frozen v1 thresholds changed')
    baseline = apply_saved_policy(primary, base_parameters, name='combined', target=.5)
    aux = validate_auxiliary_validation(auxiliary, config, config_sha, primary['workload_sha256'],
                                        [row['query_id'] for row in primary['features']])
    candidate = []
    for row, original in zip(primary['features'], baseline):
        decision = decide_consensus(row, aux[row['query_id']])
        candidate.append(dict(query_id=original['query_id'], **decision,
                              estimate=original['estimate'] if decision['answer'] else None))
    return dict(role='validation', baseline=baseline, candidate=candidate)
