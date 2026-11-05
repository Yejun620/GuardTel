import unittest
from research.validation import objective

class ValidationObjectiveTests(unittest.TestCase):
    def setUp(self):
        self.q=[dict(aggregate='count'),dict(aggregate='sum_bytes')]
    def test_aggregate_balanced_fixed_floors(self):
        self.assertEqual(objective(self.q,[0,0],[1,1048576],50000),1)
        self.assertEqual(objective(self.q,[100,10485760],[110,11534336],50000),.1)
    def test_unsupported_is_ineligible_not_zero_error(self):
        self.assertIsNone(objective(self.q,[0,0],[0,None],50000))
    def test_exact_prediction_zero(self):
        self.assertEqual(objective(self.q,[2,300],[2,300],50000),0)

if __name__=='__main__':unittest.main()
