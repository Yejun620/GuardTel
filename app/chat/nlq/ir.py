# Ported unchanged from origin/sunghyun/dev 44872fa sunghyun_lab/nlq2/ir.py (Sunghyun).
"""Query IR: the one format every English question is translated into (pure Python, no libraries).

An IR is a plain dict:

{
  "kind":    "query" | "whatif" | "unsupported" | "not_understood",
  "measure": {"op": OP, "field": FIELD or None, "p": int or None, "of": "flows" | "bytes" or None},
  "filters": [{"field": FIELD, "op": FOP, "value": ...}, ...],      # all ANDed
  "group_by": GROUP or None,
  "shape":   "number" | "table" | "top" | "ratio",
  "order":   "desc" | "asc" or None,
  "limit":   int or None,
  "reason":  str or None,          # for unsupported / not_understood
  "block":   {...} or None,        # for whatif: same filters as above, what to block
}

Conventions (written down so the parser and the tests agree):
- "flows", "connections", "sessions"       -> count
- "traffic", "bytes", "data", "volume"     -> bytes (TOTAL_BYTES unless "incoming"/"outgoing")
- "packets"                                -> TOTAL_PKTS unless "incoming"/"outgoing"
- "size" of a flow                         -> TOTAL_BYTES per flow
- a port with no side word                 -> destination port; "from port"/"source port" -> source
- a service name (dns, ssh, ...)           -> its destination port(s)
- "no reply"                               -> OUT_PKTS = 0
- "single-packet"                          -> TOTAL_PKTS = 1
- "between A and B"                        -> A <= x <= B
- the data has NO time, NO IP addresses, NO dates, NO application names beyond ports:
  such questions are kind "unsupported", never answered.
"""

OPS = ('count', 'sum', 'mean', 'min', 'max', 'median', 'percentile', 'distinct', 'share')
FIELDS = ('L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
          'FLOW_DURATION_MILLISECONDS', 'TOTAL_BYTES', 'TOTAL_PKTS', 'DST_SERVICE', 'SRC_SERVICE',
          'DST_CATEGORY', 'SRC_CATEGORY')
NUMERIC = ('IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS', 'TOTAL_BYTES',
           'TOTAL_PKTS')
GROUPS = ('PROTOCOL', 'L4_DST_PORT', 'L4_SRC_PORT', 'DST_SERVICE', 'SRC_SERVICE', 'DST_CATEGORY',
          'SRC_CATEGORY')
FOPS = ('eq', 'ne', 'in', 'not_in', 'gt', 'ge', 'lt', 'le', 'between')
SHAPES = ('number', 'table', 'top', 'ratio')
PROTO_NAME = {6: 'TCP', 17: 'UDP', 1: 'ICMP'}


def query(op='count', field=None, filters=(), group_by=None, shape=None, order=None, limit=None,
          p=None, of=None):
    """Build an IR for a normal question. shape defaults from group_by/limit."""
    if shape is None:
        shape = 'number' if group_by is None else ('top' if limit else 'table')
    return {'kind': 'query', 'measure': {'op': op, 'field': field, 'p': p, 'of': of},
            'filters': [dict(f) for f in filters], 'group_by': group_by, 'shape': shape,
            'order': order, 'limit': limit, 'reason': None, 'block': None}


def f(field, op, value):
    return {'field': field, 'op': op, 'value': value}


def unsupported(reason):
    return {'kind': 'unsupported', 'reason': reason}


def not_understood(reason):
    return {'kind': 'not_understood', 'reason': reason}


def whatif(filters):
    return {'kind': 'whatif', 'block': [dict(x) for x in filters]}


# ------------------------------------------------------------------ comparing two IRs
def _norm_value(v):
    if isinstance(v, (list, tuple, set)):
        return tuple(sorted(_norm_value(x) for x in v))
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def _norm_filters(fs):
    out = []
    for x in fs or []:
        op, v = x['op'], _norm_value(x['value'])
        if op == 'in' and isinstance(v, tuple) and len(v) == 1:      # in {53} == eq 53
            op, v = 'eq', v[0]
        if op == 'not_in' and isinstance(v, tuple) and len(v) == 1:
            op, v = 'ne', v[0]
        out.append((x['field'], op, v))
    return tuple(sorted(out, key=repr))


def normalize(ir):
    """A hashable form: two IRs mean the same question iff normalize() is equal."""
    k = ir['kind']
    if k in ('unsupported', 'not_understood'):
        return ('refuse',)               # both mean "did not answer"; the reason text is not graded
    if k == 'whatif':
        return (k, _norm_filters(ir['block']))
    m = ir['measure']
    return (k, m['op'], m.get('field'), m.get('p'), m.get('of'), _norm_filters(ir['filters']),
            ir.get('group_by'), ir.get('shape'), ir.get('order'), ir.get('limit'))


