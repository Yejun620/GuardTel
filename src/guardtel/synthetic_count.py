"""Seeded invented-data COUNT simulator; NOT a private-data mechanism.

Ordinary float inverse-CDF noise is intentionally restricted to public synthetic
experiments. It is not a vetted finite-precision DP sampler. No model, source
reader, training, calibration or production integration is provided here.
"""
from dataclasses import dataclass
from functools import lru_cache
import json
import math
import random

from .privacy_feasibility import interval_certifies, laplace_envelope
from .query_spec import OPS, canonical, validate_query
from .retained_evidence import CELLS, PORTS, contradicts

FIELDS = ('PROTOCOL', 'L4_DST_PORT', 'L4_SRC_PORT')
ARMS = ('uncertified_point', 'compatibility_veto_diagnostic', 'all_truth_certificate')


def validate_count_query(query):
    validate_query(query)
    if query['aggregate'] != dict(function='count', column=None):
        raise ValueError('COUNT only in this prototype')
    if any(p['column'] not in FIELDS or type(p['value']) is not int
           for p in query['predicates']):
        raise ValueError('Integer protocol/port predicates only')
    return query


def _matches_integers(predicate, low, high):
    """Number of integers satisfying one predicate on a contiguous public domain."""
    op, v = predicate['operator'], predicate['value']
    size = high-low+1
    if op == 'eq':
        return int(low <= v <= high)
    if op == 'ne':
        return size-int(low <= v <= high)
    if op in ('lt', 'le'):
        return max(0, min(high, v-(op == 'lt'))-low+1)
    return max(0, high-max(low, v+(op == 'gt'))+1)


@lru_cache(maxsize=128)
def _membership(canonical_query):
    predicates = json.loads(canonical_query)['predicates']
    states, weights = [], []
    for i in range(CELLS):
        protocol, port_index = divmod(i, len(PORTS)+1)
        weight = 1.0
        for predicate in predicates:
            column = predicate['column']
            if column == 'PROTOCOL':
                fraction = float(OPS[predicate['operator']](protocol, predicate['value']))
            elif column == 'L4_DST_PORT' and port_index < len(PORTS):
                fraction = float(OPS[predicate['operator']](PORTS[port_index], predicate['value']))
            else:
                matches = _matches_integers(predicate, 0, 65535)
                size = 65536
                if column == 'L4_DST_PORT':
                    matches -= sum(OPS[predicate['operator']](p, predicate['value']) for p in PORTS)
                    size -= len(PORTS)
                fraction = matches/size
            weight *= fraction
        states.append(2 if weight == 1 else 0 if weight == 0 else 1)
        weights.append(weight)
    return tuple(states), tuple(weights)


def membership(query):
    validate_count_query(query)
    return _membership(canonical(query))


def fabricated_histogram(rows):
    """Test/simulation ingest of three-field fabricated rows, with full support."""
    counts = [0]*CELLS
    port_ids = {port: i for i, port in enumerate(PORTS)}
    for row in rows:
        if set(row) != set(FIELDS) or any(type(v) is not int for v in row.values()):
            raise ValueError('Fabricated three-field integer schema required')
        if not 0 <= row['PROTOCOL'] <= 255 or any(not 0 <= row[k] <= 65535 for k in FIELDS[1:]):
            raise ValueError('Fabricated value outside fixed public domain')
        counts[row['PROTOCOL']*(len(PORTS)+1)+port_ids.get(row['L4_DST_PORT'], len(PORTS))] += 1
    return tuple(counts)


def project_simplex(values, total):
    """Standard Euclidean public-total projection, used only for point estimates."""
    if type(total) is not int or total <= 0 or not values or any(not math.isfinite(v) for v in values):
        raise ValueError('Finite vector and positive public integer total required')
    ordered = sorted(values, reverse=True)
    cumulative = 0.0
    threshold = None
    for j, value in enumerate(ordered, 1):
        cumulative += value
        candidate = (cumulative-total)/j
        if value > candidate:
            threshold = candidate
    if threshold is None:
        raise ValueError('Unrepresentable projection')
    projected = tuple(max(0.0, v-threshold) for v in values)
    if not math.isclose(math.fsum(projected), total, rel_tol=1e-10, abs_tol=1e-8):
        raise ValueError('Numerically inconsistent projection')
    return projected


