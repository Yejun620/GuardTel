"""Sound outer intervals and certificate geometry on invented records only."""
from fractions import Fraction
from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

from app.grid_synopsis import GridSynopsis, certified_point
from scripts.build_grid_synopsis import build
from guardtel.executor import ColumnarTable
from guardtel.query import COLUMNS


class GridSynopsisTests(unittest.TestCase):
    def test_certified_integer_never_violates_any_truth_in_interval(self):
        for lower in range(30):
            for upper in range(lower, 80):
                answer = certified_point(lower, upper, .5, 10)
                if answer is not None:
                    for truth in range(lower, upper+1):
                        self.assertLessEqual(abs(answer-truth), max(Fraction(1, 2)*truth, 10))
        self.assertIsNone(certified_point(0, 1000, .5, 10))

    def test_all_comparisons_and_conjunctions_enclose_true_aggregates(self):
        rng = np.random.default_rng(310)
        values = rng.integers(0, 40, (150, len(COLUMNS)))
        frame = pd.DataFrame(values, columns=COLUMNS)
        cuts = {c: [0, 10, 11, 20, 30] for c in COLUMNS}
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory)/'summary'
            build(frame, cuts, dest, 'invented')
            service = GridSynopsis(dest)
            raw = ColumnarTable({c: values[:, i] for i, c in enumerate(COLUMNS)})
            contract = dict(serious_error=dict(tau_rel=.5, tau_abs={'count': 10, 'sum:IN_BYTES': 50}))
            for _ in range(400):
                chosen = rng.choice(len(COLUMNS), int(rng.integers(1, 4)), replace=False)
                predicates = [dict(column=COLUMNS[int(i)],
                                   operator=['eq', 'ne', 'lt', 'le', 'gt', 'ge'][int(rng.integers(6))],
                                   value=int(rng.integers(45))) for i in chosen]
                for function, column in [('count', None), ('sum', 'IN_BYTES')]:
                    query = dict(aggregate=dict(function=function, column=column), predicates=predicates)
                    truth = raw.execute(query, raw.rows)['estimate']
                    lower, upper = service.bounds(query)
                    self.assertLessEqual(lower, truth); self.assertGreaterEqual(upper, truth)
                    record = service.ask(query, contract)
                    if record['estimate'] is not None:
                        floor = 10 if function == 'count' else 50
                        self.assertLessEqual(abs(record['estimate']-truth), max(.5*truth, floor))

    def test_aligned_bins_are_exact_and_tampering_is_rejected(self):
        values = np.full((10, len(COLUMNS)), 10)
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory)/'summary'
            build(pd.DataFrame(values, columns=COLUMNS), {c: [0, 10, 11] for c in COLUMNS}, dest, 'invented')
            service = GridSynopsis(dest)
            query = dict(aggregate=dict(function='count', column=None), predicates=[dict(column='IN_BYTES', operator='eq', value=10)])
            self.assertEqual(service.bounds(query), (10, 10))
            (dest/'cells.npz').write_bytes(b'changed')
            with self.assertRaises(ValueError):
                GridSynopsis(dest)
