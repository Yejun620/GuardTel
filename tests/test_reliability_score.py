"""Reliability-score boundaries and comparisons on invented records only."""
import copy
import importlib.util
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
sys.path.insert(0, str(ROOT/'scripts'))
from guardtel.reliability_score import FEATURES, FUNCTIONS, decide_score, score, validate_model, vector
from guardtel.reliability_fit import fit_models
from guardtel.reliability_experiment import freeze_role, thresholds_from_calibration
from guardtel.calibration_workload import digest, write_new
from guardtel.calibration import metrics
from guardtel.saved_zero_consensus import decide_consensus
import run_reliability_experiment as runner

CONFIG = json.loads((ROOT/'configs/evaluation/reliability_score_v1.json').read_text())


def fixture():
    queries, features, auxiliary, truth = [], [], [], []
    for fn in FUNCTIONS:
        for j in range(12):
            i = f'invented_{fn}_{j}'
            bad = j % 2
            queries.append(dict(id=i, aggregate=dict(function=fn, column={
                'count': None, 'sum': 'IN_BYTES', 'mean': 'FLOW_DURATION_MILLISECONDS'}[fn]),
                predicates=[dict(column='PROTOCOL', operator='eq', value=j)]))
            features.append(dict(query_id=i, estimate=20.0, defined=True, support_min=2 if bad else 20,
                                 support_total=40 if bad else 100, relative_se=.3 if bad else .01,
                                 replicates=5, sample_rows=20480))
            auxiliary.append(dict(query_id=i, support_by_training_seed={'43': 1 if bad else 100, '44': 900 if bad else 100}))
            truth.append(dict(query_id=i, truth=100.0 if bad else 20.0, truth_defined=True, truth_support=100))
    return queries, features, auxiliary, truth


class ReliabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.q, cls.f, cls.a, cls.t = fixture()
        cls.models, cls.diagnostics = fit_models(cls.q, cls.f, cls.a, cls.t, CONFIG, role='calibration')

    def test_signal_is_learned_with_fixed_optimizer_and_finite_residuals(self):
        for mode, model in self.models.items():
            for fn in FUNCTIONS:
                indexes = [j for j, q in enumerate(self.q) if q['aggregate']['function'] == fn]
                good, bad = indexes[:2]
                self.assertLess(score(self.q[good], self.f[good], self.a[good], model),
                                score(self.q[bad], self.f[bad], self.a[bad], model))
            for details in self.diagnostics[mode].values():
                self.assertTrue(math.isfinite(details['objective']))
                self.assertLess(details['gradient_l2'], 1e-5)

    def test_only_calibration_can_fit_before_accessing_labels(self):
        with self.assertRaisesRegex(ValueError, 'calibration'):
            fit_models(None, None, None, None, CONFIG, role='validation')

    def test_feature_schemas_reject_oracle_inputs_and_identity_mismatch(self):
        for field in ('truth', 'truth_support', 'error'):
            leaked = dict(self.f[0], **{field: 1})
            with self.assertRaises(ValueError):
                vector(self.q[0], leaked, self.a[0])
        with self.assertRaises(ValueError):
            vector(self.q[0], self.f[0], dict(self.a[0], query_id='wrong'))
        with self.assertRaises(ValueError):
            vector(self.q[0], self.f[0], dict(self.a[0], truth_support=1))

    def test_ids_values_fields_and_estimate_magnitude_are_not_predictors(self):
        q, f, a = copy.deepcopy((self.q[0], self.f[0], self.a[0]))
        original = vector(q, f, a)
        q['id'] = f['query_id'] = a['query_id'] = 'changed_identity'
        q['predicates'][0] = dict(column='L4_DST_PORT', operator='eq', value=443)
        f['estimate'] = 987654321
        self.assertEqual(original, vector(q, f, a))

    def test_undefined_estimates_abstain_and_thresholds_are_bounded(self):
        f = dict(self.f[0], defined=False, estimate=None)
        thresholds = {fn: 1 for fn in FUNCTIONS}
        result = decide_score(self.q[0], f, self.a[0], self.models['per_aggregate'], thresholds)
        self.assertFalse(result['answer']); self.assertIsNone(result['estimate'])
        for invalid in ({}, {fn: math.nan for fn in FUNCTIONS}, {fn: 1.1 for fn in FUNCTIONS}):
            with self.assertRaises(ValueError):
                decide_score(self.q[0], self.f[0], self.a[0], self.models['per_aggregate'], invalid)

    def test_model_rejects_bad_dimensions_labels_and_nonfinite_parameters(self):
        for kind in ('extra', 'weights', 'scale', 'nan'):
            model = copy.deepcopy(self.models['per_aggregate'])
            if kind == 'extra': model['models']['count']['truth'] = 1
            if kind == 'weights': model['models']['count']['weights'].pop()
            if kind == 'scale': model['models']['count']['scale'][0] = 0
            if kind == 'nan': model['models']['count']['intercept'] = math.nan
            with self.assertRaises(ValueError):validate_model(model)

    def test_quota_comparison_preserves_overall_and_per_aggregate_coverage(self):
        thresholds = thresholds_from_calibration(self.q, self.f, self.a, self.models, .5)
        frozen = freeze_role(self.q, self.f, self.a, self.models, thresholds, [.25, .5, .75])
        by_id = {q['id']: q for q in self.q}
        for point in [frozen['primary'], *frozen['secondary']]:
            for ids in point['answer_sets'].values():
                self.assertEqual(len(ids), len(set(ids)))
                for fn in FUNCTIONS:
                    self.assertEqual(sum(by_id[i]['aggregate']['function'] == fn for i in ids), point['quotas'][fn])
        report = runner.evaluate(self.q, self.f, self.t, frozen)
        self.assertEqual(report['primary']['metrics']['per_aggregate']['serious_answered'], 0)
        # Evaluation consumes sealed sets only, and cannot alter them after labels change.
        snapshot = copy.deepcopy(frozen)
        changed = [dict(t, truth=1000) for t in self.t]
        runner.evaluate(self.q, self.f, changed, frozen)
        self.assertEqual(snapshot, frozen)

    def test_cutoff_ties_include_all_for_single_query_thresholds(self):
        thresholds = thresholds_from_calibration(self.q, self.f, self.a, self.models, .25)
        # Each aggregate has six identical low-score queries, although requested quota is three.
        frozen = freeze_role(self.q, self.f, self.a, self.models, thresholds, [.25])
        self.assertEqual(len(frozen['fixed_threshold_sets']['per_aggregate']), 18)
        self.assertEqual(len(frozen['secondary'][0]['answer_sets']['per_aggregate']), 9)
        self.assertEqual(frozen['secondary'][0]['boundary_tie_group_sizes']['per_aggregate']['count'], 6)

    def test_seal_blocks_tampered_decisions_before_label_scoring(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            for name in runner.SEALED:write_new(out/name, {})
            write_new(out/'decision_seal.json', dict(validation_labels_parsed=False,
                      sha256={name: digest(out/name) for name in runner.SEALED}))
            self.assertEqual(runner.read_frozen(out), {})
            (out/'frozen_decisions.json').write_text('{"changed":true}')
            with self.assertRaisesRegex(ValueError, 'drift'):runner.read_frozen(out)

    def test_existing_attempt_refuses_before_git_fitting_or_file_reads(self):
        with patch.object(Path, 'exists', return_value=True), patch.object(runner.subprocess, 'check_output') as git:
            with self.assertRaises(FileExistsError):runner.run()
            git.assert_not_called()

    def test_end_to_end_on_invented_catalogues_seals_before_validation_truth(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            shutil.copytree(ROOT/'src', root/'src', ignore=shutil.ignore_patterns('__pycache__'))
            for name in runner.SOURCES:
                destination = root/name;destination.parent.mkdir(parents=True, exist_ok=True)
                if not destination.exists():shutil.copyfile(ROOT/name, destination)
            directory = root/'configs/evaluation/calibration_v1';directory.mkdir(parents=True)
            fresh = root/'runs/guardtel_calibration/fresh_v1';fresh.mkdir(parents=True)
            oracle = root/'runs/guardtel_calibration/oracle_v1';oracle.mkdir()
            reference_sha = 'b'*64
            role_inputs = {}
            for role in ('calibration', 'validation'):
                qs, fs, aux, ts = [], [], [], []
                for fn in FUNCTIONS:
                    indexes = [j for j, q in enumerate(self.q) if q['aggregate']['function'] == fn]
                    for j in range(60):
                        k = indexes[j % len(indexes)];i = f'{role}_{fn}_{j}'
                        q = copy.deepcopy(self.q[k]);q['id'] = i
                        q['predicates'] = [dict(column='PROTOCOL' if role == 'calibration' else 'L4_DST_PORT', operator='eq', value=j)]
                        qs.append(q);fs.append(dict(self.f[k], query_id=i));aux.append(dict(self.a[k], query_id=i));ts.append(dict(self.t[k], query_id=i))
                write_new(directory/f'{role}.json', dict(role=role, queries=qs))
                workload_sha = digest(directory/f'{role}.json')
                write_new(fresh/f'{role}_features.json', dict(role=role, features=fs, reference_rows=20000,
                          workload_sha256=workload_sha, final_queries_evaluated=False))
                write_new(oracle/f'{role}_truth.json', dict(role=role, labels=ts, reference_rows=20000,
                          workload_sha256=workload_sha, reference_sha256=reference_sha))
                folder = root/'runs/guardtel_calibration'/('saved_zero_consensus_v1' if role == 'calibration' else 'saved_consensus_validation_v1')
                folder.mkdir();write_new(folder/'auxiliary_features.json', dict(role=role, features=aux))
                write_new(folder/'plan.json', {})
                ids = [q['id'] for q, f, a in zip(qs, fs, aux) if decide_consensus(f, a)['answer']]
                write_new(folder/'comparison.json', dict(candidate=metrics(qs, fs, ts, ids, 20000)))
                write_new(folder/'seal.json', dict(sha256={p.name: digest(p) for p in folder.iterdir()}))
                role_inputs[role] = (qs, fs, aux, ts)
            write_new(directory/'manifest.json', dict(version=1, counts={r:180 for r in role_inputs},
                      sha256={r+'.json':digest(directory/(r+'.json')) for r in role_inputs}))
            write_new(oracle/'manifest.json', dict(reference_rows=20000, reference_sha256=reference_sha,
                      workload_manifest_sha256=digest(directory/'manifest.json'),
                      sha256={r:digest(oracle/(r+'_truth.json')) for r in role_inputs},
                      final_queries_evaluated=False, privacy_guarantee_claimed=False))
            write_new(fresh/'plan.json', dict(mode='development_only', reference_rows=20000,
                      final_queries_evaluated=False, privacy_guarantee_claimed=False, code_hashes={},
                      oracle_manifest_sha256=digest(oracle/'manifest.json'),
                      workload_manifest_sha256=digest(directory/'manifest.json')))
            write_new(fresh/'fitted.json', dict(selection_role='calibration', serious_error_threshold=.5))
            write_new(fresh/'seal.json', dict(sha256={p.name:digest(p) for p in fresh.iterdir()}))
            out = root/'runs/guardtel_calibration/reliability_score_v1'
            public = root/'docs/results/reliability_score_v1';public.parent.mkdir()
            report = root/'docs/RELIABILITY_SCORE_RESULTS.md'
            original_cal = runner.load_calibration_inputs
            original_val = runner.load_validation_features
            original_truth = runner.load_validation_truth
            observed = []

            def guarded_truth(*args):
                self.assertTrue((out/'decision_seal.json').exists())
                runner.read_frozen(out)
                observed.append('validation_labels_after_seal')
                return original_truth(*args)

            def fake_git(args, **kwargs):
                return b'' if args[1] == 'status' else 'a'*40+'\n'

            with (patch.multiple(runner, ROOT=root, OUT=out, PUBLIC=public, REPORT=report,
                                ATTEMPT=out.with_suffix('.attempt.json')),
                 patch.object(runner, 'load_calibration_inputs', side_effect=lambda r,o: original_cal(r,o,root=root)),
                 patch.object(runner, 'load_validation_features', side_effect=lambda r,o: original_val(r,o,root=root)),
                 patch.object(runner, 'load_validation_truth', side_effect=guarded_truth),
                 patch.object(runner.subprocess, 'check_output', side_effect=fake_git),
                 patch('builtins.print')):
                runner.run()
                with self.assertRaises(FileExistsError):runner.run()
            self.assertEqual(observed, ['validation_labels_after_seal'])
            summary = json.loads((public/'summary.json').read_text())
            self.assertFalse(summary['final_queries_evaluated'])
            self.assertFalse(summary['validation_labels_used_for_fitting'])
            self.assertEqual(summary['roles']['validation']['primary']['metrics']['per_aggregate']['serious_answered'], 0)
            self.assertEqual(len(json.loads((out/'frozen_decisions.json').read_text())['roles']['validation']['scores']['per_aggregate']), 180)

    def test_guard_rejects_truth_and_final_paths_in_a_real_child(self):
        with tempfile.TemporaryDirectory() as temp:
            raw = Path(temp)/'invented_truth.json';raw.write_text('{}')
            code = '''import sys
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from collect_reliability_decisions import guard
sys.addaudithook(guard)
try:Path(sys.argv[2]).read_text()
except PermissionError:pass
else:raise AssertionError('Truth was readable')
'''
            subprocess.run([sys.executable, '-B', '-S', '-c', code, str(ROOT/'scripts'), str(raw)], check=True)
            spec = importlib.util.spec_from_file_location('reliability_guard', ROOT/'scripts/collect_reliability_decisions.py')
            module = importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
            for path in (ROOT/'runs/guardtel_final/a.json', ROOT/'data/raw.csv',
                         ROOT/'configs/evaluation/query_split_v1/final_queries.json'):
                with self.assertRaises(PermissionError):module.guard('open', (str(path), 'r'))


if __name__ == '__main__':
    unittest.main()
