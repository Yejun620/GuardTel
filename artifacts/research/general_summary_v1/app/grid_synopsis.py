"""Retained, non-private sparse joint histograms for COUNT/SUM queries.

Bins are defined by public schema literals, not query answers. For predicates
that cut a bin, whole-cell masses provide conservative outer intervals. The
point rule projects the midpoint onto answers valid for every truth in that
interval. This is standard interval geometry, also studied in Bilol's branch;
it is not a new privacy mechanism or a claim that interval methods are novel.
"""
from fractions import Fraction
import hashlib
import json
from pathlib import Path

import numpy as np
from guardtel.query import validate

MAXIMUM = np.iinfo(np.int64).max


def certified_point(lower, upper, relative, absolute):
    """Choose an integer estimate satisfying the contract for all t in [L,U]."""
    lower, upper = int(lower), int(upper)
    if lower < 0 or upper < lower:
        raise ValueError('Ordered nonnegative outer interval required')
    rel, floor = Fraction(str(relative)), Fraction(str(absolute))
    if not 0 <= rel < 1 or floor < 0:
        raise ValueError('Invalid serious-error tolerance')
    a = max(Fraction(lower), Fraction(upper)-max(rel*upper, floor))
    b = min(Fraction(upper), Fraction(lower)+max(rel*lower, floor))
    first, last = -(-a.numerator//a.denominator), b.numerator//b.denominator
    if first > last:
        return None
    return min(max((lower+upper)//2, first), last)


class GridSynopsis:
    def __init__(self, directory):
        directory = Path(directory)
        self.meta = json.loads((directory/'metadata.json').read_text())
        if self.meta['privacy_guarantee_claimed'] is not False:
            raise ValueError('This exact synopsis is non-private')
        path = directory/'cells.npz'
        if hashlib.sha256(path.read_bytes()).hexdigest() != self.meta['cells_sha256']:
            raise ValueError('Synopsis cells changed')
        with np.load(path, allow_pickle=False) as archive:
            self.codes = archive['codes'].astype(np.int64)
            self.counts = archive['counts'].astype(np.int64)
            self.sums = archive['sums'].astype(np.int64)
        self.columns = self.meta['columns']
        if (self.codes.shape != (len(self.counts), len(self.columns)) or len(self.sums) != len(self.counts)
                or np.any(self.counts <= 0) or np.any(self.sums < 0)
                or int(self.counts.sum()) != self.meta['archive_rows']):
            raise ValueError('Invalid sparse cell inventory')
        self.lower, self.upper = {}, {}
        for i, column in enumerate(self.columns):
            cuts = np.asarray(self.meta['cuts'][column], dtype=np.int64)
            if cuts[0] != 0 or np.any(np.diff(cuts) <= 0) or np.any(self.codes[:, i] >= len(cuts)) or np.any(self.codes[:, i] < 0):
                raise ValueError('Invalid public bins')
            ends = np.concatenate([cuts[1:]-1, np.array([MAXIMUM], np.int64)])
            self.lower[column], self.upper[column] = cuts[self.codes[:, i]], ends[self.codes[:, i]]

    def bounds(self, query):
        validate(query)
        function = query['aggregate']['function']
        if (function, query['aggregate'].get('column')) not in (('count', None), ('sum', 'IN_BYTES')):
            raise ValueError('COUNT and SUM(IN_BYTES) only')
        inside = np.ones(len(self.counts), bool)
        possible = inside.copy()
        for atom in query.get('predicates', []):
            lo, hi = self.lower[atom['column']], self.upper[atom['column']]
            value, op = atom['value'], atom['operator']
            if type(value) is not int or not 0 <= value <= MAXIMUM:
                raise ValueError('Nonnegative int64 predicate literal required')
            if op == 'eq':
                certain, overlap = (lo == value) & (hi == value), (lo <= value) & (hi >= value)
            elif op == 'ne':
                certain, overlap = (value < lo) | (value > hi), ~((lo == value) & (hi == value))
            elif op == 'lt':
                certain, overlap = hi < value, lo < value
            elif op == 'le':
                certain, overlap = hi <= value, lo <= value
            elif op == 'gt':
                certain, overlap = lo > value, hi > value
            elif op == 'ge':
                certain, overlap = lo >= value, hi >= value
            else:
                raise ValueError('Unsupported interval predicate')
            inside &= certain
            possible &= overlap
        mass = self.counts if function == 'count' else self.sums
        return int(mass[inside].sum()), int(mass[possible].sum())

    def ask(self, query, contract):
        lower, upper = self.bounds(query)
        agg = query['aggregate']
        key = 'count' if agg['function'] == 'count' else 'sum:IN_BYTES'
        estimate = certified_point(lower, upper, contract['serious_error']['tau_rel'],
                                   contract['serious_error']['tau_abs'][key])
        return dict(query=query, estimate=estimate, decision='SUMMARY' if estimate is not None else 'ABSTAIN',
                    interval=[lower, upper], exact=lower == upper,
                    source='nonprivate_joint_grid_summary', privacy_guarantee_claimed=False,
                    paper_numerical_reproduction_claimed=False)
