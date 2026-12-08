import unittest
from scripts.paper_publish_closeout import scored,aggregate_only


class CloseoutPublicationTests(unittest.TestCase):
    def test_scored_nested_example_is_removed_without_mutating_source(self):
        source={'rows':[{'numeric_answers':2,'serious_errors':1}],
            'examples':[{'question':{'id':'q'},'point':10,'reference':5}]}
        self.assertTrue(scored(source))
        public=aggregate_only('02_seed_family_failures.json',source)
        self.assertFalse(scored(public));self.assertEqual(public['offline_examples_omitted'],1)
        self.assertEqual(public['rows'],source['rows']);self.assertIn('examples',source)

    def test_other_scored_exports_are_rejected(self):
        with self.assertRaises(ValueError):aggregate_only('summary.json',{'rows':[{'id':'q','point':10}]})
        public=aggregate_only('summary.json',{'rows':[{'numeric_answers':10,'numeric_risk':0.1}]})
        self.assertEqual(public['rows'][0]['numeric_answers'],10)


if __name__=='__main__':unittest.main()
