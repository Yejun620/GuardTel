"""GuardTel v2 evaluation package: q-error labels, workload generation, leak audit, policy schema, evaluator."""
import copy
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
try:
    import numpy as np  # noqa: F401
    from guardtel_v2.contract import load_contract_v2
    from guardtel_v2 import metrics as M
    from guardtel_v2.evaluate import evaluate
    from guardtel_v2.leak_audit import audit
    from guardtel_v2.schema import record_errors, validate_records
    from guardtel_v2.workload import family_of, generate, group_key, load_suite
    HAVE = True
except ImportError:
    HAVE = False

COUNT = {'aggregate': {'function': 'count', 'column': None}, 'predicates': []}
SUM = {'aggregate': {'function': 'sum', 'column': 'IN_BYTES'}, 'predicates': []}


def inspected(contract):
    return [q for p in contract['workload']['inspected_suites'] for q in load_suite(p)]


@unittest.skipUnless(HAVE, 'numpy not installed')
class QError(unittest.TestCase):
    def setUp(self):
        self.c = load_contract_v2()

    def test_symmetric_and_smoothed(self):
        self.assertAlmostEqual(M.q_error(200, 100, 1), 201 / 101)
        self.assertAlmostEqual(M.q_error(100, 200, 1), 201 / 101)
        self.assertEqual(M.q_error(0, 0, 1), 1.0)
        self.assertEqual(M.q_error(1, 0, 1), 2.0)

    def test_serious_threshold_is_strict(self):
        self.assertFalse(M.serious(1, 0, COUNT, self.c))      # q = 2 exactly
        self.assertTrue(M.serious(1.01, 0, COUNT, self.c))
        self.assertFalse(M.serious(199, 100, COUNT, self.c))  # 200/101 < 2
        self.assertTrue(M.serious(203, 100, COUNT, self.c))   # 204/101 > 2
        self.assertTrue(M.serious(49, 100, COUNT, self.c))    # 101/50 > 2
        self.assertIsNone(M.serious(None, 5, COUNT, self.c))

    def test_sum_smoothing_is_one_kib(self):
        self.assertFalse(M.serious(1024, 0, SUM, self.c))
        self.assertTrue(M.serious(1025, 0, SUM, self.c))
        self.assertTrue(M.serious(1024, 0, SUM, self.c, smoothing_scale=0.1))
        self.assertTrue(M.serious(150000, 100000, SUM, self.c, threshold=1.4))   # 151024/101024
        self.assertFalse(M.serious(150, 100, SUM, self.c, threshold=1.4))         # smoothing dominates

    def test_negative_or_nan_rejected(self):
        with self.assertRaises(ValueError):
            M.q_error(-1, 3, 1)
        with self.assertRaises(ValueError):
            M.q_error(float('nan'), 3, 1)

    def test_false_zero_and_coverage_at_risk(self):
        self.assertTrue(M.false_zero(0, 3))
        self.assertFalse(M.false_zero(0, 0))
        self.assertFalse(M.false_zero(None, 3))
        scores, labels, ok = [1, 2, 3, 4], [0, 0, 1, 1], [True] * 4
        self.assertEqual(M.coverage_at_risk(scores, labels, ok, 0.0), 0.5)
        self.assertEqual(M.coverage_at_risk(scores, labels, ok, 0.34), 0.75)
        self.assertEqual(M.coverage_at_risk([1, 1, 1, 1], labels, ok, 0.1), 0.0)


