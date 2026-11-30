"""Selected-source parity, decision behavior and actual retained-only entry point."""
import ast
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np

from app.bilol_backend import (BilolBackend, POLICIES, ROOT, coverage_hint,
                               primary_feature, query_spec, select, verify_sources)
from app.bilol_vendor.calibration.gate_features import features_from_batches
from app.bilol_vendor.calibration.retained_evidence import build, bounds
from app.bilol_vendor.calibration.simple_evidence import freeze
from guardtel.pools import PoolSet
from guardtel.query import COLUMNS

QUERY = dict(id='q', aggregate=dict(function='count', column=None), predicates=[])
CONTRACT = dict(archive_rows=100000, serious_error=dict(
    tau_rel=.5, tau_abs={'count':10, 'sum:IN_BYTES':49368.737}))


def row(protocol=6, port=80, byte=100):
    result = dict.fromkeys(COLUMNS, 0)
    result.update(PROTOCOL=protocol, L4_DST_PORT=port, IN_BYTES=byte)
    return result


def arguments(feature=None, coarse=None, fine=None):
    return dict(query=copy.deepcopy(QUERY), contract=CONTRACT,
                legacy=dict(decision='ABSTAIN', estimate=None, g2_score=1, g2_threshold=0),
                feature=feature or dict(query_id='q', estimate=50., defined=True,
                    support_min=1, support_total=2, relative_se=.01, replicates=2, sample_rows=4),
                auxiliary=dict(query_id='q', support_by_training_seed={'43':0, '44':0}),
                coarse=coarse or dict(exact=False, truth_defined=True, estimate=None, lower=0, upper=1000),
                fine=fine or dict(estimate=None, interval=[0,1000], exact=False))


