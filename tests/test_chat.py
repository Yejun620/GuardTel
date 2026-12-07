"""Chat demo tests without network, Gemini quota or raw data (fake worker and fake HTTP)."""
import io
import json
import unittest
import urllib.error

from app.chat import kofallback, plan as P, render as R
from app.chat.gemini import Gemini, LLMUnavailable
from app.chat.prompt import SCHEMA, SYSTEM, validate_router
from app.chat.router import Router

CONFIG = {'datasets': [{'id': 'nf-unsw-nb15-v2', 'name': 'NF-UNSW-NB15-v2', 'ready': True, 'meta_ko': 'a', 'meta_en': 'a'},
                       {'id': 'nf-ton-iot', 'name': 'NF-ToN-IoT', 'ready': False, 'meta_ko': 'b', 'meta_en': 'b'}],
          'engines': []}


class FakeWorker:
    def __init__(self, decision='ANSWER'):
        self.decision, self.calls = decision, []

    def call(self, req):
        self.calls.append(req)
        if req['op'] == 'raw':
            return dict(ok=True, result=dict(pools=20, rows_per_pool=20000, scale=5.0, support=10.0, value=42.0,
                                             table=[[53, 10.0], [80, 5.0]] if req['query']['group_by'] else None))
        est = None if self.decision == 'ABSTAIN' else 123.0
        rec = dict(decision=self.decision, estimate=est, source=None, reason='x')
        h = dict(model_estimate=120.0, summary_estimate=123.0, summary_sd=1.0, summary_supported=True,
                 summary_conflict=False, signals=dict(support=5.0, seed_disagreement=0.5), g2_score=-1.0,
                 g2_threshold=0.0, elapsed_ms=3.0)
        return dict(ok=True, record=rec, evidence=h)


class FakeGemini:
    def __init__(self, obj=None, fail=False):
        self.obj, self.fail, self.calls = obj, fail, 0

    def enabled(self):
        return True

    def generate(self, system, user, schema, validate=None):
        self.calls += 1
        if self.fail:
            raise LLMUnavailable('down')
        validate and validate(self.obj)
        return self.obj, 'gemini-test', [('gemini-test', 'ok')]


class PlanTests(unittest.TestCase):
    def q(self, **kw):
        base = dict(function='count', column=None, predicates=[])
        base.update(kw)
        return P.normalize(base)

    def test_tiers(self):
        self.assertEqual(P.tier(self.q(predicates=[{'column': 'PROTOCOL', 'op': 'eq', 'value': 6}]))[0], 'verified')
        self.assertEqual(P.tier(self.q(function='sum', column='IN_BYTES'))[0], 'verified')
        self.assertEqual(P.tier(self.q(function='sum', column='OUT_BYTES')), ('raw', 'sum_column'))
        self.assertEqual(P.tier(self.q(function='median', column='IN_BYTES')), ('raw', 'median'))
        four = [{'column': c, 'op': 'ge', 'value': 1} for c in ('IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS')]
        self.assertEqual(P.tier(self.q(predicates=four)), ('raw', 'too_many'))
        self.assertEqual(P.tier(self.q(predicates=[{'column': 'L4_DST_PORT', 'op': 'in', 'values': [80, 443]}])), ('raw', 'list_op'))
        self.assertEqual(P.tier(self.q(group_by='L4_DST_PORT', limit=5))[0], 'raw')

    def test_validation(self):
        with self.assertRaises(P.PlanError):
            self.q(predicates=[{'column': 'IPV4_SRC_ADDR', 'op': 'eq', 'value': 1}])
        with self.assertRaises(P.PlanError):
            self.q(predicates=[{'column': 'PROTOCOL', 'op': 'eq', 'value': -1}])
        with self.assertRaises(P.PlanError):
            self.q(function='sum', column=None)

    def test_backend_round_trip_and_dsl(self):
        q = self.q(function='sum', column='IN_BYTES', predicates=[{'column': 'L4_DST_PORT', 'op': 'eq', 'value': 443}])
        self.assertEqual(P.from_backend(P.to_backend(q)), q)
        self.assertEqual(P.dsl(q), 'sum IN_BYTES where L4_DST_PORT = 443')

    def test_captions(self):
        q = self.q(predicates=[{'column': 'PROTOCOL', 'op': 'eq', 'value': 6}, {'column': 'IN_BYTES', 'op': 'ge', 'value': 1048576}])
        self.assertEqual(P.caption(q, 'ko', 'model'), 'TCP · 들어온 바이트 1MB 이상 · 흐름 수 · 모델 추정')
        self.assertIn('incoming bytes ≥ 1MB', P.caption(q, 'en', 'summary'))

    def test_nlq_conversion(self):
        from app.chat.nlq import parse
        q = P.from_nlq(parse('How many TCP flows to port 22?'))
        self.assertEqual(P.tier(q)[0], 'verified')
        q = P.from_nlq(parse('how many web flows'))
        self.assertEqual(q['predicates'][0]['op'], 'in')


