"""Synthetic adapter/encoding tests; never access the acquired telemetry."""
import importlib.util
import itertools
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from research import count_adapters as ca
from research.nf_ton_iot import encode_row, integer, load_config, serving_encoding


class EncodingTests(unittest.TestCase):
    def row(self, **changes):
        return dict(PROTOCOL='6', L4_DST_PORT='443', IN_BYTES='1', OUT_BYTES='1',
                    IN_PKTS='0', OUT_PKTS='1', **changes)

    def test_public_boundaries_and_clipping(self):
        row = self.row()
        self.assertEqual(encode_row(row), (0, 4, 2, 1))
        row.update(PROTOCOL='255', L4_DST_PORT='65535', IN_BYTES='9007199254740993', OUT_PKTS='999999999')
        cfg = load_config()
        self.assertEqual(encode_row(row), (3, 5, len(cfg['byte_edges']) - 2, len(cfg['packet_edges']) - 2))
        self.assertEqual(integer('9007199254740993'), 9007199254740993)
        self.assertEqual(integer('6.0'), 6)
        self.assertNotIn('Label', serving_encoding())

    def test_invalid_units_fail_without_row_dropping(self):
        for value in ('NaN', 'Infinity', '-1', '1.5', '', None, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                integer(value)
        row = self.row()
        row['PROTOCOL'] = '256'
        with self.assertRaises(ValueError):
            encode_row(row)


class CountAdapterTests(unittest.TestCase):
    def setUp(self):
        self.domain = {'A': 2, 'B': 2, 'C': 2}
        self.rows = np.array(list(itertools.product(range(2), repeat=3)), dtype=int)
        self.cliques = [['A', 'B'], ['B', 'C']]

    def noiseless(self, cliques):
        return dict(domain=self.domain, public_n=len(self.rows), cliques=cliques,
                    values=ca.histograms(self.rows, self.domain, cliques), stddev=[1.] * len(cliques))

    def test_neighbor_sensitivity_and_ledger(self):
        original = ca.histograms(self.rows, self.domain, self.cliques)
        for row in self.rows:
            neighbor = self.rows.copy()
            neighbor[0] = row
            for a, b in zip(original, ca.histograms(neighbor, self.domain, self.cliques)):
                self.assertLessEqual(abs(a - b).sum(), 2)
        kwargs = dict(public_n=8, epsilon=2., seed=7, weights=[.6, .4])
        a = ca.measure(self.rows, self.domain, self.cliques, **kwargs)
        b = ca.measure(self.rows, self.domain, self.cliques, **kwargs)
        for x, y in zip(a['values'], b['values']):
            np.testing.assert_array_equal(x, y)
        self.assertAlmostEqual(sum(a['ledger']['epsilon_parts']), 2.)
        np.testing.assert_allclose(a['stddev'], np.sqrt(2) * 2 / np.array([1.2, .8]))
        with self.assertRaises(ValueError):
            ca.measure(self.rows, self.domain, self.cliques, public_n=8, epsilon=2, seed=1, weights=[1, 1])
        with self.assertRaises(ValueError):
            ca.measure(self.rows, self.domain, self.cliques, public_n=9, epsilon=2, seed=1)

    def test_supported_counts_and_explicit_unsupported(self):
        route = ca.fit_route(self.noiseless(self.cliques))
        self.assertEqual(ca.answer(route, {'A': [0], 'B': [1]}), 2.)
        self.assertIsNone(ca.answer(route, {'A': [0], 'C': [1]}))
        self.assertEqual(ca.answer(route, {}), 8.)
        self.assertEqual(ca.answer(route, {'B': []}), 0.)
        flat = ca.fit_flat(self.noiseless([list(self.domain)]))
        self.assertEqual(ca.answer(flat, {'A': [0, 0], 'C': [1]}), 2.)
        with self.assertRaises(ValueError):
            ca.answer(flat, {'A': [2]})
        with self.assertRaises(ValueError):
            ca.answer(flat, {'unknown': [0]})

    def test_npz_archive_accounting_and_integrity(self):
        for state in (ca.fit_route(self.noiseless(self.cliques)), ca.fit_flat(self.noiseless([list(self.domain)]))):
            with tempfile.TemporaryDirectory() as temp:
                out = Path(temp) / 'retained'
                size = ca.save(state, out, encoding={'fixture': 'public binary categories'})
                self.assertEqual(size, sum(p.stat().st_size for p in out.iterdir()))
                loaded = ca.load(out)
                self.assertEqual(ca.answer(loaded, {'B': [0]}), 4.)
                with self.assertRaises(FileExistsError):
                    ca.save(state, out, encoding={})
                with (out / 'state.npz').open('ab') as stream:
                    stream.write(b'tamper')
                with self.assertRaisesRegex(ValueError, 'checksum'):
                    ca.load(out)

    @unittest.skipUnless(importlib.util.find_spec('mbi'), 'Separate MBI lock environment required')
    def test_pgm_same_measurements_and_pickle_free_fresh_process_reload(self):
        measured = ca.measure(self.rows, self.domain, self.cliques, public_n=8, epsilon=2., seed=7)
        snapshot = [x.copy() for x in measured['values']]
        state = ca.fit_pgm(measured, iterations=200)
        for before, after in zip(snapshot, measured['values']):
            np.testing.assert_array_equal(before, after)
        queries = [{}, {'A': [0], 'C': [1]}, {'A': [1], 'B': [0]}, {'A': [1], 'B': [0], 'C': [0]}]
        expected = [ca.answer(state, q) for q in queries]
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / 'retained'
            size = ca.save(state, out, encoding={'fixture': 'public binary categories'})
            self.assertEqual(size, sum(p.stat().st_size for p in out.iterdir()))
            with np.load(out / 'state.npz', allow_pickle=False) as archive:
                self.assertTrue(all(archive[k].dtype.kind == 'f' for k in archive.files))
            code = '''
import json,sys
from research.count_adapters import load,answer
state=load(sys.argv[1])
print(json.dumps([answer(state,q) for q in json.loads(sys.argv[2])]))
'''
            actual = json.loads(subprocess.check_output([sys.executable, '-c', code, str(out), json.dumps(queries)], text=True))
            np.testing.assert_allclose(actual, expected, atol=1e-8, rtol=1e-9)


if __name__ == '__main__':
    unittest.main()
