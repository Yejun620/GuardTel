"""Pooled estimates, synthetic support and reference estimates (contract §4). Serving-safe."""
import numpy as np


def pooled_estimate(query, pools, archive_rows):
    """Return the deployed answer and per-pool quantities for one query."""
    function = query['aggregate']['function']
    mask = pools.table.mask(query)
    support, total = pools.per_pool(query, mask)
    scale = archive_rows / pools.pool_rows
    if function == 'count':
        per_pool = support * scale
        estimate = float(per_pool.mean())
    elif function == 'sum':
        per_pool = total * scale
        estimate = float(per_pool.mean())
    else:
        per_pool = np.array([t / s if s else np.nan for s, t in zip(support, total)], dtype=float)
        estimate = float(total.sum() / support.sum()) if support.sum() else None
    atom_support = []
    for p in query['predicates']:
        single = {'aggregate': {'function': 'count', 'column': None}, 'predicates': [p]}
        atom_support.append(float(pools.per_pool(single)[0].mean() * scale))
    values = None
    column = query['aggregate'].get('column')
    if column is not None:
        values = pools.table.arrays[column][mask]
    return {'estimate': estimate, 'answerable': estimate is not None,
            'per_pool': per_pool.astype(float), 'support': float(support.mean() * scale),
            'atom_support': atom_support, 'qualifying_values': values}


def reference_estimates(query, references, archive_rows):
    return {name: table.execute(query, archive_rows)['estimate'] for name, table in references.items()}
