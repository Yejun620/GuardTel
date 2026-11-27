"""Integration routing contracts on invented evidence, without real model or labels."""
import math
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    from app.team_hybrid import combine
    from guardtel.features import FEATURE_NAMES
    HAVE_RUNTIME = True
except ImportError:
    HAVE_RUNTIME = False


@unittest.skipUnless(HAVE_RUNTIME, 'hybrid numerical runtime not installed')
class HybridRoutingTests(unittest.TestCase):
    def signal(self, estimate=100., answerable=True, support=100., disagreement=0., function='count'):
        features = [0.] * len(FEATURE_NAMES)
        features[FEATURE_NAMES.index('log_support')] = math.log10(1 + support)
        features[FEATURE_NAMES.index('log_d_seed')] = math.log1p(disagreement)
        return dict(estimate=estimate, answerable=answerable, features=features, function=function)

    def config(self):
        return dict(params=dict(family='G2', disagreement='d_seed', **{'lambda': 4}), threshold=.277)

    def test_summary_catches_confident_zero(self):
        d = combine(self.signal(estimate=0., support=0.), self.config(), 395., 8., True)
        self.assertEqual(d['g2_decision'], 'ANSWER')
        self.assertEqual((d['decision'], d['estimate']), ('SUMMARY', 395.))

    def test_summary_noise_prevents_false_override(self):
        d = combine(self.signal(estimate=300.), self.config(), 395., 60., True)
        self.assertEqual(d['decision'], 'ANSWER')

    def test_g2_pass_uses_model(self):
        d = combine(self.signal(), self.config(), 120., 5., True)
        self.assertEqual((d['decision'], d['estimate']), ('ANSWER', 100.))

    def test_g2_reject_falls_back_to_supported_summary(self):
        d = combine(self.signal(disagreement=10.), self.config(), 120., 5., True)
        self.assertEqual((d['decision'], d['estimate']), ('SUMMARY', 120.))

    def test_g2_reject_without_summary_abstains(self):
        d = combine(self.signal(disagreement=10.), self.config())
        self.assertEqual((d['decision'], d['estimate']), ('ABSTAIN', None))

    def test_undefined_model_can_use_supported_summary(self):
        d = combine(self.signal(estimate=None, answerable=False), self.config(), 20., 5., True)
        self.assertEqual((d['decision'], d['estimate']), ('SUMMARY', 20.))


if __name__ == '__main__':
    unittest.main()
