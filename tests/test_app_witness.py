"""Witness engine (Sunghyun, app/witness_engine.py) and its chat hook. No network, no raw data, no Gemini."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

from app.chat import plan as P
from app.chat.router import Router
from app.witness_engine import WitnessEngine, chat_to_ir

ROOT = Path(__file__).resolve().parents[1]
CONFIG = {'datasets': [], 'engines': [{'id': 'hybrid', 'name': 'GuardTel · hybrid', 'ready': True, 'meta_ko': 'a', 'meta_en': 'a'},
                                      {'id': 'witness', 'name': 'GuardTel · witness', 'ready': True, 'meta_ko': 'b', 'meta_en': 'b'}]}


def q(**kw):
    base = dict(function='count', column=None, predicates=[])
    base.update(kw)
    return P.normalize(base)


class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eng = WitnessEngine()

    def test_four_models_twenty_batches(self):
        st = self.eng.status()
        self.assertEqual(len(st['models']), 4)
        self.assertEqual(st['batches_per_question'], 20)
        self.assertFalse(st['privacy_guarantee_claimed'])

    def test_all_zero_is_answered(self):          # MySQL: every model makes none
        res = self.eng.ask_chat(q(predicates=[{'column': 'L4_DST_PORT', 'op': 'eq', 'value': 3306}]))
        self.assertEqual((res['verdict'], res['decision'], res['value']), ('zero', 'ANSWER', 0.0))

    def test_disagreement_is_hidden(self):        # DNS: 3,584 / 0 / 1 / 6,484
        res = self.eng.ask_chat(q(predicates=[{'column': 'L4_DST_PORT', 'op': 'eq', 'value': 53}]))
        self.assertEqual((res['verdict'], res['reason'], res['decision']), ('hidden', 'disagree', 'ABSTAIN'))

    def test_agreement_is_not_confirmed(self):    # TCP with more than 10 packets: models agree near 8,400
        ir = {'kind': 'query', 'measure': {'op': 'count', 'field': None, 'p': None, 'of': None},
              'filters': [{'field': 'PROTOCOL', 'op': 'eq', 'value': 6}, {'field': 'TOTAL_PKTS', 'op': 'gt', 'value': 10}],
              'group_by': None, 'shape': 'number', 'order': None, 'limit': None}
        res = self.eng.ask(ir)
        self.assertEqual(res['verdict'], 'not_confirmed')
        self.assertAlmostEqual(res['value'], 8391, delta=1)

    def test_chat_query_conversion(self):
        ir = chat_to_ir(q(function='sum', column='IN_BYTES', predicates=[{'column': 'L4_DST_PORT', 'op': 'in', 'values': [80, 443]}]))
        self.assertEqual(ir['measure']['op'], 'sum')
        self.assertEqual(ir['filters'], [{'field': 'L4_DST_PORT', 'op': 'in', 'value': [80, 443]}])
        self.assertEqual(ir['shape'], 'number')

    def test_tables_are_out_of_scope(self):
        res = self.eng.ask_chat(q(group_by='PROTOCOL'))
        self.assertEqual(res['verdict'], 'unsupported')


class ServingBoundaryTests(unittest.TestCase):
    def test_reads_only_model_output(self):
        code = (
            "import sys, os; sys.path[:0] = ['.', 'src']\n"
            "opened = []\n"
            "def hook(e, a):\n"
            "    if e == 'open' and isinstance(a[0], (str, bytes, os.PathLike)): opened.append(os.path.abspath(os.fsdecode(a[0])))\n"
            "sys.addaudithook(hook)\n"
            "from app.witness_engine import WitnessEngine\n"
            "WitnessEngine()\n"
            "root = os.path.abspath('.')\n"
            "bad = [p for p in opened if p.startswith(root) and ('/data/' in p or '/runs/' in p or 'truth' in p.lower() or 'final_queries' in p)]\n"
            "print(len(bad))\n")
        out = subprocess.run([sys.executable, '-B', '-c', code], cwd=ROOT, capture_output=True, text=True, timeout=300)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.strip().splitlines()[-1], '0')


class FakeWorker:
    def __init__(self):
        self.calls = []

    def call(self, req):
        self.calls.append(req)
        models = [dict(model=m, label=m, estimate=0.0, own_check='zero', own_reason='it never made such flows', per_batch=[0.0] * 5)
                  for m in ('a', 'b', 'c', 'd')]
        if req['op'] == 'witness':
            return dict(ok=True, result=dict(engine='witness', verdict='zero', value=0.0, reason='zero', decision='ANSWER',
                                             models=models, median=0.0, tolerance=10.0,
                                             evidence_in_testing={'n': 152, 'seriously_wrong': 0.053}))
        return dict(ok=True, record=dict(decision='ANSWER', estimate=1.0, source=None, reason='x'),
                    evidence=dict(model_estimate=1.0, signals=dict(support=5.0)))


class ChatHookTests(unittest.TestCase):
    def test_engine_from_context(self):
        w = FakeWorker()
        r = Router(w, None, CONFIG)
        out = r.handle('count where L4_DST_PORT = 3306', 'en', {'engine': 'witness'})
        self.assertEqual(w.calls[-1]['op'], 'witness')
        self.assertEqual(out['cards'][0]['decision'], 'answer')
        self.assertEqual(out['cards'][0]['number'], 0)
        r.handle('count where L4_DST_PORT = 3306', 'en', {})
        self.assertEqual(w.calls[-1]['op'], 'ask')          # default stays hybrid

    def test_mode_command(self):
        r = Router(FakeWorker(), None, CONFIG)
        self.assertEqual(r.handle('/mode witness', 'en', {})['context'], {'engine': 'witness'})
        self.assertNotIn('engine', r.handle('/mode nonsense', 'en', {})['context'])

    def test_unknown_engine_falls_back(self):
        w = FakeWorker()
        Router(w, None, CONFIG).handle('count where PROTOCOL = 6', 'en', {'engine': 'bogus'})
        self.assertEqual(w.calls[-1]['op'], 'ask')

    def test_config_lists_witness(self):
        cfg = json.loads((ROOT / 'app/chat/config.json').read_text())
        self.assertIn('witness', {e['id'] for e in cfg['engines'] if e['ready']})


if __name__ == '__main__':
    unittest.main()
