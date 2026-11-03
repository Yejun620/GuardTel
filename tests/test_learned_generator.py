"""Opt-in full-runtime test: GUARDTEL_TEST_ARTIFACT points to a verified bundle."""
import os
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

@unittest.skipUnless(os.environ.get('GUARDTEL_TEST_ARTIFACT'), 'requires full runtime and model artifact')
class LearnedGeneratorTest(unittest.TestCase):
    def test_fresh_reproducible_generation_without_raw_data(self):
        from guardtel.generator import PrvTelGenerator
        import random
        import numpy as np
        import torch
        # Reject any attempt to read training/raw/saved-output files, even on this server.
        def guard(event, args):
            if event == 'open' and isinstance(args[0], (str, bytes)):
                path = os.fsdecode(args[0])
                if path.startswith('/home/yjlee/CSE310/') or Path(path).name in ('reference_input.csv','training.parquet','synthetic.csv'):
                    raise RuntimeError('Forbidden source access: '+path)
        sys.addaudithook(guard)
        g = PrvTelGenerator(os.environ['GUARDTEL_TEST_ARTIFACT'], batch_size=64)
        random.seed(8); np.random.seed(8); torch.manual_seed(8)
        before=(random.getstate(), np.random.get_state(), torch.get_rng_state().clone())
        a=g.sample(42,130)
        self.assertEqual(a,g.sample(42,130))
        self.assertNotEqual(a,g.sample(43,130))
        self.assertEqual(len(a),130)
        self.assertEqual(list(a[0]),g.columns)
        self.assertTrue(all(type(v) is int and v >= 0 for row in a for v in row.values()))
        self.assertEqual(g.sample(42,0),[])
        with self.assertRaises(ValueError): g.sample(42,-1)
        self.assertEqual(before[0],random.getstate())
        np.testing.assert_equal(before[1],np.random.get_state())
        self.assertTrue(torch.equal(before[2],torch.get_rng_state()))
if __name__ == '__main__': unittest.main()
