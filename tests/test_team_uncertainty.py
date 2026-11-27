"""Paired bootstrap edge cases with invented groups."""
import unittest
try:
    from scripts.analyze_team_uncertainty import paired_bootstrap
    HAVE=True
except ImportError:
    HAVE=False


@unittest.skipUnless(HAVE,'numerical runtime unavailable')
class PairedUncertaintyTests(unittest.TestCase):
    def test_identical_policies_have_zero_paired_difference(self):
        result=paired_bootstrap([[2,1,2,1],[1,0,1,0]],['a','b'],100)
        for key in ('answered_difference','serious_count_difference','acceptable_answer_difference','serious_rate_difference'):
            self.assertEqual(result[key]['interval_95'],[0.,0.])

    def test_no_answers_has_undefined_risk(self):
        result=paired_bootstrap([[0,0,0,0]],['a'],20)
        self.assertIsNone(result['serious_rate_difference']['mean'])

    def test_group_resampling_keeps_count_sum_pairs_together(self):
        result=paired_bootstrap([[2,2,2,0]],['a'],20)
        self.assertEqual(result['serious_count_difference']['interval_95'],[-2.,-2.])
        self.assertEqual(result['acceptable_answer_difference']['interval_95'],[2.,2.])


if __name__=='__main__':unittest.main()
