"""Prospective real-benchmark design and exact public-noisy-state baseline.

No record reader, noise sampler, reference scorer or execution controller.
Frozen synthetic/real evaluations are neither imported as data nor executed.
"""
from fractions import Fraction as F
import hashlib
import itertools
import json

from .query_spec import canonical
from .retained_evidence import PORTS
from .point_selection import select_point
from . import sum_mean_prototype as fixed

SALT = 'ton-sum-mean-design-v1/20261117'
PROTOCOLS = (0, 1, 2, 6, 17, 41, 47, 50, 51, 58, 89, 103, 112, 132, 255)
OTHER_PORTS = (1, 7, 19, 23, 81, 137, 138, 139, 161, 389, 465, 587, 993, 995, 3306, 5432, 8081, 8443, 9999, 27017)
SOURCE_PORTS = (0, 20, 22, 53, 80, 443, 1024, 3389, 8080, 12345, 40000, 49152, 50000, 65535)
RANGES = (16, 64, 128, 256, 512, 2048, 8192, 16384, 32768)
TARGETS = (('sum_bytes', 'sum', 'IN_BYTES'), ('mean_duration', 'mean', 'FLOW_DURATION_MILLISECONDS'))


def predicate_key(query):
    return json.dumps(json.loads(canonical(query))['predicates'], sort_keys=True, separators=(',', ':'))


def query_objects(value):
    if isinstance(value, dict):
        if {'id', 'aggregate', 'predicates'} <= set(value):
            q = {k: value[k] for k in ('id', 'aggregate', 'predicates')}
            canonical(q)
            yield q
        for v in value.values():
            yield from query_objects(v)
    elif isinstance(value, list):
        for v in value:
            yield from query_objects(v)


def public_workload(excluded):
    used = {predicate_key(q) for q in excluded}
    result = []
    def pool(column, operators, values, protocol_ops=('eq', 'ne')):
        return [dict(id='candidate', aggregate=dict(function='sum', column='IN_BYTES'), predicates=[
            dict(column='PROTOCOL', operator=po, value=p), dict(column=column, operator=op, value=v)])
            for p, po, op, v in itertools.product(PROTOCOLS, protocol_ops, operators, values)]
    groups = [
        ('aligned', 'protocol_eq', pool('L4_DST_PORT', ('eq', 'ne'), PORTS, ('eq',))),
        ('aligned', 'protocol_ne', pool('L4_DST_PORT', ('eq', 'ne'), PORTS, ('ne',))),
        ('partial_other', 'port_equality', pool('L4_DST_PORT', ('eq', 'ne'), OTHER_PORTS)),
        ('partial_other', 'port_range', pool('L4_DST_PORT', ('lt', 'ge'), RANGES)),
        ('unretained_src', 'source_equality', pool('L4_SRC_PORT', ('eq', 'ne'), SOURCE_PORTS)),
        ('unretained_src', 'source_range', pool('L4_SRC_PORT', ('lt', 'ge'), RANGES)),
    ]
    for section, subgroup, candidates in groups:
        ranked = sorted(candidates, key=lambda q: (hashlib.sha256((SALT + predicate_key(q)).encode()).hexdigest(), predicate_key(q)))
        picked = 0
        for q in ranked:
            key = predicate_key(q)
            if key in used:
                continue
            used.add(key)
            picked += 1
            for target, fn, column in TARGETS:
                qid = f'ton_sm_{section}_{subgroup}_{picked:02}_{target}'
                query = dict(q, id=qid, aggregate=dict(function=fn, column=column))
                result.append(dict(id=qid, target=target, slice=section, subgroup=subgroup, query=query))
            if picked == 30:
                break
        if picked != 30:
            raise ValueError('Insufficient unused predicate definitions')
    return result


def reserve_positions(previous, total=16940496, n=20000):
    if (type(total) is not int or type(n) is not int or not 0 < n <= total
            or any(type(p) is not int or not 0 <= p < total for p in previous)
            or len(set(previous)) != len(previous)):
        raise ValueError('Fixed unique in-range source positions required')
    blocked = set(previous)
    result = []
    for p in range(total):
        if p not in blocked:
            result.append(p)
            if len(result) == n:
                return result
    raise ValueError('Insufficient disjoint positions')


