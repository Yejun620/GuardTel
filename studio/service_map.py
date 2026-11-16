"""#3 Service map: what the retained model says about traffic per service category.

Serving-only. Each number is the mean over generated batches with min-max range,
so users see how stable the model's picture is.
"""
import pandas as pd

from . import ports as P


def category_table(studio, side='DST', seeds=(101, 102, 103), rows=4000):
    """Flows and bytes per category (by destination or source port), averaged over batches."""
    per = []
    for s in seeds:
        df = studio.batch(s, rows)
        g = df.groupby(f'{side}_CATEGORY').agg(flows=('TOTAL_BYTES', 'size'), bytes=('TOTAL_BYTES', 'sum'))
        g['flow_share'] = g['flows'] / len(df)
        g['byte_share'] = g['bytes'] / df['TOTAL_BYTES'].sum()
        g['seed'] = s
        per.append(g.reindex(P.CATEGORY_ORDER, fill_value=0).assign(seed=s))
    allb = pd.concat(per).rename_axis('category').reset_index()
    out = allb.groupby('category').agg(
        flow_share=('flow_share', 'mean'), flow_share_min=('flow_share', 'min'),
        flow_share_max=('flow_share', 'max'), byte_share=('byte_share', 'mean'),
        est_flows=('flows', 'mean')).reindex(P.CATEGORY_ORDER).reset_index()
    out['est_flows'] = out['est_flows'] * studio.archive_rows / rows
    out['listed_ports'] = [len(P.ports_in_category(c)) for c in out['category']]
    return out


def top_services(studio, side='DST', seeds=(101, 102, 103), rows=4000, k=12):
    frames = [studio.batch(s, rows) for s in seeds]
    df = pd.concat(frames)
    col = 'L4_DST_PORT' if side == 'DST' else 'L4_SRC_PORT'
    g = df.groupby(col).agg(flows=('TOTAL_BYTES', 'size'), bytes=('TOTAL_BYTES', 'sum'))
    g['flow_share'] = g['flows'] / len(df)
    g = g.sort_values('flows', ascending=False).head(k).reset_index().rename(columns={col: 'port'})
    g['service'] = g['port'].map(P.service_of)
    g['category'] = g['port'].map(P.category_of)
    g['note'] = [P.describe(p)['operator_note'] for p in g['port']]
    return g[['port', 'service', 'category', 'flow_share', 'bytes', 'note']]


def coverage(studio, seeds=(101, 102, 103), rows=4000):
    """How many listed services / categories the model can produce at all."""
    df = pd.concat([studio.batch(s, rows) for s in seeds])
    seen_ports = set(df['L4_DST_PORT']) | set(df['L4_SRC_PORT'])
    listed = {p.port for p in P.KNOWN_PORTS}
    cats = set(df['DST_CATEGORY']) | set(df['SRC_CATEGORY'])
    return {'distinct_ports': len(seen_ports), 'listed_services_emitted': len(seen_ports & listed),
            'listed_services_total': len(listed),
            'missing_categories': [c for c in P.CATEGORY_ORDER if c not in cats]}
