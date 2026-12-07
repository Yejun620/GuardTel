"""P1-5: numpy executor matches execute_query; oracle stays out of serving modules."""
import ast
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
SERVING_MODULES = ['executor', 'query', 'contract', 'estimate', 'features', 'baselines', 'gate', 'pools', 'serving', 'metrics']

try:
    import numpy  # noqa: F401
    HAVE_NUMPY = True
except ImportError:
    HAVE_NUMPY = False


class OracleIsolation(unittest.TestCase):
    def test_serving_modules_do_not_import_oracle(self):
        for name in SERVING_MODULES:
            path = ROOT / 'src/guardtel' / f'{name}.py'
            if not path.exists():
                continue
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    names = [a.name for a in node.names] + [getattr(node, 'module', '') or '']
                    self.assertFalse(any('oracle' in n for n in names), f'{name}.py imports the oracle')


@unittest.skipUnless(HAVE_NUMPY, 'numpy not installed')
class ExecutorParity(unittest.TestCase):
    def test_calibration_and_development_on_saved_synthetic(self):
        from guardtel.executor import ColumnarTable
        from guardtel.team_demo import execute_query
        from guardtel.query import COLUMNS
        table = ColumnarTable.from_csv(ROOT / 'examples/development_evaluation/native_nonprivate_seed42.csv')
        rows = [dict(zip(COLUMNS, v)) for v in zip(*[table.arrays[c].tolist() for c in COLUMNS])]
        queries = []
        for path in ['configs/evaluation/calibration_v1/queries.json',
                     'configs/evaluation/query_split_v1/development.json']:
            queries += json.loads((ROOT / path).read_text())['queries']
        self.assertEqual(len(queries), 392)
        for q in queries:
            ref, new = execute_query(rows, q, 20000), table.execute(q, 20000)
            self.assertEqual(ref['defined'], new['defined'], q['id'])
            self.assertEqual(ref['synthetic_support'], new['synthetic_support'], q['id'])
            if ref['defined']:
                self.assertAlmostEqual(ref['estimate'], new['estimate'], delta=1e-9 * max(1.0, abs(ref['estimate'])))

    def test_empty_mean_is_undefined(self):
        from guardtel.executor import ColumnarTable
        from guardtel.query import COLUMNS
        table = ColumnarTable({c: [1, 2] for c in COLUMNS})
        q = {'id': 'x', 'aggregate': {'function': 'mean', 'column': 'IN_BYTES'},
             'predicates': [{'column': 'IN_BYTES', 'operator': 'ge', 'value': 5}]}
        self.assertIsNone(table.execute(q, 10)['estimate'])
        q['aggregate'] = {'function': 'count', 'column': None}
        self.assertEqual(table.execute(q, 10)['estimate'], 0)


if __name__ == '__main__':
    unittest.main()
