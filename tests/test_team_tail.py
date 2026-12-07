"""Tail correction and uncertainty routing contracts on invented evidence."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from app.summary_tail import TailSummary
    from app.team_hybrid_v2 import route
    HAVE = True
except ImportError:
    HAVE = False


@unittest.skipUnless(HAVE, 'numerical runtime unavailable')
class TailTests(unittest.TestCase):
    def test_tail_is_added_before_final_clamp(self):
        document = dict(meta=dict(privacy_guarantee_claimed=False, epsilon_count=.5, epsilon_sum=.5),
            cells={'TCP|22|4': [1, -200]}, tail_excess={'TCP|22|4': 500})
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'summary.json'
            path.write_text(json.dumps(document))
            summary = TailSummary(path)
            query = dict(aggregate=dict(function='sum', column='IN_BYTES'), predicates=[])
            self.assertEqual(summary.answer(query), 300)
            query['aggregate'] = dict(function='count', column=None)
            self.assertEqual(summary.answer(query), 1)

    def base(self, decision='ABSTAIN', estimate=100):
        return dict(query=dict(aggregate=dict(function='count', column=None)),
                    g2_decision=decision, model_estimate=estimate)

    def test_imprecise_fallback_abstains(self):
        self.assertEqual(route(self.base(), 1, 20, True)['decision'], 'ABSTAIN')

    def test_precise_fallback_answers_summary(self):
        self.assertEqual(route(self.base(), 100, 2, True)['decision'], 'SUMMARY')

    def test_conflict_and_imprecise_summary_abstains_even_if_g2_passed(self):
        self.assertEqual(route(self.base('ANSWER'), 1, 20, True)['decision'], 'ABSTAIN')

    def test_tail_only_ablation_keeps_old_fallback_behavior(self):
        self.assertEqual(route(self.base(), 1, 20, True, False)['decision'], 'SUMMARY')

    def test_nan_summary_cannot_be_shown(self):
        self.assertEqual(route(self.base(), float('nan'), 0, True)['decision'], 'ABSTAIN')


if __name__ == '__main__':
    unittest.main()
