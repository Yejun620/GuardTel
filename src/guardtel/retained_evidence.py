"""Nonprivate fixed-grid retained evidence, with conservative query bounds.

No query catalogue or per-query labels enter construction. This is an exact
aggregate baseline, not a privacy mechanism or a new sketching algorithm.
"""
import json
import math
from pathlib import Path
import struct

from .query_spec import FIELDS, OPS, validate_query, validate_rows

PORTS = (0, 20, 21, 22, 25, 53, 80, 110, 123, 443, 445, 1024, 3389, 8080, 49152, 65535)
CELLS = 256 * (len(PORTS) + 1)
MAGIC = b'GTEVID01'
CAP = 192 * 1024


def build(rows):
    validate_rows(rows)
    cells = [[0, 0, 0, 0] for _ in range(CELLS)]
    port_ids = {port: i for i, port in enumerate(PORTS)}
    for row in rows:
        i = row['PROTOCOL'] * (len(PORTS) + 1) + port_ids.get(row['L4_DST_PORT'], len(PORTS))
        cell = cells[i]
        cell[0] += 1
        cell[1] += row['IN_BYTES']
        cell[2] += row['FLOW_DURATION_MILLISECONDS']
        cell[3] = max(cell[3], row['FLOW_DURATION_MILLISECONDS'])
    return dict(version=1, rows=len(rows), ports=list(PORTS), cells=cells,
                privacy_guarantee_claimed=False)


def validate(evidence):
    if (set(evidence) != {'version', 'rows', 'ports', 'cells', 'privacy_guarantee_claimed'}
            or evidence['version'] != 1 or type(evidence['rows']) is not int
            or evidence['rows'] <= 0 or evidence['ports'] != list(PORTS)
            or evidence['privacy_guarantee_claimed'] is not False
            or len(evidence['cells']) != CELLS):
        raise ValueError('Wrong retained-evidence contract')
    for cell in evidence['cells']:
        if (len(cell) != 4 or any(type(v) is not int or not 0 <= v < 2**64 for v in cell)
                or (cell[0] == 0 and any(cell))
                or (cell[0] and not cell[3] <= cell[2] <= cell[0] * cell[3])):
            raise ValueError('Malformed aggregate cell')
    if sum(c[0] for c in evidence['cells']) != evidence['rows']:
        raise ValueError('Retained row-count mismatch')
    return evidence


def save(evidence, path):
    validate(evidence)
    header = json.dumps({k: v for k, v in evidence.items() if k != 'cells'},
                        sort_keys=True, separators=(',', ':')).encode()
    payload = MAGIC + struct.pack('<I', len(header)) + header
    payload += b''.join(struct.pack('<4Q', *cell) for cell in evidence['cells'])
    if len(payload) > CAP:
        raise ValueError('Retained evidence exceeds declared 192KiB cap')
    with Path(path).open('xb') as stream:
        stream.write(payload)
    Path(path).chmod(0o600)
    return len(payload)


def load(path):
    raw = Path(path).read_bytes()
    if len(raw) < 12 or raw[:8] != MAGIC:
        raise ValueError('Wrong retained-evidence format')
    size = struct.unpack('<I', raw[8:12])[0]
    if size > 4096 or len(raw) != 12 + size + CELLS * 32 or len(raw) > CAP:
        raise ValueError('Wrong retained-evidence payload size')
    value = json.loads(raw[12:12 + size])
    value['cells'] = [list(c) for c in struct.iter_unpack('<4Q', raw[12 + size:])]
    return validate(value)


def _state(predicate, protocol, port):
    """Return 0 impossible, 1 partial, 2 all for a public cell domain."""
    column, op, value = predicate['column'], predicate['operator'], predicate['value']
    if column == 'PROTOCOL':
        return 2 if OPS[op](protocol, value) else 0
    if column == 'L4_DST_PORT' and port < len(PORTS):
        return 2 if OPS[op](PORTS[port], value) else 0
    if column == 'L4_DST_PORT':
        low, high = 1, 65534  # 0 and 65535 are singleton cells.
        member = float(value).is_integer() and 0 <= value <= 65535 and value not in PORTS
    else:
        low, high = 0, 65535 if column == 'L4_SRC_PORT' else 2**63 - 1
        member = float(value).is_integer() and low <= value <= high
    if op == 'eq':
        return 1 if member else 0
    if op == 'ne':
        return 1 if member else 2
    first, last = OPS[op](low, value), OPS[op](high, value)
    return 2 if first and last else 0 if not first and not last else 1


def bounds(evidence, query):
    validate_query(query)
    function, column = query['aggregate']['function'], query['aggregate']['column']
    if (function == 'sum' and column != 'IN_BYTES') or (function == 'mean' and column != 'FLOW_DURATION_MILLISECONDS'):
        raise ValueError('Evidence supports COUNT, SUM(IN_BYTES), MEAN(duration)')
    certain = [0, 0, 0]
    possible = [0, 0, 0]
    maximum = 0
    for i, cell in enumerate(evidence['cells']):
        if not cell[0]:
            continue
        states = [_state(p, i // (len(PORTS) + 1), i % (len(PORTS) + 1)) for p in query['predicates']]
        if 0 in states:
            continue
        for j in range(3):
            possible[j] += cell[j]
            if all(s == 2 for s in states):
                certain[j] += cell[j]
        maximum = max(maximum, cell[3])
    exact_membership = certain[0] == possible[0]
    if function in ('count', 'sum'):
        j = 0 if function == 'count' else 1
        low, high = certain[j], possible[j]
        exact = low == high
        estimate = low if exact else None
        defined = True
    else:
        low = certain[2] / possible[0] if possible[0] else None
        high = maximum if possible[0] else None
        exact = exact_membership
        defined = bool(possible[0]) if exact else None
        estimate = certain[2] / certain[0] if exact and certain[0] else None
        if exact and defined:
            low = high = estimate
    return dict(query_id=query['id'], lower=low, upper=high, exact=exact,
                truth_defined=defined, estimate=estimate,
                certain_count=certain[0], possible_count=possible[0])


def contradicts(estimate, interval):
    """Veto only demonstrable >50% error; not a general risk guarantee."""
    if estimate is None:
        return False
    if type(estimate) not in (int, float) or not math.isfinite(estimate) or estimate < 0:
        raise ValueError('Finite nonnegative estimate required')
    if interval['truth_defined'] is False:
        return True
    low, high = interval['lower'], interval['upper']
    if low is None or high is None:
        return False
    # The acceptable estimate interval is [t - .5*max(t,1), t + .5*max(t,1)].
    # Its endpoints are monotone in t; outside their union disproves tolerance.
    return estimate < low - .5 * max(low, 1) or estimate > high + .5 * max(high, 1)
