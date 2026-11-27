import unittest
from app.refined_guard import project,veto,decisions,record
from scripts.fit_refinement_gate import fit,upper_bound


class IntervalRefinement(unittest.TestCase):
    def test_projection_never_increases_error_and_veto_only_removes_bad_answers(self):
        for lower in range(0,16,3):
            for upper in range(lower,lower+16,3):
                for point in range(-10,50):
                    repaired = project(point,[lower,upper])
                    kept = veto(point,[lower,upper],.5,2)
                    for truth in range(lower,upper+1):
                        self.assertLessEqual(abs(repaired-truth),abs(point-truth))
                        if kept is None:
                            self.assertGreater(abs(point-truth),max(.5*truth,2))

    def test_uncertified_model_does_not_receive_summary_certificate(self):
        feature = dict(query=dict(id='x',aggregate=dict(function='count',column=None)),
                       model_estimate=1000,g2_decision='ANSWER',g2_score=.2,g2_threshold=.3)
        summary = dict(estimate=None,interval=[0,100],exact=False)
        contract = dict(serious_error=dict(tau_rel=.5,tau_abs={'count':10}))
        r = record(feature,summary,contract,.25,'calibrated_projection',{})
        self.assertEqual(r['estimate'],100)
        self.assertIsNone(r['uncertainty']['interval'])
        self.assertFalse(r['uncertainty']['within_tolerance_for_all_interval_values'])
        self.assertIsNone(decisions(feature,summary,contract,None)['calibrated_projection'])


class CalibrationScreen(unittest.TestCase):
    def test_small_zero_error_sample_does_not_pass_as_evidence_of_low_risk(self):
        result = fit([0.]*20,[False]*20,[0.],720)
        self.assertIsNone(result['threshold'])
        self.assertGreater(upper_bound(0,20,.05/720),.1)

    def test_selects_largest_eligible_prefix_and_rejects_all_bad(self):
        scores = list(range(500));errors = [False]*250+[True]*250
        result = fit(scores,errors,[100,200,300,499],720)
        self.assertEqual(result['threshold'],200)
        self.assertIsNone(fit(scores,[True]*500,[100,499],720)['threshold'])
        self.assertEqual(upper_bound(1,1,.01),1)


if __name__=='__main__':unittest.main()
