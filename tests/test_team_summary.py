"""Check clipping, full box support and invalid input using invented flows."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
try:
    import pandas as pd
    from scripts.build_team_summary import build_cells
    HAVE_RUNTIME = True
except ImportError:
    HAVE_RUNTIME = False


@unittest.skipUnless(HAVE_RUNTIME, 'numpy/pandas not installed')
class TeamSummaryTests(unittest.TestCase):
    def frame(self, size):
        return pd.DataFrame([dict(PROTOCOL=6, L4_DST_PORT=22, IN_BYTES=size)])

    def test_last_bucket_clips_bytes_and_retains_empty_boxes(self):
        one = build_cells(self.frame(262144))
        huge = build_cells(self.frame(10**9))
        self.assertEqual(one, huge)
        self.assertEqual(len(one), 1200)
        self.assertIn('UDP|22|0', one)

    def test_negative_bytes_rejected(self):
        with self.assertRaises(ValueError):
            build_cells(self.frame(-1))

    def test_non_integer_bytes_rejected(self):
        with self.assertRaises(ValueError):
            build_cells(self.frame(12.5))


if __name__ == '__main__':
    unittest.main()
