"""Review-stage COUNT encoding, integer bounds and retained-state contract.

No randomness, source acquisition or private-release runner. Structural checks
cannot establish that a vector was privatized. Real deployment is not approved.
"""
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation, ROUND_FLOOR
from fractions import Fraction
import re

from .query_spec import FIELDS
from .retained_evidence import CELLS, PORTS

CAPS = (65535, 65535, 255, 1048575, 1048575, 65535, 65535, 16777215)
EPSILON_SCALES = {'1': 2, '1/2': 4}
ENCODING = 'public_eight_field_floor_clip_invalid_zero_v1'
STATUS = 'review_candidate_not_release_approved'
INTEGER_TEXT = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?\Z')


def encode_value(value, cap):
    """Fixed total mapping for a selected field, never observed-range fitting."""
    if type(value) is int:
        return min(max(value, 0), cap)
    if type(value) is not str or len(value) > 128 or not value.isascii():
        return 0
    value = value.strip()
    if not INTEGER_TEXT.fullmatch(value):
        return 0
    try:
        number = Decimal(value)
        if not number.is_finite() or number <= 0:
            return 0
        if number >= cap:
            return cap
        return int(number.to_integral_value(rounding=ROUND_FLOOR))
    except (InvalidOperation, OverflowError, ValueError):
        return 0


def encode_record(record):
    """One input position always maps to one eight-field bounded tuple.

    Missing/malformed fields become zero; extra keys are ignored. This is a
    recordwise contract, not a CSV parser or an attested real-data ingest path.
    """
    if not isinstance(record, Mapping):
        record = {}
    return tuple(encode_value(record.get(name), cap) for name, cap in zip(FIELDS, CAPS))


def encoded_histogram(records):
    histogram = [0]*CELLS
    port_ids = {port: i for i, port in enumerate(PORTS)}
    for record in records:
        encoded = encode_record(record)
        histogram[encoded[2]*17+port_ids.get(encoded[1],16)] += 1
    return tuple(histogram)


def geometric_radius(epsilon, *, cells=CELLS, beta=Fraction(1,60)):
    """Conservative exact-integer radius for the proposed discrete COUNT path.

    For geometric scale b, Pr(|Z|>R) <= 2*exp(-R/b). Set R=b*m and use
    exp(-m)<=2**(-m), choosing m with exact rational comparisons. No numerical
    logarithm or floating-point confidence calculation enters this bound.
    """
    if epsilon not in EPSILON_SCALES or type(cells) is not int or cells <= 0:
        raise ValueError('Reviewed epsilon and positive public dimension required')
    if type(beta) is not Fraction or not 0 < beta < 1:
        raise ValueError('Exact rational confidence failure budget required')
    m = 0
    while Fraction(2*cells, 2**m) > beta:
        m += 1
    return dict(radius=EPSILON_SCALES[epsilon]*m, scale=EPSILON_SCALES[epsilon],
                dyadic_tail_exponent=m, failure_bound=Fraction(2*cells,2**m))


def integer_region(noisy_counts, public_rows, radius):
    if (type(public_rows) is not int or public_rows <= 0 or type(radius) is not int or radius < 0
            or len(noisy_counts) != CELLS or any(type(v) is not int for v in noisy_counts)):
        raise ValueError('Full integer count vector and public integer parameters required')
    lower = tuple(max(0,v-radius) for v in noisy_counts)
    upper = tuple(min(public_rows,v+radius) for v in noisy_counts)
    consistent = all(l <= u for l,u in zip(lower,upper)) and sum(lower) <= public_rows <= sum(upper)
    return dict(public_rows=public_rows, lower=lower, upper=upper, consistent=consistent)


def interval_for_public_cells(region, certain, possible):
    """Exact integer interval for public A/B cell membership; no query truth."""
    certain, possible = set(certain), set(possible)
    if not certain <= possible or any(type(i) is not int or not 0 <= i < CELLS for i in possible):
        raise ValueError('Public certain cells must be a subset of possible cells')
    n = region['public_rows']
    if not possible:
        return (0,0)
    if len(certain) == CELLS:
        return (n,n)
    if not region['consistent']:
        return None
    low, high = region['lower'], region['upper']
    lower = max(0, sum(low[i] for i in certain), n-sum(high[i] for i in range(CELLS) if i not in certain))
    upper = min(n, sum(high[i] for i in possible), n-sum(low[i] for i in range(CELLS) if i not in possible))
    return (lower,upper) if lower <= upper else None


def certifies_rational_count(estimate, interval):
    if type(estimate) not in (int,Fraction) or estimate < 0:
        raise ValueError('Nonnegative exact integer/rational estimate required')
    if interval is None:
        return False
    lower, upper = interval
    if type(lower) is not int or type(upper) is not int or not 0 <= lower <= upper:
        raise ValueError('Ordered nonnegative integer interval required')
    # Multiply by two instead of using floating tolerance arithmetic.
    return 2*upper-max(upper,1) <= 2*estimate <= 2*lower+max(lower,1)


def candidate_manifest(noisy_counts, epsilon):
    manifest = dict(status=STATUS, encoding=ENCODING, schema_version=1, public_rows=20000,
        sampler='opendp-0.16.0-make_geometric-i64-unbounded', count_epsilon=epsilon,
        count_beta='1/60', radius=geometric_radius(epsilon)['radius'], noisy_counts=list(noisy_counts))
    return validate_candidate_manifest(manifest)


def validate_candidate_manifest(manifest):
    expected = {'status','encoding','schema_version','public_rows','sampler',
                'count_epsilon','count_beta','radius','noisy_counts'}
    if not isinstance(manifest,dict) or set(manifest) != expected:
        raise ValueError('Strict reviewed COUNT-only retained metadata allowlist required')
    if (manifest['status'] != STATUS or manifest['encoding'] != ENCODING
            or type(manifest['schema_version']) is not int or manifest['schema_version'] != 1
            or type(manifest['public_rows']) is not int or manifest['public_rows'] != 20000
            or manifest['sampler'] != 'opendp-0.16.0-make_geometric-i64-unbounded'
            or manifest['count_beta'] != '1/60'
            or manifest['count_epsilon'] not in EPSILON_SCALES
            or type(manifest['radius']) is not int
            or manifest['radius'] != geometric_radius(manifest['count_epsilon'])['radius']):
        raise ValueError('Unreviewed COUNT metadata or mechanism version')
    values = manifest['noisy_counts']
    if not isinstance(values,list) or len(values) != CELLS or any(type(v) is not int or not -(2**63) <= v < 2**63 for v in values):
        raise ValueError('Full signed-i64 noisy vector required')
    return manifest
