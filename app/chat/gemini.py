"""Gemini REST client with a model fallback chain, local rate limiting and usage counters (stdlib only).

The API key is read from the environment or a file outside the repository and is never logged or returned.
Free-tier limits come from app/chat/config.json (copied from AI Studio); the API does not expose them.
"""
import datetime as dt
import json
import os
from pathlib import Path
import re
import threading
import time
import urllib.error
import urllib.request


class LLMUnavailable(RuntimeError):
    pass


def load_key(cfg):
    key = os.environ.get(cfg.get('key_env', 'GEMINI_API_KEY'), '').strip()
    if not key:
        path = Path(os.path.expanduser(cfg.get('key_file', '~/.config/guardtel/gemini.key')))
        try:
            key = path.read_text().strip()
        except OSError:
            key = ''
    return key or None


def _today():
    # Gemini daily quotas reset at midnight Pacific time
    return (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=8)).strftime('%Y-%m-%d')


class Gemini:
    def __init__(self, cfg, usage_path=None, opener=None, key=None):
        self.cfg = cfg
        self.key = key if key is not None else load_key(cfg)
        self.endpoint = cfg.get('endpoint', 'https://generativelanguage.googleapis.com/v1beta').rstrip('/')
        self.timeout = cfg.get('timeout_s', 12)
        self.models = [dict(m) for m in cfg.get('models', [])]
        self.usage_path = Path(usage_path) if usage_path else None
        self.open = opener or urllib.request.urlopen
        self.lock = threading.Lock()
        self.state = {m['id']: dict(cool_until=0.0, recent=[], fails=0, exhausted_day=None, no_thinking=False)
                      for m in self.models}
        self.usage = self._load_usage()
        self.discovered = None

    # ------------------------------------------------------------ bookkeeping
    def _load_usage(self):
        try:
            data = json.loads(self.usage_path.read_text()) if self.usage_path else {}
        except (OSError, ValueError):
            data = {}
        return data if data.get('day') == _today() else {'day': _today(), 'count': {}}

    def _save_usage(self):
        if not self.usage_path:
            return
        try:
            self.usage_path.parent.mkdir(parents=True, exist_ok=True)
            self.usage_path.write_text(json.dumps(self.usage))
        except OSError:
            pass

    def _used(self, mid):
        if self.usage.get('day') != _today():
            self.usage = {'day': _today(), 'count': {}}
        return self.usage['count'].get(mid, 0)

    def _ready(self, m, now):
        st = self.state[m['id']]
        if st['exhausted_day'] == _today() or now < st['cool_until']:
            return False
        if self._used(m['id']) >= m.get('rpd', 10 ** 9):
            return False
        st['recent'] = [t for t in st['recent'] if now - t < 60]
        return len(st['recent']) < m.get('rpm', 10 ** 9)

    def status(self):
        now = time.time()
        with self.lock:
            return dict(enabled=bool(self.key), day=self.usage.get('day'), models=[
                dict(id=m['id'], label=m.get('label', m['id']), used_today=self._used(m['id']), rpd=m.get('rpd'),
                     rpm=m.get('rpm'), available=self._ready(m, now),
                     listed=None if self.discovered is None else m['id'] in self.discovered)
                for m in self.models])

    def enabled(self):
        return bool(self.key) and any(self._ready(m, time.time()) for m in self.models)

    # ------------------------------------------------------------ discovery
    def discover(self):
        """Keep only models that ListModels reports for this key (best effort)."""
        if not self.key:
            return
        try:
            req = urllib.request.Request(f'{self.endpoint}/models?pageSize=200', headers={'x-goog-api-key': self.key})
            with self.open(req, timeout=self.timeout) as r:
                data = json.load(r)
            names = {m['name'].split('/', 1)[1] for m in data.get('models', [])
                     if 'generateContent' in m.get('supportedGenerationMethods', [])}
            with self.lock:
                self.discovered = names
                self.models = [m for m in self.models if m['id'] in names]
        except Exception:
            pass  # keep the configured list; failures are handled per call

    # ------------------------------------------------------------ calls
    def _body(self, m, system, user, schema, thinking):
        gc = {'temperature': 0, 'maxOutputTokens': self.cfg.get('max_output_tokens', 1024),
              'responseMimeType': 'application/json', 'responseJsonSchema': schema}
        if thinking:
            gc['thinkingConfig'] = ({'thinkingLevel': 'minimal'} if m.get('thinking') == 'level'
                                    else {'thinkingBudget': 0} if m.get('thinking') == 'budget' else None)
            if gc['thinkingConfig'] is None:
                del gc['thinkingConfig']
        return {'systemInstruction': {'parts': [{'text': system}]},
                'contents': [{'role': 'user', 'parts': [{'text': user}]}], 'generationConfig': gc}

    def _post(self, mid, body):
        req = urllib.request.Request(f'{self.endpoint}/models/{mid}:generateContent', data=json.dumps(body).encode(),
                                     headers={'Content-Type': 'application/json', 'x-goog-api-key': self.key})
        with self.open(req, timeout=self.timeout) as r:
            return json.load(r)

    @staticmethod
    def _retry_delay(err_text):
        m = re.search(r'"retryDelay"\s*:\s*"(\d+(?:\.\d+)?)s"', err_text)
        return float(m.group(1)) if m else None

    def generate(self, system, user, schema, validate=None):
        """Return (parsed JSON, model id, attempts). Raises LLMUnavailable when every model fails."""
        if not self.key:
            raise LLMUnavailable('no API key')
        attempts = []
        for m in list(self.models):
            mid = m['id']
            with self.lock:
                if not self._ready(m, time.time()):
                    attempts.append((mid, 'skipped'))
                    continue
            st = self.state[mid]
            thinking = not st['no_thinking']
            for retry in range(2):
                with self.lock:
                    st['recent'].append(time.time())
                    self.usage['count'][mid] = self._used(mid) + 1
                    self._save_usage()
                try:
                    data = self._post(mid, self._body(m, system, user, schema, thinking))
                    parts = data['candidates'][0]['content']['parts']
                    text = ''.join(p.get('text', '') for p in parts if not p.get('thought'))
                    obj = json.loads(text)
                    if validate:
                        validate(obj)
                    st['fails'] = 0
                    attempts.append((mid, 'ok'))
                    return obj, mid, attempts
                except urllib.error.HTTPError as e:
                    body = e.read().decode('utf-8', 'replace') if hasattr(e, 'read') else ''
                    if e.code == 400 and thinking and retry == 0:
                        st['no_thinking'] = True
                        thinking = False
                        attempts.append((mid, 'retry-without-thinking'))
                        continue
                    if e.code == 429:
                        if re.search(r'per ?day|PerDay|daily', body, re.I):
                            st['exhausted_day'] = _today()
                        st['cool_until'] = time.time() + (self._retry_delay(body) or 60)
                    else:
                        st['fails'] += 1
                        if st['fails'] >= 3:
                            st['cool_until'] = time.time() + 300
                    attempts.append((mid, f'http-{e.code}'))
                    break
                except (urllib.error.URLError, TimeoutError, OSError) as e:
                    st['fails'] += 1
                    if st['fails'] >= 3:
                        st['cool_until'] = time.time() + 300
                    attempts.append((mid, f'network-{type(e).__name__}'))
                    break
                except (KeyError, IndexError, ValueError, TypeError) as e:
                    attempts.append((mid, f'bad-output-{type(e).__name__}'))
                    if retry == 0:
                        continue
                    break
        raise LLMUnavailable('all models failed: ' + ', '.join(f'{a}:{b}' for a, b in attempts))
