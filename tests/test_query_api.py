"""Serving inventory/API tests with invented records and a mocked retained model."""
import contextlib
import copy
import hashlib
import http.client
import io
import importlib.util
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'scripts'))
from guardtel import calibration_workload as workload, serving_artifacts as artifacts
from guardtel.query_api import QueryEngine, QueryNotApproved, make_handler, parse_request
from guardtel.query_spec import FIELDS, answer

spec = importlib.util.spec_from_file_location('bundle_builder', ROOT / 'scripts/build_serving_bundle.py')
builder = importlib.util.module_from_spec(spec); spec.loader.exec_module(builder)


def row(duration=0):
    result = {key: 0 for key in FIELDS}; result['FLOW_DURATION_MILLISECONDS'] = duration
    return result


class InventedGenerator:
    artifact_version = 'native_nonprivate_seed42_v1'
    def __init__(self, duration=10000): self.duration = duration; self.calls = []
    def sample(self, seed, n_rows):
        self.calls.append((seed, n_rows)); return [row(self.duration) for _ in range(n_rows)]


class QueryAPITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.root = Path(self.temp.name) / 'bundle'; self.root.mkdir()
        self.stack = contextlib.ExitStack(); self.addCleanup(self.stack.close); self.addCleanup(self.temp.cleanup)
        for name in artifacts.expected_files():
            path = self.root / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_text('invented fixture\n')
        csv = ','.join(FIELDS) + '\n' + (','.join(str(row(10000)[key]) for key in FIELDS) + '\n') * 20000
        hashes = []
        for name, _ in artifacts.AUXILIARY:
            path = self.root / 'artifacts/auxiliary' / name; path.write_text(csv); hashes.append((name, artifacts.sha256(path)))
        model = dict(files={name: dict(sha256=artifacts.sha256(self.root / 'artifacts/model' / name),
                                      bytes=(self.root / 'artifacts/model' / name).stat().st_size)
                            for name in artifacts.MODEL_FILES if name != 'manifest.json'})
        self.write('artifacts/model/manifest.json', model)
        model_sha = artifacts.sha256(self.root / 'artifacts/model/manifest.json')
        self.stack.enter_context(patch.object(artifacts, 'MODEL_MANIFEST_SHA', model_sha))
        self.stack.enter_context(patch.object(artifacts, 'AUXILIARY', tuple(hashes)))
        policy = json.loads((ROOT / 'configs/serving/consensus_development_v1.json').read_text())
        policy['model_manifest_sha256'] = model_sha
        policy['auxiliary_outputs'] = [dict(o, sha256=sha) for o, (_, sha) in zip(policy['auxiliary_outputs'], hashes)]
        self.policy = policy
        self.write('configs/serving/consensus_development_v1.json', policy)
        source = json.loads((ROOT / 'configs/evaluation/saved_zero_consensus_v1.json').read_text())
        source['outputs'] = policy['auxiliary_outputs']; self.write('configs/evaluation/saved_zero_consensus_v1.json', source)
        self.write('configs/inference/team_model.json', dict(manifest_sha256=model_sha, artifact_version='native_nonprivate_seed42_v1'))
        for name in ('manifest.json', 'calibration.json', 'validation.json'):
            shutil.copyfile(workload.DIRECTORY / name, self.root / 'configs/evaluation/calibration_v1' / name)
        self.reseal()
        self.queries = workload.load()

    def write(self, name, value):
        (self.root / name).write_text(json.dumps(value))

    def reseal(self):
        files = artifacts.inventory(self.root)
        self.write('manifest.json', dict(format_version=1, artifact_version=artifacts.artifact_version(files),
                                        scope='development_only', files=files))

    def engine(self, generator=None):
        generator = generator or InventedGenerator()
        return QueryEngine(self.root, generator_factory=lambda _: generator), generator

    def test_bundle_accepts_exact_inventory_and_rejects_added_truth_even_if_resealed(self):
        verified = artifacts.verify_bundle(self.root)
        self.assertEqual(set(verified['manifest']['files']), artifacts.expected_files())
        self.assertFalse(any('truth' in name or name.startswith(('data/', 'runs/', 'research/')) for name in artifacts.expected_files()))
        (self.root / 'development_truth.json').write_text('offline values')
        with self.assertRaises(ValueError): artifacts.verify_bundle(self.root)
        self.reseal()
        with self.assertRaises(ValueError): artifacts.verify_bundle(self.root)

    def test_tampering_symlinks_and_policy_retuning_rejected_before_model_loading(self):
        path = self.root / 'artifacts/model/model.pth'; path.write_text('changed')
        with self.assertRaises(ValueError): artifacts.verify_bundle(self.root)
        self.reseal()
        with self.assertRaises(ValueError): artifacts.verify_bundle(self.root)

    def test_symlink_and_catalogue_digest_rejected(self):
        path = self.root / 'README.md'; path.unlink(); path.symlink_to(ROOT / 'README.md')
        with self.assertRaises(ValueError): artifacts.verify_bundle(self.root)
        policy = copy.deepcopy(self.policy); policy['workload_manifest_sha256'] = '0' * 64
        with self.assertRaises(ValueError): artifacts.validate_policy(policy)
        policy = copy.deepcopy(self.policy); policy['base_policy']['max_relative_se'] = .05
        with self.assertRaises(ValueError): artifacts.validate_policy(policy)

    def test_answer_metadata_fixed_budget_and_role_cache(self):
        engine, generator = self.engine(); q = self.queries['calibration'][0]
        before = copy.deepcopy(q)
        result = engine.query(q)
        self.assertEqual(q, before)
        self.assertEqual(result['decision'], 'answer'); self.assertEqual(result['estimate'], 20000)
        self.assertFalse(result['privacy_guarantee_claimed']); self.assertEqual(result['scope'], 'development_only')
        self.assertEqual(result['artifact_version'], engine.health()['artifact_version'])
        self.assertEqual(set(generator.calls), {(seed, 4096) for seed in self.policy['seeds_by_role']['calibration']})
        self.assertEqual(result, engine.query(q)); self.assertEqual(len(generator.calls), 5)
        engine.query(self.queries['validation'][0]); self.assertEqual(len(generator.calls), 10)
        self.assertEqual(generator.calls[5:], [(seed, 4096) for seed in self.policy['seeds_by_role']['validation']])

    def test_abstention_has_null_estimate_and_same_consensus_reason(self):
        engine, _ = self.engine(InventedGenerator(duration=0))
        result = engine.query(self.queries['calibration'][0])
        self.assertEqual(result['decision'], 'abstain'); self.assertIsNone(result['estimate'])
        self.assertEqual(result['reason'], 'saved_output_support_disagreement')
        for key in ('truth', 'truth_support', 'error', 'serious_error', 'raw_support'): self.assertNotIn(key, result)

    def test_empty_mean_stays_undefined(self):
        engine, _ = self.engine(InventedGenerator(duration=0))
        q = next(q for q in self.queries['calibration'] if q['aggregate']['function']=='mean' and not answer([row()],q,1)['defined'])
        result = engine.query(q)
        self.assertEqual(result['reason'], 'undefined_estimate'); self.assertIsNone(result['estimate'])

    def test_final_and_new_query_id_spoofing_blocked_before_any_samples(self):
        engine, generator = self.engine()
        final = json.loads((ROOT / 'configs/evaluation/query_split_v1/final_queries.json').read_text())['queries'][0]
        final['id'] = self.queries['calibration'][0]['id']
        with self.assertRaises(ValueError): engine.query(final)
        q = copy.deepcopy(self.queries['calibration'][0]); q['predicates'][0]['value'] = 10001
        with self.assertRaises(QueryNotApproved): engine.query(q)
        self.assertEqual(generator.calls, [])
        q = copy.deepcopy(self.queries['calibration'][0]); q['truth'] = 1
        with self.assertRaises(ValueError): engine.query(q)
        self.assertEqual(generator.calls, [])

    def test_wrong_model_or_sampling_budget_cannot_persist_as_valid_cache(self):
        generator = InventedGenerator(); generator.artifact_version = 'other'
        engine, _ = self.engine(generator)
        for _ in range(2):
            with self.assertRaises(ValueError): engine.query(self.queries['calibration'][0])
        self.assertFalse(engine.health()['model_loaded'])
        generator = InventedGenerator(); generator.sample = lambda seed, count: [row()]
        engine, _ = self.engine(generator)
        with self.assertRaises(ValueError): engine.query(self.queries['calibration'][0])
        self.assertEqual(engine._batches, {})

    def test_request_json_rejects_duplicates_nonfinite_and_unknown_truth_fields(self):
        for payload in (b'{"id":"a","id":"b"}', b'{"value":NaN}', b'not json', b'\xff'):
            with self.assertRaises((ValueError, UnicodeError)): parse_request(payload)

    def test_http_contract_and_validation_errors(self):
        engine, _ = self.engine()
        handler = make_handler(engine); handler.log_message = lambda *args: None
        class MemorySocket:
            def __init__(self, raw): self.input=io.BytesIO(raw);self.output=io.BytesIO()
            def makefile(self,*args): return self.input
            def sendall(self,data): self.output.write(data)
            def settimeout(self,*args): pass
        def request(method,path,data=None,content_type='application/json'):
            body=(data or '').encode()
            raw=(f'{method} {path} HTTP/1.0\r\nHost: localhost\r\nContent-Type: {content_type}\r\nContent-Length: {len(body)}\r\n\r\n').encode()+body
            sock=MemorySocket(raw);handler(sock,('127.0.0.1',12345),object())
            response=http.client.HTTPResponse(MemorySocket(sock.output.getvalue()))
            response.begin();return response.status,json.loads(response.read())
        self.assertEqual(request('GET','/health')[0],200)
        self.assertEqual(request('GET','/unknown')[0],404)
        status,body=request('POST','/query',json.dumps(self.queries['calibration'][0]))
        self.assertEqual(status,200);self.assertEqual(body['estimate'],20000)
        self.assertEqual(request('POST','/query','{"id":"a","id":"b"}')[0],400)
        self.assertEqual(request('POST','/query','{}','text/plain')[0],415)
        q=copy.deepcopy(self.queries['calibration'][0]);q['predicates'][0]['value']=10001
        self.assertEqual(request('POST','/query',json.dumps(q))[0],403)
        self.assertEqual(request('POST','/query','x'*16385)[0],400)

    def test_builder_refuses_existing_output_before_copying_or_extracting(self):
        with patch.object(Path,'exists',return_value=True), patch.object(builder,'install',side_effect=AssertionError('Model copied')) as install:
            with self.assertRaises(FileExistsError): builder.build(self.root)
            install.assert_not_called()


if __name__ == '__main__': unittest.main()
