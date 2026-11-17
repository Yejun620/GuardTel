"""Pure manual intervals: no dataset, noisy draw or scored-prediction replay."""
from fractions import Fraction
import importlib.util
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from guardtel.point_selection import select_point, worst_absolute_error


class ExactPointSelection(unittest.TestCase):
    def test_independent_finite_geometry_and_minimax_enumeration(self):
        s = importlib.util.spec_from_file_location('geometry', ROOT/'scripts/verify_point_selection.py')
        checker = importlib.util.module_from_spec(s);s.loader.exec_module(checker)
        r = checker.verify(json.loads(checker.PLAN.read_text()))
        self.assertEqual(r['interval_domain_cases'], 459)
        self.assertGreater(r['certified_competitor_checks'], 1000)
        self.assertEqual(r['certificate_failures'], 0)

    def test_certified_midpoint_stays_exactly_unchanged(self):
        d = select_point((2, 4), 6, truth_defined_guaranteed=True)
        self.assertTrue(d['accepted']);self.assertEqual(d['answer'], 3)
        self.assertEqual(d['reason'], 'midpoint_preserved')

    def test_projection_adds_feasible_answer_when_midpoint_is_not_certified(self):
        d = select_point((2, 5), 6, truth_defined_guaranteed=True)
        self.assertEqual(d['answer'], 3);self.assertEqual(d['allowable'], (Fraction(5, 2), 3))
        self.assertEqual(d['reason'], 'midpoint_projected')

    def test_sharp_zero_and_public_upper_boundary_do_not_drift(self):
        for value in (0, Fraction(1, 3), 7, 10**80):
            d = select_point((value, value), value, truth_defined_guaranteed=True)
            self.assertEqual(d['answer'], value)
            self.assertEqual(worst_absolute_error(d['answer'], (value, value)), 0)

    def test_subunit_kink_and_inclusive_half_error_boundary(self):
        d = select_point((0, 1), 1, truth_defined_guaranteed=True)
        self.assertEqual(d['answer'], Fraction(1, 2))
        d = select_point((Fraction(1, 3), Fraction(2, 3)), 1, truth_defined_guaranteed=True)
        self.assertEqual(d['answer'], Fraction(1, 2));self.assertIs(type(d['answer']), Fraction)
        self.assertEqual(select_point((1, 3), 3, truth_defined_guaranteed=True)['answer'], Fraction(3, 2))

    def test_missing_inconsistent_out_of_domain_and_undefined_inputs_abstain(self):
        for interval, domain, defined in ((None, 3, True), ((2, 1), 3, True), ((0, 4), 3, True), ((0, 0), 3, False), ((1, 4), 4, True)):
            d = select_point(interval, domain, truth_defined_guaranteed=defined)
            self.assertFalse(d['accepted']);self.assertIsNone(d['answer'])

    def test_float_boolean_negative_and_missing_definedness_are_refused(self):
        for value in (0.5, True, -1, float('nan'), float('inf'), '1/2'):
            with self.assertRaises(ValueError):select_point((0, value), 3, truth_defined_guaranteed=True)
        with self.assertRaises(ValueError):select_point((0, 1), 1, truth_defined_guaranteed=1)
        with self.assertRaises(TypeError):select_point((0, 1), 1)
        with self.assertRaises(ValueError):select_point((0,), 1, truth_defined_guaranteed=True)

    def test_minimax_does_not_imply_individual_truth_dominance(self):
        d = select_point((2, 4), 6, truth_defined_guaranteed=True);old = Fraction(5, 2)
        self.assertGreater(abs(d['answer']-2), abs(old-2))
        self.assertLess(worst_absolute_error(d['answer'], (2, 4)), worst_absolute_error(old, (2, 4)))


if __name__ == '__main__':unittest.main()
