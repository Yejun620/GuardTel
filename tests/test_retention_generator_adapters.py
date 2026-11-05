"""Generator/hybrid integration on invented records, never real telemetry."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from research import count_adapters as ca
from research import generator_adapters as ga
from research.nf_ton_iot import serving_encoding

AVAILABLE = all(importlib.util.find_spec(p) for p in ('torch', 'pandas', 'opacus'))


@unittest.skipUnless(AVAILABLE, 'Separate count-comparison or original research environment required')
class GeneratorAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.encoding = serving_encoding()
        cls.encoding.update(byte_cap=1, packet_cap=1, byte_edges=[0, 1, 2], packet_edges=[0, 1, 2])
        cls.domain = {'protocol': 4, 'port': 6, 'bytes': 2, 'packets': 2}
        rng = np.random.default_rng(99)
        cls.rows = np.column_stack([rng.integers(n, size=32) for n in cls.domain.values()])
        cls.measured = ca.measure(cls.rows, cls.domain, [list(cls.domain)], public_n=32, epsilon=2., seed=7)
        cls.source = ga.common_input(cls.measured, encoding=cls.encoding)
        cls.options = dict(hidden=4, latent=2, epochs=2, training_rows=64, batch_size=16, seed=37, serving_draws=64)
        cls.generator = ga.fit_generator(cls.source, **cls.options)
        cls.queries = [dict(id='fixture-'+label, split='development', aggregate='count', predicates=[dict(field='protocol', op='eq', value=label)]) for label in ('TCP', 'UDP')]

    def test_single_release_ledger_and_no_hidden_encoder_or_samples(self):
        self.assertEqual(self.generator['private_input'], self.source['private_input'])
        self.assertEqual(self.generator['private_input']['downstream_epsilon'], 0.)
        self.assertEqual(self.source['private_input']['ledger']['epsilon_parts'], [2.])
        self.assertTrue(all(k.startswith(('base_net.', 'categorical_net.')) for k in self.generator['weights']))
        with self.assertRaises(ValueError):
            bad = copy.deepcopy(self.source)
            bad['tables'][0].flat[0] += 1
            ga.fit_generator(bad, **self.options)
        with self.assertRaises(ValueError):
            bad = copy.deepcopy(self.encoding)
            bad['port_labels'] = [0]
            ga.common_input(self.measured, encoding=bad)

    def test_training_is_seeded_and_preserves_global_torch_rng(self):
        import torch
        before = torch.random.get_rng_state().clone()
        fitted = ga.fit_generator(self.source, **self.options)
        self.assertTrue(torch.equal(before, torch.random.get_rng_state()))
        for k, value in fitted['weights'].items():
            np.testing.assert_array_equal(value, self.generator['weights'][k])

    def test_numpy_serving_matches_actual_upstream_decoder(self):
        import torch
        from prvtel.models.VAE_corr import Decoder
        decoder = Decoder(2, 0, num_categories=list(self.domain.values()), hidden_dim=4)
        keys = decoder.load_state_dict({k: torch.from_numpy(v) for k, v in self.generator['weights'].items()}, strict=False)
        self.assertTrue(all(k.startswith('continuous_mean_net.') for k in keys.missing_keys))
        self.assertFalse(keys.unexpected_keys)
        z = np.random.default_rng(self.generator['config']['serving_seed']).normal(size=(64, 2)).astype(np.float32)
        with torch.no_grad():
            logits = decoder(torch.from_numpy(z))[0]
            expected = [torch.softmax(x, dim=1).numpy() for x in torch.split(logits, list(self.domain.values()), dim=1)]
        actual = ga.probabilities(self.generator)
        for field, values in zip(self.domain, expected):
            np.testing.assert_allclose(actual[field], values, atol=1e-7, rtol=1e-6)
        self.assertAlmostEqual(ca.answer(self.generator, {f:list(range(n)) for f,n in self.domain.items()}), 32.)
        self.assertEqual(ca.answer(self.generator, {'bytes': []}), 0.)
        self.assertEqual(ca.answer(self.generator, {}), 32.)

    def test_hybrid_routes_supported_summaries_and_falls_back(self):
        state = ga.fit_hybrid(self.source, self.generator, self.queries, byte_cap=100000)
        self.assertTrue(state['summaries'])
        self.assertEqual(state['private_input'], self.source['private_input'])
        query = {'protocol': [0]}
        self.assertAlmostEqual(ca.answer(state, query), ca.answer(self.source, query))
        full = {f:[0] for f in self.domain}
        self.assertAlmostEqual(ca.answer(state, full), ca.answer(self.generator, full))
        self.assertTrue(all(len(s['fields']) <= 3 for s in state['summaries']))

    def test_selection_forbids_later_splits_changed_sources_and_too_small_cap(self):
        for split in ('validation', 'final', None):
            q = copy.deepcopy(self.queries)
            q[0]['split'] = split
            with self.subTest(split=split), self.assertRaises(ValueError):
                ga.fit_hybrid(self.source, self.generator, q, byte_cap=100000)
        disguised = dict(split='development', aggregate='count', predicates=[
            dict(field='protocol', op='eq', value='TCP'), dict(field='packets', op='eq', value=0)])
        with self.assertRaisesRegex(ValueError, 'family'):
            ga.fit_hybrid(self.source, self.generator, [disguised], byte_cap=100000)
        different = ga.common_input(ca.measure(self.rows, self.domain, [list(self.domain)], public_n=32, epsilon=2., seed=17), encoding=self.encoding)
        with self.assertRaises(ValueError):
            ga.fit_hybrid(different, self.generator, self.queries, byte_cap=100000)
        with self.assertRaisesRegex(ValueError, 'exceeds retention cap'):
            ga.fit_hybrid(self.source, self.generator, self.queries, byte_cap=1)

    def test_complete_cap_accounting_and_pickle_free_numpy_only_reload(self):
        hybrid = ga.fit_hybrid(self.source, self.generator, self.queries, byte_cap=10000, strategy='uniform')
        for state in (self.source, self.generator, hybrid):
            with tempfile.TemporaryDirectory() as temp:
                out = Path(temp) / 'retained'
                size = ca.save(state, out, encoding=self.encoding)
                self.assertEqual(size, sum(p.stat().st_size for p in out.iterdir()))
                if state['method'] == 'hybrid':
                    self.assertLessEqual(size, 10000)
                with np.load(out / 'state.npz', allow_pickle=False) as z:
                    self.assertTrue(all(z[k].dtype.kind == 'f' for k in z.files))
                queries = [{}, {'protocol':[0]}, {f:[0] for f in self.domain}]
                expected = [ca.answer(state, q) for q in queries]
                code = '''
import sys,json
sys.modules['torch']=None
sys.modules['prvtel']=None
from research.count_adapters import load,answer
s=load(sys.argv[1])
print(json.dumps([answer(s,q) for q in json.loads(sys.argv[2])]))
'''
                actual = json.loads(subprocess.check_output([sys.executable, '-c', code, str(out), json.dumps(queries)], text=True))
                np.testing.assert_allclose(actual, expected, atol=1e-8)
                restored = ca.load(out)
                self.assertEqual(restored['private_input'], state['private_input'])

    def test_archive_checksum_and_encoding_substitution_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'retained'
            with self.assertRaises(ValueError):
                ca.save(self.generator, out, encoding={})
            self.assertFalse(out.exists())
            ca.save(self.generator, out, encoding=self.encoding)
            with self.assertRaises(FileExistsError):
                ca.save(self.generator, out, encoding=self.encoding)
            with (out / 'state.npz').open('ab') as stream:
                stream.write(b'tamper')
            with self.assertRaisesRegex(ValueError, 'checksum'):
                ca.load(out)

    @unittest.skipUnless(importlib.util.find_spec('mbi'), 'Combined count-comparison environment required')
    def test_pgm_control_shares_exact_release_and_persists_ledger(self):
        # Simplex projection discards a uniform offset; source matching must also
        # bind the ORIGINAL noisy measurement, not only its corrected vector.
        changed = copy.deepcopy(self.measured)
        changed['values'][0] += 1.
        with self.assertRaisesRegex(ValueError, 'differs'):
            ga.fit_pgm_shared(changed, self.source, iterations=100)
        state = ga.fit_pgm_shared(self.measured, self.source, iterations=100)
        self.assertEqual(state['private_input'], self.generator['private_input'])
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'pgm'
            ca.save(state, out, encoding=self.encoding)
            loaded = ca.load(out)
            self.assertEqual(loaded['private_input'], self.source['private_input'])
            self.assertAlmostEqual(ca.answer(loaded, {}), 32.)


if __name__ == '__main__':
    unittest.main()
