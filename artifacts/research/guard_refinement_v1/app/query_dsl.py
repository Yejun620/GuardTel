"""Tiny query language for the demo: one supported aggregate plus up to three conjunctive predicates.

    count where PROTOCOL = 17 and L4_DST_PORT = 53
    sum IN_BYTES where IN_PKTS >= 8
    mean FLOW_DURATION_MILLISECONDS where L4_SRC_PORT = 443 and OUT_PKTS < 4

Column names are case-insensitive; a few operator-friendly aliases are accepted.
Anything outside the supported family is rejected with a clear message.
"""
import re

from guardtel.query import COLUMNS, validate

ALIASES = {'proto': 'PROTOCOL', 'protocol': 'PROTOCOL', 'dport': 'L4_DST_PORT', 'dst_port': 'L4_DST_PORT',
           'sport': 'L4_SRC_PORT', 'src_port': 'L4_SRC_PORT', 'in_bytes': 'IN_BYTES', 'out_bytes': 'OUT_BYTES',
           'in_pkts': 'IN_PKTS', 'out_pkts': 'OUT_PKTS', 'duration': 'FLOW_DURATION_MILLISECONDS',
           'duration_ms': 'FLOW_DURATION_MILLISECONDS'}
OPS = {'=': 'eq', '==': 'eq', '!=': 'ne', '<': 'lt', '<=': 'le', '>': 'gt', '>=': 'ge'}
SUPPORTED_AGGREGATES = {('count', None), ('sum', 'IN_BYTES'), ('mean', 'FLOW_DURATION_MILLISECONDS')}
MAX_PREDICATES = 3
_PRED = re.compile(r'^\s*([A-Za-z_0-9]+)\s*(==|!=|<=|>=|=|<|>)\s*(-?\d+)\s*$')


class QueryError(ValueError):
    pass


def column(name):
    key = name.strip()
    if key.upper() in COLUMNS:
        return key.upper()
    if key.lower() in ALIASES:
        return ALIASES[key.lower()]
    raise QueryError(f'Unknown column "{name}". Columns: {", ".join(COLUMNS)}')


def parse(text, query_id='adhoc'):
    text = ' '.join(text.strip().split())
    if not text:
        raise QueryError('Empty query.')
    parts = re.split(r'\s+where\s+', text, maxsplit=1, flags=re.I)
    head, tail = parts[0], (parts[1] if len(parts) == 2 else '')
    words = head.split()
    function = words[0].lower()
    agg_column = column(words[1]) if len(words) > 1 else None
    if len(words) > 2:
        raise QueryError('Use "count", "sum IN_BYTES" or "mean FLOW_DURATION_MILLISECONDS" before "where".')
    if (function, agg_column) not in SUPPORTED_AGGREGATES:
        raise QueryError('Supported aggregates: count, sum IN_BYTES, mean FLOW_DURATION_MILLISECONDS.')
    predicates = []
    if tail:
        for part in re.split(r'\s+and\s+', tail, flags=re.I):
            m = _PRED.match(part)
            if not m:
                raise QueryError(f'Cannot read condition "{part}". Use COLUMN OP INTEGER, joined by "and".')
            predicates.append({'column': column(m.group(1)), 'operator': OPS[m.group(2)], 'value': int(m.group(3))})
    if len(predicates) > MAX_PREDICATES:
        raise QueryError(f'At most {MAX_PREDICATES} conditions are supported.')
    query = {'id': query_id, 'aggregate': {'function': function, 'column': agg_column}, 'predicates': predicates}
    try:
        validate(query)
    except ValueError as exc:
        raise QueryError(str(exc)) from None
    return query


def render(query):
    agg = query['aggregate']
    head = agg['function'] if agg['column'] is None else f"{agg['function']} {agg['column']}"
    inverse = {v: k for k, v in OPS.items() if k != '=='}
    conds = [f"{p['column']} {inverse[p['operator']]} {p['value']}" for p in query['predicates']]
    return head + (' where ' + ' and '.join(conds) if conds else '')
