"""Offline comparison: baseline (port2vec) vs port-group models, against the 20k pilot archive.
Own query workload (built from real top ports + the team contract's *calibration* grids, never the
final suite). Serious-error label follows the team contract: |est-truth| > max(0.5*|est|, floor)."""
import json, sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from studio import ports as P

real = pd.read_csv(ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv')
FLOOR = {'count': 10, 'sum': 49368.737, 'mean': 10}
OPS = {'eq': np.equal, 'ge': np.greater_equal, 'lt': np.less}

def add(df):
    df = df.copy(); df['DST_CAT'] = df['L4_DST_PORT'].map(P.category_of); df['SRC_CAT'] = df['L4_SRC_PORT'].map(P.category_of)
    return df
real = add(real)

def workload():
    Q = []
    topd = real['L4_DST_PORT'].value_counts().head(15).index.tolist()
    tops = real['L4_SRC_PORT'].value_counts().head(15).index.tolist()
    gd = [0, 23, 69, 111, 135, 137, 139, 143, 161, 179, 389, 993, 995, 1433, 1900, 3306, 5060, 5353, 8080, 8443]
    gs = [20, 67, 80, 123, 137, 1900, 5353, 8080]
    for p in sorted(set(topd + gd)):
        Q.append(('port', 'count', None, [('L4_DST_PORT', 'eq', p)]))
        Q.append(('port', 'sum', 'IN_BYTES', [('L4_DST_PORT', 'eq', p)]))
        for proto in (6, 17):
            Q.append(('port2', 'count', None, [('L4_DST_PORT', 'eq', p), ('PROTOCOL', 'eq', proto)]))
        Q.append(('port2', 'count', None, [('L4_DST_PORT', 'eq', p), ('IN_BYTES', 'ge', 1024)]))
    for p in sorted(set(tops + gs)):
        Q.append(('port', 'count', None, [('L4_SRC_PORT', 'eq', p)]))
        Q.append(('port2', 'count', None, [('L4_SRC_PORT', 'eq', p), ('OUT_PKTS', 'ge', 2)]))
    for c in P.CATEGORY_ORDER:
        for side in ('DST_CAT', 'SRC_CAT'):
            Q.append(('category', 'count', None, [(side, 'eq', c)]))
            Q.append(('category', 'sum', 'IN_BYTES', [(side, 'eq', c)]))
    for col, grid in (('IN_BYTES', [128, 1024, 8192, 131072]), ('OUT_BYTES', [128, 2048, 32768]),
                      ('IN_PKTS', [4, 16, 64]), ('OUT_PKTS', [2, 8, 32])):
        for v in grid:
            for op in ('lt', 'ge'):
                Q.append(('numeric', 'count', None, [(col, op, v)]))
                Q.append(('numeric', 'sum', 'IN_BYTES', [(col, op, v)]))
                for proto in (6, 17):
                    Q.append(('numeric2', 'count', None, [(col, op, v), ('PROTOCOL', 'eq', proto)]))
    return Q

def run(df, q):
    _, f, col, preds = q
    m = np.ones(len(df), bool)
    for c, op, v in preds:
        m &= OPS[op](df[c].to_numpy(), v) if not isinstance(v, str) else (df[c] == v).to_numpy()
    s = 20000 / len(df)
    if f == 'count': return m.sum() * s, int(m.sum())
    if f == 'sum': return float(df.loc[m, col].sum()) * s, int(m.sum())
    return (float(df.loc[m, col].mean()) if m.any() else None), int(m.sum())

def tvd(a, b):
    pa, pb = a.value_counts(normalize=True), b.value_counts(normalize=True)
    return float(0.5 * pa.subtract(pb, fill_value=0).abs().sum())

def score(name, syn):
    syn = add(syn)
    rows = []
    for q in workload():
        t, ts = run(real, q); e, _ = run(syn, q)
        tol = max(0.5 * abs(e), FLOOR[q[1]]) if e is not None else None
        rows.append({'family': q[0], 'agg': q[1], 'true_support': ts,
                     'serious': True if e is None else abs(e - t) > tol,
                     'rel_err': abs(e - t) / max(abs(t), 1) if e is not None else None})
    r = pd.DataFrame(rows)
    fam = r.groupby('family').agg(n=('serious', 'size'), serious=('serious', 'mean'), med_rel=('rel_err', 'median'))
    listed = {p.port for p in P.KNOWN_PORTS}
    real_l = (set(real.L4_DST_PORT) | set(real.L4_SRC_PORT)) & listed
    syn_l = (set(syn.L4_DST_PORT) | set(syn.L4_SRC_PORT)) & listed
    dist = {
        'dst_category_tvd': tvd(real.DST_CAT, syn.DST_CAT), 'src_category_tvd': tvd(real.SRC_CAT, syn.SRC_CAT),
        'dst_port_class_tvd': tvd(real.L4_DST_PORT.map(P.port_class), syn.L4_DST_PORT.map(P.port_class)),
        'protocol_tvd': tvd(real.PROTOCOL, syn.PROTOCOL),
        'distinct_ports': int(len(set(syn.L4_DST_PORT) | set(syn.L4_SRC_PORT))),
        'listed_services_in_real_emitted': f'{len(syn_l & real_l)}/{len(real_l)}',
        'max_in_bytes': int(syn.IN_BYTES.max()), 'sum_in_bytes_ratio': float(syn.IN_BYTES.sum() / real.IN_BYTES.sum()),
        'impossible_out_rows': float(((syn.OUT_BYTES > 0) != (syn.OUT_PKTS > 0)).mean()),
    }
    return {'name': name, 'overall_serious': float(r.serious.mean()), 'n_queries': len(r),
            'by_family': fam.round(3).reset_index().to_dict('records'), 'distribution': dist}

if __name__ == '__main__':
    out = []
    for path in sys.argv[1:]:
        name = Path(path).stem if 'base' in path else Path(path).parent.name
        out.append(score(name, pd.read_csv(path)))
    print(json.dumps(out, indent=1, default=str))
