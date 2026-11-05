import unittest
from research.evaluator import evaluate


class EvaluatorTests(unittest.TestCase):
    rows = [{'port': 80, 'bytes': 200}, {'port': 443, 'bytes': -5}]

    def test_scaling_and_clipping(self):
        self.assertEqual(evaluate(self.rows, [('port', 'eq', 80)], archive_rows=100, byte_cap=100),
                         {'count': 50, 'sum_bytes': 5000})

    def test_zero_and_range_boundary(self):
        self.assertEqual(evaluate(self.rows, [('port', 'range', (81, 443))], archive_rows=2, byte_cap=100),
                         {'count': 0, 'sum_bytes': 0})

    def test_oracle_and_repeated_sample_agree(self):
        options = dict(archive_rows=2, byte_cap=100)
        self.assertEqual(evaluate(self.rows, [], **options), evaluate(self.rows * 3, [], **options))

    def test_invalid_input(self):
        for rows in ([], [{'port': 80, 'bytes': float('nan')}]):
            with self.assertRaises(ValueError):
                evaluate(rows, [], archive_rows=2, byte_cap=100)


if __name__ == '__main__':
    unittest.main()