class TextTests(unittest.TestCase):
    def test_josa(self):
        self.assertEqual(R.josa('흐름', ('은', '는')), '은')
        self.assertEqual(R.josa('바이트', ('은', '는')), '는')
        self.assertEqual(R.josa('합계', ('은', '는')), '는')

    def test_korean_fallback(self):
        kind, q = kofallback.parse('1MB 넘는 UDP 흐름의 바이트 합계는?')
        self.assertEqual(kind, 'query')
        self.assertEqual((q['function'], q['column']), ('sum', 'IN_BYTES'))
        self.assertIn({'column': 'IN_BYTES', 'op': 'gt', 'value': 1048576}, q['predicates'])
        self.assertEqual(kofallback.parse('어제 트래픽은?'), ('unsupported', 'time'))
        self.assertIsNone(kofallback.parse('김치찌개 레시피'))

    def test_prompt_schema(self):
        self.assertIn('IN_BYTES', SYSTEM)
        json.dumps(SCHEMA)
        with self.assertRaises(ValueError):
            validate_router({'action': 'run_query'})


class RouterTests(unittest.TestCase):
    def test_slash_and_dsl_use_no_llm(self):
        g = FakeGemini({'action': 'help', 'lang': 'ko'})
        r = Router(FakeWorker(), g, CONFIG)
        self.assertEqual(r.handle('/datasets', 'ko')['route']['parser'], 'slash')
        out = r.handle('count where PROTOCOL = 6', 'ko')
        self.assertEqual(out['route']['parser'], 'dsl')
        self.assertEqual(out['cards'][0]['decision'], 'answer')
        self.assertEqual(g.calls, 0)

    def test_llm_query_and_cache(self):
        obj = {'action': 'run_query', 'lang': 'ko', 'subject': 'TCP 흐름', 'combine': 'none',
               'queries': [{'function': 'count', 'column': '', 'predicates': [{'column': 'PROTOCOL', 'op': 'eq', 'value': 6}],
                            'group_by': '', 'limit': 0, 'order': ''}]}
        g = FakeGemini(obj)
        r = Router(FakeWorker('SUMMARY'), g, CONFIG)
        out = r.handle('TCP 흐름은 몇 개야?', 'ko')
        self.assertTrue(out['text'].startswith('TCP 흐름은 약 **123개**예요.'))
        self.assertEqual(out['cards'][0]['decision'], 'summary')
        again = r.handle('TCP 흐름은 몇 개야?', 'ko')
        self.assertEqual(again['route']['parser'], 'cache')
        self.assertEqual(g.calls, 1)

    def test_abstain_hides_number_in_text(self):
        obj = {'action': 'run_query', 'lang': 'ko', 'queries': [{'function': 'count', 'column': '', 'predicates': []}]}
        out = Router(FakeWorker('ABSTAIN'), FakeGemini(obj), CONFIG).handle('전체 흐름 몇 개?', 'ko')
        card = out['cards'][0]
        self.assertTrue(card['raw'])
        self.assertNotIn('120', out['text'])
        self.assertIn('warn', card)

    def test_unvalidated_is_abstain(self):
        obj = {'action': 'run_query', 'lang': 'en', 'queries': [{'function': 'count', 'column': '', 'predicates': [],
                                                                'group_by': 'L4_DST_PORT', 'limit': 5, 'order': 'desc'}]}
        out = Router(FakeWorker(), FakeGemini(obj), CONFIG).handle('top 5 ports by count?', 'en')
        card = out['cards'][0]
        self.assertEqual((card['decision'], card['raw'], card['unvalidated']), ('abstain', True, True))
        self.assertEqual(len(card['table']['rows']), 2)

    def test_zero_support_guard(self):
        class ZeroWorker(FakeWorker):
            def call(self, req):
                res = super().call(req)
                res['evidence'].update(signals=dict(support=0.0, seed_disagreement=0.0), model_estimate=0.0,
                                       summary_precise=False)
                res['record'].update(estimate=0.0)
                return res
        cfg = dict(CONFIG, zero_support_guard=True)
        out = Router(ZeroWorker(), None, cfg).handle('sum IN_BYTES where L4_DST_PORT = 443', 'ko')
        card = out['cards'][0]
        self.assertEqual(card['decision'], 'abstain')
        self.assertEqual(card['record']['decision'], 'ANSWER')        # original kept for the record
        self.assertIn('MODEL → ABSTAIN', card['evidence'][0][1])
        out = Router(ZeroWorker(), None, dict(CONFIG, zero_support_guard=False)).handle('sum IN_BYTES where L4_DST_PORT = 443', 'ko')
        self.assertEqual(out['cards'][0]['decision'], 'answer')

    def test_llm_down_falls_back_to_rules(self):
        out = Router(FakeWorker(), FakeGemini(fail=True), CONFIG).handle('TCP 흐름은 몇 개야?', 'ko')
        self.assertTrue(out['route']['fallback'])
        self.assertEqual(out['cards'][0]['dsl'], 'count where PROTOCOL = 6')

    def test_actions(self):
        for obj, needle in (({'action': 'out_of_scope', 'lang': 'ko'}, '네트워크 흐름 통계'),
                            ({'action': 'about', 'lang': 'en', 'topic': 'privacy'}, 'no privacy guarantee'),
                            ({'action': 'switch_dataset', 'lang': 'ko', 'dataset': 'NF-ToN-IoT'}, '준비 중')):
            out = Router(FakeWorker(), FakeGemini(obj), CONFIG).handle('question words here', 'ko')
            self.assertIn(needle, out['text'])


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class GeminiFallbackTests(unittest.TestCase):
    def test_429_moves_to_next_model(self):
        seen = []

        def opener(req, timeout=None):
            mid = req.full_url.split('/models/')[1].split(':')[0]
            seen.append(mid)
            if mid == 'a':
                raise urllib.error.HTTPError(req.full_url, 429, 'quota', {}, io.BytesIO(b'{"retryDelay": "30s"}'))
            body = {'candidates': [{'content': {'parts': [{'text': json.dumps({'action': 'help', 'lang': 'ko'})}]}}]}
            return FakeResponse(json.dumps(body).encode())

        g = Gemini({'models': [{'id': 'a', 'rpm': 5, 'rpd': 20, 'thinking': 'level'}, {'id': 'b', 'rpm': 5, 'rpd': 20}]},
                   opener=opener, key='test')
        obj, model, _ = g.generate('s', 'u', {}, validate_router)
        self.assertEqual((obj['action'], model), ('help', 'b'))
        obj, model, _ = g.generate('s', 'u', {}, validate_router)
        self.assertEqual(model, 'b')                     # 'a' is cooling down, not retried
        self.assertEqual(seen, ['a', 'b', 'b'])

    def test_daily_limit_and_no_key(self):
        g = Gemini({'models': [{'id': 'a', 'rpm': 5, 'rpd': 0}]}, opener=None, key='test')
        with self.assertRaises(LLMUnavailable):
            g.generate('s', 'u', {})
        with self.assertRaises(LLMUnavailable):
            Gemini({'models': []}, key='').generate('s', 'u', {})


if __name__ == '__main__':
    unittest.main()