class BilolIntegrationTests(unittest.TestCase):
    def test_vectorized_features_match_upstream_row_executor(self):
        batches = [[row(byte=3), row(protocol=17, byte=8)],
                   [row(byte=5), row(byte=11)],
                   [row(protocol=17, byte=2), row(protocol=17, byte=6)]]
        arrays = {name: np.array([r[name] for batch in batches for r in batch], dtype=np.int64)
                  for name in COLUMNS}
        pools = PoolSet(arrays, np.repeat(np.arange(3), 2), 3)
        for function, column in (('count',None), ('sum','IN_BYTES')):
            for protocol in (6, 17, 255):
                query = dict(QUERY, aggregate=dict(function=function, column=column),
                             predicates=[dict(column='PROTOCOL', operator='eq', value=protocol)])
                expected = features_from_batches(batches, [query], 100)[0]
                actual = primary_feature(query, pools, 100)
                for key in expected:
                    if key in ('estimate','relative_se'):
                        self.assertAlmostEqual(actual[key], expected[key], places=12)
                    else:
                        self.assertEqual(actual[key], expected[key])

    def test_original_zero_support_consensus_is_active(self):
        args = arguments()
        args['feature'].update(estimate=0., support_min=0, support_total=0, relative_se=0.)
        args['auxiliary']['support_by_training_seed']['44'] = 1
        variance = select(policy='bilol_variance', **args)
        consensus = select(policy='bilol_consensus', **args)
        self.assertEqual(variance['decision'], 'ANSWER')
        self.assertEqual(consensus['decision'], 'ABSTAIN')
        self.assertIn('saved_output_support_disagreement', consensus['reason'])
        args['auxiliary']['support_by_training_seed']['44'] = 0
        self.assertEqual(select(policy='bilol_consensus', **args)['estimate'], 0.)

    def test_coarse_fallback_matches_original_simple_evidence(self):
        evidence = build([row(), row(protocol=17), row(byte=1000)])
        for field, value in (('PROTOCOL',6), ('IN_BYTES',200)):
            query = dict(QUERY, predicates=[dict(column=field, operator='ge', value=value)])
            for point, rse in ((0.,0.), (2.,.01), (1000.,.01), (2.,.03)):
                args = arguments(); args['query'] = query
                args['feature'].update(estimate=point, relative_se=rse)
                args['coarse'] = bounds(evidence, query)
                source = freeze([query], [args['feature']], evidence)
                result = select(policy='bilol_coarse', **args)
                accepted = 'q' in source['sets']['simple_summary_fallback']
                self.assertEqual(result['estimate'] is not None, accepted)
                if accepted:
                    self.assertEqual(result['estimate'], source['estimates']['simple_summary_fallback']['q'])

    def test_summary_first_and_no_certificate_for_model_fallback(self):
        args = arguments(fine=dict(estimate=95, interval=[90,100], exact=False))
        result = select(policy='bilol_fine', **args)
        self.assertEqual(result['source'], 'joint_grid_summary')
        self.assertTrue(result['uncertainty']['within_tolerance_for_all_interval_values'])
        result = select(policy='bilol_fine', **arguments())
        self.assertEqual(result['decision'], 'ANSWER')
        self.assertIsNone(result['uncertainty']['interval'])
        self.assertFalse(result['uncertainty']['within_tolerance_for_all_interval_values'])
        args = arguments(); args['feature']['estimate'] = 2000.
        self.assertEqual(select(policy='bilol_fine', **args)['decision'], 'ABSTAIN')

    def test_queries_reject_labels_unsupported_aggregates_and_bad_domains(self):
        for update in (dict(truth=2), dict(labels={}), dict(aggregate=dict(function='mean', column='FLOW_DURATION_MILLISECONDS'))):
            with self.assertRaises(ValueError):
                query_spec(dict(QUERY, **update))
        for value in (-1, 1.2, True, 2**63):
            with self.assertRaises(ValueError):
                query_spec(dict(QUERY, predicates=[dict(column='IN_BYTES', operator='ge', value=value)]))
        self.assertEqual(query_spec(dict(QUERY, group='metadata-only')), QUERY)

    def test_retention_branch_checker_reports_structural_limits(self):
        self.assertEqual(coverage_hint(QUERY), 'covered_count')
        q = dict(QUERY, predicates=[dict(column='IN_BYTES', operator='ge', value=5)])
        self.assertEqual(coverage_hint(q), 'unsupported_missing_byte_bins')
        q['predicates'][0]['column'] = 'IN_PKTS'
        self.assertEqual(coverage_hint(q), 'unsupported_missing_packets')

    def test_pinned_source_bodies_match_both_upstream_branches(self):
        manifest = json.loads((ROOT/'app/bilol_vendor/UPSTREAM.json').read_text())
        verify_sources()
        for name, spec in manifest['files'].items():
            if 'commit' not in spec:
                continue
            source = subprocess.run(['git','show',spec['commit']+':'+spec['path']],
                                    cwd=ROOT, check=True, capture_output=True).stdout
            self.assertEqual(hashlib.sha256(source).hexdigest(), spec['source_sha256'])
            local = (ROOT/'app/bilol_vendor'/name).read_bytes()
            if 'function_sha256' not in spec:
                self.assertEqual(source, local)
            else:
                def bodies(raw):
                    text = raw.decode()
                    return {n.name: ast.get_source_segment(text, n)
                            for n in ast.parse(text).body if isinstance(n, ast.FunctionDef)}
                upstream, imported = bodies(source), bodies(local)
                for function, expected in spec['function_sha256'].items():
                    self.assertEqual(upstream[function], imported[function])
                    self.assertEqual(hashlib.sha256(imported[function].encode()).hexdigest(), expected)

    def test_actual_bundle_peer_roles_and_fail_closed_artifacts(self):
        backend = BilolBackend('bilol_fine')
        self.assertEqual(set(backend.versions['actual_peer_roles'].values()), {'seed43','seed44'})
        self.assertFalse(backend.versions['model_weights_modified'])
        record = backend.ask(QUERY)
        self.assertEqual(record['estimate'], 100000)
        self.assertFalse(record['transfer']['calibrated_for_current_archive'])
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp)
            for source in (ROOT/'artifacts/integration/bilol_v1').iterdir():
                (target/source.name).write_bytes(source.read_bytes())
            (target/'coarse.bin').write_bytes(b'invalid')
            with self.assertRaisesRegex(ValueError, 'artifact changed'):
                BilolBackend('bilol_fine', bundle=target)

    def test_actual_worker_rejects_injection_and_recovers_from_invalid_json(self):
        requests = '\n'.join(('bad json', json.dumps(dict(text='count where PROTOCOL = 6')),
                              json.dumps(dict(query=dict(QUERY, truth=3))),
                              json.dumps(dict(text='count', policy='legacy'))))+'\n'
        result = subprocess.run([sys.executable,'-B','scripts/bilol_backend.py','--policy','bilol_fine'],
                                cwd=ROOT, input=requests, capture_output=True, text=True, check=True)
        rows = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual([r['ok'] for r in rows], [False,True,False,False])
        self.assertEqual(rows[1]['record']['schema_version'], 'guardtel-response-v1')
        self.assertFalse(rows[1]['scored'])


if __name__ == '__main__':
    unittest.main()
