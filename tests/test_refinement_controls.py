from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from scripts import run_guard_refinement as run


class RefinementControls(unittest.TestCase):
    def test_final_marker_refuses_another_inference(self):
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory);(out/'final').mkdir()
            with patch.object(run,'OUT',out),patch.object(run,'predict') as inference:
                with self.assertRaises(FileExistsError):run.consume_final({}, {})
                inference.assert_not_called()

    def test_model_extension_must_add_coverage_on_every_seed(self):
        rule=dict(service_min_family_coverage=.75,model_min_family_coverage=.60,max_dev_risk=.05,
                  min_model_coverage_gain=.01,max_model_bytes=1000)
        m=dict(selection=rule,synopses={'x':dict(cost=dict(common_deflate6_bytes=100))})
        def metric(cov):
            return dict(coverage=cov,risk=.01,acceptable_answer_rate=cov-.01,
                        families={'public':dict(coverage=cov),'midpoint':dict(coverage=cov)})
        cases={f'{arm}_seed{s}':{'x/summary':metric(.8),'x/calibrated_projection':metric(.85)}
               for arm in run.ARMS for s in run.SEEDS}
        costs={case:{'x':dict(common_deflate6_bytes=900)} for case in cases}
        report=dict(suites=dict(development=dict(cases=cases)))
        result=run.select(m,report,costs)
        self.assertIsNotNone(result['primary_model_extension'])
        for arm in run.ARMS:cases[f'{arm}_seed44']['x/calibrated_projection']=metric(.8)
        result=run.select(m,report,costs)
        self.assertIsNone(result['primary_model_extension'])
        self.assertEqual(result['primary_service']['synopsis'],'x')


if __name__=='__main__':unittest.main()
