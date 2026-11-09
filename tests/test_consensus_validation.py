"""Frozen validation policy, pre-label seal and role boundaries on invented data."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src')); sys.path.insert(0, str(ROOT / 'scripts'))
from guardtel import calibration_workload as workload
from guardtel.calibration import metrics
from guardtel.consensus_validation import apply_validation_policy
from guardtel.gate_features import SAMPLE_ROWS, SEEDS
from guardtel.gating import decide
from guardtel.saved_zero_consensus import decide_consensus
from guardtel.zero_support_gate import BASE_KEY, BASE_POLICY

spec = importlib.util.spec_from_file_location('validation_script', ROOT / 'scripts/validate_saved_zero_consensus.py')
script = importlib.util.module_from_spec(spec); spec.loader.exec_module(script)


def feature(i='q', estimate=0, support=0, se=0):
    return dict(query_id=i, estimate=estimate, defined=estimate is not None, support_min=support//5,
                support_total=support, relative_se=se, replicates=5, sample_rows=20480)


def aux(i='q', a=0):
    return dict(query_id=i, support_by_training_seed={'43': a, '44': 0})


def payloads():
    config = json.loads((ROOT / script.CONFIG).read_text())
    q = workload.load()['validation'][0]; sha = workload.digest(workload.DIRECTORY / 'validation.json')
    primary = dict(role='validation', backend='fresh', fresh_vae_inference=True,
                   model_artifact_version='invented', inference_seeds=[s+1000000 for s in SEEDS],
                   rows_per_seed=SAMPLE_ROWS, reference_rows=20000, features=[feature(q['id'])],
                   scope='Invented features only', workload_sha256=sha, feature_read_guard=True,
                   final_queries_evaluated=False)
    auxiliary = dict(role='validation', backend='saved_synthetic_outputs', fresh_vae_inference=False,
                     feature_read_guard=True, final_queries_evaluated=False, source_config_sha256='config',
                     workload_sha256=sha, auxiliary_outputs=copy.deepcopy(config['outputs']),
                     features=[aux(q['id'])], extra_synthetic_records=40000,
                     extra_csv_bytes=100, extraction_seconds=.1)
    parameters = dict(version=1, model_artifact_version='invented', backend='fresh', reference_rows=20000,
                      workload_manifest_sha256=workload.digest(workload.DIRECTORY / 'manifest.json'),
                      policies={BASE_KEY: copy.deepcopy(BASE_POLICY)})
    return primary, auxiliary, parameters, config


def invented_comparison():
    specs = [('correct_zero', 0, 0, 0, 0, 0), ('caught_miss', 10, 0, 0, 0, 1),
             ('shared_miss', 10, 0, 0, 0, 0), ('positive', 10, 10, 50, .01, 1),
             ('uncertain', 10, 10, 50, .1, 1)]
    queries = []; features = []; labels = []; frozen = dict(role='validation', baseline=[], candidate=[])
    for i, truth, estimate, support, se, vote in specs:
        queries.append(dict(id=i, aggregate=dict(function='count', column=None), predicates=[]))
        f = feature(i, estimate, support, se); features.append(f)
        labels.append(dict(query_id=i, truth=truth, truth_defined=True, truth_support=truth))
        for name, d in [('baseline', decide(f, BASE_POLICY)), ('candidate', decide_consensus(f, aux(i, vote)))]:
            frozen[name].append(dict(query_id=i, **d, estimate=estimate if d['answer'] else None))
    recorded = metrics(queries, features, labels, [r['query_id'] for r in frozen['baseline'] if r['answer']], 20000)
    return queries, features, labels, frozen, recorded


class ValidationTests(unittest.TestCase):
    def test_exact_frozen_rule_retained_estimates_and_inputs_unchanged(self):
        primary, auxiliary, parameters, config = payloads()
        original = copy.deepcopy((primary, auxiliary, parameters, config))
        kept = apply_validation_policy(primary, auxiliary, parameters, config, 'config')
        self.assertEqual(kept['candidate'], kept['baseline'])
        self.assertEqual((primary, auxiliary, parameters, config), original)
        auxiliary['features'][0]['support_by_training_seed']['43'] = 1
        dropped = apply_validation_policy(primary, auxiliary, parameters, config, 'config')['candidate'][0]
        self.assertFalse(dropped['answer']); self.assertIsNone(dropped['estimate'])
        self.assertEqual(dropped['reason'], 'saved_output_support_disagreement')
        primary['features'][0].update(estimate=12.25, support_min=10, support_total=50, relative_se=.02)
        result = apply_validation_policy(primary, auxiliary, parameters, config, 'config')
        self.assertEqual(result['candidate'], result['baseline'])
        self.assertEqual(result['candidate'][0]['estimate'], 12.25)

    def test_role_oracle_and_provenance_rejections(self):
        p, a, params, cfg = payloads()
        for role in ('calibration', 'final'):
            wrong = copy.deepcopy(p); wrong['role'] = role
            with self.assertRaises(ValueError): apply_validation_policy(wrong, a, params, cfg, 'config')
            wrong = copy.deepcopy(a); wrong['role'] = role
            with self.assertRaises(ValueError): apply_validation_policy(p, wrong, params, cfg, 'config')
        for key, value in [('truth', 0), ('extra_synthetic_records', 20000), ('source_config_sha256', 'other'),
                           ('fresh_vae_inference', True)]:
            wrong = copy.deepcopy(a); wrong[key] = value
            with self.assertRaises(ValueError): apply_validation_policy(p, wrong, params, cfg, 'config')
        wrong = copy.deepcopy(a); wrong['features'][0]['truth_support'] = 0
        with self.assertRaises(ValueError): apply_validation_policy(p, wrong, params, cfg, 'config')
        wrong = copy.deepcopy(p); wrong['inference_seeds'] = list(SEEDS)
        with self.assertRaises(ValueError): apply_validation_policy(wrong, a, params, cfg, 'config')
        wrong = copy.deepcopy(params); wrong['policies'][BASE_KEY]['max_relative_se'] = .05
        with self.assertRaises(ValueError): apply_validation_policy(p, a, wrong, cfg, 'config')

    def test_comparison_scores_frozen_decisions_without_refitting_or_redeciding(self):
        q, f, t, frozen, recorded = invented_comparison()
        before = copy.deepcopy(frozen)
        with patch('guardtel.calibration.fit', side_effect=AssertionError('Refitting')), \
                patch('guardtel.saved_zero_consensus.decide_consensus', side_effect=AssertionError('Redeciding')):
            s = script.compare_frozen(q, f, t, frozen, recorded, 20000)
        self.assertEqual(frozen, before)
        self.assertEqual((s['baseline']['answered'], s['baseline']['serious_answered']), (4, 2))
        self.assertEqual((s['candidate']['answered'], s['candidate']['serious_answered']), (3, 1))
        self.assertTrue(s['observed_joint_criterion_met'])
        self.assertEqual(s['primary_zero_partition']['auxiliary_consensus']['serious'], 1)
        self.assertEqual(s['primary_zero_partition']['auxiliary_disagreement']['queries'], 1)
        self.assertFalse(s['threshold_refitting']); self.assertFalse(s['final_queries_evaluated'])
        self.assertNotIn('query_id', json.dumps(s)); self.assertNotIn('truth_support', json.dumps(s))

    def test_frozen_estimate_changes_and_archived_metric_drift_rejected(self):
        q, f, t, frozen, recorded = invented_comparison()
        wrong = copy.deepcopy(frozen); wrong['candidate'][3]['estimate'] += 1
        with self.assertRaises(ValueError): script.compare_frozen(q, f, t, wrong, recorded, 20000)
        wrong_record = dict(recorded, coverage=.1)
        with self.assertRaisesRegex(ValueError, 'archived'): script.compare_frozen(q, f, t, frozen, wrong_record, 20000)
        wrong = copy.deepcopy(frozen); wrong['candidate'][-1].update(answer=True, estimate=10)
        with self.assertRaises(ValueError): script.compare_frozen(q, f, t, wrong, recorded, 20000)

    def test_no_answers_risk_undefined_and_exact_correct_zeros_counted_as_cost(self):
        q, f, t, frozen, _ = invented_comparison()
        q=q[:1]; f=f[:1]; t=t[:1]
        frozen={k: v[:1] if isinstance(v,list) else v for k,v in frozen.items()}
        frozen['candidate'][0].update(answer=False, estimate=None, reason='saved_output_support_disagreement')
        recorded=metrics(q,f,t,[q[0]['id']],20000)
        s=script.compare_frozen(q,f,t,frozen,recorded,20000)
        self.assertEqual(s['candidate']['coverage'],0)
        self.assertIsNone(s['candidate']['serious_error_rate'])
        self.assertFalse(s['observed_joint_criterion_met'])
        self.assertEqual(s['primary_zero_partition']['auxiliary_disagreement']['exact_correct_zeros'],1)

    def test_feature_loader_never_parses_labels_and_rejects_final_role(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp); run=root/'run'; oracle=root/'oracle'; d=root/'configs/evaluation/calibration_v1'
            for p in (run,oracle,d):p.mkdir(parents=True)
            for name in ('manifest.json','validation.json'):(d/name).write_bytes((workload.DIRECTORY/name).read_bytes())
            qs=workload.load()['validation']; p,_,_,_=payloads(); p['features']=[feature(q['id']) for q in qs]
            def write(path,data):path.write_text(json.dumps(data))
            write(run/'validation_features.json',p)
            m=dict(reference_rows=20000,reference_sha256='reference',final_queries_evaluated=False,
                   privacy_guarantee_claimed=False,workload_manifest_sha256=workload.digest(d/'manifest.json'),sha256={})
            write(oracle/'manifest.json',m)
            write(run/'plan.json',dict(mode='development_only',reference_rows=20000,final_queries_evaluated=False,
                  privacy_guarantee_claimed=False,oracle_manifest_sha256=workload.digest(oracle/'manifest.json'),
                  workload_manifest_sha256=workload.digest(d/'manifest.json')))
            (oracle/'calibration_truth.json').write_text('DO NOT PARSE')
            (oracle/'validation_truth.json').write_text('DO NOT PARSE BEFORE SEAL')
            original=script.read_json; parsed=[]
            def read(path):
                self.assertNotIn('truth',Path(path).name);parsed.append(Path(path).name);return original(path)
            with patch.object(script,'read_json',side_effect=read):
                script.load_validation_features(run,oracle,root)
            self.assertIn('validation_features.json',parsed)
            p['role']='final';write(run/'validation_features.json',p)
            with self.assertRaises(ValueError):script.load_validation_features(run,oracle,root)

    def test_truth_loader_reads_validation_only_and_rejects_wrong_role(self):
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp);path=d/'validation_truth.json'
            truth=dict(role='validation',reference_rows=20000,reference_sha256='ref',workload_sha256='work',labels=[])
            path.write_text(json.dumps(truth));m=dict(sha256=dict(validation=workload.digest(path)),reference_sha256='ref')
            primary=dict(reference_rows=20000,workload_sha256='work')
            (d/'calibration_truth.json').write_text('DO NOT PARSE')
            parsed=[];original=script.read_json
            def read(path):parsed.append(Path(path).name);return original(path)
            with patch.object(script,'read_json',side_effect=read):script.load_validation_truth(d,m,primary)
            self.assertEqual(parsed,['validation_truth.json'])
            truth['role']='final';path.write_text(json.dumps(truth));m['sha256']['validation']=workload.digest(path)
            with self.assertRaises(ValueError):script.load_validation_truth(d,m,primary)

    def test_decision_seal_passes_before_labels_and_drift_blocks_label_parse(self):
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp)
            for name in ('parameters.json','auxiliary_features.json'):(d/name).write_text('{}')
            (d/'plan.json').write_text(json.dumps(dict(candidate_parameters_sha256=workload.digest(d/'parameters.json'))))
            (d/'decisions.json').write_text(json.dumps(dict(role='validation',baseline=[],candidate=[])))
            (d/'decision_seal.json').write_text(json.dumps(dict(label_values_parsed=False,
                sha256={n:workload.digest(d/n) for n in script.DECISION_INPUTS})))
            with patch.object(script,'load_validation_truth',return_value=dict(labels=[])) as labels, \
                    patch.object(script,'compare_frozen',return_value={'checked':True}):
                self.assertEqual(script.score_validation(d,d,{},dict(features=[],reference_rows=20000),[],{}),{'checked':True})
                labels.assert_called_once()
            (d/'decisions.json').write_text('changed')
            with patch.object(script,'load_validation_truth',side_effect=AssertionError('Labels parsed')) as labels:
                with self.assertRaisesRegex(ValueError,'decision drift'):
                    script.score_validation(d,d,{},dict(features=[],reference_rows=20000),[],{})
                labels.assert_not_called()

    def test_existing_output_refused_before_old_runs_or_labels_are_read(self):
        with patch.object(Path,'exists',return_value=True), \
                patch.object(script,'verify_seal',side_effect=AssertionError('Read old run')) as verify:
            with self.assertRaises(FileExistsError):
                script.export(ROOT/'runs/base',ROOT/'runs/oracle',ROOT/'runs/calibration',
                              ROOT/'runs/existing',ROOT/'docs/results/existing',ROOT/'docs/existing.md')
            verify.assert_not_called()


if __name__ == '__main__':unittest.main()
