"""GuardTel-3 tests on invented data only (no model, no raw archive, no truth)."""
import json
import math
import tempfile
import unittest
from pathlib import Path

from studio.engine import Studio
from studio.guard3 import EDGES, Summary, byte_bucket, decide, fits, relax, signals
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_studio import FakeGen  # noqa: E402


def table(cells, eps=(0.5, 0.5)):
    d = tempfile.mkdtemp()
    p = Path(d) / 't.json'
    p.write_text(json.dumps({'meta': {'epsilon_count': eps[0], 'epsilon_sum': eps[1]}, 'cells': cells}))
    return Summary(p)


Q = lambda f, col, preds: {'aggregate': {'function': f, 'column': col}, 'predicates': preds}  # noqa: E731


class Guard3Tests(unittest.TestCase):
    def test_fits_and_relax(self):
        self.assertTrue(fits(Q('count', None, [{'column': 'PROTOCOL', 'operator': 'eq', 'value': 17},
                                               {'column': 'L4_DST_PORT', 'operator': 'eq', 'value': 53}])))
        self.assertFalse(fits(Q('count', None, [{'column': 'OUT_PKTS', 'operator': 'ge', 'value': 2}])))
        self.assertFalse(fits(Q('count', None, [{'column': 'L4_DST_PORT', 'operator': 'eq', 'value': 50000}])))
        self.assertTrue(fits(Q('sum', 'IN_BYTES', [{'column': 'IN_BYTES', 'operator': 'ge', 'value': 1024}])))
        r = relax(Q('mean', 'FLOW_DURATION_MILLISECONDS', [{'column': 'PROTOCOL', 'operator': 'eq', 'value': 6},
                                                           {'column': 'OUT_PKTS', 'operator': 'ge', 'value': 2}]))
        self.assertEqual((r['aggregate']['function'], len(r['predicates'])), ('count', 1))

    def test_buckets(self):
        self.assertEqual([byte_bucket(x) for x in (0, 127, 128, 1024, 65535, 10**7)], [0, 0, 1, 2, 3, 4])
        self.assertEqual(len(EDGES), 4)

    def test_summary_sums_unclamped_boxes(self):
        s = table({'UDP|53|0': [10, 500], 'UDP|53|1': [-2, -100], 'TCP|80|2': [5, 9000]})
        self.assertEqual(s.answer(Q('count', None, [{'column': 'L4_DST_PORT', 'operator': 'eq', 'value': 53}])), 8)
        self.assertEqual(s.answer(Q('count', None, [{'column': 'PROTOCOL', 'operator': 'eq', 'value': 1}])), 0)
        self.assertIsNone(s.answer(Q('count', None, [{'column': 'OUT_PKTS', 'operator': 'ge', 'value': 2}])))

    def test_three_decisions(self):
        base = {'undefined': False, 'estimate': 100.0, 'spread': 0.05, 'anchor_gap': 0.0, 'fits': True,
                'summary_answer': 120.0, 'relaxed': Q('count', None, [])}
        p = {'lambda': 0.0, 'threshold': 0.2}
        self.assertEqual(decide(base, p)['decision'], 'ANSWER')
        self.assertEqual(decide(dict(base, spread=0.9), p)['decision'], 'SUMMARY')
        no_fit = dict(base, spread=0.9, fits=False, summary_answer=None,
                      relaxed=Q('count', None, [{'column': 'PROTOCOL', 'operator': 'eq', 'value': 6}]))
        d = decide(no_fit, p)
        self.assertEqual(d['decision'], 'ABSTAIN')
        self.assertIn('PROTOCOL', d['suggestion'])
        self.assertEqual(decide(dict(base, undefined=True, estimate=None, fits=False, summary_answer=None),
                                p)['decision'], 'ABSTAIN')

    def test_r1_blind_spot_rule(self):
        base = {'undefined': False, 'estimate': 0.0, 'spread': 0.0, 'anchor_gap': 0.0, 'fits': True,
                'summary_answer': 395.0, 'summary_sd': 8.0, 'function': 'count', 'relaxed': Q('count', None, [])}
        p = {'lambda': 0.0, 'threshold': 0.2}
        self.assertEqual(decide(base, p)['decision'], 'ANSWER')                       # v1: trusts agreeing zeros
        d = decide(base, dict(p, direct_check=True))
        self.assertEqual((d['decision'], d['answer'], d['rule']), ('SUMMARY', 395.0, 'R1'))
        small = dict(base, summary_answer=9.0)                                         # within the 10-flow floor
        self.assertEqual(decide(small, dict(p, direct_check=True))['decision'], 'ANSWER')
        noisy = dict(base, estimate=300.0, summary_answer=395.0, summary_sd=60.0)       # gap 95 < 2 sigma
        self.assertEqual(decide(noisy, dict(p, direct_check=True))['decision'], 'ANSWER')

    def test_signals_run_without_raw_data(self):
        studio = Studio(generator=FakeGen(), archive_rows=20000)
        s = signals(studio, table({'UDP|53|0': [5000, 1e5]}),
                    Q('count', None, [{'column': 'L4_DST_PORT', 'operator': 'eq', 'value': 53}]), seeds=(1, 2), rows=300)
        self.assertTrue(s['fits'])
        self.assertTrue(math.isfinite(s['spread']))


if __name__ == '__main__':
    unittest.main()
