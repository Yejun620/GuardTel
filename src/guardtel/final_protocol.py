"""Frozen final definitions and synthetic-only answer sets; no oracle inputs."""
import json
import math
from pathlib import Path

from guardtel.gate_features import validate_feature
from guardtel.gating import decide, ranking
from guardtel.query_spec import canonical
from guardtel.saved_zero_consensus import RULE, decide_consensus, index_auxiliary
from guardtel.zero_support_gate import BASE_KEY, BASE_POLICY, decide_zero_support

FINAL_SUITE_SHA = '5b61f84e8e708395482a04a1603590d7b645d306a7673fcf4ebc1628af8f8941'
TARGETS = (.25, .5, .75, .9, 1.0)
FINAL_SEEDS = (2104729, 2130363, 2155921, 2181081, 2206369)


def validate_choices(config):
    if (config['version'] != 1 or config['study'] != 'guardtel_consensus_96_final_v1'
            or config['suite_sha256'] != FINAL_SUITE_SHA or config['query_count'] != 96
            or config['reference_rows'] != 20000 or config['rows_per_seed'] != 4096
            or config['rule'] != RULE or config['support_bins'] != ['0', '1-9', '10-99', '100+']
            or config['inference_seeds'] != list(FINAL_SEEDS)
            or config['base_policy'] != BASE_POLICY
            or config['coverage_targets'] != list(TARGETS)
            or config['minimum_candidate_coverage'] != .5
            or config['serious_error_threshold'] != .5 or config['stabilized_error_floor'] != 1
            or config['primary_training_seed'] != 42 or config['auxiliary_training_seeds'] != [43, 44]
            or config['privacy_guarantee_claimed'] is not False
            or config['training_seed_repetition'] is not False or config['reruns_allowed'] is not False):
        raise ValueError('Final choices differ from the frozen study')
    return config


def load_final_queries(path):
    import hashlib
    path = Path(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != FINAL_SUITE_SHA:
        raise ValueError('Reserved final query definitions changed')
    payload = json.loads(path.read_text()); qs = payload['queries']
    if (len(qs) != 96 or len({q['id'] for q in qs}) != 96
            or len({canonical(q) for q in qs}) != 96
            or any(sum(q['aggregate']['function'] == fn for q in qs) != n
                   for fn, n in [('count', 48), ('sum', 24), ('mean', 24)])
            or any(sum(len(q['predicates']) == k for q in qs) != 32 for k in (1, 2, 3))):
        raise ValueError('Wrong final workload shape')
    return qs


def answer_sets(queries, features, auxiliary, policies):
    ids = [q['id'] for q in queries]
    f = {row['query_id']: validate_feature(row) for row in features}
    if len(f) != len(features) or len(set(ids)) != len(ids) or set(f) != set(ids):
        raise ValueError('Missing/duplicate final feature identity')
    aux = index_auxiliary(auxiliary, ids)
    if policies.get(BASE_KEY) != BASE_POLICY:
        raise ValueError('Previously selected combined policy changed')
    fixed = {key: (dict(policy=p, answered=[i for i in ids if decide(f[i], p)['answer']])
                   if p is not None else None) for key, p in policies.items()}
    eligible = [i for i in ids if f[i]['defined']]
    matched = []
    for target in TARGETS:
        requested = math.ceil(target * len(ids)); count = min(requested, len(eligible))
        for name in ('support_only', 'variance_only', 'combined'):
            ordered = sorted(eligible, key=lambda i: (ranking(f[i], name, BASE_POLICY), i))
            matched.append(dict(name=name, target_coverage=target, quota_limited=count < requested,
                                requested=requested, answered=ordered[:count]))
    return dict(answer_all=eligible, fixed_policies=fixed,
                consensus=[i for i in ids if decide_consensus(f[i], aux[i])['answer']],
                zero_support_v2=[i for i in ids if decide_zero_support(f[i], BASE_POLICY)['answer']],
                matched_coverage=matched)
