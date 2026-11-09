"""Label-free ranking and operating points for the fixed development experiment."""
import math

from .gate_features import validate_feature
from .gating import ranking
from .query_spec import canonical
from .reliability_score import FUNCTIONS, decide_score, score
from .saved_zero_consensus import decide_consensus, index_auxiliary

METHODS = ('per_aggregate', 'pooled', 'support_only', 'variance_only', 'consensus_priority')


def indexed(queries, features, auxiliary):
    f = {r['query_id']: validate_feature(r) for r in features}
    ids = {q['id'] for q in queries}
    if len(ids) != len(queries) or len(f) != len(features) or set(f) != ids:
        raise ValueError('Incomplete or duplicate development features')
    return f, index_auxiliary(auxiliary, ids)


def thresholds_from_calibration(queries, features, auxiliary, models, target):
    f, aux = indexed(queries, features, auxiliary)
    result = {}
    for mode, model in models.items():
        thresholds = {}
        for fn in FUNCTIONS:
            group = [q for q in queries if q['aggregate']['function'] == fn]
            values = sorted(score(q, f[q['id']], aux[q['id']], model)
                            for q in group if f[q['id']]['defined'])
            if not values:
                raise ValueError('No defined calibration estimate for an aggregate')
            quota = min(math.ceil(target * len(group)), len(values))
            thresholds[fn] = values[quota - 1]
        result[mode] = thresholds
    return result


def freeze_role(queries, features, auxiliary, models, thresholds, targets):
    f, aux = indexed(queries, features, auxiliary)
    eligible = [q for q in queries if f[q['id']]['defined']]
    consensus = {q['id'] for q in queries if decide_consensus(f[q['id']], aux[q['id']])['answer']}
    scores = {mode: {q['id']: score(q, f[q['id']], aux[q['id']], model) for q in queries}
              for mode, model in models.items()}

    def key(q, method):
        i = q['id']
        if method in models:
            return (scores[method][i],)
        if method in ('support_only', 'variance_only'):
            return (ranking(f[i], method),)
        return (int(i not in consensus), ranking(f[i], 'variance_only'), -f[i]['support_min'])

    def quota_comparison(quotas):
        sets, ties = {}, {}
        for method in METHODS:
            answer_ids, boundary = [], {}
            for fn in FUNCTIONS:
                group = [q for q in eligible if q['aggregate']['function'] == fn]
                ordered = sorted(group, key=lambda q: (key(q, method), canonical(q)))
                count = quotas[fn]
                if not 0 <= count <= len(ordered):
                    raise ValueError('Infeasible aggregate quota')
                answer_ids.extend(q['id'] for q in ordered[:count])
                boundary[fn] = (sum(key(q, method) == key(ordered[count-1], method) for q in ordered)
                                if count else 0)
            sets[method] = sorted(answer_ids)
            ties[method] = boundary
        return dict(quotas=quotas, answer_sets=sets, boundary_tie_group_sizes=ties)

    consensus_quotas = {fn: sum(q['id'] in consensus and q['aggregate']['function'] == fn for q in queries)
                        for fn in FUNCTIONS}
    primary = quota_comparison(consensus_quotas)
    primary['answer_sets']['exact_consensus'] = sorted(consensus)
    secondary = []
    for target in targets:
        requested = {fn: math.ceil(target * sum(q['aggregate']['function'] == fn for q in queries)) for fn in FUNCTIONS}
        quotas = {fn: min(requested[fn], sum(q['aggregate']['function'] == fn for q in eligible)) for fn in FUNCTIONS}
        secondary.append(dict(target=target, requested_quotas=requested,
                              quota_limited=quotas != requested, **quota_comparison(quotas)))
    fixed = {}
    for mode, model in models.items():
        fixed[mode] = sorted(q['id'] for q in queries
                             if decide_score(q, f[q['id']], aux[q['id']], model, thresholds[mode])['answer'])
    return dict(scores=scores, primary=primary, secondary=secondary, fixed_threshold_sets=fixed)
