#!/usr/bin/env python3
"""Local team demo: isolated retained-only worker and separate aggregate results.

Lifecycle, local-request checks and explicit routes adapt Bilol's research demo
at origin/codex/bilol-guardtel-calibration f9f3b0b. This wrapper uses the team's
final-evaluated 100k hybrid, not Bilol's separately frozen research policy.
"""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import signal
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[1]
SERVICE = 'guardtel_final_demo_v1'
WORKSPACE_ID = hashlib.sha256(str(ROOT).encode()).hexdigest()[:16]
BUNDLE = ROOT / 'artifacts/serving/final_demo_v1'
ASSETS = ROOT / 'app/final_demo_assets'
EVIDENCE = ROOT / 'docs/results/final_demo_2026-11-26.json'
STATIC = {'/': (ASSETS / 'index.html', 'text/html; charset=utf-8'),
          '/demo.js': (ASSETS / 'demo.js', 'text/javascript; charset=utf-8'),
          '/demo.css': (ASSETS / 'demo.css', 'text/css; charset=utf-8')}


class RetainedBackend:
    def __init__(self, runtime, bundle=BUNDLE):
        self.runtime, self.bundle = str(runtime), Path(bundle)
        self.process, self.health = None, None
        self.inbox = queue.Queue()
        self.lock = threading.Lock()

    def start(self):
        self.process = subprocess.Popen(
            [self.runtime, '-B', '-m', 'app.final_demo_service', '--bundle', str(self.bundle)],
            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
            env={**os.environ, 'CUDA_VISIBLE_DEVICES': '', 'PYTHONDONTWRITEBYTECODE': '1'})

        def read():
            for line in self.process.stdout:
                try:
                    self.inbox.put(json.loads(line))
                except ValueError:
                    self.inbox.put(dict(ok=False, error='Invalid worker response'))
            self.inbox.put(dict(ok=False, error='Serving worker exited'))

        threading.Thread(target=read, daemon=True).start()
        self.health = self.inbox.get(timeout=30)
        if not self.health.get('ready') or self.health.get('forbidden_attempts'):
            self.close()
            raise RuntimeError('Retained worker did not pass startup checks')

    def available(self):
        return self.process is not None and self.process.poll() is None and bool(self.health and self.health.get('ready'))

    def ask(self, text):
        with self.lock:
            if not self.available():
                raise RuntimeError('Retained worker is unavailable')
            self.process.stdin.write(json.dumps(dict(text=text)) + '\n')
            self.process.stdin.flush()
            result = self.inbox.get(timeout=30)
            if not result.get('ok'):
                raise ValueError(result.get('error', 'Query failed'))
            return result

    def close(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.kill(); self.process.wait(timeout=5)
            for stream in (self.process.stdin, self.process.stdout):
                if stream:
                    stream.close()


def strict_text(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate request key')
            result[key] = value
        return result
    value = json.loads(raw.decode('utf-8'), object_pairs_hook=unique)
    if not isinstance(value, dict) or set(value) != {'text'} or not isinstance(value['text'], str):
        raise ValueError('Enter one query in the text field')
    if not 0 < len(value['text'].strip()) <= 2000:
        raise ValueError('Enter a query of at most 2000 characters')
    return value['text']


def make_handler(backend, startup_error=None):
    class Handler(BaseHTTPRequestHandler):
        def local_request(self):
            hosts = {f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'}
            return (self.headers.get('Host') in hosts and
                    (not self.headers.get('Origin') or self.headers.get('Origin') in {f'http://{h}' for h in hosts}))

        def respond(self, code, value):
            body = json.dumps(value, allow_nan=False).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers(); self.wfile.write(body)

        def do_GET(self):
            if not self.local_request():
                self.respond(403, dict(error='Use the local demo address')); return
            if self.path == '/api/status':
                self.respond(200, dict(service=SERVICE, workspace_id=WORKSPACE_ID, pid=os.getpid(),
                                       available=bool(backend and backend.available()),
                                       health=backend.health if backend else None,
                                       reason=startup_error, privacy_guarantee_claimed=False)); return
            if self.path == '/api/questions':
                self.respond(200, json.loads((BUNDLE / 'questions.json').read_text())); return
            if self.path == '/api/evidence':
                self.respond(200, json.loads(EVIDENCE.read_text())); return
            resource = STATIC.get(self.path.split('?', 1)[0])
            if resource is None:
                self.respond(404, dict(error='Unknown demo route')); return
            path, mime = resource
            body = path.read_bytes()
            if path.name == 'index.html':
                initial = [dict(available=bool(backend and backend.available()), reason=startup_error),
                           json.loads((BUNDLE / 'questions.json').read_text()), json.loads(EVIDENCE.read_text())]
                payload = json.dumps(initial, allow_nan=False).replace('<', '\\u003c')
                body = body.replace(b'<!--BOOTSTRAP-->',
                    ('<script id="bootstrap" type="application/json">' + payload + '</script>').encode())
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(body)))
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers(); self.wfile.write(body)

        def do_POST(self):
            if not self.local_request():
                self.respond(403, dict(error='Only same-origin local requests are accepted')); return
            if self.path != '/api/query':
                self.respond(404, dict(error='Unknown demo route')); return
            if self.headers.get_content_type() != 'application/json':
                self.respond(415, dict(error='Use Content-Type: application/json')); return
            try:
                size = int(self.headers.get('Content-Length', '-1'))
                if not 0 < size <= 8192 or self.headers.get('Transfer-Encoding'):
                    raise ValueError('Invalid request size')
                self.connection.settimeout(10)
                text = strict_text(self.rfile.read(size))
            except (ValueError, UnicodeError, TimeoutError, RecursionError) as error:
                self.respond(400, dict(error=str(error))); return
            if not backend or not backend.available():
                self.respond(503, dict(error='Retained service is unavailable; inspect the demo startup log')); return
            try:
                self.respond(200, backend.ask(text))
            except ValueError as error:
                self.respond(400, dict(error=str(error)))
            except (RuntimeError, OSError, queue.Empty):
                self.respond(502, dict(error='Serving worker failed; no stored answer was substituted'))
    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8880)
    parser.add_argument('--runtime', type=Path, default=Path(sys.executable))
    parser.add_argument('--offline', action='store_true')
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error('Port must be between0 and65535')
    backend, error, server = None, None, None
    if not args.offline:
        try:
            backend = RetainedBackend(args.runtime); backend.start()
        except Exception as exc:
            if backend:
                backend.close()
            backend, error = None, f'Live startup failed: {type(exc).__name__}. Inspect the demo log.'
            print(error, file=sys.stderr, flush=True)

    def stop(_signum, _frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    try:
        server = ThreadingHTTPServer(('127.0.0.1', args.port), make_handler(backend, error))
        server.daemon_threads = True
        print(f'GuardTel team demo: http://127.0.0.1:{server.server_port}', flush=True)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if server:
            server.server_close()
        if backend:
            backend.close()


if __name__ == '__main__':
    main()
