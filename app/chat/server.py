"""GuardTel chat demo server (stdlib http.server, localhost only).

    python -B -m app.chat.server --port 8890            # then open http://127.0.0.1:8890/
    python -B -m app.chat.server --no-llm                # rule-based only (no Gemini calls)

The server talks to Gemini and to a separate retained-only worker process; it never opens raw data.
"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from app.chat.gemini import Gemini  # noqa: E402
from app.chat.router import Router  # noqa: E402

STATIC = Path(__file__).resolve().parent / 'static'
RUNS = ROOT / 'runs' / 'chat'
CONFIG = json.loads((Path(__file__).resolve().parent / 'config.json').read_text())


class Worker:
    """The retained-only GuardTel worker as a JSON-lines subprocess, restarted if it dies."""

    def __init__(self, python=sys.executable, timeout=30):
        self.python, self.timeout = python, timeout
        self.lock = threading.Lock()
        self.proc, self.status = None, None
        self.start()

    def start(self):
        self.proc = subprocess.Popen([self.python, '-B', '-m', 'app.chat.worker'], cwd=ROOT, text=True, bufsize=1,
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        line = self._readline(120)
        self.status = json.loads(line) if line else None
        if not self.status or not self.status.get('ready'):
            raise RuntimeError('GuardTel worker did not start')

    def _readline(self, timeout):
        box = {}
        t = threading.Thread(target=lambda: box.setdefault('line', self.proc.stdout.readline()), daemon=True)
        t.start()
        t.join(timeout)
        return box.get('line')

    def call(self, request):
        with self.lock:
            for attempt in range(2):
                if self.proc.poll() is not None:
                    self.start()
                try:
                    self.proc.stdin.write(json.dumps(request) + '\n')
                    self.proc.stdin.flush()
                    line = self._readline(self.timeout)
                    if line:
                        return json.loads(line)
                except (BrokenPipeError, OSError, ValueError):
                    pass
                self.proc.kill()
            return dict(ok=False, error='GuardTel worker unavailable')

    def close(self):
        if self.proc and self.proc.poll() is None:
            self.proc.kill()


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        server_version = 'GuardTelChat/1'

        def log_message(self, *args):
            pass

        def send(self, code, body, ctype='application/json; charset=utf-8'):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            path = self.path.split('?', 1)[0]
            if path == '/api/status':
                return self.send(200, app.status())
            name = 'index.html' if path in ('/', '') else path.lstrip('/')
            target = (STATIC / name).resolve()
            if STATIC not in target.parents or not target.is_file():
                return self.send(404, {'error': 'not found'})
            ctype = mimetypes.guess_type(target.name)[0] or 'application/octet-stream'
            if ctype.startswith('text/') or ctype.endswith('javascript'):
                ctype += '; charset=utf-8'
            self.send(200, target.read_bytes(), ctype)

        def do_POST(self):
            if self.path != '/api/chat':
                return self.send(404, {'error': 'not found'})
            try:
                length = int(self.headers.get('Content-Length', 0))
                if length > 20000:
                    return self.send(413, {'error': 'too large'})
                req = json.loads(self.rfile.read(length) or b'{}')
                out = app.router.handle(str(req.get('text', '')), req.get('lang') if req.get('lang') in ('ko', 'en') else 'ko',
                                        req.get('context') if isinstance(req.get('context'), dict) else {})
                app.log(req.get('text', ''), out)
                return self.send(200, out)
            except ValueError:
                return self.send(400, {'error': 'bad request'})
    return Handler


class App:
    def __init__(self, use_llm=True):
        RUNS.mkdir(parents=True, exist_ok=True)
        self.worker = Worker()
        self.gemini = Gemini(CONFIG['gemini'], usage_path=RUNS / 'gemini_usage.json') if use_llm else None
        if self.gemini and self.gemini.key:
            threading.Thread(target=self.gemini.discover, daemon=True).start()
        self.router = Router(self.worker, self.gemini, CONFIG, cache_path=RUNS / 'parse_cache.json')
        self.log_path = RUNS / 'chat_log.jsonl'

    def status(self):
        return dict(worker=self.worker.status, llm=self.gemini.status() if self.gemini else dict(enabled=False),
                    datasets=CONFIG['datasets'], engines=CONFIG['engines'], privacy_guarantee_claimed=False)

    def log(self, text, out):
        rec = dict(ts=time.strftime('%Y-%m-%dT%H:%M:%S%z'), text=str(text)[:500], route=out.get('route'),
                   decisions=[c.get('decision') for c in out.get('cards', [])])
        if 'temporal' in out:
            rec['temporal'] = {key: out['temporal'].get(key) for key in ('archive', 'decision', 'reason', 'source')}
        try:
            with self.log_path.open('a') as f:
                f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        except OSError:
            pass


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--port', type=int, default=8890)
    ap.add_argument('--no-llm', action='store_true')
    args = ap.parse_args()
    app = App(use_llm=not args.no_llm)
    httpd = ThreadingHTTPServer(('127.0.0.1', args.port), make_handler(app))
    llm = 'Gemini on' if app.gemini and app.gemini.key else 'rules only'
    print(f'GuardTel chat: http://127.0.0.1:{args.port}/  ({llm}; Ctrl+C to stop)', flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.worker.close()


if __name__ == '__main__':
    main()
