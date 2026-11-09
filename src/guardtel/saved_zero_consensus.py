"""Synthetic-only fixed-output support signal; not fresh neural inference."""
import csv
import math
from pathlib import Path

from .calibration_workload import digest
from .gate_features import validate_feature
from .gating import decide
from .query_spec import FIELDS, answer, validate_query, validate_rows
from .zero_support_gate import BASE_POLICY

RULE = 'saved_output_zero_consensus_probe_v1'
SEEDS = ('43', '44')


def validate_auxiliary(feature):
    if set(feature) != {'query_id', 'support_by_training_seed'}:
        raise ValueError('Unexpected auxiliary feature fields; oracle inputs forbidden')
    if not isinstance(feature['query_id'], str) or not feature['query_id']:
        raise ValueError('Missing auxiliary query identity')
    support = feature['support_by_training_seed']
    if (not isinstance(support, dict) or set(support) != set(SEEDS)
            or any(type(v) is not int or not 0 <= v <= 20000 for v in support.values())):
        raise ValueError('Two bounded saved-output support counts required')
    return feature


def decide_consensus(primary, auxiliary):
    validate_feature(primary); validate_auxiliary(auxiliary)
    if primary['query_id'] != auxiliary['query_id']:
        raise ValueError('Primary and auxiliary query identities differ')
    baseline = decide(primary, BASE_POLICY)
    if (baseline['answer'] and primary['support_total'] == 0
            and any(auxiliary['support_by_training_seed'].values())):
        return dict(answer=False, reason='saved_output_support_disagreement')
    return baseline


def index_auxiliary(features, query_ids):
    indexed = {f['query_id']: validate_auxiliary(f) for f in features}
    if len(indexed) != len(features) or set(indexed) != set(query_ids):
        raise ValueError('Missing, duplicate or unknown auxiliary query identity')
    return indexed


def validate_payload(payload, config, config_sha, workload_sha, query_ids):
    if set(payload) != {'role', 'backend', 'fresh_vae_inference', 'feature_read_guard',
                        'final_queries_evaluated', 'config_sha256', 'workload_sha256',
                        'auxiliary_outputs', 'features', 'extra_synthetic_records',
                        'extra_csv_bytes', 'extraction_seconds'}:
        raise ValueError('Unexpected auxiliary payload fields')
    if (payload['role'] != 'calibration' or payload['backend'] != 'saved_synthetic_outputs'
            or payload['fresh_vae_inference'] is not False or payload['feature_read_guard'] is not True
            or payload['final_queries_evaluated'] is not False
            or payload['config_sha256'] != config_sha or payload['workload_sha256'] != workload_sha
            or payload['auxiliary_outputs'] != config['outputs']
            or type(payload['extra_synthetic_records']) is not int
            or payload['extra_synthetic_records'] != 40000
            or type(payload['extra_csv_bytes']) is not int or payload['extra_csv_bytes'] <= 0
            or type(payload['extraction_seconds']) not in (int, float)
            or not math.isfinite(payload['extraction_seconds']) or payload['extraction_seconds'] < 0):
        raise ValueError('Wrong auxiliary source, workload, scope or budget')
    return index_auxiliary(payload['features'], query_ids)


def counts_from_rows(rows, queries):
    validate_rows(rows)
    for query in queries:
        validate_query(query)
    if len({q['id'] for q in queries}) != len(queries):
        raise ValueError('Duplicate auxiliary query ids')
    return {q['id']: answer(rows, q, len(rows))['synthetic_support'] for q in queries}


def collect_saved_support(directory, queries, config):
    """Read only allowlisted generated CSVs, never the bundle's offline manifest/truth."""
    if (set(config) != {'version', 'mode', 'role', 'reference_rows', 'minimum_coverage',
                       'base_policy_key', 'source_training_reference_sha256', 'outputs'}
            or config['version'] != 1 or config['mode'] != 'saved_output_zero_consensus_probe'
            or config['role'] != 'calibration' or config['reference_rows'] != 20000
            or config['minimum_coverage'] != .5 or config['base_policy_key'] != 'combined;target=0.5'):
        raise ValueError('Unexpected fixed probe config')
    outputs = config['outputs']
    if len(outputs) != 2 or [str(o['training_seed']) for o in outputs] != list(SEEDS):
        raise ValueError('Exactly the two recorded auxiliary models required')
    directory = Path(directory).resolve(); by_seed = {}
    for source in outputs:
        if (set(source) != {'training_seed', 'epochs', 'rows', 'file', 'sha256'}
                or source['epochs'] != 200 or source['rows'] != 20000):
            raise ValueError('Wrong saved model budget/config')
        path = (directory / source['file']).resolve()
        if path.parent != directory or path.name != f"native_nonprivate_seed{source['training_seed']}.csv":
            raise ValueError('Output is not an allowlisted nonprivate CSV')
        if digest(path) != source['sha256']:
            raise ValueError('Saved synthetic output drift')
        with path.open(newline='') as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != list(FIELDS):
                raise ValueError('Saved output schema mismatch')
            rows = [{key: int(value) for key, value in row.items()} for row in reader]
        if len(rows) != source['rows']:
            raise ValueError('Saved output row-count mismatch')
        by_seed[str(source['training_seed'])] = counts_from_rows(rows, queries)
    return [validate_auxiliary(dict(query_id=q['id'], support_by_training_seed={
        seed: by_seed[seed][q['id']] for seed in SEEDS})) for q in queries]
