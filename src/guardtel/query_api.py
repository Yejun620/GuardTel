"""Development-only query API using the unchanged frozen consensus decision."""
import csv
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import threading

from .calibration_workload import load
from .gate_features import features_from_batches
from .query_spec import FIELDS, canonical, validate_query, validate_rows
from .saved_zero_consensus import counts_from_rows, decide_consensus
from .serving_artifacts import verify_bundle


class QueryNotApproved(ValueError):
    pass


class QueryEngine:
    def __init__(self, bundle, *, generator_factory=None):
        verified = verify_bundle(bundle)
        self.root = verified['root']; self.policy = verified['policy']
        self.artifact_version = verified['manifest']['artifact_version']
        self.roles = {}
        for role, queries in load(self.root / 'configs/evaluation/calibration_v1').items():
            for q in queries:
                key = canonical(q)
                if key in self.roles: raise ValueError('Ambiguous development query identity')
                self.roles[key] = role
        self.auxiliary = {}
        for source in self.policy['auxiliary_outputs']:
            with (self.root / 'artifacts/auxiliary' / source['file']).open(newline='') as stream:
                reader = csv.DictReader(stream)
                if reader.fieldnames != list(FIELDS): raise ValueError('Wrong auxiliary schema')
                rows = [{key: int(value) for key, value in row.items()} for row in reader]
            if len(rows) != source['rows']: raise ValueError('Wrong auxiliary row budget')
            validate_rows(rows)
            self.auxiliary[str(source['training_seed'])] = rows
        self._factory = generator_factory; self._generator = None; self._batches = {}
        self._lock = threading.RLock()

    def health(self):
        return dict(status='ready', scope='development_only', artifact_version=self.artifact_version,
                    model_loaded=self._generator is not None,
                    model_artifact_version=self.policy['model_artifact_version'], policy_version=self.policy['rule'],
                    primary_backend='fresh_prvtel', auxiliary_backend='saved_synthetic_outputs',
                    privacy_guarantee_claimed=False)

    def query(self, query):
        validate_query(query)
        role = self.roles.get(canonical(query))
        if role is None:
            raise QueryNotApproved('Only the approved development catalogue is admitted; final and new queries are closed')
        with self._lock:
            if role not in self._batches:
                if self._generator is None:
                    if self._factory is None:
                        from .generator import PrvTelGenerator
                        if Path(__file__).resolve().parents[2] != self.root:
                            raise RuntimeError('Launch the copied serving code from its isolated bundle')
                        generator = PrvTelGenerator(self.root / 'artifacts/model', device='cpu')
                    else:
                        generator = self._factory(self.root / 'artifacts/model')
                    if generator.artifact_version != self.policy['model_artifact_version']:
                        raise ValueError('Generator model version changed')
                    self._generator = generator
                batches = [self._generator.sample(seed, self.policy['rows_per_seed'])
                           for seed in self.policy['seeds_by_role'][role]]
                if any(len(batch) != self.policy['rows_per_seed'] for batch in batches):
                    raise ValueError('Generator returned the wrong sample budget')
                for batch in batches: validate_rows(batch)
                self._batches[role] = batches
            primary = features_from_batches(self._batches[role], [query], self.policy['reference_rows'])[0]
            auxiliary = dict(query_id=query['id'], support_by_training_seed={
                seed: counts_from_rows(rows, [query])[query['id']] for seed, rows in self.auxiliary.items()})
            decision = decide_consensus(primary, auxiliary)
            return dict(query_id=query['id'], decision='answer' if decision['answer'] else 'abstain',
                        estimate=primary['estimate'] if decision['answer'] else None, reason=decision['reason'],
                        artifact_version=self.artifact_version, model_artifact_version=self.policy['model_artifact_version'],
                        policy_version=self.policy['rule'], scope='development_only', primary_backend='fresh_prvtel',
                        auxiliary_backend='saved_synthetic_outputs', privacy_guarantee_claimed=False)


def parse_request(raw):
    def object_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result: raise ValueError('Duplicate JSON key')
            result[key] = value
        return result
    def invalid_constant(value):
        raise ValueError('Nonfinite JSON constant')
    return json.loads(raw.decode('utf-8'), object_pairs_hook=object_pairs, parse_constant=invalid_constant)


def make_handler(engine):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, code, body):
            data = json.dumps(body, allow_nan=False).encode()
            self.send_response(code); self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)

        def do_GET(self):
            if self.path == '/health': self.respond(200, engine.health())
            else: self.respond(404, dict(error='Unknown endpoint'))

        def do_POST(self):
            if self.path != '/query': self.respond(404, dict(error='Unknown endpoint')); return
            if self.headers.get_content_type() != 'application/json':
                self.respond(415, dict(error='Content-Type must be application/json')); return
            try:
                if self.headers.get('Transfer-Encoding'): raise ValueError('Chunked requests are not admitted')
                length = int(self.headers.get('Content-Length', '-1'))
                if not 0 < length <= 16384: raise ValueError('Query body must be 1..16384 bytes')
                self.connection.settimeout(30)
                query = parse_request(self.rfile.read(length))
                validate_query(query)
            except (ValueError, TypeError, KeyError, UnicodeError, TimeoutError, RecursionError):
                self.respond(400, dict(error='Invalid query or request'))
                return
            try: result = engine.query(query)
            except QueryNotApproved as exc: self.respond(403, dict(error=str(exc)))
            except Exception: self.respond(500, dict(error='Query execution failed'))
            else: self.respond(200, result)

    return Handler


def serve(engine, port):
    server = HTTPServer(('127.0.0.1', port), make_handler(engine))
    print(f'GuardTel development API: http://127.0.0.1:{server.server_port}', flush=True)
    try: server.serve_forever()
    finally: server.server_close()
