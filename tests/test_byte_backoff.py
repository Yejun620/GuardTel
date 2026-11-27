import unittest
from types import SimpleNamespace
import numpy as np
from app.byte_backoff import ByteBackoff, BACKOFF_SEED_OFFSET


class BackoffTests(unittest.TestCase):
    def corrector(self):
        instance = ByteBackoff.__new__(ByteBackoff)
        def draw(arrays, seed):
            self.assertTrue(np.all(arrays['L4_DST_PORT'] == 53))
            self.assertTrue(np.all(arrays['PROTOCOL'] == 17))
            return np.full(len(arrays['IN_BYTES']), seed, dtype=np.int64), {}
        instance.global_corrector = SimpleNamespace(dst=np.array([53]), proto=np.array([17]), apply=draw)
        return instance

    def test_only_unknown_bytes_change_and_paired_draws_match(self):
        source = dict(L4_DST_PORT=np.array([53,80,53]), PROTOCOL=np.array([17,6,6]), IN_BYTES=np.array([1,2,3]))
        first = np.array([100,2,3]); second = np.array([200,2,3])
        a, info = self.corrector().apply(source, first, 7)
        b, _ = self.corrector().apply(source, second, 7)
        self.assertEqual(a.tolist(), [100,7+BACKOFF_SEED_OFFSET,7+BACKOFF_SEED_OFFSET])
        self.assertEqual(b[0], 200)
        self.assertTrue(np.array_equal(a[1:], b[1:]))
        self.assertEqual(first.tolist(), [100,2,3])
        self.assertEqual(source['IN_BYTES'].tolist(), [1,2,3])
        self.assertEqual(info['backoff_rows'], 2)

    def test_no_unknown_and_empty_inputs(self):
        for n in (0,2):
            source = dict(L4_DST_PORT=np.full(n,53), PROTOCOL=np.full(n,17), IN_BYTES=np.arange(n))
            result, info = self.corrector().apply(source, source['IN_BYTES'], 1)
            self.assertTrue(np.array_equal(result, source['IN_BYTES']))
            self.assertIsNot(result, source['IN_BYTES'])
            self.assertEqual(info['backoff_rows'], 0)


if __name__ == '__main__':
    unittest.main()
