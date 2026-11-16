"""Generate batches from the retained model and run extended queries on them.

Extended query format (a superset of the team QuerySpec):
  {"aggregate": {"function": "count"|"sum"|"mean"|"share", "column": str|None},
   "predicates": [{"column": ..., "operator": eq|ne|lt|le|gt|ge|in|not_in, "value": ...}]}
Extra derived columns: TOTAL_BYTES, TOTAL_PKTS, SRC_CATEGORY, DST_CATEGORY,
SRC_SERVICE, DST_SERVICE, and ANY_PORT (true if source OR destination port matches).
"""
import json
import statistics
import time
from collections import OrderedDict
from pathlib import Path

import numpy as np
import pandas as pd

from . import ports as P

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ARTIFACT = ROOT / 'runs/artifacts/native_nonprivate_seed42_v1'
OPS = {'eq': np.equal, 'ne': np.not_equal, 'lt': np.less, 'le': np.less_equal,
       'gt': np.greater, 'ge': np.greater_equal}
SYMBOL = {'eq': '=', 'ne': '!=', 'lt': '<', 'le': '<=', 'gt': '>', 'ge': '>=', 'in': 'in', 'not_in': 'not in'}


def add_derived(df):
    df = df.copy()
    df['TOTAL_BYTES'] = df['IN_BYTES'] + df['OUT_BYTES']
    df['TOTAL_PKTS'] = df['IN_PKTS'] + df['OUT_PKTS']
    for side, col in (('SRC', 'L4_SRC_PORT'), ('DST', 'L4_DST_PORT')):
        uniq = pd.unique(df[col])
        cat = {p: P.category_of(p) for p in uniq}
        svc = {p: P.service_of(p) for p in uniq}
        df[f'{side}_CATEGORY'] = df[col].map(cat)
        df[f'{side}_SERVICE'] = df[col].map(svc)
    return df


def mask(df, predicates):
    m = np.ones(len(df), dtype=bool)
    for p in predicates:
        col, op, val = p['column'], p['operator'], p['value']
        if col == 'ANY_PORT':
            vals = list(val) if op in ('in', 'not_in') else [val]
            hit = df['L4_SRC_PORT'].isin(vals).to_numpy() | df['L4_DST_PORT'].isin(vals).to_numpy()
            m &= ~hit if op in ('ne', 'not_in') else hit
        elif op in ('in', 'not_in'):
            hit = df[col].isin(list(val)).to_numpy()
            m &= ~hit if op == 'not_in' else hit
        else:
            m &= OPS[op](df[col].to_numpy(), val)
    return m


def evaluate(df, query, archive_rows):
    """One batch -> (estimate or None, matching rows)."""
    m = mask(df, query.get('predicates', []))
    n = int(m.sum())
    agg = query['aggregate']
    f, col = agg['function'], agg.get('column')
    scale = archive_rows / len(df)
    if f == 'count':
        return n * scale, n
    if f == 'share':
        return n / len(df), n
    if f == 'sum':
        return float(df.loc[m, col].sum()) * scale, n
    if f == 'mean':
        return (float(df.loc[m, col].mean()) if n else None), n
    raise ValueError(f'unknown aggregate {f}')


def describe(query):
    agg = query['aggregate']
    f = agg['function']
    head = {'count': 'COUNT(*)', 'share': 'SHARE OF FLOWS'}.get(f) or f"{f.upper()}({agg['column']})"
    conds = []
    for p in query.get('predicates', []):
        v = p['value']
        if isinstance(v, (list, tuple)):
            v = '{' + ', '.join(map(str, v)) + '}'
        conds.append(f"{p['column']} {SYMBOL[p['operator']]} {v}")
    return head + (' WHERE ' + ' AND '.join(conds) if conds else '')


class CsvReplay:
    """Backend for a saved model output (e.g. an experiment's synthetic.csv). Batches are
    seeded subsamples of that fixed output, NOT fresh model inference; the UI labels this."""

    def __init__(self, path):
        self.frame = pd.read_csv(path)
        self.artifact_version = f'replay:{Path(path).name}'

    def sample(self, seed, n):
        n = min(int(n), len(self.frame))
        return self.frame.sample(n=n, random_state=int(seed)).to_dict('records')


class Studio:
    """Loads the model once; caches generated batches as DataFrames."""

    def __init__(self, artifact_dir=DEFAULT_ARTIFACT, device='cpu', cache=16, generator=None,
                 archive_rows=None):
        if generator is None:
            from guardtel.generator import PrvTelGenerator
            artifact_dir = Path(artifact_dir)
            generator = PrvTelGenerator(artifact_dir, device)
            manifest = json.loads((artifact_dir / 'manifest.json').read_text())
            archive_rows = int(manifest['training_rows'])   # retained metadata, not raw data
        self.generator, self.archive_rows = generator, int(archive_rows)
        self._cache, self._size = OrderedDict(), cache

    def batch(self, seed, rows):
        key = (int(seed), int(rows))
        if key not in self._cache:
            self._cache[key] = add_derived(pd.DataFrame(self.generator.sample(*key)))
            if len(self._cache) > self._size:
                self._cache.popitem(last=False)
        self._cache.move_to_end(key)
        return self._cache[key]

    def answer(self, query, seeds=(101, 102, 103), rows=4000):
        from .trust import assess
        t0 = time.perf_counter()
        per = []
        for s in seeds:
            df = self.batch(s, rows)
            est, n = evaluate(df, query, self.archive_rows)
            per.append({'seed': int(s), 'estimate': est, 'matching_rows': n, 'rows': len(df)})
        defined = [b['estimate'] for b in per if b['estimate'] is not None]
        mean = statistics.fmean(defined) if defined else None
        std = statistics.stdev(defined) if len(defined) > 1 else None
        out = {'query': query, 'text': describe(query), 'estimate': mean, 'std': std,
               'per_batch': per, 'seconds': time.perf_counter() - t0, 'archive_rows': self.archive_rows}
        out['trust'] = assess(out)
        return out
