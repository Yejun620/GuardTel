"""Invented-input checks for generator comparison and retained information."""
import copy
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel import retained_evidence as evidence
from guardtel import tree_generator as tree
from guardtel import generator_challenge as challenge
from guardtel.query_spec import FIELDS, answer, canonical


def row(protocol=6, port=443, value=100, packets=3, duration=1000):
    return dict(zip(FIELDS, (12345, port, protocol, value, value//2, packets, 1, duration)))


def query(function='count', predicates=None, id='invented'):
    return dict(id=id, aggregate=dict(function=function, column=challenge.AGGREGATES[function]),
                predicates=predicates or [])


class RetainedEvidenceTests(unittest.TestCase):
    def test_exact_public_cells_and_port_complements_answer_all_aggregates(self):
        rows = [row(), row(value=20, duration=2000), row(17, 53, 17, duration=30), row(17, 9999)]
        retained = evidence.build(rows)
        for op in ('eq', 'ne'):
            predicates = [dict(column='L4_DST_PORT', operator=op, value=443)]
            for fn in challenge.AGGREGATES:
                q = query(fn, predicates)
                interval = evidence.bounds(retained, q)
                self.assertTrue(interval['exact'])
                self.assertEqual(interval['estimate'], answer(rows, q, len(rows))['estimate'])

    def test_partial_port_and_unretained_field_bounds_contain_truth(self):
        rows = [row(6, p, v, packets=k, duration=d) for p, v, k, d in
                ((443, 1, 1, 0), (53, 9, 11, 50), (9999, 50, 7, 200), (12345, 17, 2, 300))]
        retained = evidence.build(rows)
        for field, values in (('L4_DST_PORT', (1, 53, 9999, 10000, 65535)),
                              ('IN_PKTS', (0, 2, 10, 65536)), ('IN_BYTES', (0, 10, 50))):
            for op in ('eq', 'ne', 'lt', 'le', 'gt', 'ge'):
                for value in values:
                    for fn in challenge.AGGREGATES:
                        q = query(fn, [dict(column=field, operator=op, value=value)])
                        truth = answer(rows, q, len(rows))['estimate']
                        interval = evidence.bounds(retained, q)
                        if truth is not None:
                            self.assertLessEqual(interval['lower'], truth)
                            self.assertGreaterEqual(interval['upper'], truth)
                        if interval['exact']:
                            self.assertEqual(interval['estimate'], truth)

    def test_exact_empty_means_are_undefined_not_correct_zeros(self):
        retained = evidence.build([row()])
        predicate = [dict(column='PROTOCOL', operator='eq', value=17)]
        interval = evidence.bounds(retained, query('mean', predicate))
        self.assertTrue(interval['exact'])
        self.assertIs(interval['truth_defined'], False)
        self.assertIsNone(interval['estimate'])
        self.assertTrue(evidence.contradicts(0, interval))
        self.assertEqual(evidence.bounds(retained, query('count', predicate))['estimate'], 0)

    def test_summary_finds_shared_synthetic_omission(self):
        # Identical repeated synthetic zeros cannot disclose the five missing flows.
        rows = [row(17, 53) for _ in range(5)]
        q = query('count', [dict(column='PROTOCOL', operator='eq', value=17)])
        from guardtel.gate_features import features_from_batches
        repeated = [[row()] for _ in range(5)]
        feature = features_from_batches(repeated, [q], len(rows))[0]
        self.assertEqual(feature['estimate'], 0)
        self.assertEqual(feature['relative_se'], 0)
        interval = evidence.bounds(evidence.build(rows), q)
        self.assertEqual(interval['estimate'], 5)
        self.assertTrue(evidence.contradicts(feature['estimate'], interval))

    def test_same_evidence_cannot_certify_unretained_predicate(self):
        first, second = [row(packets=1)], [row(packets=20)]
        a, b = evidence.build(first), evidence.build(second)
        self.assertEqual(a, b)
        q = query('count', [dict(column='IN_PKTS', operator='gt', value=10)])
        self.assertNotEqual(answer(first, q, 1)['estimate'], answer(second, q, 1)['estimate'])
        interval = evidence.bounds(a, q)
        self.assertFalse(interval['exact'])
        self.assertEqual((interval['lower'], interval['upper']), (0, 1))

    def test_veto_is_conservative_at_error_boundary_and_uncertain_intervals(self):
        exact = dict(lower=100, upper=100, truth_defined=True)
        self.assertFalse(evidence.contradicts(50, exact))
        self.assertFalse(evidence.contradicts(150, exact))
        self.assertTrue(evidence.contradicts(49, exact))
        self.assertTrue(evidence.contradicts(151, exact))
        uncertain = dict(lower=0, upper=200, truth_defined=None)
        self.assertFalse(evidence.contradicts(100, uncertain))
        self.assertTrue(evidence.contradicts(301, uncertain))

    def test_binary_roundtrip_cap_corruption_and_no_overwrite(self):
        retained = evidence.build([row(), row(17, 53)])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'evidence.bin'
            size = evidence.save(retained, path)
            self.assertLess(size, evidence.CAP)
            self.assertEqual(evidence.load(path), retained)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                evidence.save(retained, path)
            path.write_bytes(path.read_bytes()[:-1])
            with self.assertRaises(ValueError):
                evidence.load(path)


class TreeBaselineTests(unittest.TestCase):
    def test_model_retains_dependence_and_serialized_reload_is_reproducible(self):
        rows = [row(6, 443, 8, duration=64)]*50 + [row(17, 53, 1024, duration=8192)]*50
        model = tree.fit(rows)
        copy_model = json.loads(json.dumps(model))
        first = tree.sample(model, 3, 200)
        self.assertEqual(first, tree.sample(copy_model, 3, 200))
        self.assertNotEqual(first, tree.sample(model, 4, 200))
        self.assertTrue(all((r['PROTOCOL'], r['L4_DST_PORT']) in ((6, 443), (17, 53)) for r in first))
        self.assertTrue(all((r['PROTOCOL'], r['IN_BYTES']) in ((6, 8), (17, 1024)) for r in first))

    def test_other_ports_use_only_the_public_remainder(self):
        model = tree.fit([row(port=9999)]*20)
        samples = tree.sample(model, 9, 100)
        self.assertTrue(all(r['L4_DST_PORT'] not in evidence.PORTS for r in samples))
        self.assertGreater(len({r['L4_DST_PORT'] for r in samples}), 1)

    def test_sampling_restores_global_rng_and_handles_integer_limits(self):
        model = tree.fit([row(value=2**63-1, duration=2**63-1)]*3)
        random.seed(4)
        before = random.getstate()
        self.assertEqual(tree.sample(model, 8, 1)[0]['IN_BYTES'], 2**63-1)
        self.assertEqual(random.getstate(), before)
        self.assertEqual(tree.sample(model, 8, 0), [])
        with self.assertRaises(ValueError):
            tree.sample(model, 8, -1)


class ChallengeTests(unittest.TestCase):
    def test_complete_toy_lifecycle_seals_before_oracle_and_refuses_repeat(self):
        import importlib.util
        from contextlib import ExitStack
        from guardtel.gate_features import features_from_batches
        from guardtel.value_features import collect_value_features
        from guardtel.saved_zero_consensus import counts_from_rows
        from guardtel.offline_oracle import labels
        spec = importlib.util.spec_from_file_location('challenge_lifecycle', ROOT/'scripts/run_generator_challenge.py')
        runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner)
        rows = [row(), row(17,53)]
        qs = [query('count',[dict(column='IN_PKTS',operator='ge',value=i)],id=f'invented_{i}') for i in range(360)]
        # Public frozen weights are parameters, not oracle labels or model output.
        params = json.loads((ROOT/'configs/evaluation/generator_challenge_v1/parameters.json').read_text())
        stage = []
        with tempfile.TemporaryDirectory() as temp, ExitStack() as stack:
            root = Path(temp)
            directory, out, public = root/'config', root/'run', root/'public'
            directory.mkdir()
            (directory/'queries.json').write_text(json.dumps(dict(queries=qs)))
            (directory/'parameters.json').write_text(json.dumps(params))
            study = dict(scope='invented',runtime={},frozen_inputs={},worker_hashes={},
                reference_rows=2,reference_sha256='invented_reference',rows_per_seed=2,
                worker_timeout_seconds=1,historical_calibration={})
            (directory/'study.json').write_text(json.dumps(study))
            for name,value in dict(ROOT=root,DIRECTORY=directory,OUT=out,ATTEMPT=root/'attempt.json',
                                   PUBLIC=public,REPORT=root/'report.md').items():
                stack.enter_context(patch.object(runner,name,value))
            stack.enter_context(patch.object(runner,'verify_inputs'))
            stack.enter_context(patch.object(runner,'validate_workload'))
            stack.enter_context(patch.object(runner,'storage',return_value={g:{a:dict(retained_bytes=1) for a in challenge.ARMS} for g in runner.GENERATORS}))
            stack.enter_context(patch.object(runner,'tree_bytes',return_value=1))
            stack.enter_context(patch.object(runner.subprocess,'check_output',side_effect=[b'', 'invented_revision\n']))
            stack.enter_context(patch('guardtel.offline_oracle.read_reference',return_value=(rows,'invented_reference')))
            def child(command,**kwargs):
                self.assertTrue((out/'model_seal.json').exists())
                self.assertFalse((out/'challenge_truth.json').exists())
                generator = command[command.index('--worker')+1]
                stage.append(generator)
                batches = [rows for _ in challenge.SEEDS]
                f = features_from_batches(batches,qs,2)
                auxiliary_rows = {s:rows for s in ('43','44')}
                auxiliary = [dict(query_id=q['id'],support_by_training_seed={s:counts_from_rows(rs,[q])[q['id']] for s,rs in auxiliary_rows.items()}) for q in qs]
                values = collect_value_features(batches,qs,auxiliary_rows,2)
                retained = evidence.load(out/'evidence.bin')
                payload = dict(generator=generator,raw_oracle_reads_denied=True,
                    workload_sha256=runner.digest(directory/'queries.json'),inference_seeds=list(challenge.SEEDS),
                    rows_per_seed=2,reference_rows=2,
                    primary_backend='fresh_verified_vae' if generator=='prvtel' else 'fresh_tree_ancestral',
                    auxiliary_backend='fixed_saved_prvtel_seed43_44',features=f,auxiliary=auxiliary,
                    value_features=values,decisions=challenge.freeze(qs,f,auxiliary,values,params['candidate'],params['baseline'],retained),
                    sample_and_load_seconds=0,all_policy_batch_seconds=0,process_peak_rss_bytes=1)
                runner.write(out/(generator+'_synthetic.json'),payload)
            stack.enter_context(patch.object(runner.subprocess,'run',side_effect=child))
            def oracle(records,questions):
                self.assertEqual(stage,list(runner.GENERATORS))
                self.assertTrue((out/'decision_seal.json').exists())
                self.assertFalse((out/'challenge_truth.json').exists())
                stage.append('oracle')
                return labels(records,questions)
            stack.enter_context(patch('guardtel.offline_oracle.labels',side_effect=oracle))
            runner.run()
            self.assertEqual(stage,['prvtel','chow_liu','oracle'])
            self.assertTrue((out/'completed.json').exists())
            self.assertEqual(out.stat().st_mode&0o777,0o700)
            self.assertTrue(all(p.stat().st_mode&0o777==0o600 for p in out.iterdir()))
            self.assertNotIn('labels',json.loads((public/'summary.json').read_text()))
            with self.assertRaises(FileExistsError):
                runner.run()

    def test_summary_veto_removes_false_zero_and_fallback_competes_with_summary_alone(self):
        from guardtel.gate_features import features_from_batches
        from guardtel.value_features import collect_value_features
        from guardtel.saved_zero_consensus import counts_from_rows
        q = query('count', [dict(column='PROTOCOL', operator='eq', value=17)])
        batches = [[row()]*2 for _ in range(5)]
        auxiliary_rows = {s:[row()]*2 for s in ('43', '44')}
        primary = features_from_batches(batches, [q], 5)
        auxiliary = [dict(query_id=q['id'], support_by_training_seed={s:counts_from_rows(rs,[q])[q['id']] for s,rs in auxiliary_rows.items()})]
        values = collect_value_features(batches, [q], auxiliary_rows, 5)
        retained = evidence.build([row(17, 53)]*5)
        with patch.object(challenge, 'decide', return_value=dict(answer=True)):
            result = challenge.freeze([q],primary,auxiliary,values,{}, {},retained)
        self.assertEqual(result['sets']['frozen_guardtel'], ['invented'])
        self.assertEqual(result['sets']['summary_veto'], [])
        self.assertEqual(result['estimates']['summary_fallback']['invented'], 5)
        self.assertEqual(result['estimates']['summary_only']['invented'], 5)
        self.assertEqual(result['sets']['summary_fallback'], result['sets']['summary_only'])

    def test_existing_attempt_blocks_controller_before_ingestion_or_inference(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('challenge_runner', ROOT/'scripts/run_generator_challenge.py')
        runner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(runner)
        with tempfile.TemporaryDirectory() as temp:
            attempt = Path(temp)/'attempt.json'
            attempt.write_text('{}')
            with patch.object(runner,'ATTEMPT',attempt), patch.object(runner,'read') as read:
                with self.assertRaises(FileExistsError):
                    runner.run()
                read.assert_not_called()

    def test_public_workload_is_balanced_disjoint_and_reproducible(self):
        qs = challenge.workload([])
        self.assertEqual(len(qs), 360)
        self.assertEqual(qs, challenge.workload([]))
        self.assertEqual(len({canonical(q) for q in qs}), 360)
        reserved = challenge.workload(qs)
        self.assertFalse({canonical(q) for q in qs} & {canonical(q) for q in reserved})
        for section in challenge.SLICES:
            for fn in challenge.AGGREGATES:
                self.assertEqual(sum(f'_{section}_{fn}_' in q['id'] for q in qs), 40)

    def test_undefined_truth_is_a_serious_error_and_inputs_are_unchanged(self):
        qs = [query('mean')]
        decisions = dict(sets=dict(candidate=['invented']), estimates=dict(candidate=dict(invented=0)))
        truth = [dict(query_id='invented', truth=None, truth_defined=False, truth_support=0)]
        before = copy.deepcopy((decisions, truth))
        result = challenge.metrics(qs, decisions, truth)['candidate']
        self.assertEqual(result['serious_answered'], 1)
        self.assertEqual(result['answered_undefined_truth'], 1)
        self.assertEqual((decisions, truth), before)


if __name__ == '__main__':
    unittest.main()
