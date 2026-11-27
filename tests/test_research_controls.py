"""Development selection and one-shot holdout controls on invented metrics."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import run_team_research_extension as run


class ResearchControls(unittest.TestCase):
    def test_selection_uses_both_development_scopes_and_rejects_no_answers(self):
        rule=dict(max_risk_each_seed=.05,min_development_coverage=.75,min_stress_coverage=.5,min_general_development_coverage=.5)
        m=dict(selection_rule=rule,cases=[dict(n=20000,cost=dict(common_deflate6_bytes=1000))])
        def arm(cost,coverage,risk=0):
            return dict(kind='grid',level='example',cost=dict(common_deflate6_bytes=cost),
                        metrics=dict(coverage=coverage,risk=risk,strata=dict(general=dict(coverage=coverage))))
        report=dict(suites=dict(development=dict(arms={'small':arm(10,.8),'large':arm(20,1)}),
                               stress_development=dict(arms={'small':arm(10,.6),'large':arm(20,.9)})))
        self.assertEqual(run.select_candidate(report,m)['selected_id'],'small')
        report['suites']['stress_development']['arms']['small']=arm(10,.49)
        self.assertEqual(run.select_candidate(report,m)['selected_id'],'large')
        report['suites']['development']['arms']['large']=arm(20,0,None)
        self.assertIsNone(run.select_candidate(report,m)['selected_id'])

    def test_existing_final_freeze_blocks_another_serving_run(self):
        with tempfile.TemporaryDirectory() as directory:
            out=Path(directory);(out/'fresh_final').mkdir()
            (out/'manifest.json').write_text('{}')
            (out/'selection.json').write_text(json.dumps(dict(selected=dict(kind='grid',level='medium'))))
            (out/'fresh_final/freeze.json').write_text('{}')
            with patch.object(run,'OUT',out), patch.object(run,'load_manifest',return_value=dict(definitions=dict(suites={}))), \
                    patch.object(run,'run_predictions') as serving:
                with self.assertRaises(FileExistsError):run.final()
                serving.assert_not_called()

    def test_metrics_do_not_call_zero_coverage_zero_risk(self):
        q=dict(id='x',stratum='general',aggregate=dict(function='count',column=None))
        m=run.measures([None],[q],{'x':dict(truth=100,support=100)},dict(serious_error=dict(tau_rel=.5,tau_abs={'count':10})))
        self.assertEqual(m['coverage'],0)
        self.assertIsNone(m['risk'])
