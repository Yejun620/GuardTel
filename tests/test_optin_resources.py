"""Fixed measurement aggregation on invented timings, never live queries."""
import copy
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel.optin_resources import ORDER,summarize


def fixture():
    runs=[]
    for mode in ORDER:
        warm=[dict(arity=a,aggregate=fn,seconds=.1 if mode=='consensus' else .12)
              for _ in range(5) for a in (1,2,3) for fn in ('count','sum','mean')]
        runs.append(dict(mode=mode,warm_requests=warm,startup_seconds=.2,first_calibration_seconds=6,
                         first_validation_seconds=3,new_role_seconds=3.2 if mode=='reliability' else None,
                         common_peak_main_rss_bytes=600,common_peak_tree_rss_bytes=600,
                         peak_main_rss_bytes=650 if mode=='reliability' else 600,
                         maximum_sample_gap_seconds=.025,samples=500))
    return runs


class OptinResourceTests(unittest.TestCase):
    def test_fixed_schedule_pairs_counts_and_distinct_cache_peaks(self):
        s=summarize(fixture())
        self.assertEqual(s['modes']['consensus']['warm']['n'],135)
        self.assertEqual(s['modes']['reliability']['warm']['median_seconds'],.12)
        self.assertEqual(s['modes']['reliability']['common_two_role_peak_main_rss_bytes'],[600]*3)
        self.assertEqual(s['modes']['reliability']['full_peak_main_rss_bytes'],[650]*3)
        self.assertEqual(s['modes']['reliability']['first_new_development_role']['n'],3)
        self.assertNotIn('first_new_development_role',s['modes']['consensus'])
        for pair in s['paired_warm_medians']:self.assertAlmostEqual(pair['reliability_minus_consensus_seconds'],.02)
        self.assertTrue(s['no_oracle_scoring']);self.assertFalse(s['final_queries_evaluated'])

    def test_wrong_process_order_or_missing_requests_cannot_be_summarized(self):
        for kind in ('order','requests','categories','nonfinite'):
            runs=fixture()
            if kind=='order':runs.reverse()
            if kind=='requests':runs[0]['warm_requests'].pop()
            if kind=='categories':runs[0]['warm_requests'][0]['arity']=3
            if kind=='nonfinite':runs[0]['warm_requests'][0]['seconds']=float('nan')
            with self.assertRaises(ValueError):summarize(runs)


if __name__=='__main__':unittest.main()
