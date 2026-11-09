"""Opt-in serving boundaries with invented models/records and no inference."""
import copy
import http.client
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
import test_query_api as base_tests
from guardtel import optin_artifacts as oa
from guardtel.optin_api import create_engine
from guardtel.query_api import QueryEngine,QueryNotApproved,make_handler
from guardtel.reliability_score import FEATURES,FUNCTIONS,VERSION
from guardtel.serving_artifacts import inventory,sha256
import build_optin_bundle as builder


class OptinAPITests(unittest.TestCase):
    def setUp(self):
        self.fixture=base_tests.QueryAPITests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        original=self.fixture.root;self.root=original.parent/'optin';self.root.mkdir();original.rename(self.root/'base')
        self.base=self.root/'base';self.fixture.root=self.base
        self.patches=patch.object(oa,'BASE_VERSION',json.loads((self.base/'manifest.json').read_text())['artifact_version'])
        self.patches.start();self.addCleanup(self.patches.stop)
        for name in oa.expected_files():
            p=self.root/name
            if not p.exists():p.parent.mkdir(parents=True,exist_ok=True);p.write_text('invented overlay source')
        prefix=self.root/oa.CONFIG_PREFIX
        for name in oa.PINNED_CONFIG:
            (prefix/name).write_bytes((ROOT/oa.CONFIG_PREFIX/name).read_bytes())
        rule=json.loads((prefix/'operating_rule.json').read_text())
        for fitted in rule['model']['models'].values():
            fitted.update(center=[0.0]*len(FEATURES),scale=[1.0]*len(FEATURES),weights=[0.0]*len(FEATURES),intercept=0.0)
        rule['thresholds']={fn:.4 for fn in FUNCTIONS}
        (prefix/'operating_rule.json').write_text(json.dumps(rule))
        pins={name:sha256(prefix/name) for name in oa.PINNED_CONFIG}
        self.pin_patch=patch.dict(oa.PINNED_CONFIG,pins,clear=True);self.pin_patch.start();self.addCleanup(self.pin_patch.stop)
        self.reseal();self.queries=self.fixture.queries
        self.new=json.loads((prefix/'queries.json').read_text())['queries']

    def reseal(self):
        files=inventory(self.root)
        (self.root/'manifest.json').write_text(json.dumps(dict(format_version=1,
          artifact_version=oa.artifact_version(files),scope='development_optin_reliability_v1',files=files)))

    def engine(self,policy='reliability',generator=None):
        generator=generator or base_tests.InventedGenerator()
        return create_engine(self.root,policy,generator_factory=lambda _:generator),generator

    def test_default_engine_matches_original_consensus_response_and_identity(self):
        generator=base_tests.InventedGenerator()
        engine=create_engine(self.root,generator_factory=lambda _:generator)
        original=QueryEngine(self.base,generator_factory=lambda _:base_tests.InventedGenerator())
        self.assertEqual(engine.health(),original.health())
        q=self.queries['calibration'][0]
        self.assertEqual(engine.query(q),original.query(q))
        self.assertNotIn('policy_mode',engine.health())
        self.assertEqual(len(engine.roles),360)

    def test_score_optin_changes_decision_preserves_null_and_reports_frozen_identity(self):
        engine,generator=self.engine();health=engine.health()
        self.assertFalse(health['model_loaded']);self.assertEqual(health['approved_queries'],540)
        result=engine.query(self.queries['calibration'][0])
        self.assertEqual(result['decision'],'abstain');self.assertIsNone(result['estimate'])
        self.assertEqual(result['reason'],'reliability_score');self.assertEqual(result['policy_version'],VERSION)
        self.assertEqual(result['policy_mode'],'reliability_opt_in')
        self.assertEqual(result['operating_rule_sha256'],oa.PINNED_CONFIG['operating_rule.json'])
        self.assertFalse(result['privacy_guarantee_claimed'])
        self.assertFalse({'truth','truth_support','error','raw_support','score'}&set(result))
        self.assertEqual(result,engine.query(self.queries['calibration'][0]));self.assertEqual(len(generator.calls),5)

    def test_new_queries_require_optin_and_unknown_id_spoofing_is_rejected_before_samples(self):
        consensus,cg=self.engine('consensus');reliability,rg=self.engine()
        with self.assertRaises(QueryNotApproved):consensus.query(self.new[0])
        self.assertEqual(cg.calls,[])
        q=copy.deepcopy(self.queries['calibration'][0]);q['predicates'][0]['value']=10001
        q['id']=self.new[0]['id']
        with self.assertRaises(QueryNotApproved):reliability.query(q)
        self.assertEqual(rg.calls,[]);self.assertFalse(reliability.health()['model_loaded'])
        result=reliability.query(dict(self.new[0],id='renamed_public_definition'))
        self.assertEqual(result['query_id'],'renamed_public_definition')
        self.assertEqual(len(rg.calls),5)

    def test_all_three_roles_have_exact_separate_seed_caches(self):
        engine,generator=self.engine()
        expected=[]
        for role,q in [('calibration',self.queries['calibration'][0]),('validation',self.queries['validation'][0]),('unseen_development',self.new[0])]:
            engine.query(q);expected.extend((seed,4096) for seed in engine.seeds_by_role[role])
            self.assertEqual(generator.calls,expected)
            engine.query(q);self.assertEqual(generator.calls,expected)
        self.assertEqual(len(engine._batches),3)

    def test_undefined_means_always_abstain(self):
        engine,_=self.engine(generator=base_tests.InventedGenerator(duration=0))
        q=next(q for q in self.queries['calibration'] if q['aggregate']['function']=='mean'
               and not base_tests.answer([base_tests.row()],q,1)['defined'])
        result=engine.query(q)
        self.assertEqual(result['reason'],'undefined_estimate');self.assertIsNone(result['estimate'])

    def test_invented_accepting_threshold_keeps_primary_estimate(self):
        path=self.root/oa.CONFIG_PREFIX/'operating_rule.json';rule=json.loads(path.read_text())
        rule['thresholds']={fn:1 for fn in FUNCTIONS};path.write_text(json.dumps(rule))
        oa.PINNED_CONFIG['operating_rule.json']=sha256(path);self.reseal()
        engine,_=self.engine();result=engine.query(self.queries['calibration'][0])
        self.assertEqual(result['decision'],'answer');self.assertEqual(result['estimate'],20000)

    def test_wrong_generator_and_short_samples_cannot_create_a_role_cache(self):
        wrong=base_tests.InventedGenerator();wrong.artifact_version='wrong'
        engine,_=self.engine(generator=wrong)
        with self.assertRaises(ValueError):engine.query(self.queries['calibration'][0])
        self.assertFalse(engine.health()['model_loaded']);self.assertEqual(engine._batches,{})
        short=base_tests.InventedGenerator();short.sample=lambda seed,n:[base_tests.row()]
        engine,_=self.engine(generator=short)
        with self.assertRaises(ValueError):engine.query(self.queries['calibration'][0])
        self.assertEqual(engine._batches,{})

    def test_pinned_rule_drift_is_rejected_even_if_outer_manifest_is_resealed(self):
        path=self.root/oa.CONFIG_PREFIX/'operating_rule.json';rule=json.loads(path.read_text())
        rule['thresholds']['count']=.9;path.write_text(json.dumps(rule));self.reseal()
        with self.assertRaises(ValueError):self.engine()

    def test_extra_oracle_and_symlink_payloads_are_rejected(self):
        (self.root/'unseen_truth.json').write_text('invented labels');self.reseal()
        with self.assertRaises(ValueError):oa.verify_optin_bundle(self.root)
        (self.root/'unseen_truth.json').unlink();self.reseal()
        p=self.root/'README.md';p.unlink();p.symlink_to(ROOT/'README.md')
        with self.assertRaises(ValueError):oa.verify_optin_bundle(self.root)

    def test_builder_existing_output_and_invalid_mode_refuse_before_reads(self):
        with patch.object(Path,'exists',return_value=True),patch.object(builder,'verify_bundle') as verify:
            with self.assertRaises(FileExistsError):builder.build(self.root)
            verify.assert_not_called()
        with patch('guardtel.optin_api.verify_optin_bundle') as verify:
            with self.assertRaises(ValueError):create_engine(self.root,'automatic')
            verify.assert_not_called()

    def test_http_errors_and_optin_metadata_use_original_handler(self):
        engine,_=self.engine();handler=make_handler(engine);handler.log_message=lambda *args:None
        class Socket:
            def __init__(self,raw):self.input=io.BytesIO(raw);self.output=io.BytesIO()
            def makefile(self,*args):return self.input
            def sendall(self,data):self.output.write(data)
            def settimeout(self,*args):pass
        def request(method,path,data='{}'):
            body=data.encode();raw=(f'{method} {path} HTTP/1.0\r\nHost: localhost\r\nContent-Type: application/json\r\nContent-Length: {len(body)}\r\n\r\n').encode()+body
            sock=Socket(raw);handler(sock,('127.0.0.1',12345),object())
            response=http.client.HTTPResponse(Socket(sock.output.getvalue()));response.begin()
            return response.status,json.loads(response.read())
        self.assertEqual(request('GET','/health')[1]['policy_mode'],'reliability_opt_in')
        self.assertEqual(request('POST','/query',json.dumps(self.new[0]))[0],200)
        self.assertEqual(request('POST','/query','{"id":"a","id":"b"}')[0],400)
        q=copy.deepcopy(self.new[0]);q['predicates'][0]['value']=10001
        self.assertEqual(request('POST','/query',json.dumps(q))[0],403)


if __name__=='__main__':unittest.main()
