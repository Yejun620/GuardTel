"""Invented-only SUM/MEAN simulation and exact conservative certificates.

The seeded float simulator is NOT a finite-precision private mechanism.
No record reader, model fitting, private sampler or source-data path exists.
"""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
import hashlib
import json
import math
import random

from .count_privacy_contract import encode_record
from .query_spec import FIELDS, OPS, validate_query
from .retained_evidence import PORTS, CELLS

N = 20000
CAPS = (1048575, 16777215)
TARGETS = ('sum_bytes', 'mean_duration')
POLICIES = ('midpoint', 'adaptive')
SEEDS = (2026111701, 2026111702, 2026111703, 2026111704, 2026111705)
AXES = dict(full=(38, 76*CAPS[0], 76*CAPS[1]), split=(76, 152*CAPS[0], 152*CAPS[1]))


def rational(x):
    if x is None:
        return None
    x = Fraction(x)
    return dict(numerator=x.numerator, denominator=x.denominator)


def fraction(x):
    return Fraction(x['numerator'], x['denominator'])


def region(vectors, n, caps, radii):
    """An outer region only; no projection, truth, support filtering or fitting."""
    if (type(n) is not int or n < 0 or len(vectors) != 3 or len(caps) != 2
            or any(type(v) is not int or v <= 0 for v in caps)
            or len(radii) != 3 or any(type(v) is not int or v < 0 for v in radii)
            or not vectors[0] or any(len(v) != len(vectors[0]) for v in vectors)
            or any(type(x) is not int for vector in vectors for x in vector)):
        raise ValueError('Exact integer bounded state required')
    low = [[max(0, x-r) for x in vector] for vector, r in zip(vectors, radii)]
    high = [[min(n*c, x+r) for x in vector] for vector, r, c in zip(vectors, radii, (1, *caps))]
    for i in range(len(vectors[0])):
        low[0][i] = max(low[0][i], *((low[j][i]+cap-1)//cap for j, cap in enumerate(caps, 1)))
    total_l, total_u = sum(low[0]), sum(high[0])
    for i in range(len(vectors[0])):
        low[0][i] = max(low[0][i], n-total_u+high[0][i])
    # Complement upper bounds use the ORIGINAL lower sum and original lower cell.
    # Recompute after lower tightening; every new lower is a valid constraint.
    total_l = sum(low[0])
    for i in range(len(vectors[0])):
        high[0][i] = min(high[0][i], n-total_l+low[0][i])
        for j, cap in enumerate(caps, 1):
            high[j][i] = min(high[j][i], cap*high[0][i])
    consistent = (sum(low[0]) <= n <= sum(high[0])
                  and all(l <= u for ls, us in zip(low, high) for l, u in zip(ls, us)))
    return dict(n=n, caps=tuple(caps), low=low, high=high, consistent=consistent)


def query_bounds(prepared, states):
    if len(states) != len(prepared['low'][0]) or any(type(s) is not int or s not in (0, 1, 2) for s in states):
        raise ValueError('Certain/possible public membership required')
    if not any(states):
        return dict(count=(0, 0), sums=((0, 0), (0, 0)), public_empty=True, caps=prepared['caps'], n=prepared['n'])
    if not prepared['consistent']:
        return None
    low, high, n, caps = (prepared[k] for k in ('low', 'high', 'n', 'caps'))
    c = (max(sum(v for v, s in zip(low[0], states) if s == 2), n-sum(v for v, s in zip(high[0], states) if s != 2), 0),
         min(sum(v for v, s in zip(high[0], states) if s != 0), n-sum(v for v, s in zip(low[0], states) if s == 0), n))
    sums = [(sum(v for v, s in zip(low[j], states) if s == 2), sum(v for v, s in zip(high[j], states) if s != 0)) for j in (1, 2)]
    c = (max(c[0], *((ls+cap-1)//cap for (ls, _), cap in zip(sums, caps))), c[1])
    sums = tuple((ls, min(us, cap*c[1])) for (ls, us), cap in zip(sums, caps))
    if c[0] > c[1] or any(ls > us for ls, us in sums):
        return None
    return dict(count=c, sums=sums, public_empty=False, caps=caps, n=n)


def truth_interval(bounds, target):
    if target not in TARGETS:
        raise ValueError('Only clipped byte SUM and duration MEAN')
    if bounds is None:
        return None
    if target == 'sum_bytes':
        return tuple(map(Fraction, bounds['sums'][0]))
    cl, cu = bounds['count']
    if cl < 1:
        return None
    sl, su = bounds['sums'][1]
    return Fraction(sl, cu), min(Fraction(bounds['caps'][1]), Fraction(su, cl))


def decide(bounds, target, policy):
    if policy not in POLICIES:
        raise ValueError('Unknown summary control')
    interval = truth_interval(bounds, target)
    if interval is None:
        return dict(accepted=False, answer=None, interval=None,
                    reason='inconsistent_region' if bounds is None else 'undefined_or_uncertain_mean')
    l, u = interval
    domain = bounds['n']*bounds['caps'][0] if target == 'sum_bytes' else bounds['caps'][1]
    half = Fraction(1, 2)
    a, b = max(Fraction(0), u-half*max(u, 1)), min(Fraction(domain), l+half*max(l, 1))
    point = (l+u)*half if policy == 'midpoint' else (a+b)*half
    if bounds['public_empty']:point = Fraction(0)
    accepted = a <= point <= b
    return dict(accepted=accepted, answer=rational(point) if accepted else None,
                interval=[rational(l), rational(u)],
                reason='public_empty' if bounds['public_empty'] else 'certified' if accepted else 'wide_interval')


def _matches(op, value, low, high):
    if op == 'eq': return int(low <= value <= high)
    if op == 'ne': return high-low+1-int(low <= value <= high)
    if op in ('lt', 'le'): return max(0, min(high, value-(op == 'lt'))-low+1)
    return max(0, high-max(low, value+(op == 'gt'))+1)


@lru_cache(maxsize=64)
def _membership(serialized):
    predicates = json.loads(serialized)
    states = []
    for i in range(CELLS):
        protocol, port = divmod(i, 17); certain = possible = True
        for p in predicates:
            if p['column'] == 'PROTOCOL':
                matches, size = int(OPS[p['operator']](protocol, p['value'])), 1
            elif p['column'] == 'L4_DST_PORT' and port < 16:
                matches, size = int(OPS[p['operator']](PORTS[port], p['value'])), 1
            else:
                matches, size = _matches(p['operator'], p['value'], 0, 65535), 65536
                if p['column'] == 'L4_DST_PORT':
                    matches -= sum(OPS[p['operator']](v, p['value']) for v in PORTS); size -= 16
            possible &= matches > 0; certain &= matches == size
        states.append(2 if certain else 1 if possible else 0)
    return tuple(states)


def membership(query):
    validate_query(query)
    if any(p['column'] not in ('PROTOCOL', 'L4_DST_PORT', 'L4_SRC_PORT') or type(p['value']) is not int for p in query['predicates']):
        raise ValueError('Only public integer protocol/port predicates')
    return _membership(json.dumps(query['predicates'], sort_keys=True))


def catalogue():
    cases = []
    for n in (0, 1, 10, 100, 1000, 10000, 20000):
        for theta in ('0', '1/1000', '1/100', '1/10', '1/2', '1'):
            for shape in ('near_constant_exact_total', 'cap_spikes_same_exact_total'):
                cases.append(dict(id=f'case_{len(cases):03}', support=n, theta=theta, shape=shape, variant='aligned', port=443))
    for variant, port in (('partial_OTHER', 8443), ('unretained_source_port', 443)):
        for n in (0, 10, 1000, 10000):
            cases.append(dict(id=f'case_{len(cases):03}', support=n, theta='1/10', shape='near_constant_exact_total', variant=variant, port=port))
    return cases


def queries(case):
    predicates = [dict(column='PROTOCOL', operator='eq', value=6)]
    predicates.append(dict(column='L4_SRC_PORT' if case['variant'] == 'unretained_source_port' else 'L4_DST_PORT', operator='eq', value=40000 if case['variant'] == 'unretained_source_port' else case['port']))
    result = []
    for target in TARGETS:
        result.append(dict(id=case['id']+'_'+target, target=target, public_empty=False,
                           query=dict(id=case['id']+'_'+target, aggregate=dict(function='sum' if target == 'sum_bytes' else 'mean', column='IN_BYTES' if target == 'sum_bytes' else 'FLOW_DURATION_MILLISECONDS'), predicates=predicates)))
    if case['id'] == 'case_000':
        for target in TARGETS:
            q = dict(result[0 if target == 'sum_bytes' else 1]['query']);q = {**q, 'id':'public_empty_'+target,
                'predicates':[dict(column='PROTOCOL', operator='eq', value=256)]}
            result.append(dict(id=q['id'], target=target, query=q, public_empty=True))
    return result


def invented_records(case):
    """Compressed public factory, no files. Multiplicity is not a privacy unit."""
    n = case['support']; values = []
    for cap in CAPS:
        total = int(n*Fraction(case['theta'])*cap)
        if not n: values.append([])
        elif case['shape'] == 'near_constant_exact_total':
            base, rem = divmod(total, n); values.append([base+1]*rem+[base]*(n-rem))
        else:
            full, rem = divmod(total, cap); values.append([cap]*full+([rem] if rem else [])+[0]*(n-full-bool(rem)))
    rows = []
    for (b, d), count in Counter(zip(*values)).items():
        row = dict.fromkeys(FIELDS, 0);row.update(PROTOCOL=6, L4_DST_PORT=case['port'], L4_SRC_PORT=40000, IN_BYTES=b, FLOW_DURATION_MILLISECONDS=d)
        rows.append((row, count))
    if N-n:
        row = dict.fromkeys(FIELDS, 0);row.update(PROTOCOL=17, L4_DST_PORT=53, L4_SRC_PORT=12345);rows.append((row, N-n))
    return rows


def exact_vectors(records):
    vectors = [[0]*CELLS for _ in range(3)];size = 0
    for row, multiplicity in records:
        encoded = encode_record(row);i = encoded[2]*17+(PORTS.index(encoded[1]) if encoded[1] in PORTS else 16)
        if type(multiplicity) is not int or multiplicity < 0: raise ValueError('Invented multiplicity')
        size += multiplicity
        for vector, value in zip(vectors, (1, encoded[3], encoded[7])):vector[i] += multiplicity*value
    if size != N: raise ValueError('Fixed invented N required')
    return vectors


def simulate(exact, axis, seed, state_key):
    """Float inverse-CDF difference of Geo0 variates: invented diagnostics ONLY."""
    if axis not in AXES or seed not in SEEDS: raise ValueError('Frozen invented simulation only')
    h = hashlib.sha256(json.dumps([seed, axis, state_key], separators=(',', ':')).encode()).digest()
    rng = random.Random(int.from_bytes(h, 'big'));noisy = [];bounded = True;maximum = []
    for vector, radius in zip(exact, AXES[axis]):
        scale = radius//19;values = [];worst = 0
        for truth in vector:
            u = (rng.getrandbits(52)+0.5)/2**52;v = (rng.getrandbits(52)+0.5)/2**52
            z = math.floor(-scale*math.log(u))-math.floor(-scale*math.log(v))
            observed = min(2**63-1, max(-2**63, truth+z));values.append(observed);worst = max(worst, abs(observed-truth))
        noisy.append(values);maximum.append(worst);bounded &= worst <= radius
    return noisy, dict(bounded_noise_event=bounded, maximum_absolute_noise=maximum)


def invented_truth(records, query, target):
    count = total = 0
    for row, multiplicity in records:
        encoded = dict(zip(FIELDS, encode_record(row)))
        if all(OPS[p['operator']](encoded[p['column']], p['value']) for p in query['predicates']):
            count += multiplicity;total += multiplicity*encoded['IN_BYTES' if target == 'sum_bytes' else 'FLOW_DURATION_MILLISECONDS']
    return Fraction(total) if target == 'sum_bytes' else Fraction(total, count) if count else None


def encoding_diagnostics():
    """Separate public fixture shifts, never a certificate for original values."""
    fixtures = []
    for name, byte_value, duration_value in (('above_cap', 10*CAPS[0], 2*CAPS[1]),
                                            ('fractional', '12.9', '1.9'),
                                            ('invalid', True, 'NaN'), ('missing', None, None)):
        encoded = encode_record(dict(IN_BYTES=byte_value, FLOW_DURATION_MILLISECONDS=duration_value))
        original = None if name in ('invalid', 'missing') else (Fraction(str(byte_value)), Fraction(str(duration_value))/2)
        fixtures.append(dict(name=name, rows=2, raw_byte_value=byte_value, raw_duration_value=duration_value,
            encoded_sum_bytes=encoded[3], encoded_mean_duration=rational(Fraction(encoded[7], 2)),
            original_sum_bytes=rational(original[0]) if original else None,
            original_mean_duration=rational(original[1]) if original else None,
            original_truth_unavailable=original is None))
    return fixtures
