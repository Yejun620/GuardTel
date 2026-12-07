"""Retained-table statistics and label-free protection for the paper adapter.

This extends the workload supported by the prototype. It is not the frozen
COUNT/SUM release and does not claim to reproduce the private PrvTel paper.
There are deliberately no filesystem, raw-data or evaluator imports here.
"""
import math
import numpy as np

COLUMNS = ('L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES',
           'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS')
BIN_STARTS = {
    'L4_SRC_PORT': [0, 1, 22, 53, 80, 443, 1024, 49152, 65536],
    'L4_DST_PORT': [0, 1, 22, 53, 80, 443, 1024, 49152, 65536],
    'PROTOCOL': [0, 1, 6, 7, 17, 18, 58, 59, 256],
    'IN_BYTES': [0, 1, 64, 256, 1024, 4096, 16384, 65536, 1048576],
    'OUT_BYTES': [0, 1, 64, 256, 1024, 4096, 16384, 65536, 1048576],
    'IN_PKTS': [0, 1, 2, 4, 16, 64, 256, 1024, 4096],
    'OUT_PKTS': [0, 1, 2, 4, 16, 64, 256, 1024, 4096],
    'FLOW_DURATION_MILLISECONDS': [0, 1, 10, 100, 1000, 10000, 60000, 600000, 3600000],
}


def absolute_floor(query):
    family = query['family']
    if family == 'count': return 10.0
    if family == 'sum': return 49368.737  # preserved historical contract floor
    if family == 'frequency': return 0.001  # probabilities, not counts
    if family == 'entropy': return 0.05  # nats, using public bins
    if family == 'cardinality': return 10.0
    return 1.0  # quantile in the field's native integer unit


def tolerance(query, value, relative=0.5):
    return max(relative * abs(float(value)), absolute_floor(query))


def serious(query, estimate, truth, relative=0.5):
    return abs(float(estimate)-float(truth)) > tolerance(query, truth, relative)


def entropy(counts):
    counts = np.maximum(np.asarray(counts, float), 0)
    total = counts.sum()
    if not total: return 0.0
    p = counts[counts > 0] / total
    return float(-np.sum(p*np.log(p)))


class Table:
    def __init__(self, values, archive_rows):
        self.values = np.asarray(values, dtype=np.int64)
        if self.values.ndim != 2 or self.values.shape[1] != len(COLUMNS) or not len(self.values):
            raise ValueError('Eight nonempty integer fields required')
        if np.any(self.values < 0): raise ValueError('Nonnegative flow values required')
        self.n, self.archive_rows = len(self.values), archive_rows
        self.codes = np.column_stack([
            np.searchsorted(BIN_STARTS[c], self.values[:, i], side='right')-1
            for i, c in enumerate(COLUMNS)])
        self.cache = {}

    def evaluate(self, query):
        key = query['group']
        family = query['family']
        if family in ('count', 'sum'):
            if key not in self.cache:
                mask = np.ones(self.n, bool)
                for atom in query['predicates']:
                    x = self.values[:, COLUMNS.index(atom['column'])]
                    op = atom['operator']; v = atom['value']
                    mask &= {'eq': np.equal, 'ge': np.greater_equal,
                             'lt': np.less}[op](x, v)
                count = int(mask.sum())
                total = float(self.values[mask, COLUMNS.index('IN_BYTES')].sum(dtype=np.float64))
                self.cache[key] = (count, total)
            count, total = self.cache[key]
            return (count if family == 'count' else total)*self.archive_rows/self.n, count
        fields = query['fields']; cols = [COLUMNS.index(c) for c in fields]
        if family == 'quantile':
            if key not in self.cache: self.cache[key] = np.sort(self.values[:, cols[0]])
            return float(np.quantile(self.cache[key], query['q'])), self.n
        if family == 'entropy':
            if key not in self.cache:
                self.cache[key] = entropy(np.bincount(self.codes[:, cols[0]], minlength=9))
            return self.cache[key], self.n
        if family == 'cardinality':
            if key not in self.cache:
                self.cache[key] = int(len(np.unique(self.values[:, cols], axis=0)))
            return float(self.cache[key]), self.n
        if family == 'frequency':
            if key not in self.cache:
                joint = self.codes[:, cols[0]]*9 + self.codes[:, cols[1]]
                self.cache[key] = np.bincount(joint, minlength=81)
            count = int(self.cache[key][query['bins'][0]*9+query['bins'][1]])
            return count/self.n, count
        raise ValueError('Unknown statistic family')


def features(query, point, support, batches, peers):
    if not math.isfinite(point): raise ValueError('Finite point required')
    scale = tolerance(query, point)
    disagreement = max((abs(float(p)-point)/scale for p in peers), default=0.0)
    variation = float(np.std(batches, ddof=1))/scale if len(batches)>1 else 0.0
    support = float(support)
    # Same support/disagreement score shape as frozen G2; new statistic adapter.
    gate_score = -math.log10(1+support)+4*math.log1p(min(disagreement, 1e6))
    simple_score = -math.log10(1+support)+math.log1p(min(variation, 1e6))
    return dict(support=support, disagreement=disagreement, variation=variation,
                gate_score=gate_score, simple_score=simple_score)


def cutoff(values, coverage):
    if coverage == 1: return max(values)
    return float(np.quantile(values, coverage, method='higher'))


def hybrid(point, accepted, summary, query):
    """Conservative summary override; summaries are additional retained information."""
    if summary is not None:
        lower, upper = summary['interval']
        conflict = point < lower-tolerance(query, lower) or point > upper+tolerance(query, upper)
        if summary['estimate'] is not None and (conflict or not accepted):
            return summary['estimate'], 'SUMMARY'
        if conflict: return None, 'ABSTAIN'
    return (point, 'MODEL') if accepted else (None, 'ABSTAIN')