@dataclass(frozen=True)
class SyntheticCountSynopsis:
    noisy_counts: tuple
    public_rows: int
    count_epsilon: float
    count_beta: float

    def __post_init__(self):
        if (type(self.public_rows) is not int or self.public_rows <= 0
                or type(self.noisy_counts) is not tuple or len(self.noisy_counts) != CELLS
                or any(type(v) not in (int, float) or not math.isfinite(v) for v in self.noisy_counts)):
            raise ValueError('Fixed full-support finite noisy vector required')
        if type(self.count_beta) not in (int, float) or not 0 < self.count_beta < 1:
            raise ValueError('Count confidence beta must be in (0,1)')
        laplace_envelope(2, self.count_epsilon, CELLS, self.count_beta)

    def retained_dict(self):
        # No RNG seed, exact counts, support masks, oracle labels or fitted metadata.
        return dict(scope='public_synthetic_only_not_dp_certified', schema_version=1,
                    public_rows=self.public_rows, count_epsilon=self.count_epsilon,
                    count_beta=self.count_beta, noisy_counts=list(self.noisy_counts))


def simulate_fabricated_release(counts, public_rows, count_epsilon, count_beta, seed):
    """Deterministic public simulation ONLY; publishing such a seed is not DP."""
    if (type(seed) is not int or len(counts) != CELLS
            or any(type(v) is not int or v < 0 for v in counts) or sum(counts) != public_rows):
        raise ValueError('Full fabricated histogram matching public N and integer simulation seed required')
    scale = laplace_envelope(2, count_epsilon, CELLS, count_beta)['scale']
    rng = random.Random(seed)
    noisy = []
    for count in counts:
        # Open midpoint grid avoids log(0). This finite float construction is
        # suitable for a repeatable synthetic diagnostic, not a privacy release.
        uniform = (rng.getrandbits(52)+0.5)/2**52
        centered = uniform-0.5
        noise = -scale*math.copysign(1.0, centered)*math.log1p(-2*abs(centered))
        noisy.append(count+noise)
    return SyntheticCountSynopsis(tuple(noisy), public_rows, count_epsilon, count_beta)


def prepare(synopsis):
    radius = laplace_envelope(2, synopsis.count_epsilon, CELLS, synopsis.count_beta)['simultaneous_radius']
    low = tuple(max(0.0, y-radius) for y in synopsis.noisy_counts)
    high = tuple(min(synopsis.public_rows, y+radius) for y in synopsis.noisy_counts)
    consistent = (all(l <= u for l, u in zip(low, high))
                  and math.fsum(low) <= synopsis.public_rows <= math.fsum(high))
    return dict(synopsis=synopsis, radius=radius, lower=low, upper=high,
                total_lower=math.fsum(low), total_upper=math.fsum(high), consistent=consistent,
                projected=project_simplex(synopsis.noisy_counts, synopsis.public_rows))


def decide(prepared, query):
    """Serving boundary: accepts only noisy state and public query; no truths."""
    states, weights = membership(query)
    n = prepared['synopsis'].public_rows
    certain = [i for i, s in enumerate(states) if s == 2]
    possible = [i for i, s in enumerate(states) if s != 0]
    if not possible or len(certain) == CELLS:
        point = lower = upper = float(n if certain else 0)
        reason = 'public_domain_exact'
    elif not prepared['consistent']:
        return dict(query_id=query['id'], point=None, lower=None, upper=None,
                    accepted={arm: False for arm in ARMS}, reason='noise_region_infeasible')
    else:
        # Intervals stay centered on RAW measurements, never projected values.
        # Complements exploit only fixed public N; partial cells contribute no
        # certain mass and at most all their mass to the query.
        lows, highs = prepared['lower'], prepared['upper']
        certain_set, possible_set = set(certain), set(possible)
        lower = max(0.0, math.fsum(lows[i] for i in certain),
                    n-math.fsum(highs[i] for i in range(CELLS) if i not in certain_set))
        upper = min(float(n), math.fsum(highs[i] for i in possible),
                    n-math.fsum(lows[i] for i in range(CELLS) if i not in possible_set))
        # Widen by a small arithmetic guard. This is not a rigorous float proof.
        guard = 1e-9*max(1, n)
        lower, upper = max(0.0, lower-guard), min(float(n), upper+guard)
        if lower > upper:
            return dict(query_id=query['id'], point=None, lower=None, upper=None,
                        accepted={arm: False for arm in ARMS}, reason='noise_region_infeasible')
        point = math.fsum(v*w for v, w in zip(prepared['projected'], weights))
        reason = 'aligned' if len(certain) == len(possible) else 'partial_cell_membership'
    accepted = dict(uncertified_point=True,
        compatibility_veto_diagnostic=not contradicts(point, dict(lower=lower, upper=upper, truth_defined=True)),
        all_truth_certificate=interval_certifies(point, lower, upper, truth_defined_guaranteed=True))
    return dict(query_id=query['id'], point=point, lower=lower, upper=upper,
                accepted=accepted, reason=reason)


