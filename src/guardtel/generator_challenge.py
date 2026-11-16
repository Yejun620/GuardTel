"""Fixed public workload and policies for a generator/evidence falsification study."""
import math
import random
import statistics

from .query_spec import canonical, validate_query
from .retained_evidence import PORTS, bounds, contradicts
from .mean_policy import decide

SLICES = ('aligned', 'partial', 'unsupported')
AGGREGATES = dict(count=None, sum='IN_BYTES', mean='FLOW_DURATION_MILLISECONDS')
SEEDS = (11104729, 11130363, 11155921, 11181081, 11206369)
ARMS = ('answer_all', 'simple_variance', 'frozen_guardtel', 'summary_veto', 'summary_fallback', 'summary_only')


def workload(excluded, seed=2026111601):
    used = {canonical(q) for q in excluded}
    rng = random.Random(seed)
    result = []
    for section in SLICES:
        for function, column in AGGREGATES.items():
            group = []
            for _ in range(200000):
                protocol = dict(column='PROTOCOL', operator=rng.choice(('eq', 'ne')),
                                value=rng.choice((1, 6, 17, 47, 132)))
                if section == 'aligned':
                    predicates = [protocol, dict(column='L4_DST_PORT',
                        operator=rng.choice(('eq', 'ne')), value=rng.choice(PORTS))]
                elif section == 'partial':
                    predicates = [protocol, dict(column='L4_DST_PORT',
                        operator=rng.choice(('lt', 'ge')), value=2**rng.randrange(1, 16))]
                else:
                    field = rng.choice(('L4_SRC_PORT', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS',
                                        'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS'))
                    predicates = [protocol, dict(column=field, operator=rng.choice(('lt', 'ge')),
                        value=2**rng.randrange(0, 16 if 'PKTS' in field or 'PORT' in field else 30))]
                q = dict(id=f'challenge_{section}_{function}_{len(group)+1:03}',
                    aggregate=dict(function=function, column=column), predicates=predicates)
                key = canonical(q)
                if key in used:
                    continue
                used.add(key)
                group.append(q)
                if len(group) == 40:
                    break
            if len(group) != 40:
                raise ValueError('Insufficient unused public challenge queries')
            result.extend(group)
    return result


def freeze(queries, features, auxiliary, value_features, candidate, baseline_rule, evidence):
    from .value_protocol import indexed
    f, a, v = indexed(queries, features, auxiliary, value_features)
    sets = {name: [] for name in ARMS}
    estimates = {name: {} for name in ARMS}
    intervals = {}
    for q in queries:
        i = q['id']
        interval = bounds(evidence, q)
        intervals[i] = interval
        gate = decide(q, f[i], a[i], v[i], candidate, baseline_rule)['answer']
        veto = contradicts(f[i]['estimate'], interval)
        exact_answer = interval['exact'] and interval['truth_defined'] is True
        accepted = dict(answer_all=f[i]['defined'],
            simple_variance=f[i]['defined'] and f[i]['relative_se'] is not None and f[i]['relative_se'] <= .02,
            frozen_guardtel=gate, summary_veto=gate and not veto,
            summary_fallback=exact_answer or (gate and not veto), summary_only=exact_answer)
        for name, answer in accepted.items():
            value = interval['estimate'] if name == 'summary_only' or (name == 'summary_fallback' and exact_answer) else f[i]['estimate']
            estimates[name][i] = value
            if answer:
                if value is None:
                    raise ValueError('An accepted estimate must be defined')
                sets[name].append(i)
    return dict(sets={name: sorted(ids) for name, ids in sets.items()},
                estimates=estimates, intervals=intervals, offline_oracle_accessed=False)


def metrics(queries, decisions, truth):
    ids = {q['id'] for q in queries}
    indexed = {t['query_id']: t for t in truth}
    if set(indexed) != ids or len(indexed) != len(truth):
        raise ValueError('Complete unique oracle batch required')
    result = {}
    for name, accepted in decisions['sets'].items():
        if len(set(accepted)) != len(accepted) or not set(accepted) <= ids:
            raise ValueError('Wrong accepted query identities')
        errors, serious, undefined, strata = [], 0, 0, {}
        native = {fn: [] for fn in AGGREGATES}
        for q in queries:
            i = q['id']
            fn = q['aggregate']['function']
            section = next((s for s in SLICES if f'_{s}_' in i), 'invented')
            t = indexed[i]
            truth_group = 'truth_undefined' if not t['truth_defined'] else 'truth_zero' if t['truth']==0 else 'truth_nonzero'
            support = t['truth_support']
            support_group = 'support_0' if support==0 else 'support_1_9' if support<10 else 'support_10_99' if support<100 else 'support_100_plus'
            groups = (fn, section, truth_group, support_group)
            for group in groups:
                strata.setdefault(group, dict(total=0, answered=0, serious=0))['total'] += 1
            if i not in accepted:
                continue
            value = decisions['estimates'][name][i]
            if value is None or not math.isfinite(value) or value < 0:
                raise ValueError('Invalid accepted estimate')
            if not t['truth_defined']:
                undefined += 1
                bad = True
            else:
                error = abs(value - t['truth'])
                native[fn].append(error)
                relative = error / max(abs(t['truth']), 1)
                errors.append(relative)
                bad = relative > .5
            serious += int(bad)
            for group in groups:
                strata[group]['answered'] += 1
                strata[group]['serious'] += int(bad)
        result[name] = dict(total_queries=len(queries), answered=len(accepted),
            coverage=len(accepted)/len(queries), serious_answered=serious,
            serious_error_rate=serious/len(accepted) if accepted else None,
            within_tolerance=len(accepted)-serious, answered_undefined_truth=undefined,
            mean_stabilized_relative_error=statistics.mean(errors) if errors else None,
            mae_by_aggregate={fn: statistics.mean(values) if values else None for fn, values in native.items()},
            strata=strata, observed_five_percent_target_met=bool(accepted) and serious/len(accepted)<=.05)
    return result
