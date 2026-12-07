"""P1 checks: contract constants, query algebra, calibration generator and leak audit.
Standard library only (runs with python -B -S)."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.contract import load_contract, tau_abs  # noqa: E402
from guardtel.leak_audit import audit  # noqa: E402
from guardtel.query import atoms, canonical, complement, complement_siblings, template_key  # noqa: E402

spec = importlib.util.spec_from_file_location('freeze', ROOT / 'scripts/freeze_query_split_v1.py')
freeze = importlib.util.module_from_spec(spec)
spec.loader.exec_module(freeze)
CONTRACT = load_contract()


def suite(name):
    return json.loads((ROOT / CONTRACT['suites'][name]['path']).read_text())['queries']


def q(identifier, function, column, *preds):
    return {'id': identifier, 'aggregate': {'function': function, 'column': column},
            'predicates': [{'column': c, 'operator': o, 'value': v} for c, o, v in preds]}


class ContractConstants(unittest.TestCase):
    def test_values_match_document(self):
        c = CONTRACT
        self.assertEqual(c['serious_error']['tau_rel'], 0.5)
        self.assertEqual(tau_abs(c, {'function': 'count', 'column': None}), 10)
        self.assertAlmostEqual(tau_abs(c, {'function': 'sum', 'column': 'IN_BYTES'}), 98737474 * 10 / 20000, places=3)
        self.assertEqual(tau_abs(c, {'function': 'mean', 'column': 'FLOW_DURATION_MILLISECONDS'}), 10)
        self.assertEqual(c['metrics']['coverage'], 0.7)
        self.assertEqual(c['archive']['rows'], 20000)
        self.assertEqual(c['suites']['calibration']['size'], 384)
        self.assertEqual(c['estimation']['pool_seeds'], list(range(1000, 1020)))
        self.assertEqual(len(c['calibration']['free_column_sets']), 44)
        self.assertEqual(c['decision']['h2_min_relative_reduction'], 0.3)
        self.assertFalse(c['privacy_guarantee_claimed'])

    def test_grids_respect_rule_a(self):
        cal = CONTRACT['calibration']
        for column, values in cal['grids'].items():
            if column == 'PROTOCOL':
                continue
            for v in values:
                self.assertNotIn(v, cal['final_pool'][column])
                if column in cal['numeric_columns']:
                    for f in cal['final_pool'][column]:
                        self.assertGreaterEqual(max(v, f) / min(v, f), 2, (column, v, f))

    def test_frozen_pin_rejects_modified_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'contract_v1.json'
            path.write_text((ROOT / 'configs/evaluation/contract_v1.json').read_text())
            (Path(d) / 'contract_v1.json.sha256').write_text('0' * 64 + '\n')
            with self.assertRaises(ValueError):
                load_contract(path)
            with self.assertRaises(ValueError):
                load_contract(Path(d) / 'missing.json', require_frozen=True)


class QueryAlgebra(unittest.TestCase):
    def test_integer_operator_normalization(self):
        self.assertEqual(atoms(q('a', 'count', None, ('IN_PKTS', 'le', 7))), (('IN_PKTS', 'lt', 8),))
        self.assertEqual(atoms(q('a', 'count', None, ('IN_PKTS', 'gt', 7))), (('IN_PKTS', 'ge', 8),))
        self.assertEqual(canonical(q('a', 'count', None, ('IN_PKTS', 'le', 7))),
                         canonical(q('b', 'count', None, ('IN_PKTS', 'lt', 8))))

    def test_complements(self):
        self.assertEqual(complement(('IN_BYTES', 'lt', 5)), ('IN_BYTES', 'ge', 5))
        self.assertEqual(complement(complement(('PROTOCOL', 'eq', 6))), ('PROTOCOL', 'eq', 6))
        sibs = set(complement_siblings((('IN_BYTES', 'lt', 5), ('PROTOCOL', 'eq', 6))))
        self.assertEqual(sibs, {(('IN_BYTES', 'ge', 5), ('PROTOCOL', 'eq', 6)),
                                (('IN_BYTES', 'lt', 5), ('PROTOCOL', 'ne', 6))})

    def test_canonical_matches_frozen_split_definition(self):
        for query in suite('final') + suite('development'):
            self.assertEqual(canonical(query), freeze.canonical(query))

    def test_template_keys(self):
        self.assertEqual(template_key(q('a', 'sum', 'IN_BYTES', ('IN_BYTES', 'le', 9))), 'c1:IN_BYTES:lt')
        self.assertEqual(template_key(q('a', 'count', None, ('PROTOCOL', 'eq', 6), ('IN_PKTS', 'ge', 4))),
                         'c2:IN_PKTS+PROTOCOL')


class CalibrationWorkload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out = Path(cls.tmp.name) / 'cal'
        subprocess.run([sys.executable, '-B', '-S', str(ROOT / 'scripts/p1_make_calibration.py'),
                        '--out', str(out), '--fixed-timestamp', 'T'], check=True, capture_output=True)
        cls.generated = out / 'queries.json'
        cls.queries = json.loads(cls.generated.read_text())['queries']

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_committed_file_is_reproducible(self):
        committed = ROOT / CONTRACT['suites']['calibration']['path']
        if not committed.exists():
            self.skipTest('calibration_v1 not generated yet')
        self.assertEqual(committed.read_bytes(), self.generated.read_bytes())

    def test_composition(self):
        counts = {}
        for query in self.queries:
            key = (len(query['predicates']), query['aggregate']['function'])
            counts[key] = counts.get(key, 0) + 1
        for k in (1, 2, 3):
            self.assertEqual((counts[(k, 'count')], counts[(k, 'sum')], counts[(k, 'mean')]), (64, 32, 32))

    def test_templates_and_values(self):
        cal = CONTRACT['calibration']
        free = {tuple(sorted(s)) for s in cal['free_column_sets']}
        for query in self.queries:
            a = atoms(query)
            for c, _, v in a:
                self.assertIn(v, cal['grids'][c])
            if len(a) == 1:
                self.assertNotEqual(a[0][0], 'PROTOCOL')
                self.assertIn(a[0][1], ('lt', 'ne'))
            else:
                self.assertIn(tuple(c for c, _, _ in a), free)

    def test_audit_passes(self):
        result = audit(self.queries, suite('development'), suite('final'), CONTRACT)
        self.assertEqual(result['violations'], [])
        self.assertEqual(result['final_queries_executed'], 0)


class LeakAuditDetects(unittest.TestCase):
    def run_audit(self, calibration):
        return {v['rule'] for v in audit(calibration, suite('development'), suite('final'), CONTRACT)['violations']}

    def test_final_value_and_near_threshold(self):
        self.assertIn('A', self.run_audit([q('x', 'count', None, ('IN_PKTS', 'lt', 8))]))
        self.assertIn('A', self.run_audit([q('x', 'count', None, ('IN_BYTES', 'lt', 600))]))
        self.assertIn('A', self.run_audit([q('x', 'count', None, ('L4_SRC_PORT', 'ne', 53))]))

    def test_protocol_at_complexity_one(self):
        self.assertIn('B', self.run_audit([q('x', 'count', None, ('PROTOCOL', 'ne', 6))]))

    def test_complement_sibling(self):
        a = q('a', 'count', None, ('IN_PKTS', 'ge', 4), ('PROTOCOL', 'eq', 6))
        b = q('b', 'sum', 'IN_BYTES', ('IN_PKTS', 'lt', 4), ('PROTOCOL', 'eq', 6))
        self.assertIn('C', self.run_audit([a, b]))

    def test_final_column_set_and_identity(self):
        final_query = copy.deepcopy(suite('final')[40])
        self.assertTrue({'D', 'template'} <= self.run_audit([final_query]))

    def test_wrong_operator_at_complexity_one(self):
        self.assertIn('template', self.run_audit([q('x', 'count', None, ('IN_BYTES', 'ge', 128))]))


if __name__ == '__main__':
    unittest.main()