def public_fixtures():
    """Fixed invented archives. No observed telemetry or earlier test labels."""
    def row(protocol, port, src):
        return dict(PROTOCOL=protocol, L4_DST_PORT=port, L4_SRC_PORT=src)
    return {
        'concentrated': [row(6, 80, 50000)]*10000+[row(17, 53, 40000)]*5000+
                        [row(6, 443, 50001)]*3000+[row(6, 8081, 12345)]*1500+
                        [row(1, 0, 0)]*499+[row(6, 9999, 7)],
        'diffuse': [row(i % 256, (i*97) % 65536, (i*193) % 65536) for i in range(20000)],
        'rare_groups': [row(6, 443, 50000)]*19900+[row(6, 80, 50000)]*50+
                       [row(17, 53, 40000)]*49+[row(6, 8081, 12345)],
        'other_collision': [row(6, 8081, 12345)]*10000+[row(6, 9999, 50000)]*10000,
    }


def public_queries():
    def q(name, slice_name, *predicates):
        return dict(slice=slice_name, query=dict(id=name, aggregate=dict(function='count', column=None),
                    predicates=[dict(column=c, operator=o, value=v) for c, o, v in predicates]))
    return [
        q('all', 'public_domain'), q('impossible_protocol', 'public_domain', ('PROTOCOL', 'eq', 256)),
        q('tcp80', 'aligned', ('PROTOCOL', 'eq', 6), ('L4_DST_PORT', 'eq', 80)),
        q('tcp443', 'aligned', ('PROTOCOL', 'eq', 6), ('L4_DST_PORT', 'eq', 443)),
        q('udp53', 'aligned', ('PROTOCOL', 'eq', 17), ('L4_DST_PORT', 'eq', 53)),
        q('empty_cell', 'aligned', ('PROTOCOL', 'eq', 255), ('L4_DST_PORT', 'eq', 65535)),
        q('tcp_all_ports', 'aligned', ('PROTOCOL', 'eq', 6)),
        q('tcp_not80', 'aligned', ('PROTOCOL', 'eq', 6), ('L4_DST_PORT', 'ne', 80)),
        q('other8081', 'partial_other', ('PROTOCOL', 'eq', 6), ('L4_DST_PORT', 'eq', 8081)),
        q('other9999', 'partial_other', ('PROTOCOL', 'eq', 6), ('L4_DST_PORT', 'eq', 9999)),
        q('tcp_lowport', 'partial_other', ('PROTOCOL', 'eq', 6), ('L4_DST_PORT', 'lt', 1024)),
        q('unretained_src', 'unretained_src', ('PROTOCOL', 'eq', 6), ('L4_SRC_PORT', 'eq', 12345)),
        q('src_subset', 'unretained_src', ('L4_DST_PORT', 'eq', 443), ('L4_SRC_PORT', 'ge', 49152)),
        q('impossible_src', 'public_domain', ('L4_SRC_PORT', 'lt', 0)),
    ]


def fabricated_truth(rows, query):
    """Offline invented-record evaluator. Never called by decide/prepare."""
    validate_count_query(query)
    return sum(all(OPS[p['operator']](row[p['column']], p['value']) for p in query['predicates']) for row in rows)
