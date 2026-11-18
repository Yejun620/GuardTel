"""Serve the research demo and an optional frozen development-only API.

The child API runs from its verified serving bundle. This presentation wrapper
does not import research controllers, compute truths, fit rules, or admit new
query definitions. It binds loopback only and never serves arbitrary files.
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
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / 'docs/report'
DEFAULT_BUNDLE = ROOT / 'runs/serving/reliability_optin_v1'
SERVICE = 'guardtel_research_demo_v1'
WORKSPACE_ID = hashlib.sha256(str(ROOT).encode()).hexdigest()[:16]
STATIC = {f'/{name}': REPORT / name for name in (
    'mini_demo.html', 'midpoint_checkup.html', 'executive_summary.html',
    'results_overview.html')}
STATIC['/'] = REPORT / 'mini_demo.html'
FIELDS = {'L4_SRC_PORT': 'source port', 'L4_DST_PORT': 'destination port',
          'PROTOCOL': 'protocol', 'IN_BYTES': 'incoming bytes',
          'OUT_BYTES': 'outgoing bytes', 'IN_PKTS': 'incoming packets',
          'OUT_PKTS': 'outgoing packets', 'FLOW_DURATION_MILLISECONDS': 'duration in ms'}
OPS = {'eq': '=', 'ne': '≠', 'lt': '<', 'le': '≤', 'gt': '>', 'ge': '≥'}


def describe(query):
    fn = query['aggregate']['function']
    start = {'count': 'Count connections', 'sum': 'Total incoming bytes',
             'mean': 'Average duration in ms'}[fn]
    clauses = [f"{FIELDS[p['column']]} {OPS[p['operator']]} {p['value']:,}"
               for p in query['predicates']]
    return start + (' where ' + ' and '.join(clauses) if clauses else '')


def read_catalogue(bundle):
    """Read only the two frozen public development catalogues, with hash checks."""
    bundle = Path(bundle).resolve()
    manifest = json.loads((bundle / 'manifest.json').read_text())
    entries = {}
    for role in ('calibration', 'validation'):
        name = f'base/configs/evaluation/calibration_v1/{role}.json'
        raw = (bundle / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != manifest['files'][name]['sha256']:
            raise ValueError('Public development catalogue checksum mismatch')
        for query in json.loads(raw)['queries']:
            if query['id'] in entries:
                raise ValueError('Duplicate approved query ID')
            entries[query['id']] = {'id': query['id'], 'label': describe(query),
                'function': query['aggregate']['function'], 'role': role, 'query': query}
    if len(entries) != 360:
        raise ValueError('Expected exactly the original 360 development definitions')
    return entries


def strict_object(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate request key')
            result[key] = value
        return result
    def nonfinite(_):
        raise ValueError('Nonfinite JSON is not accepted')
    value = json.loads(raw.decode('utf-8'), object_pairs_hook=unique,
                       parse_constant=nonfinite)
    if not isinstance(value, dict) or set(value) != {'query_id'} or type(value['query_id']) is not str:
        raise ValueError('Choose one approved query ID')
    return value['query_id']


class FrozenBackend:
    def __init__(self, bundle, runtime):
        self.bundle = Path(bundle).resolve()
        self.catalogue = read_catalogue(self.bundle)
        self.process = None
        self.url = None
        self.runtime = str(Path(runtime).resolve())

    def start(self):
        launcher = self.bundle / 'scripts/serve_guardtel_optin.py'
        command = [self.runtime, '-B', str(launcher), '--bundle', str(self.bundle),
                   '--policy', 'consensus', '--port', '0']
        self.process = subprocess.Popen(command, cwd=self.bundle, stdout=subprocess.PIPE,
                                        stderr=None, text=True, bufsize=1)
        first_line = queue.Queue()
        def read_first():
            first_line.put(self.process.stdout.readline())
        threading.Thread(target=read_first, daemon=True).start()
        try:
            line = first_line.get(timeout=20).strip()
            prefix = 'GuardTel development API: http://127.0.0.1:'
            if not line.startswith(prefix) or not line[len(prefix):].isdigit():
                raise RuntimeError('The frozen API did not start; inspect the terminal')
            self.url = line[len('GuardTel development API: '):]
            self.health()
        except Exception:
            self.close()
            raise
        # Drain stdout without retaining query output or filling the pipe.
        def drain():
            for _ in self.process.stdout:
                pass
        threading.Thread(target=drain, daemon=True).start()

    def health(self):
        if not self.url or self.process.poll() is not None:
            raise RuntimeError('The frozen API is not running')
        with urllib.request.urlopen(self.url + '/health', timeout=3) as response:
            return json.load(response)

    def query(self, query_id):
        if query_id not in self.catalogue:
            raise KeyError('Question is not in the approved development catalogue')
        payload = json.dumps(self.catalogue[query_id]['query']).encode()
        request = urllib.request.Request(self.url + '/query', data=payload,
                                         headers={'Content-Type': 'application/json'})
        with urllib.request.urlopen(request, timeout=120) as response:
            result = json.load(response)
        if result.get('scope') != 'development_only' or result.get('privacy_guarantee_claimed') is not False:
            raise RuntimeError('Unexpected serving response scope')
        return result

    def close(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.terminate()
                try:
                    self.process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait(timeout=5)
            if self.process.stdout is not None:
                self.process.stdout.close()


def make_handler(backend=None, startup_error=None):
    class Handler(BaseHTTPRequestHandler):
        def json_response(self, status, data):
            body = json.dumps(data, allow_nan=False).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(body)

        def local_request(self):
            port = self.server.server_port
            hosts = {f'127.0.0.1:{port}', f'localhost:{port}'}
            if self.headers.get('Host') not in hosts:
                return False
            origin = self.headers.get('Origin')
            return not origin or origin in {f'http://{host}' for host in hosts}

        def do_GET(self):
            if not self.local_request():
                self.json_response(403, {'error': 'Use the local demo address'})
                return
            if self.path == '/api/status':
                identity = {'service': SERVICE, 'workspace_id': WORKSPACE_ID, 'pid': os.getpid()}
                if backend is None:
                    self.json_response(200, {**identity, 'available': False,
                        'reason': startup_error or 'Live inference was not requested. Offline examples remain available.'})
                    return
                try:
                    health = backend.health()
                    self.json_response(200, {**identity, 'available': True, 'health': health,
                                             'approved_queries': len(backend.catalogue)})
                except Exception:
                    self.json_response(200, {**identity, 'available': False,
                                             'reason': 'Live API unavailable; inspect the launch terminal.'})
                return
            if self.path == '/api/catalogue':
                self.json_response(200, {'queries': list(backend.catalogue.values()) if backend else []})
                return
            path = STATIC.get(self.path.split('?', 1)[0])
            if path is None or not path.is_file():
                self.json_response(404, {'error': 'Unknown demo route'})
                return
            body = path.read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(body)

        def do_POST(self):
            if not self.local_request():
                self.json_response(403, {'error': 'Only same-origin local demo requests are accepted'})
                return
            if self.path != '/api/query':
                self.json_response(404, {'error': 'Unknown demo route'})
                return
            if self.headers.get_content_type() != 'application/json':
                self.json_response(415, {'error': 'Content-Type must be application/json'})
                return
            try:
                if self.headers.get('Transfer-Encoding'):
                    raise ValueError('Chunked requests are not supported')
                length = int(self.headers.get('Content-Length', '-1'))
                if not 0 < length <= 4096:
                    raise ValueError('Choose one approved query ID')
                self.connection.settimeout(10)
                query_id = strict_object(self.rfile.read(length))
            except (ValueError, UnicodeError, TypeError, TimeoutError, RecursionError):
                self.json_response(400, {'error': 'Invalid request: choose one approved query ID'})
                return
            if backend is None:
                self.json_response(503, {'error': 'Live inference unavailable. The offline demonstrations still work.'})
                return
            if query_id not in backend.catalogue:
                self.json_response(403, {'error': 'Only approved development questions are admitted; new and final questions are closed.'})
                return
            started = time.monotonic()
            try:
                result = backend.query(query_id)
            except Exception:
                self.json_response(502, {'error': 'Live inference failed. Inspect the launch terminal and compatible runtime; no simulated response was substituted.'})
                return
            self.json_response(200, {'response': result,
                'query': backend.catalogue[query_id]['query'],
                'label': backend.catalogue[query_id]['label'],
                'observed_seconds': round(time.monotonic() - started, 3),
                'mode': 'live_frozen_development_api', 'scored': False})
    return Handler


def main():
    def stop(_signum, _frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, stop)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8870)
    parser.add_argument('--bundle', type=Path, default=DEFAULT_BUNDLE)
    parser.add_argument('--runtime', type=Path, default=Path(sys.executable))
    parser.add_argument('--offline', action='store_true', help='Serve only invented examples and stored evidence')
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error('Port must be between 0 and 65535')
    backend = None
    error = None
    if not args.offline:
        try:
            backend = FrozenBackend(args.bundle, args.runtime)
            backend.start()
        except Exception as exc:
            if backend is not None:
                backend.close()
            backend = None
            error = 'Live startup failed. Use a compatible inference runtime and the verified serving bundle.'
            print(f'{error} ({type(exc).__name__})', file=sys.stderr, flush=True)
    server = None
    try:
        server = ThreadingHTTPServer(('127.0.0.1', args.port), make_handler(backend, error))
        print(f'GuardTel research demo: http://127.0.0.1:{server.server_port}', flush=True)
        print('Live frozen development API: ' + ('available' if backend else 'unavailable; offline tools ready'), flush=True)
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        if server is not None:
            server.server_close()
        if backend is not None:
            backend.close()


if __name__ == '__main__':
    main()
