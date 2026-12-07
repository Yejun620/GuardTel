"""Numpy columnar query executor (serving-safe; contract §4).

Semantics are defined by guardtel.team_demo.execute_query; parity is tested on
every calibration and development query. COUNT/SUM scale by archive_rows/rows;
MEAN is the mean over qualifying rows and undefined (None) when none qualify.
"""
import numpy as np

from .query import COLUMNS, validate

_OPS = {'eq': np.equal, 'ne': np.not_equal, 'lt': np.less, 'le': np.less_equal,
        'gt': np.greater, 'ge': np.greater_equal}


class ColumnarTable:
    """Integer columns held as int64 arrays."""

    def __init__(self, arrays):
        lengths = {len(arrays[c]) for c in COLUMNS}
        if len(lengths) != 1 or 0 in lengths:
            raise ValueError('Columns must be nonempty and equally long.')
        self.arrays = {c: np.asarray(arrays[c], dtype=np.int64) for c in COLUMNS}
        self.rows = lengths.pop()

    @classmethod
    def from_rows(cls, rows):
        return cls({c: [r[c] for r in rows] for c in COLUMNS})

    @classmethod
    def from_csv(cls, path):
        import csv
        with open(path, newline='') as stream:
            reader = csv.reader(stream)
            header = next(reader)
            if tuple(header) != COLUMNS:
                raise ValueError(f'Unexpected columns in {path}: {header}')
            data = np.array([[int(v) for v in row] for row in reader], dtype=np.int64)
        return cls({c: data[:, i] for i, c in enumerate(COLUMNS)})

    def mask(self, query):
        m = np.ones(self.rows, dtype=bool)
        for p in query.get('predicates', []):
            m &= _OPS[p['operator']](self.arrays[p['column']], p['value'])
        return m

    def raw(self, query):
        """(support, aggregate_sum) without scaling; aggregate_sum is None for COUNT."""
        validate(query)
        m = self.mask(query)
        support = int(m.sum())
        column = query['aggregate'].get('column')
        total = int(self.arrays[column][m].sum()) if column is not None else None
        return support, total

    def execute(self, query, archive_rows):
        if type(archive_rows) is not int or archive_rows <= 0:
            raise ValueError('archive_rows must be a positive integer.')
        support, total = self.raw(query)
        function = query['aggregate']['function']
        scale = archive_rows / self.rows
        if function == 'count':
            estimate = support * scale
        elif function == 'sum':
            estimate = total * scale
        else:
            estimate = total / support if support else None
        return dict(query_id=query.get('id'), aggregate=function, estimate=estimate,
                    defined=estimate is not None, synthetic_support=support,
                    sample_rows=self.rows, archive_rows=archive_rows)
