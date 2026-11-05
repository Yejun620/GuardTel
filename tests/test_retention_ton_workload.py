"""New public workload/compiler tests, using invented records only."""
import hashlib
import itertools
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from research import ton_workload as work
from research import count_adapters as ca
from research.nf_ton_iot import encode_row, load_config


def query(field, op, value):
    return dict(aggregate='count', predicates=[dict(field=field, op=op, value=value)])


class TonWorkloadTests(unittest.TestCase):
    def test_repository_definitions_match_export_and_hashes(self):
        folder = Path('research/workloads/ton-count-v1')
        for name, expected in work.artifacts().items():
            self.assertEqual((folder / name).read_bytes(), expected, name)

    def test_complete_disjoint_family_partition_and_counts(self):
        allq = work.build()
        fields = ['protocol', 'port', 'bytes', 'packets']
        expected = {tuple(c) for n in range(5) for c in itertools.combinations(fields, n)}
        families = [{tuple(f) for f in fs} for fs in work.FAMILIES.values()]
        self.assertEqual(set.union(*families), expected)
        for a, b in itertools.combinations(families, 2):
            self.assertFalse(a & b)
        self.assertTrue(all(q['split'] == 'final' for q in allq if len(q['predicates']) == 4))
        self.assertEqual({s: sum(q['split'] == s for q in allq) for s in work.FAMILIES},
                         {'development': 201, 'validation': 135, 'final': 864})
        self.assertEqual(len({q['id'] for q in allq}), 1200)

    def test_all_generated_queries_match_independent_raw_fixture_counts(self):
        cfg = load_config()
        points = [0, 1, 3, 4, 31, 32, 63, 64, 1023, 1024, 16383, 16384, 1048576, 1048583]
        raw, semantic = [], []
        for i in range(84):
            p = [6, 17, 1, 42][i % 4]
            d = [0, 22, 53, 80, 443, 50000][i % 6]
            b, k = points[i % len(points)], points[(i * 5 + 2) % len(points)]
            raw.append(dict(PROTOCOL=str(p), L4_DST_PORT=str(d), IN_BYTES=str(b), OUT_BYTES='0', IN_PKTS=str(k), OUT_PKTS='0'))
            semantic.append(dict(protocol={6: 'TCP', 17: 'UDP', 1: 'ICMP'}.get(p, 'OTHER'),
                                 port=d if d in [0, 22, 53, 80, 443] else 'OTHER',
                                 bytes=min(b, 1048576), packets=min(k, 65536)))
        rows = np.array([encode_row(r) for r in raw], int)
        domain = {'protocol': 4, 'port': 6, 'bytes': 21, 'packets': 17}
        state = ca.fit_flat(dict(domain=domain, public_n=len(rows), cliques=[list(domain)],
                                 values=ca.histograms(rows, domain, [list(domain)])))
        def matches(row, predicates):
            for p in predicates:
                x, v = row[p['field']], p['value']
                if p['op'] == 'eq' and x != v:
                    return False
                if p['op'] == 'in' and x not in v:
                    return False
                if p['op'] == 'range' and not v[0] <= x < v[1]:
                    return False
            return True
        for q in work.build(cfg):
            expected = sum(matches(r, q['predicates']) for r in semantic)
            compiled = work.compile_query(q, cfg)
            self.assertEqual(compiled['status'], 'supported')
            self.assertEqual(ca.answer(state, compiled['conditions']), expected, q['id'])

    def test_threshold_and_clipped_support_semantics(self):
        self.assertEqual(work.compile_query(query('bytes', 'range', [0, 2]))['conditions'], {'bytes': [0, 1]})
        self.assertEqual(work.compile_query(query('packets', 'eq', 1))['conditions'], {'packets': [1]})
        self.assertEqual(work.compile_query(query('bytes', 'lt', -1))['conditions'], {'bytes': []})
        self.assertEqual(work.compile_query(query('bytes', 'ge', 2000000))['conditions'], {'bytes': []})
        self.assertEqual(work.compile_query(query('bytes', 'eq', -1))['conditions'], {'bytes': []})
        self.assertEqual(work.compile_query(query('bytes', 'range', [-5, 2000000]))['conditions'], {'bytes': list(range(21))})
        self.assertEqual(work.compile_query(query('bytes', 'ge', 0))['conditions'], {'bytes': list(range(21))})

    def test_partial_bins_and_other_are_not_silently_broadened(self):
        for q in [query('bytes', 'lt', 10), query('packets', 'range', [3, 32]), query('bytes', 'eq', 1048576)]:
            self.assertEqual(work.compile_query(q), dict(status='unsupported_partial_bin', conditions=None))
        self.assertEqual(work.compile_query(query('port', 'eq', 'OTHER'))['conditions'], {'port': [5]})
        self.assertEqual(work.compile_query(query('port', 'eq', 12345))['conditions'], None)
        self.assertEqual(work.compile_query(query('port', 'range', [0, 1024]))['status'], 'unsupported_category_operator')

    def test_intersection_deduplication_and_explicit_empty_set(self):
        q = dict(aggregate='count', predicates=[dict(field='protocol', op='in', value=['TCP', 'UDP', 'UDP']),
                                               dict(field='protocol', op='eq', value='ICMP')])
        self.assertEqual(work.compile_query(q)['conditions'], {'protocol': []})
        self.assertEqual(work.compile_query(query('port', 'in', []))['conditions'], {'port': []})
        self.assertEqual(work.compile_query(dict(aggregate='count', predicates=[]))['conditions'], {})

    def test_malformed_definitions_fail(self):
        for q in [[], dict(aggregate='sum_bytes', predicates=[]), query('IPV4_SRC_ADDR', 'eq', 'x'),
                  query('bytes', 'range', [10, 0]), query('bytes', 'lt', 2.5),
                  query('bytes', 'lt', True), query('port', 'eq', True),
                  query('protocol', 'eq', 6), query('port', 'in', 'OTHER')]:
            with self.subTest(q=q), self.assertRaises(ValueError):
                work.compile_query(q)

    def test_export_hashes_reproducibility_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as temp, patch('zipfile.ZipFile', side_effect=AssertionError('No data access permitted')):
            out = Path(temp) / 'definitions'
            work.export(out)
            work.verify(out)
            manifest = json.loads((out / 'manifest.json').read_text())
            self.assertEqual(manifest['queries_sha256'], hashlib.sha256((out / 'queries.json').read_bytes()).hexdigest())
            self.assertEqual(manifest['compiled_sha256'], hashlib.sha256((out / 'compiled.json').read_bytes()).hexdigest())
            self.assertEqual(manifest['encoding_sha256'], 'f85be9250cf88a00048b2a575bd4da8a6349a62e88bce40ed3ff96661d27f0d3')
            with self.assertRaises(FileExistsError):
                work.export(out)
            (out / 'compiled.json').write_text('[]\n')
            with self.assertRaisesRegex(ValueError, 'provenance changed'):
                work.verify(out)


if __name__ == '__main__':
    unittest.main()
