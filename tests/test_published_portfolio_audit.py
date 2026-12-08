"""Data-free denominator, formatting and JSON-pointer cases for the portfolio audit."""
import importlib.util
import hashlib
from pathlib import Path
import sys
import subprocess
import unittest

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'scripts'))
spec=importlib.util.spec_from_file_location('portfolio',ROOT/'scripts/audit_published_portfolio.py')
P=importlib.util.module_from_spec(spec);spec.loader.exec_module(P)


class PortfolioTests(unittest.TestCase):
    def test_cli_starts_under_isolated_python(self):
        result=subprocess.run([sys.executable,'-I','-B',str(ROOT/'scripts/audit_published_portfolio.py'),'--help'],
            text=True,capture_output=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('--ref',result.stdout)

    def test_defined_and_empty_counts_need_not_partition_requests(self):
        row=dict(queries=10,numeric_answers=8,invalid_numeric_on_undefined=2,numeric_serious_errors=3,
                 reference_defined=8,reference_empty=6,service_answers=8,unsafe_answers=5)
        ratios=P.metric_ratios(row)
        self.assertEqual(ratios['defined_numeric_coverage'],.75)
        self.assertEqual(ratios['numeric_risk'],.5)
        self.assertEqual(ratios['service_risk'],.625)

    def test_no_valid_numeric_answers_has_undefined_numeric_risk(self):
        row=dict(query_seed_pairs=10,numeric_answers=2,invalid_numeric_on_undefined=2,serious_errors=0,
                 service_answers=2,unsafe_answers=2)
        self.assertIsNone(P.metric_ratios(row)['numeric_risk'])
        self.assertEqual(P.metric_ratios(row)['service_risk'],1)

    def test_json_pointer_handles_escaped_keys_and_arrays(self):
        value={'a/b':[{'tilde~key':17}]}
        self.assertEqual(P.resolve(value,'/a~1b/0/tilde~0key'),17)
        self.assertIs(P.resolve(value,''),value)
        with self.assertRaises(ValueError):P.resolve(value,'a/b')

    def test_claim_rendering_preserves_percent_and_byte_unit_distinction(self):
        self.assertEqual(P.rendered_claim(dict(value=.03046875,format='percent',digits=2)),'3.05')
        self.assertEqual(P.rendered_claim(dict(value=658156/1024,format='float',digits=1)),'642.7')
        self.assertEqual(P.rendered_claim(dict(value=1280,format='int',digits=2)),'1280')

    def test_recursive_walk_preserves_metric_context(self):
        value={'all':{'numeric_risk':.2},'nonempty':[{'numeric_risk':.3}]}
        rows=dict(P.walk(value))
        self.assertEqual(rows['/nonempty/0']['numeric_risk'],.3)
        self.assertEqual(rows['/all']['numeric_risk'],.2)

    def test_seed_membership_accepts_order_but_not_duplicates_or_missing_runs(self):
        self.assertTrue(P.same_seed_membership(['48','49','42','43','44'],[42,43,44,48,49]))
        self.assertFalse(P.same_seed_membership(['42','42','43'],[42,43,44]))
        self.assertFalse(P.same_seed_membership(['42','43'],[42,43,44]))

    def test_renamed_public_source_is_found_before_later_checks_read_it(self):
        audit=P.PortfolioAudit.__new__(P.PortfolioAudit)
        audit.paths={'paper/results/renamed_resource_results.json','models/bank.npz'}
        audit.inputs={};seen=[]
        data=b'{"rows": []}'
        def blob(path):
            seen.append(path);audit.inputs[path]=hashlib.sha256(data).hexdigest();return data
        audit.blob=blob
        catalog=audit.public_json_digest_catalog()
        self.assertEqual(catalog[hashlib.sha256(data).hexdigest()],['paper/results/renamed_resource_results.json'])
        self.assertEqual(seen,['paper/results/renamed_resource_results.json'])


if __name__=='__main__':unittest.main()
