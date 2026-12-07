"""P4: query DSL, decision log, app isolation from truth, demo-query golden decisions."""
import ast
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import app  # noqa: E402,F401
from app.decision_log import DecisionLog, check_record  # noqa: E402
from app.query_dsl import QueryError, parse, render  # noqa: E402

POOLS = ROOT / 'runs/pools/native_nonprivate_seed42_v1_k20_n20000.npz'


class QueryDSL(unittest.TestCase):
    def test_parse_and_round_trip(self):
        q = parse('count where proto = 17 and DPORT=53')
        self.assertEqual(q['aggregate'], {'function': 'count', 'column': None})
        self.assertEqual(q['predicates'], [{'column': 'PROTOCOL', 'operator': 'eq', 'value': 17},
                                           {'column': 'L4_DST_PORT', 'operator': 'eq', 'value': 53}])
        self.assertEqual(parse(render(q))['predicates'], q['predicates'])
        q = parse('mean FLOW_DURATION_MILLISECONDS where IN_PKTS >= 8')
        self.assertEqual(q['predicates'][0]['operator'], 'ge')
        self.assertEqual(parse('sum in_bytes')['predicates'], [])

    def test_rejections(self):
        for bad in ['', 'max IN_BYTES', 'sum OUT_BYTES', 'count where FOO = 1', 'count where PROTOCOL ~ 6',
                    'count where PROTOCOL = 6 and PROTOCOL = 17',
                    'count where IN_PKTS > 1 and OUT_PKTS > 1 and IN_BYTES > 1 and OUT_BYTES > 1',
                    'count where IN_BYTES > 1.5']:
            with self.assertRaises(QueryError, msg=bad):
                parse(bad)


class DecisionLogTests(unittest.TestCase):
    def record(self, **extra):
        r = {f: None for f in ('ts', 'source', 'release_commit', 'gate', 'threshold', 'query', 'query_canonical',
                               'decision', 'reason', 'estimate', 'score', 'signals', 'latency_ms')}
        r.update(extra)
        return r

    def test_append_and_tail(self):
        with tempfile.TemporaryDirectory() as d:
            log = DecisionLog(Path(d) / 'x.jsonl')
            log.append(self.record(decision='ANSWER'))
            log.append(self.record(decision='ABSTAIN'))
            self.assertEqual([r['decision'] for r in log.tail()], ['ANSWER', 'ABSTAIN'])

    def test_rejects_truth_fields_and_missing_fields(self):
        with self.assertRaises(ValueError):
            check_record(self.record(signals={'truth': 3}))
        with self.assertRaises(ValueError):
            check_record({'ts': 1})


class AppIsolation(unittest.TestCase):
    def test_app_never_imports_oracle_or_offline(self):
        for path in (ROOT / 'app').glob('*.py'):
            if path.name == 'evaluator_view.py':
                continue  # the offline evaluator view runs as a separate process by design
            for node in ast.walk(ast.parse(path.read_text())):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    names = [a.name for a in node.names] + [getattr(node, 'module', '') or '']
                    self.assertFalse(any(n and ('oracle' in n or 'offline' in n) for n in names), path.name)

    def test_demo_file_has_no_truth(self):
        text = (ROOT / 'app/demo_queries.json').read_text()
        for word in ('"truth"', '"true_support"', '"serious"'):
            self.assertNotIn(word, text)


@unittest.skipUnless(POOLS.exists(), 'pool cache not available')
class ServiceBoundaryAndGolden(unittest.TestCase):
    CHILD = r'''
import json, os, sys
from pathlib import Path
root = Path(os.environ["GT_ROOT"])
forbidden = [str(root / p) for p in ("data", "runs/oracle", "runs/p4/demo_truth.json",
             "examples/development_evaluation/development_truth.json",
             "configs/evaluation/query_split_v1/final_queries.json")]
blocked = []
def hook(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)):
        p = os.path.abspath(os.fsdecode(args[0]))
        if any(p == f or p.startswith(f + os.sep) for f in forbidden):
            blocked.append(p); raise PermissionError(p)
sys.addaudithook(hook)
sys.path.insert(0, str(root))
from app.service import GuardTelService
svc = GuardTelService(log=None, source="test")
demo = json.loads((root / "app/demo_queries.json").read_text())["queries"]
got = {d["key"]: svc.ask(d["query"], log=False)["decision"] for d in demo}
print(json.dumps({"got": got, "expected": {d["key"]: d["expected_decision"] for d in demo},
                  "blocked": blocked, "oracle": "guardtel.oracle" in sys.modules}))
'''

    def test_demo_decisions_match_and_no_forbidden_reads(self):
        run = subprocess.run([sys.executable, '-B', '-c', self.CHILD], capture_output=True, text=True, check=True,
                             env={**os.environ, 'GT_ROOT': str(ROOT)})
        r = json.loads(run.stdout.strip().splitlines()[-1])
        self.assertEqual(r['got'], r['expected'])
        self.assertEqual(r['blocked'], [])
        self.assertFalse(r['oracle'])


if __name__ == '__main__':
    unittest.main()
