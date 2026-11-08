"""P4: the Streamlit dashboard starts headless and answers a predeclared demo query."""
import os
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
POOLS = ROOT / 'runs/pools/native_nonprivate_seed42_v1_k20_n20000.npz'
try:
    from streamlit.testing.v1 import AppTest
    HAVE = True
except ImportError:
    HAVE = False


@unittest.skipUnless(HAVE and POOLS.exists(), 'streamlit or pool cache not available')
class DashboardSmoke(unittest.TestCase):
    def test_demo_query_abstains_and_logs(self):
        with tempfile.TemporaryDirectory() as d:
            os.environ['GUARDTEL_LOG'] = str(Path(d) / 'log.jsonl')
            try:
                at = AppTest.from_file(str(ROOT / 'app/dashboard.py'), default_timeout=120).run()
                self.assertFalse(at.exception)
                pick = next(o for o in at.selectbox[0].options if o.startswith('D3'))
                at.selectbox[0].select(pick).run()
                at.button[0].click().run()
                self.assertFalse(at.exception)
                self.assertTrue(any('ABSTAIN' in e.value for e in at.error))
                self.assertTrue((Path(d) / 'log.jsonl').exists())
            finally:
                os.environ.pop('GUARDTEL_LOG', None)


@unittest.skipUnless(HAVE and (ROOT / 'runs/p5/calibration/report.json').exists(), 'no evaluator output')
class EvaluatorViewSmoke(unittest.TestCase):
    def test_renders_dry_run_with_warning(self):
        at = AppTest.from_file(str(ROOT / 'app/evaluator_view.py'), default_timeout=120).run()
        self.assertFalse(at.exception)
        self.assertTrue(any('NOT evidence' in w.value for w in at.warning) or at.sidebar.radio[0].value == 'final')


if __name__ == '__main__':
    unittest.main()
