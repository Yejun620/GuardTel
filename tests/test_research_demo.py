"""Presentation-wrapper checks with an invented backend, never a model or oracle."""
import importlib.util
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import threading
import unittest
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('research_demo_server', ROOT / 'scripts/serve_research_demo.py')
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)


class FakeBackend:
    def __init__(self):
        self.calls = []
        self.fail = False
        query = {'id': 'invented_approved', 'aggregate': {'function': 'count', 'column': None},
                 'predicates': [{'column': 'IN_BYTES', 'operator': 'ge', 'value': 64}]}
        self.catalogue = {query['id']: {'id': query['id'], 'label': 'Invented question',
                         'function': 'count', 'role': 'calibration', 'query': query}}

    def health(self):
        return {'scope': 'development_only', 'model_loaded': False}

    def query(self, query_id):
        self.calls.append(query_id)
        if self.fail:
            raise RuntimeError('No output available')
        return {'query_id': query_id, 'decision': 'answer', 'estimate': 12,
                'scope': 'development_only', 'privacy_guarantee_claimed': False}


class DemoHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.backend = FakeBackend()
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), demo.make_handler(cls.backend))
        cls.base = f'http://127.0.0.1:{cls.server.server_port}'
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def setUp(self):
        self.backend.calls.clear()
        self.backend.fail = False

    def request(self, path, body=None, headers=None):
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        headers = {'Content-Type': 'application/json', **(headers or {})}
        request = urllib.request.Request(self.base + path, data=body, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=4) as response:
                return response.status, response.read()
        except urllib.error.HTTPError as error:
            return error.code, error.read()

    def test_known_question_is_forwarded_without_truth_or_scoring(self):
        code, raw = self.request('/api/query', {'query_id': 'invented_approved'})
        result = json.loads(raw)
        self.assertEqual(code, 200)
        self.assertEqual(self.backend.calls, ['invented_approved'])
        self.assertFalse(result['scored'])
        self.assertEqual(result['mode'], 'live_frozen_development_api')
        self.assertNotIn('truth', result)

    def test_unknown_or_final_id_cannot_reach_backend(self):
        for query_id in ('not_approved', 'final_query_01', '../../data/source.csv'):
            code, _ = self.request('/api/query', {'query_id': query_id})
            self.assertEqual(code, 403)
        self.assertEqual(self.backend.calls, [])

    def test_truth_parameters_and_duplicate_json_keys_are_rejected(self):
        payloads = [b'{"query_id":"invented_approved","truth":12}',
                    b'{"query_id":"invented_approved","query_id":"other"}',
                    b'{"query_id":true}', b'{"query_id":NaN}']
        for payload in payloads:
            self.assertEqual(self.request('/api/query', payload)[0], 400)
        self.assertEqual(self.backend.calls, [])

    def test_cross_origin_and_untrusted_host_are_rejected_before_backend(self):
        for headers in ({'Origin': 'https://unrelated.example'}, {'Host': 'unrelated.example'}):
            self.assertEqual(self.request('/api/query', {'query_id': 'invented_approved'}, headers)[0], 403)
        self.assertEqual(self.backend.calls, [])

    def test_body_size_and_content_type_are_bounded(self):
        self.assertEqual(self.request('/api/query', b'x' * 4097)[0], 400)
        self.assertEqual(self.request('/api/query', b'{}', {'Content-Type': 'text/plain'})[0], 415)
        self.assertEqual(self.backend.calls, [])

    def test_no_arbitrary_file_or_research_state_is_served(self):
        for path in ('/../README.md', '/%2e%2e/README.md', '/data/source.csv',
                     '/runs/private/manifest.json', '/demo_app.js'):
            self.assertEqual(self.request(path)[0], 404)
        self.assertEqual(self.request('/')[0], 200)

    def test_failure_does_not_fall_back_to_a_simulated_answer(self):
        self.backend.fail = True
        code, raw = self.request('/api/query', {'query_id': 'invented_approved'})
        self.assertEqual(code, 502)
        self.assertNotIn('response', json.loads(raw))

    def test_catalogue_contains_definitions_not_truths(self):
        code, raw = self.request('/api/catalogue')
        self.assertEqual(code, 200)
        self.assertNotIn('truth', json.loads(raw)['queries'][0])
        self.assertEqual(self.backend.calls, [])


class DemoParsingTests(unittest.TestCase):
    def test_read_only_catalogue_format_and_request_shape(self):
        self.assertEqual(demo.strict_object(b'{"query_id":"invented_approved"}'), 'invented_approved')
        for raw in (b'[]', b'null', b'{"query_id":3}', b'{"query_id":"x","query":{}}'):
            with self.assertRaises(ValueError):
                demo.strict_object(raw)

    def test_human_labels_preserve_units_and_predicates(self):
        query = {'aggregate': {'function': 'mean', 'column': 'FLOW_DURATION_MILLISECONDS'},
                 'predicates': [{'column': 'IN_BYTES', 'operator': 'ge', 'value': 1024}]}
        self.assertEqual(demo.describe(query), 'Average duration in ms where incoming bytes ≥ 1,024')


if __name__ == '__main__':
    unittest.main()
