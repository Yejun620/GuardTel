"""Independent-audit regression cases: metric denominator and split mistakes."""
import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('audit',Path(__file__).resolve().parents[1]/'scripts/audit_team_evaluation.py')
A=importlib.util.module_from_spec(spec);spec.loader.exec_module(A)


class AuditTests(unittest.TestCase):
    def test_numeric_risk_excludes_undefined_answers_but_service_risk_counts_them(self):
        row=dict(query_seed_pairs=20,numeric_answers=10,invalid_numeric_on_undefined=2,
            serious_errors=2,service_answers=12,unsafe_answers=4,
            model_added_answers=4,model_added_unsafe=1)
        metrics=A.metric_expectations(row)
        self.assertEqual(metrics['numeric_risk'],.25)
        self.assertEqual(metrics['service_risk'],1/3)
        self.assertEqual(metrics['model_added_risk'],.25)
        self.assertNotEqual(metrics['numeric_risk'],2/10)

    def test_no_answers_has_undefined_risk_not_zero(self):
        row=dict(query_seed_pairs=20,numeric_answers=0,invalid_numeric_on_undefined=0,
            serious_errors=0,service_answers=0,unsafe_answers=0)
        self.assertIsNone(A.metric_expectations(row)['numeric_risk'])
        self.assertFalse(A.same(None,0))

    def test_nonfinite_ratios_cannot_pass(self):
        self.assertFalse(A.same(float('nan'),float('nan')))
        self.assertFalse(A.same(float('inf'),float('inf')))

    def test_shared_parent_and_predicates_are_detected(self):
        p=[dict(column='IN_BYTES',operator='ge',value=100)]
        rows=[dict(id='a',split='calibration',block='shared',group='a',predicates=p),
              dict(id='b',split='evaluation',block='shared',group='b',predicates=p)]
        checks=A.split_checks(rows)
        self.assertFalse(checks['calibration_evaluation_blocks_disjoint'])
        self.assertFalse(checks['exact_predicate_signatures_disjoint'])
        self.assertTrue(checks['calibration_evaluation_groups_disjoint'])

    def test_duplicate_question_id_is_detected(self):
        rows=[dict(id='same',split='calibration',block='a',group='a',predicates=[]),
              dict(id='same',split='evaluation',block='b',group='b',predicates=[])]
        self.assertFalse(A.split_checks(rows)['unique_query_ids'])


if __name__=='__main__':unittest.main()
