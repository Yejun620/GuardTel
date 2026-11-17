"""Fresh invented archives for a three-point-rule comparison, never real input."""
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
import random

from . import sum_mean_prototype as fixed
from .point_selection import select_point

SEEDS = (2026111711, 2026111712, 2026111713, 2026111714, 2026111715)
SUPPORTS = (0, 2, 25, 250, 2500, 12500, 19999)
MEANS = ('0', '1/2000', '1/50', '1/5', '4/5', '1')
POLICIES = ('midpoint', 'adaptive', 'projected')


def catalogue():
    cases = []
    for support in SUPPORTS:
        for theta in MEANS:
            for shape in ('constant', 'spikes'):
                cases.append(dict(id=f'fresh_{len(cases):03}', support=support, theta=theta, shape=shape, variant='aligned', port=80))
    for variant, port in (('partial_OTHER', 8081), ('unretained_source_port', 80)):
        for support in (2, 250, 12500, 19999):
            cases.append(dict(id=f'fresh_{len(cases):03}', support=support, theta='1/5', shape='constant', variant=variant, port=port))
    return cases


def records(case):
    n = case['support'];values = []
    for cap in fixed.CAPS:
        total = int(n*Fraction(case['theta'])*cap)
        if not n:values.append([])
        elif case['shape'] == 'constant':
            base, extra = divmod(total, n);values.append([base+1]*extra+[base]*(n-extra))
        else:
            full, extra = divmod(total, cap);values.append([cap]*full+([extra] if extra else [])+[0]*(n-full-bool(extra)))
    result = []
    for (b,d), count in Counter(zip(*values)).items():
        row = dict.fromkeys(fixed.FIELDS, 0);row.update(PROTOCOL=47, L4_DST_PORT=case['port'], L4_SRC_PORT=23456, IN_BYTES=b, FLOW_DURATION_MILLISECONDS=d)
        result.append((row, count))
    row = dict.fromkeys(fixed.FIELDS, 0)
    row.update(PROTOCOL=132, L4_DST_PORT=22, L4_SRC_PORT=11111, IN_BYTES=fixed.CAPS[0]//8, FLOW_DURATION_MILLISECONDS=fixed.CAPS[1]//16)
    result.append((row, fixed.N-n))
    return result


def queries(case):
    predicates = [dict(column='PROTOCOL', operator='eq', value=47),
                  dict(column='L4_SRC_PORT' if case['variant']=='unretained_source_port' else 'L4_DST_PORT', operator='eq', value=23456 if case['variant']=='unretained_source_port' else case['port'])]
    result = []
    for target in fixed.TARGETS:
        query = dict(id=case['id']+'_'+target, aggregate=dict(function='sum' if target=='sum_bytes' else 'mean', column='IN_BYTES' if target=='sum_bytes' else 'FLOW_DURATION_MILLISECONDS'), predicates=predicates)
        result.append(dict(id=query['id'], target=target, query=query, public_empty=False))
    if case['id']=='fresh_000':
        for item in result[:2]:
            query = {**item['query'], 'id':'fresh_empty_'+item['target'], 'predicates':[dict(column='PROTOCOL', operator='eq', value=257)]}
            result.append(dict(id=query['id'], target=item['target'], query=query, public_empty=True))
    return result


def decisions(prepared, query, target):
    bounds = fixed.query_bounds(prepared, fixed.membership(query))
    result = {p:fixed.decide(bounds, target, p) for p in ('midpoint', 'adaptive')}
    interval = fixed.truth_interval(bounds, target)
    domain = (bounds['n']*bounds['caps'][0] if target=='sum_bytes' else bounds['caps'][1]) if bounds else 0
    projected = select_point(interval, domain, truth_defined_guaranteed=bounds is not None and (target=='sum_bytes' or bounds['count'][0]>=1))
    result['projected'] = dict(accepted=projected['accepted'], answer=fixed.rational(projected['answer']),
        interval=[fixed.rational(x) for x in interval] if interval is not None else None, reason=projected['reason'])
    return result


def simulate(exact, axis, seed, state_key):
    """The same diagnostic float noise family, with NEW frozen seeds only."""
    if seed not in SEEDS or axis not in fixed.AXES:raise ValueError('Fresh invented design only')
    rng = random.Random(int.from_bytes(hashlib.sha256(json.dumps([seed,axis,state_key],separators=(',',':')).encode()).digest(),'big'))
    vectors = [];inside = True
    for vector, radius in zip(exact, fixed.AXES[axis]):
        scale = radius//19;noisy = []
        for truth in vector:
            a = (rng.getrandbits(52)+0.5)/2**52;b = (rng.getrandbits(52)+0.5)/2**52
            z = math.floor(-scale*math.log(a))-math.floor(-scale*math.log(b))
            value = min(2**63-1,max(-2**63,truth+z));noisy.append(value);inside &= abs(value-truth)<=radius
        vectors.append(noisy)
    return vectors, bool(inside)


def sample_errors(entries, labels, ids, policy):
    total = Fraction(0);serious = 0
    for qid in ids:
        truth = labels[qid];d = entries[qid]['policies'][policy]
        if truth is None:serious += 1;continue
        error = abs(fixed.fraction(d['answer'])-truth);total += error
        serious += error > Fraction(1,2)*max(truth,1)
    return total, serious


def practical_check(entries, labels, core_ids):
    """Exact preregistered checks on identical answer sets, no float thresholds."""
    adaptive = {q for q in core_ids if entries[q]['policies']['adaptive']['accepted']}
    projected = {q for q in core_ids if entries[q]['policies']['projected']['accepted']}
    midpoint = {q for q in core_ids if entries[q]['policies']['midpoint']['accepted']}
    if adaptive != projected or not midpoint<=projected:raise ValueError('Acceptance invariant failed')
    for q in midpoint:
        if entries[q]['policies']['midpoint']['answer'] != entries[q]['policies']['projected']['answer']:
            raise ValueError('Certified midpoint changed')
    defined_matched = {q for q in adaptive if labels[q] is not None}
    new = defined_matched-midpoint
    a, bad_a = sample_errors(entries, labels, adaptive, 'adaptive')
    p, bad_p = sample_errors(entries, labels, projected, 'projected')
    extra_a, _ = sample_errors(entries, labels, new, 'adaptive');extra_p, _ = sample_errors(entries, labels, new, 'projected')
    reduction = bool(defined_matched and a>0 and 5*p<=4*a)
    extra_ok = bool(new and extra_p<=extra_a)
    reliability = bool(adaptive and bad_p<=bad_a and 20*bad_p<=len(projected))
    return dict(matched_answer_count=len(defined_matched), all_adaptive_answers=len(adaptive), midpoint_answer_count=len(midpoint), additional_answer_count=len(new),
        adaptive_sum_absolute_error=fixed.rational(a), projected_sum_absolute_error=fixed.rational(p),
        mae_reduction_fraction=fixed.rational((a-p)/a) if a else None,
        additional_adaptive_sum_absolute_error=fixed.rational(extra_a), additional_projected_sum_absolute_error=fixed.rational(extra_p),
        at_least_twenty_percent_mae_reduction=reduction, additional_subset_not_worse=extra_ok,
        reliability_condition_passed=reliability, adaptive_serious=bad_a, projected_serious=bad_p,
        practical_criterion_passed=reduction and extra_ok and reliability)
