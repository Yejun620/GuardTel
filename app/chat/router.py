"""One chat turn: slash command -> DSL -> cache -> nlq2 (strict) -> Gemini -> rule fallback.

Gemini is called at most once per turn and only to understand the question. Every number, decision and
sentence shown to the user comes from the GuardTel worker and the templates in render.py.
"""
import hashlib
import json
from pathlib import Path
import re
import threading
import time

from app.chat import kofallback, plan as P, render as R
from app.chat.gemini import LLMUnavailable
from app.chat.nlq import parse as nlq_parse
from app.chat.prompt import SCHEMA, SYSTEM, TOPICS, user_message, validate_router

HANGUL = re.compile(r'[가-힣]')
CONTEXT_WORDS = re.compile(r'\b(it|those|these|that|them|what about|how about|instead|same)\b|그럼|그중|그거|거기서|대신|같은\s*조건|아까', re.I)
DSL_START = re.compile(r'^\s*(count|sum|mean)\b', re.I)


def detect_lang(text, fallback='ko'):
    if HANGUL.search(text):
        return 'ko'
    return 'en' if re.search(r'[a-zA-Z]', text) else fallback


class Router:
    def __init__(self, worker, gemini, config, cache_path=None):
        self.worker, self.gemini, self.config = worker, gemini, config
        self.cache_path = Path(cache_path) if cache_path else None
        self.cache = self._load_cache()
        self.lock = threading.Lock()
        self.local = threading.local()          # per-request engine choice (hybrid | witness)

    # ------------------------------------------------------------ cache
    def _load_cache(self):
        try:
            return json.loads(self.cache_path.read_text()) if self.cache_path else {}
        except (OSError, ValueError):
            return {}

    def _cache_key(self, text, previous):
        norm = ' '.join(text.lower().split()).rstrip('?.!？。')
        return hashlib.sha256((norm + '|' + json.dumps(previous, sort_keys=True)).encode()).hexdigest()[:24]

    def _cache_put(self, k, obj):
        with self.lock:
            self.cache[k] = obj
            if self.cache_path:
                try:
                    self.cache_path.parent.mkdir(parents=True, exist_ok=True)
                    self.cache_path.write_text(json.dumps(self.cache, ensure_ascii=False))
                except OSError:
                    pass

    # ------------------------------------------------------------ entry point
    def handle(self, text, ui_lang='ko', context=None):
        started = time.perf_counter()
        context = context or {}
        previous = context.get('last_query')
        engines = {e['id'] for e in self.config.get('engines', []) if e.get('ready')}
        self.local.engine = context.get('engine') if context.get('engine') in engines else 'hybrid'
        text = (text or '').strip()[:1000]
        natural = not text.startswith('/') and not DSL_START.match(text)
        lang = context.get('lang_lock') or (detect_lang(text, ui_lang) if natural else ui_lang)
        route = {'parser': None, 'model': None, 'fallback': False}
        try:
            if not text:
                out = self.reply(lang, R.pick(R.TEXT['not_understood'], lang), suggest=self.examples(lang))
            elif text.startswith('/'):
                route['parser'] = 'slash'
                out = self.slash(text, lang, context)
            elif DSL_START.match(text):
                route['parser'] = 'dsl'
                out = self.dsl(text, lang)
            else:
                out = self.natural(text, lang, previous, route)
        except Exception as exc:  # keep the chat alive; the error text is generic
            out = self.reply(lang, R.pick(R.TEXT['error'], lang))
            route['error'] = f'{type(exc).__name__}: {exc}'
        out.setdefault('context', {})
        out['route'] = dict(route, ms=round(1000 * (time.perf_counter() - started)))
        return out

    # ------------------------------------------------------------ helpers
    def reply(self, lang, text, cards=None, suggest=None, context=None):
        return dict(ok=True, lang=lang, text=text, cards=cards or [], suggest=suggest or [], context=context or {})

    def examples(self, lang):
        return [dict(label=q, q=q) for q in R.EXAMPLES[lang]]

    def datasets_text(self, lang):
        ko = lang == 'ko'
        lines = []
        for d in self.config['datasets']:
            state = ('사용 중' if ko else 'in use') if d['ready'] else ('준비 중' if ko else 'coming soon')
            lines.append(f"- **{d['name']}** · {d['meta_ko' if ko else 'meta_en']} · {state}")
        return ('사용할 수 있는 데이터예요.\n' if ko else 'Available datasets:\n') + '\n'.join(lines)

    def switch_dataset(self, name, lang):
        ko = lang == 'ko'
        want = (name or '').lower().replace('_', '-').replace(' ', '-')
        for d in self.config['datasets']:
            if want and (want in d['id'] or want in d['name'].lower()):
                if d['ready']:
                    return self.reply(lang, (f"이미 **{d['name']}**를 사용하고 있어요." if ko else f"Already using **{d['name']}**."))
                return self.reply(lang, (f"**{d['name']}**는 아직 준비 중이에요. 생성 모델, 요약 통계, Gate 보정이 필요해요." if ko else
                                         f"**{d['name']}** is coming soon; it needs its own generator, summary and Gate calibration."))
        return self.reply(lang, self.datasets_text(lang))

    # ------------------------------------------------------------ slash commands
    def slash(self, text, lang, context):
        cmd, _, arg = text[1:].partition(' ')
        cmd, arg = cmd.lower(), arg.strip()
        if cmd in ('help', '도움말'):
            return self.reply(lang, R.pick(R.TEXT['help'], lang))
        if cmd in ('examples', 'example', '예시'):
            return self.reply(lang, R.pick(R.TEXT['examples'], lang), suggest=self.examples(lang))
        if cmd in ('schema', '스키마'):
            return self.reply(lang, R.pick(R.TEXT['schema'], lang))
        if cmd in ('datasets', 'datasetlist', 'data'):
            return self.reply(lang, self.datasets_text(lang))
        if cmd in ('dataset', 'datasetchange'):
            return self.switch_dataset(arg, lang)
        if cmd == 'about':
            topic = arg.lower() if arg.lower() in TOPICS else 'guardtel'
            return self.reply(lang, R.pick(R.ABOUT[topic], lang))
        if cmd == 'lang' and arg in ('ko', 'en'):
            return self.reply(arg, R.pick(R.TEXT['lang_' + arg], arg), context={'lang_lock': arg})
        if cmd == 'reset':
            return self.reply(lang, R.pick(R.TEXT['reset'], lang), context={'reset': True})
        if cmd == 'mode':
            ready = {e['id']: e for e in self.config.get('engines', []) if e.get('ready')}
            if arg in ready:
                e = ready[arg]
                return self.reply(lang, (f"엔진을 **{e['name']}**(으)로 바꿨어요. {e['meta_ko']}" if lang == 'ko' else
                                         f"Engine switched to **{e['name']}**. {e['meta_en']}"), context={'engine': arg})
            names = ', '.join(f"`{k}`" for k in ready)
            return self.reply(lang, (f'쓸 수 있는 엔진: {names}. 예: `/mode witness`' if lang == 'ko' else
                                     f'Available engines: {names}. e.g. `/mode witness`'))
        if cmd == 'compare':
            return self.reply(lang, R.pick(R.TEXT['soon'], lang))
        if cmd == 'time':
            return self.temporal(arg, lang)
        return self.reply(lang, R.pick(R.TEXT['help'], lang))

    def temporal(self, arg, lang):
        ko = lang == 'ko'
        args = arg.split()
        if len(args) != 4 or args[0] not in ('count', 'peak'):
            return self.reply(lang, ('사용법 ' if ko else 'Usage ') +
                              '`/time count tcp 2018-08-05T14:00Z 2018-08-05T17:00Z`')
        kind, profile, start, end = args
        response = self.worker.call(dict(op='temporal', kind=kind, profile=profile, start=start, end=end))
        if not response.get('ok'):
            return self.reply(lang, '시간 자료를 불러오지 못했어요.' if ko else 'Could not load the time archive.')
        answer = response['result']
        decision = answer['decision']
        if decision == 'ABSTAIN':
            reason = answer['reason']
            if reason == 'no_temporal_bundle':
                text = '시간 자료가 연결되지 않았어요.' if ko else 'No time archive is configured.'
            else:
                text = ('답을 보류했어요.' if ko else 'Answer withheld.') + f' (`{reason}`)'
        else:
            value = answer['value']
            label = ('보존 집계로 확인' if ko else 'Supported by retained summaries') if decision == 'ANSWER' else (
                '모델 추정 · 확인 안 됨' if ko else 'Model estimate · unconfirmed')
            if value is None:
                value = '해당 흐름 없음' if ko else 'No matching flows'
            elif kind == 'count':
                value = f'{value:,}'
                if 'interval' in answer:
                    lower, upper = answer['interval']
                    if lower != upper:
                        value += f' [{lower:,}, {upper:,}]'
            text = f'**{label}** · {value}\n\n{answer["start"]} → {answer["end"]}'
        return dict(self.reply(lang, text), temporal=answer)

    # ------------------------------------------------------------ DSL
    def dsl(self, text, lang):
        from app.query_dsl import QueryError, parse
        try:
            spec = parse(text)
        except QueryError as exc:
            return self.reply(lang, (f'쿼리를 읽지 못했어요: {exc}' if lang == 'ko' else f'Could not read the query: {exc}'))
        return self.answer([P.from_backend(spec)], lang, None)

    # ------------------------------------------------------------ natural language
    def natural(self, text, lang, previous, route):
        has_context = bool(previous) and bool(CONTEXT_WORDS.search(text))
        ckey = self._cache_key(text, previous if has_context else None)
        if ckey in self.cache:
            route['parser'] = 'cache'
            return self.dispatch(self.cache[ckey], lang, has_context and previous)
        if lang == 'en' and not has_context:
            ir = nlq_parse(text)
            if ir.get('kind') == 'query':
                try:
                    q = P.from_nlq(ir)
                    if P.tier(q)[0] == 'verified':   # unvalidated readings go to Gemini, which may find a verified one
                        route['parser'] = 'nlq2'
                        return self.answer([q], lang, None)
                except P.PlanError:
                    pass
        if self.gemini is not None and self.gemini.enabled():
            try:
                obj, model, attempts = self.gemini.generate(SYSTEM, user_message(text, previous if has_context else None),
                                                            SCHEMA, validate_router)
                route.update(parser='gemini', model=model, attempts=attempts)
                self._cache_put(ckey, obj)
                return self.dispatch(obj, obj.get('lang') or lang, previous)
            except LLMUnavailable as exc:
                route['llm_error'] = str(exc)
        route.update(parser='rules', fallback=True)
        return self.rules(text, lang)

    def rules(self, text, lang):
        if lang == 'en':
            ir = nlq_parse(text)
            if ir.get('kind') == 'query':
                try:
                    return self.answer([P.from_nlq(ir)], lang, None)
                except P.PlanError:
                    pass
            if ir.get('kind') == 'unsupported':
                reason = ir.get('reason', '').lower()
                code = next((c for w, c in (('time', 'time'), ('date', 'time'), ('ip', 'ip'), ('host', 'host'),
                                            ('application', 'application'), ('app', 'application')) if w in reason), 'other')
                return self.reply(lang, R.pick(R.UNSUPPORTED[code], lang))
        else:
            res = kofallback.parse(text)
            if res and res[0] == 'query':
                return self.answer([res[1]], lang, None)
            if res and res[0] == 'unsupported':
                return self.reply(lang, R.pick(R.UNSUPPORTED[res[1]], lang))
        return self.reply(lang, R.pick(R.TEXT['not_understood'], lang), suggest=self.examples(lang))

    def dispatch(self, obj, lang, previous):
        action = obj.get('action')
        if action == 'run_query':
            queries = []
            for item in (obj.get('queries') or [])[:3]:
                try:
                    queries.append(P.from_llm(item))
                except P.PlanError:
                    pass
            if not queries:
                return self.reply(lang, R.pick(R.TEXT['not_understood'], lang), suggest=self.examples(lang))
            subject = (obj.get('subject') or '').strip()[:80] or None
            return self.answer(queries, lang, subject if len(queries) == 1 else None, obj.get('combine'))
        if action == 'about':
            topic = obj.get('topic') if obj.get('topic') in TOPICS else 'guardtel'
            return self.reply(lang, R.pick(R.ABOUT[topic], lang))
        if action == 'help':
            return self.reply(lang, R.pick(R.TEXT['help'], lang))
        if action == 'examples':
            return self.reply(lang, R.pick(R.TEXT['examples'], lang), suggest=self.examples(lang))
        if action == 'schema':
            return self.reply(lang, R.pick(R.TEXT['schema'], lang))
        if action == 'datasets':
            return self.reply(lang, self.datasets_text(lang))
        if action == 'switch_dataset':
            return self.switch_dataset(obj.get('dataset'), lang)
        if action == 'clarify':
            q = (obj.get('clarify_question') or '').strip()[:300]
            return self.reply(lang, q or R.pick(R.TEXT['not_understood'], lang))
        if action == 'unsupported_data':
            return self.reply(lang, R.pick(R.UNSUPPORTED.get(obj.get('unsupported_reason') or 'other', R.UNSUPPORTED['other']), lang))
        return self.reply(lang, R.pick(R.TEXT['out_of_scope'], lang), suggest=self.examples(lang))

    # ------------------------------------------------------------ execution
    def run(self, q, lang, subject):
        if getattr(self.local, 'engine', 'hybrid') == 'witness' and not q['group_by']:
            from app.chat import witness_card as W
            res = self.worker.call({'op': 'witness', 'query': q})
            if not res.get('ok'):
                raise RuntimeError(res.get('error'))
            text, card = W.card(q, res['result'], lang, subject)
            card['record'] = {'engine': 'witness', 'decision': res['result'].get('decision'),
                              'verdict': res['result']['verdict'], 'reason': res['result'].get('reason')}
            dec = res['result'].get('decision', 'ABSTAIN')
            return text, card, dec, (res['result']['value'] if res['result']['verdict'] == 'zero' else None)
        t, code = P.tier(q)
        if t == 'verified':
            res = self.worker.call({'op': 'ask', 'query': P.to_backend(q)})
            if not res.get('ok'):
                raise RuntimeError(res.get('error'))
            rec, h = res['record'], res['evidence']
            override = None
            if (self.config.get('zero_support_guard') and rec['decision'] == 'ANSWER'
                    and not (h.get('signals') or {}).get('support')):
                if h.get('summary_supported') and h.get('summary_precise') and h.get('summary_estimate') is not None:
                    rec = dict(rec, decision='SUMMARY', estimate=h['summary_estimate'], source='legacy_tail_summary')
                else:
                    rec = dict(rec, decision='ABSTAIN', estimate=None, source=None)
                override = 'zero_support'
            text, card = R.verified(q, rec, h, lang, subject, override)
            card['record'] = res['record']
            return text, card, rec['decision'], rec.get('estimate')
        res = self.worker.call({'op': 'raw', 'query': q})
        if not res.get('ok'):
            raise RuntimeError(res.get('error'))
        text, card = R.raw(q, res['result'], code, lang, subject)
        return text, card, 'ABSTAIN', None

    def answer(self, queries, lang, subject, combine=None):
        texts, cards, results = [], [], []
        for q in queries:
            text, card, decision, value = self.run(q, lang, subject)
            texts.append(text)
            cards.append(card)
            results.append((decision, value))
        if combine in ('ratio', 'difference') and len(results) == 2:
            (d1, v1), (d2, v2) = results
            ko = lang == 'ko'
            if 'ABSTAIN' in (d1, d2) or v1 is None or v2 is None:
                texts.append('둘 중 하나를 보류해서 비교 값은 내지 않을게요.' if ko else 'One side was withheld, so no comparison is given.')
            elif combine == 'ratio' and v2:
                texts.append(f'비교하면 첫 번째가 두 번째의 약 **{v1 / v2:,.2f}배**예요.' if ko else f'The first is about **{v1 / v2:,.2f}×** the second.')
            elif combine == 'difference':
                texts.append(f'차이는 약 **{v1 - v2:,.0f}**예요.' if ko else f'The difference is about **{v1 - v2:,.0f}**.')
        return self.reply(lang, '\n\n'.join(texts), cards=cards, context={'last_query': queries[-1]})