def consistent_wls(vectors, n, caps, scales):
    """Unique weighted-L2 projection onto c>=0, sum(c)=N, 0<=s_j<=cap_j*c.

    Exact rational event sweep for the common count multiplier. No fitted weight,
    iterative tolerance, query-specific optimization or data-dependent tuning.
    Returns projected vectors and the half-objective Lagrange multiplier.
    """
    if (type(n) is not int or n <= 0 or len(vectors) != 3 or not vectors[0]
            or any(len(v) != len(vectors[0]) for v in vectors)
            or any(type(x) is not int or not -2**63 <= x < 2**63 for v in vectors for x in v)
            or len(caps) != 2 or len(scales) != 3
            or any(type(x) is not int or x <= 0 for x in (*caps, *scales))):
        raise ValueError('Exact public parameters and signed-i64 noisy vectors required')
    weights = [F(1, s*s) for s in scales]
    cells = []
    events = {}
    def event(level, slope, intercept):
        old = events.get(level, (F(0), F(0)))
        events[level] = (old[0] + slope, old[1] + intercept)
    for values in zip(*vectors):
        terms = [(F(values[j+1], cap), weights[j+1]*cap*cap, weights[j+1]*cap*values[j+1])
                 for j, cap in enumerate(caps) if values[j+1] > 0]
        terms.sort()
        a = weights[0] + sum((t[1] for t in terms), F(0))
        b = weights[0]*values[0] + sum((t[2] for t in terms), F(0))
        cells.append((a, b, terms))
        event(b, 1/a, b/a)
        for threshold in sorted({t[0] for t in terms}):
            level = b-a*threshold
            a2 = a-sum((t[1] for t in terms if t[0] == threshold), F(0))
            b2 = b-sum((t[2] for t in terms if t[0] == threshold), F(0))
            event(level, 1/a2-1/a, b2/a2-b/a)
            a, b = a2, b2
    slope = intercept = F(0)
    levels = sorted(events, reverse=True)
    multiplier = None
    for i, level in enumerate(levels):
        ds, di = events[level]
        slope += ds
        intercept += di
        candidate = (intercept-n)/slope
        if candidate <= level and (i+1 == len(levels) or candidate >= levels[i+1]):
            multiplier = candidate
            break
    if multiplier is None:
        raise ValueError('No exact projection multiplier')
    counts = []
    for a, b, terms in cells:
        count = max(F(0), (b-multiplier)/a)
        for threshold in sorted({t[0] for t in terms}):
            if count <= threshold:
                break
            a -= sum((t[1] for t in terms if t[0] == threshold), F(0))
            b -= sum((t[2] for t in terms if t[0] == threshold), F(0))
            count = max(F(0), (b-multiplier)/a)
        counts.append(count)
    if sum(counts) != n:
        raise ValueError('Exact count consistency failed')
    sums = [[min(max(F(z), 0), cap*c) for z, c in zip(vector, counts)] for vector, cap in zip(vectors[1:], caps)]
    return [counts, *sums], multiplier


def consistent_decision(projected_vectors, prepared, query, target):
    membership = fixed.membership(query)
    bounds = fixed.query_bounds(prepared, membership)
    interval = fixed.truth_interval(bounds, target)
    maximum = (bounds['n']*bounds['caps'][0] if target == 'sum_bytes' else bounds['caps'][1]) if bounds else 0
    cert = select_point(interval, maximum, truth_defined_guaranteed=bounds is not None and (target == 'sum_bytes' or bounds['count'][0] >= 1))
    if not cert['accepted']:
        return dict(accepted=False, answer=None)
    point = sum(interval)/2  # Partial membership has no identified plug-in point.
    if all(s in (0, 2) for s in membership):
        totals = [sum((v for v, s in zip(vector, membership) if s == 2), F(0)) for vector in projected_vectors]
        if target == 'sum_bytes':
            point = totals[1]
        elif totals[0] > 0:
            point = totals[2]/totals[0]
    lo, hi = cert['allowable']
    return dict(accepted=True, answer=fixed.rational(min(max(point, lo), hi)))
