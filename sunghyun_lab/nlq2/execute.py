"""Run a query IR on one flow table (a PrvTel batch, or the real pilot offline).

  from execute import run
  out = run(ir, df, archive_rows=20000)

`df` needs the 8 NetFlow columns; derived columns (TOTAL_BYTES, TOTAL_PKTS, *_SERVICE, *_CATEGORY)
are added if missing. Counts and sums are scaled from the table's size to `archive_rows`; averages,
extremes, percentiles and shares are not. COUNT(DISTINCT ...) is NOT scaled and depends on table size.

Result (always a dict):
  number : {'shape': 'number', 'value': float or None, 'rows': matching rows}
  table  : {'shape': 'table', 'groups': {label: value}, 'rows': ...}
  top    : {'shape': 'top', 'top': [(label, value), ...], 'groups': {...}, 'rows': ...}
  ratio  : {'shape': 'ratio', 'value': a / b, 'parts': {label_a: a, label_b: b}, 'rows': ...}
"""
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from studio.engine import add_derived  # noqa: E402

PROTO_NAME = {6: 'TCP', 17: 'UDP', 1: 'ICMP'}
_CMP = {'eq': np.equal, 'ne': np.not_equal, 'gt': np.greater, 'ge': np.greater_equal,
        'lt': np.less, 'le': np.less_equal}


def ensure_derived(df):
    need = ('TOTAL_BYTES', 'TOTAL_PKTS', 'DST_SERVICE', 'SRC_SERVICE', 'DST_CATEGORY', 'SRC_CATEGORY')
    return df if all(c in df.columns for c in need) else add_derived(df)


def mask(df, filters):
    m = np.ones(len(df), dtype=bool)
    for x in filters:
        col, op, v = df[x['field']], x['op'], x['value']
        if op == 'in':
            m &= col.isin(list(v)).to_numpy()
        elif op == 'not_in':
            m &= ~col.isin(list(v)).to_numpy()
        elif op == 'between':
            lo, hi = v
            a = col.to_numpy()
            m &= (a >= lo) & (a <= hi)
        else:
            m &= _CMP[op](col.to_numpy(), v)
    return m


def _measure(sub, full, m_, scale):
    """One value for rows `sub` (a filtered table); `full` is the unfiltered table (for shares)."""
    op, fld = m_['op'], m_.get('field')
    if op == 'count':
        return len(sub) * scale
    if op == 'sum':
        return float(sub[fld].sum()) * scale
    if op == 'share':
        if m_.get('of') == 'bytes':
            tot = float(full['TOTAL_BYTES'].sum())
            return float(sub['TOTAL_BYTES'].sum()) / tot if tot else None
        return len(sub) / len(full) if len(full) else None
    if op == 'distinct':
        return float(sub[fld].nunique())
    if len(sub) == 0:
        return None                       # an average / extreme of nothing is undefined
    a = sub[fld].to_numpy(dtype=float)
    return {'mean': lambda: a.mean(), 'min': lambda: a.min(), 'max': lambda: a.max(),
            'median': lambda: float(np.median(a)),
            'percentile': lambda: float(np.percentile(a, m_['p']))}[op]()


def label(field, value):
    if field == 'PROTOCOL':
        return PROTO_NAME.get(int(value), str(value))
    if field in ('L4_DST_PORT', 'L4_SRC_PORT'):
        return str(int(value))
    return str(value)


def run(ir, df, archive_rows=20000):
    if ir['kind'] != 'query':
        raise ValueError(f"cannot run a {ir['kind']} IR")
    df = ensure_derived(df)
    scale = archive_rows / len(df)
    m = mask(df, ir['filters'])
    sub = df[m]
    meas = ir['measure']
    if ir['group_by'] is None:
        return {'shape': 'number', 'value': _measure(sub, df, meas, scale), 'rows': int(m.sum())}
    g = ir['group_by']
    groups = {}
    for key, part in sub.groupby(g, sort=False):
        groups[label(g, key)] = _measure(part, df, meas, scale)
    # a value that the filter names but no row has is a real 0 for counts and sums
    for x in ir['filters']:
        if x['field'] == g and x['op'] in ('eq', 'in') and meas['op'] in ('count', 'sum'):
            for v in (x['value'] if x['op'] == 'in' else [x['value']]):
                groups.setdefault(label(g, v), 0.0)
    out = {'groups': groups, 'rows': int(m.sum())}
    if ir['shape'] == 'table':
        return dict(out, shape='table')
    if ir['shape'] == 'ratio':
        x = next(x for x in ir['filters'] if x['field'] == g and x['op'] == 'in')
        a, b = (label(g, v) for v in x['value'][:2])
        va, vb = groups.get(a), groups.get(b)
        return dict(out, shape='ratio', parts={a: va, b: vb},
                    value=(va / vb) if (va is not None and vb) else None)
    ranked = sorted(((k, v) for k, v in groups.items() if v is not None),
                    key=lambda kv: kv[1], reverse=(ir.get('order') or 'desc') == 'desc')
    return dict(out, shape='top', top=ranked[:ir['limit']])


def show(res, max_rows=8):
    """Short text for a result."""
    def fmt(v):
        if v is None:
            return 'no answer'
        return f'{v:,.4f}' if abs(v) < 1 and v != 0 else f'{v:,.0f}'
    if res['shape'] == 'number':
        return fmt(res['value'])
    if res['shape'] == 'ratio':
        (a, va), (b, vb) = res['parts'].items()
        r = 'no answer' if res['value'] is None else f"{res['value']:.2f}"
        return f"{a}:{b} = {r}  ({a} {fmt(va)}, {b} {fmt(vb)})"
    items = res['top'] if res['shape'] == 'top' else sorted(
        res['groups'].items(), key=lambda kv: -(kv[1] or 0))[:max_rows]
    return ' · '.join(f'{k} {fmt(v)}' for k, v in items)
