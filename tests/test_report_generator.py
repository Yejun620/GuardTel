"""P6-prep: the report generator runs on the calibration dry run and its numbers match report.json."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'runs/p5/calibration/report.json'
sys.path.insert(0, str(ROOT / 'scripts'))


@unittest.skipUnless(SRC.exists(), 'no calibration dry run')
class ReportGenerator(unittest.TestCase):
    def test_generates_and_matches(self):
        subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/p6_make_report.py'), '--suite', 'calibration'],
                       check=True, capture_output=True)
        summary = json.loads((ROOT / 'runs/p6/calibration/summary.json').read_text())
        report = json.loads(SRC.read_text())
        self.assertEqual(summary['outcome'], report['H2']['outcome'])
        for p, v in summary['sr70'].items():
            self.assertEqual(v, report['policies'][p]['sr_at_coverage'])
        for f in summary['figures'].values():
            self.assertTrue((ROOT / f).stat().st_size > 10000, f)
        doc = (ROOT / summary['document']).read_text()
        self.assertIn('NOT evidence', doc)
        self.assertIn(f"{report['policies']['guardtel']['sr_at_coverage']:.3f}", doc)
        self.assertFalse((ROOT / 'docs/reports/40_FINAL_RESULTS.md').exists() and not (ROOT / 'runs/p5/final').exists())

    def test_taxonomy_rules(self):
        from p6_make_report import classify
        base = {'aggregate': 'count', 'truth': 50, 'true_support': 50, 'estimate': 200, 'd_seed': 1.0, 's_var': 1.0}
        self.assertEqual(classify({**base, 'truth': 0, 'true_support': 0}), 'phantom')
        self.assertEqual(classify({**base, 'aggregate': 'mean', 'truth': None, 'true_support': 0}), 'phantom')
        self.assertEqual(classify({**base, 'estimate': 0}), 'missed')
        self.assertEqual(classify({**base, 'd_seed': 0.1, 's_var': 0.1}), 'stable_bias')
        self.assertEqual(classify(base), 'small_group')
        self.assertEqual(classify({**base, 'true_support': 500, 'aggregate': 'sum'}), 'value_magnitude')
        self.assertEqual(classify({**base, 'true_support': 500}), 'large_group_count')


if __name__ == '__main__':
    unittest.main()