# ------------------------------------------------------------------ checking an IR
def validate(ir):
    """Return a list of problems (empty = fine)."""
    k = ir.get('kind')
    if k in ('unsupported', 'not_understood'):
        return [] if ir.get('reason') else ['missing reason']
    if k == 'whatif':
        return [] if ir.get('block') else ['nothing to block']
    probs = []
    m = ir['measure']
    if m['op'] not in OPS:
        probs.append(f"unknown op {m['op']}")
    if m['op'] in ('sum', 'mean', 'min', 'max', 'median', 'percentile') and m['field'] not in NUMERIC:
        probs.append(f"{m['op']} needs a numeric field, got {m['field']}")
    if m['op'] == 'distinct' and m['field'] not in FIELDS:
        probs.append('distinct needs a field')
    if m['op'] == 'percentile' and not (m.get('p') and 0 < m['p'] < 100):
        probs.append('percentile needs p in 1..99')
    if m['op'] == 'share' and m.get('of') not in ('flows', 'bytes'):
        probs.append('share needs of=flows|bytes')
    for x in ir['filters']:
        if x['field'] not in FIELDS:
            probs.append(f"unknown field {x['field']}")
        if x['op'] not in FOPS:
            probs.append(f"unknown filter op {x['op']}")
        if x['op'] == 'between' and not (isinstance(x['value'], (list, tuple)) and len(x['value']) == 2):
            probs.append('between needs [low, high]')
    if ir['group_by'] is not None and ir['group_by'] not in GROUPS:
        probs.append(f"cannot group by {ir['group_by']}")
    if ir['shape'] not in SHAPES:
        probs.append(f"unknown shape {ir['shape']}")
    if ir['shape'] in ('table', 'top', 'ratio') and ir['group_by'] is None:
        probs.append(f"shape {ir['shape']} needs group_by")
    if ir['shape'] == 'top' and not ir.get('limit'):
        probs.append('top needs a limit')
    return probs


# ------------------------------------------------------------------ "Read as"
_FOP = {'eq': '=', 'ne': '≠', 'gt': '>', 'ge': '≥', 'lt': '<', 'le': '≤', 'in': 'in', 'not_in': 'not in'}


def _val(field, v):
    if field == 'PROTOCOL':
        if isinstance(v, (list, tuple)):
            return '{' + ', '.join(PROTO_NAME.get(x, str(x)) for x in v) + '}'
        return PROTO_NAME.get(v, str(v))
    if isinstance(v, (list, tuple)):
        return '{' + ', '.join(str(_norm_value(x)) for x in v) + '}'
    if field in ('L4_DST_PORT', 'L4_SRC_PORT'):
        return str(_norm_value(v))
    if isinstance(v, float):
        return f'{_norm_value(v):,}' if v.is_integer() else f'{v:,}'
    return f'{v:,}' if isinstance(v, int) else str(v)


def read_as(ir):
    """One line a person can check, SQL-like."""
    k = ir['kind']
    if k == 'unsupported':
        return f"CANNOT ANSWER: {ir['reason']}"
    if k == 'not_understood':
        return f"NOT UNDERSTOOD: {ir['reason']}"
    if k == 'whatif':
        return 'WHAT-IF BLOCK ' + ' AND '.join(
            f"{x['field']} {_FOP.get(x['op'], x['op'])} {_val(x['field'], x['value'])}" for x in ir['block'])
    m = ir['measure']
    op, fld = m['op'], m['field']
    head = {'count': 'COUNT(*)', 'distinct': f'COUNT(DISTINCT {fld})',
            'share': f"SHARE OF {'FLOWS' if m.get('of') == 'flows' else 'BYTES'}",
            'percentile': f"P{m.get('p')}({fld})"}.get(op, f'{op.upper()}({fld})')
    parts = [head]
    conds = []
    for x in ir['filters']:
        if x['op'] == 'between':
            lo, hi = x['value']
            conds.append(f"{x['field']} BETWEEN {_val(x['field'], lo)} AND {_val(x['field'], hi)}")
        else:
            conds.append(f"{x['field']} {_FOP[x['op']]} {_val(x['field'], x['value'])}")
    if conds:
        parts.append('WHERE ' + ' AND '.join(conds))
    if ir['group_by']:
        parts.append(f"BY {ir['group_by']}")
    if ir['shape'] == 'top':
        parts.append(f"TOP {ir['limit']} ({ir.get('order') or 'desc'})")
    if ir['shape'] == 'ratio':
        parts.append('AS RATIO')
    return ' '.join(parts)