@unittest.skipUnless(HAVE, 'numpy not installed')
class Workload(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = load_contract_v2()
        cls.inspected = inspected(cls.c)
        cls.splits = generate(cls.c, cls.inspected)

    def test_deterministic(self):
        self.assertEqual(generate(self.c, self.inspected), self.splits)

    def test_quotas_pairs_and_shares(self):
        wl = self.c['workload']
        generated = [q for qs in self.splits.values() for q in qs if not q['id'].startswith('v2_carry')]
        per_k = {k: sum(1 for q in generated if len(q['predicates']) == k) for k in (1, 2, 3)}
        self.assertEqual(per_k, {k: 2 * wl['predicate_sets_per_complexity'][str(k)] for k in (1, 2, 3)})
        total = len(generated)
        for split, target in wl['split_targets'].items():
            share = sum(1 for q in generated if q['split'] == split) / total
            self.assertLess(abs(share - target), 0.05, split)

    def test_audit_passes(self):
        report = audit(self.splits, self.inspected, self.c)
        self.assertTrue(report['passed'], report['violations'][:5])
        self.assertEqual(report['protected_executed'], 0)

    def test_carried_queries_and_their_groups_stay_in_development(self):
        carried = [q for q in self.splits['development'] if q['id'].startswith('v2_carry')]
        self.assertEqual(len(carried), 12)  # 6 COUNT development queries with 1-3 predicates, paired
        forced = {q['group'] for q in carried}
        for split in ('calibration', 'final'):
            self.assertFalse(forced & {q['group'] for q in self.splits[split]})

    def test_families(self):
        wl = self.c['workload']
        self.assertEqual(family_of('IN_BYTES', 1023, wl), 'low')
        self.assertEqual(family_of('IN_BYTES', 1024, wl), 'mid')
        self.assertEqual(family_of('IN_BYTES', 10**9, wl), 'high')
        self.assertEqual(group_key((('PROTOCOL', 'eq', 6), ('IN_BYTES', 'lt', 64)), wl),
                         'c2:IN_BYTES=low+PROTOCOL=all')


@unittest.skipUnless(HAVE, 'numpy not installed')
class AuditCatches(unittest.TestCase):
    def setUp(self):
        self.c = load_contract_v2()
        self.inspected = inspected(self.c)
        self.splits = copy.deepcopy(generate(self.c, self.inspected))

    def rules(self, splits, protected=()):
        return {v['rule'] for v in audit(splits, self.inspected, self.c, protected)['violations']}

    def test_duplicate_identity(self):
        self.splits['final'].append(copy.deepcopy(self.splits['final'][0]))
        self.assertIn('V2', self.rules(self.splits))

    def test_group_crossing_splits(self):
        q = copy.deepcopy(self.splits['final'][0])
        q['split'] = 'calibration'
        self.splits['final'] = [x for x in self.splits['final'] if x['pair'] != q['pair']]
        self.splits['calibration'].append(q)
        self.assertTrue({'V3', 'V5'} & self.rules(self.splits))

    def test_complement_sibling(self):
        q = copy.deepcopy(self.splits['final'][0])
        p = q['predicates'][0]
        p['operator'] = {'eq': 'ne', 'ne': 'eq', 'lt': 'ge', 'ge': 'lt'}[p['operator']]
        q['id'] += '_sib'
        self.splits['final'].append(q)
        self.assertIn('V4', self.rules(self.splits))

    def test_inspected_query_in_final(self):
        tcp = next(q for q in load_suite('configs/evaluation/query_split_v1/development.json') if q['id'] == 'tcp')
        q = {'id': 'leak', 'aggregate': tcp['aggregate'], 'predicates': tcp['predicates'], 'split': 'final',
             'group': 'c1:PROTOCOL=all', 'pair': 'leak'}
        self.splits['final'].append(q)
        self.assertIn('V6', self.rules(self.splits))

    def test_unpaired_and_protected(self):
        self.splits['final'] = [q for q in self.splits['final'] if q['id'] != self.splits['final'][0]['id']]
        self.assertIn('V3', self.rules(self.splits))
        protected = [copy.deepcopy(self.splits['calibration'][0])]
        self.assertIn('V7', self.rules(self.splits, protected))


def record(qid, decision='ANSWER', estimate=10.0, risk=0.5, source='model', support='approximate'):
    sources = {'model': {'support': 'approximate', 'estimate': 10.0},
               'summary': {'support': 'unsupported', 'estimate': None}}
    if estimate is None:
        sources[source] = {'support': 'unsupported', 'estimate': None}
    elif source in sources:
        sources[source] = {'support': support, 'estimate': estimate if support != 'unsupported' else None}
    candidate = None if estimate is None else {'source': source, 'estimate': estimate, 'risk': risk}
    return {'query_id': qid, 'policy': 'p', 'decision': decision, 'reason': 'test',
            'candidate': candidate, 'sources': sources, 'latency_ms': 1.0}


@unittest.skipUnless(HAVE, 'numpy not installed')
class Schema(unittest.TestCase):
    def setUp(self):
        self.c = load_contract_v2()

    def test_valid(self):
        self.assertEqual(record_errors(record('a'), self.c), [])
        self.assertEqual(record_errors(record('a', 'ABSTAIN', None), self.c), [])
        self.assertEqual(record_errors(record('a', risk=math.inf), self.c), [])

    def test_rejections(self):
        bad = record('a')
        bad['sources']['model']['truth'] = 3
        self.assertTrue(any('forbidden' in e for e in record_errors(bad, self.c)))
        self.assertTrue(record_errors(record('a', 'ANSWER', None), self.c))
        self.assertTrue(record_errors(record('a', source='summary', support='unsupported'), self.c))
        self.assertTrue(record_errors(record('a', estimate=-1.0), self.c))
        self.assertTrue(record_errors(record('a', risk=float('nan')), self.c))
        mismatch = record('a')
        mismatch['candidate']['estimate'] = 11.0
        self.assertTrue(record_errors(mismatch, self.c))

    def test_coverage_of_ids(self):
        with self.assertRaises(ValueError):
            validate_records([record('a')], self.c, ['a', 'b'])
        with self.assertRaises(ValueError):
            validate_records([record('a'), record('a')], self.c, ['a'])


@unittest.skipUnless(HAVE, 'numpy not installed')
class Evaluator(unittest.TestCase):
    def test_deployed_and_matched_views(self):
        c = load_contract_v2()
        qs = [dict(COUNT, id=i) for i in 'abcd']
        truths = {'a': {'truth': 10.0, 'true_support': 10}, 'b': {'truth': 10.0, 'true_support': 10},
                  'c': {'truth': 10.0, 'true_support': 10}, 'd': {'truth': 5.0, 'true_support': 5}}
        recs = [record('a', estimate=10.0, risk=0.1),                     # good, answered
                record('b', estimate=50.0, risk=0.2),                     # serious, answered
                record('c', 'ABSTAIN', estimate=0.0, risk=0.9),           # would be serious, false zero
                record('d', 'ABSTAIN', estimate=None)]                    # no candidate
        out = evaluate(qs, recs, truths, c)
        s = out['summary']
        self.assertEqual(s['deployed']['answered'], 2)
        self.assertEqual(s['deployed']['risk'], 0.5)
        self.assertEqual(s['deployed']['coverage'], 0.5)
        self.assertEqual(s['unsupported_rate'], 0.25)
        self.assertAlmostEqual(s['answer_all_candidates']['risk'], 2 / 3)
        self.assertEqual(s['matched']['0.5']['risk'], 0.5)    # answers a, b
        self.assertEqual(s['matched']['0.7']['answered'], 3)  # round(2.8) = 3 -> a, b, c
        self.assertEqual(s['coverage_at_risk']['0.1'], 0.25)
        self.assertEqual(s['deployed']['source_shares'], {'model': 1.0})
        self.assertEqual(sum(r['false_zero'] for r in out['per_query']), 1)


@unittest.skipUnless(HAVE, 'numpy not installed')
class Boundary(unittest.TestCase):
    def test_generation_never_opens_sealed_final_or_data(self):
        code = r'''
import sys
sys.path.insert(0, "src")
def hook(event, args):
    if event == "open" and isinstance(args[0], str) and (
            "final_queries" in args[0] or "/data/" in args[0] or "runs/oracle" in args[0]):
        raise RuntimeError("blocked open: " + args[0])
sys.addaudithook(hook)
from guardtel_v2.contract import load_contract_v2
from guardtel_v2.workload import generate, load_suite
c = load_contract_v2()
splits = generate(c, [q for p in c["workload"]["inspected_suites"] for q in load_suite(p)])
mods = [m for m in sys.modules if m in ("guardtel.oracle", "guardtel.offline")]
print(sum(map(len, splits.values())), mods)
'''
        r = subprocess.run([sys.executable, '-B', '-c', code], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.split()[-1], '[]')

    def test_cli_refuses_existing_out(self):
        with tempfile.TemporaryDirectory() as d:
            r = subprocess.run([sys.executable, '-B', 'scripts/v2_make_workload.py', '--out', d],
                               cwd=ROOT, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('FileExistsError', r.stderr)


if __name__ == '__main__':
    unittest.main()
