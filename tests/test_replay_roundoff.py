import unittest
import numpy as np
from app.replay_roundoff import check_replay


class ReplayRoundoffTests(unittest.TestCase):
    def test_allows_small_numeric_drift_without_changing_retained_values(self):
        native=dict(IN_BYTES=np.array([0,1254332,1195949]),PROTOCOL=np.array([6,6,17]))
        replayed=dict(IN_BYTES=np.array([0,1254331,1195947]),PROTOCOL=np.array([6,6,17]))
        before={k:v.copy() for k,v in native.items()}
        result=check_replay(native,replayed,['PROTOCOL'])
        self.assertEqual(result['IN_BYTES']['changed'],2)
        for k in native:self.assertTrue(np.array_equal(before[k],native[k]))

    def test_changed_stream_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'Numeric replay'):
            check_replay(dict(IN_BYTES=np.array([1000,1200000])),dict(IN_BYTES=np.array([1030,1200000])),[])

    def test_categories_always_require_exact_agreement(self):
        with self.assertRaisesRegex(ValueError,'Categorical replay'):
            check_replay(dict(L4_DST_PORT=np.array([100000])),dict(L4_DST_PORT=np.array([100001])),['L4_DST_PORT'])

    def test_missing_and_nonfinite_fields_are_rejected(self):
        with self.assertRaises(ValueError):check_replay({'x':np.array([1])},{},[])
        with self.assertRaises(ValueError):check_replay({'x':np.array([1])},{'x':np.array([np.nan])},[])


if __name__=='__main__':unittest.main()
