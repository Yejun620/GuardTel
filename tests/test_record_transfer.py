"""Record-transfer provenance and isolation checks using invented records only."""
import contextlib
import copy
import csv
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
sys.path.insert(0, str(ROOT / 'scripts'))
from guardtel import record_transfer as transfer
from guardtel.query_spec import FIELDS
import run_record_transfer as runner


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_npy(path, values, *, descr='<i8', shape=None):
    """Write an invented NPY v1 fixture without importing NumPy."""
    shape = (len(values),) if shape is None else shape
    header = repr(dict(descr=descr, fortran_order=False, shape=shape))
    padding = (-(10 + len(header) + 1)) % 64
    encoded = (header + ' ' * padding + '\n').encode('latin1')
    fmt = {'<i8': '<q', '<f8': '<d', '|u1': '<B'}[descr]
    Path(path).write_bytes(b'\x93NUMPY\x01\x00' + struct.pack('<H', len(encoded))
                           + encoded + b''.join(struct.pack(fmt, value) for value in values))


def invented_row(index):
    row = {name: index + 1 for name in FIELDS}
    row['L4_SRC_PORT'] = 1000 + index
    row['L4_DST_PORT'] = 443
    row['PROTOCOL'] = 6
    row['FLOW_DURATION_MILLISECONDS'] = (index + 1) * 100
    return row


def write_csv(path, rows, fields=FIELDS):
    with Path(path).open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def csv_fixture(directory):
    source = directory / 'source.csv'
    rows = [invented_row(index) for index in range(8)]
    fields = tuple(FIELDS) + ('Label',)
    write_csv(source, [dict(row, Label=0) for row in rows], fields)
    training = directory / 'training.csv'
    # The original projected training artifact uses LF even on CSV's default CRLF hosts.
    with training.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(rows[index] for index in (0, 4))
    options = dict(expected_sha256=digest(source), expected_total_rows=8,
                   expected_columns=list(fields), training_indices=[0, 4],
                   expected_training_selected_sha256=digest(training))
    return source, rows, options


def prediction_fixture():
    queries = [dict(id=name, aggregate=dict(function='mean', column='FLOW_DURATION_MILLISECONDS'),
        predicates=[] if name == 'all' else [dict(column='PROTOCOL', operator='eq', value=17)])
        for name in ('all', 'empty')]
    features = [dict(query_id=name, estimate=estimate, defined=True, support_min=1,
        support_total=2, relative_se=.01, replicates=2, sample_rows=4)
        for name, estimate in (('all', 120), ('empty', 50))]
    payload = dict(features=features, frozen=dict(defined_estimates=2,
        fixed_sets=dict(answer_all=['all', 'empty'], consensus=['all'],
                        old_cutoff=['all'], new_cutoff=['all', 'empty'])))
    params = dict(fixed_model_sha256='a' * 64, new_rule=dict(cutoff=dict(value=.34)))
    return queries, payload, params


@contextlib.contextmanager
def invented_controller():
    with tempfile.TemporaryDirectory() as temp, contextlib.ExitStack() as stack:
        root = Path(temp)
        source, _, options = csv_fixture(root)
        indices_path = root / 'training_indices.npy'
        write_npy(indices_path, [0, 4])
        directory = root / 'configs/evaluation/invented_record_transfer'
        directory.mkdir(parents=True)
        out = root / 'runs/calibration/invented_record_transfer'
        out.parent.mkdir(parents=True)
        public = root / 'docs/results/invented_record_transfer'
        report = root / 'docs/INVENTED_RECORD_TRANSFER_RESULTS.md'
        report.parent.mkdir(parents=True)
        fixed = root / 'fixed.json'
        fixed.write_text('{"model": "fixed invented fixture"}\n')
        queries, payload, params = prediction_fixture()
        cache = root / 'cached_predictions.json'
        cache.write_text(json.dumps(payload))
        reserved = transfer.reserve_indices(8, [0, 4], 2)
        study = dict(frozen_inputs={'fixed.json': digest(fixed), 'cached_predictions.json': digest(cache)},
            training_indices=indices_path.name, training_indices_sha256=digest(indices_path),
            training_rows=2, source_rows=8, reference_rows=2, reservation_seed=2026111101,
            reserved_indices_sha256=hashlib.sha256(json.dumps(reserved, separators=(',', ':')).encode()).hexdigest(),
            source_csv=source.name, source_sha256=digest(source), source_columns=options['expected_columns'],
            training_selected_sha256=options['expected_training_selected_sha256'],
            fixed_model_sha256=params['fixed_model_sha256'], fixed_cutoff=.34,
            scope='Invented fixture only; never real scientific evidence')
        (directory / 'study.json').write_text(json.dumps(study))
        stack.enter_context(patch.multiple(runner, ROOT=root, DIRECTORY=directory, OUT=out,
            ATTEMPT=out.with_suffix('.attempt.json'), PUBLIC=public, REPORT=report))
        def fake_git(command, **kwargs):
            return b'' if command[1] == 'status' else 'b' * 40 + '\n'
        stack.enter_context(patch.object(runner.subprocess, 'check_output', side_effect=fake_git))
        stack.enter_context(patch.object(runner.platform, 'platform', return_value='Invented-test-platform'))
        stack.enter_context(patch.object(runner, 'cached_predictions',
            side_effect=lambda _: (queries, json.loads(cache.read_text()), copy.deepcopy(params))))
        yield dict(root=root, out=out, public=public, report=report, fixed=fixed,
                   source=source, cache=cache, study=study)


class RecordTransferTests(unittest.TestCase):
    def test_reservation_is_reproducible_disjoint_and_not_a_contiguous_slice(self):
        excluded = [1, 3, 5, 7]
        result = transfer.reserve_indices(40, excluded, 12)
        self.assertEqual(result, transfer.reserve_indices(40, list(reversed(excluded)), 12))
        self.assertEqual(len(set(result)), 12)
        self.assertFalse(set(result) & set(excluded))
        self.assertTrue(all(0 <= index < 40 for index in result))
        self.assertNotEqual(result, list(range(min(result), min(result) + 12)))
        self.assertNotEqual(result, transfer.reserve_indices(40, excluded, 12, seed=7))

    def test_reservation_invalid_sizes_and_indices_fail_closed(self):
        for total, excluded, count in ((0, [], 1), (5, [0, 1], 4), (5, [], 0),
                                       (5, [-1], 1), (5, [5], 1), (5, [1, 1], 1)):
            with self.subTest(total=total, excluded=excluded, count=count):
                with self.assertRaises(ValueError):
                    transfer.reserve_indices(total, excluded, count)

    def test_npy_indices_load_with_pinned_identity_and_expected_count(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'indices.npy'
            write_npy(path, [0, 4, 9])
            self.assertEqual(transfer.load_source_indices(path, digest(path), 3), [0, 4, 9])
            with self.assertRaises(ValueError):
                transfer.load_source_indices(path, '0' * 64, 3)
            with self.assertRaises(ValueError):
                transfer.load_source_indices(path, digest(path), 2)

    def test_npy_rejects_float_multidimensional_duplicate_and_negative_indices(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'indices.npy'
            for values, kwargs in (([1., 2.], {'descr': '<f8'}),
                                   ([1, 2], {'shape': (1, 2)}),
                                   ([1, 1], {}), ([-1, 2], {}), ([2, 1], {})):
                with self.subTest(values=values, kwargs=kwargs):
                    write_npy(path, values, **kwargs)
                    with self.assertRaises(ValueError):
                        transfer.load_source_indices(path, digest(path), 2)

    def test_npy_rejects_truncation_and_unexpected_trailing_payload(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'indices.npy'
            write_npy(path, [2, 4])
            original = path.read_bytes()
            for payload in (original[:-1], original + b'extra'):
                path.write_bytes(payload)
                with self.assertRaises(ValueError):
                    transfer.load_source_indices(path, digest(path), 2)

    def test_csv_projection_preserves_source_identity_and_reconstructs_training(self):
        with tempfile.TemporaryDirectory() as temp:
            source, rows, options = csv_fixture(Path(temp))
            selected, provenance = transfer.read_projected_reference(source, [2, 7], **options)
            self.assertEqual(selected, [rows[2], rows[7]])
            self.assertEqual(provenance['source_sha256'], digest(source))
            self.assertEqual(provenance['source_rows'], 8)
            self.assertEqual(provenance['reference_rows'], 2)
            self.assertEqual(provenance['training_rows'], 2)
            self.assertEqual(provenance['training_selected_sha256'],
                             options['expected_training_selected_sha256'])
            self.assertEqual(provenance['projected_training_overlap_count'], 0)
            self.assertEqual(provenance['full_row_training_overlap_count'], 0)

    def test_csv_rejects_overlapping_ids_and_wrong_training_projection(self):
        with tempfile.TemporaryDirectory() as temp:
            source, _, options = csv_fixture(Path(temp))
            for indices in ([0, 7], [2, 2], [-1, 7], [2, 8]):
                with self.subTest(indices=indices):
                    with self.assertRaises(ValueError):
                        transfer.read_projected_reference(source, indices, **options)
            options['expected_training_selected_sha256'] = '0' * 64
            with self.assertRaises(ValueError):
                transfer.read_projected_reference(source, [2, 7], **options)

    def test_value_duplicates_are_disclosed_without_filtering_reserved_ids(self):
        with tempfile.TemporaryDirectory() as temp:
            source, rows, options = csv_fixture(Path(temp))
            rows[2] = dict(rows[0])
            full_rows = [dict(row, Label=0) for row in rows]
            # Same eight modeled fields, but different full source row.
            full_rows[2]['Label'] = 1
            write_csv(source, full_rows, options['expected_columns'])
            options['expected_sha256'] = digest(source)
            selected, provenance = transfer.read_projected_reference(source, [2, 7], **options)
            self.assertEqual(len(selected), 2)
            self.assertEqual(selected[0], rows[0])
            self.assertEqual(provenance['projected_training_overlap_count'], 1)
            self.assertEqual(provenance['full_row_training_overlap_count'], 0)

    def test_csv_rejects_changed_source_schema_and_row_count(self):
        with tempfile.TemporaryDirectory() as temp:
            source, _, options = csv_fixture(Path(temp))
            changed = dict(options, expected_sha256='0' * 64)
            with self.assertRaises(ValueError):
                transfer.read_projected_reference(source, [2, 7], **changed)
            changed = dict(options, expected_total_rows=9)
            with self.assertRaises(ValueError):
                transfer.read_projected_reference(source, [2, 7], **changed)
            changed = dict(options, expected_columns=list(reversed(options['expected_columns'])))
            with self.assertRaises(ValueError):
                transfer.read_projected_reference(source, [2, 7], **changed)

    def test_csv_identity_is_checked_before_projection_and_again_after_reading(self):
        with tempfile.TemporaryDirectory() as temp:
            source, _, options = csv_fixture(Path(temp))
            with patch.object(transfer, '_project') as project:
                with self.assertRaises(ValueError):
                    transfer.read_projected_reference(source, [2, 7],
                        **dict(options, expected_sha256='0' * 64))
                project.assert_not_called()
            original_project = transfer._project
            changed = []
            def change_during_read(row):
                result = original_project(row)
                if not changed:
                    with source.open('ab') as stream:
                        stream.write(b'\n')
                    changed.append(True)
                return result
            with patch.object(transfer, '_project', side_effect=change_during_read):
                with self.assertRaises(ValueError):
                    transfer.read_projected_reference(source, [2, 7], **options)

    def test_csv_rejects_invalid_target_numbers_without_silent_cleaning(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            for field, value in (('IN_BYTES', '-1'), ('IN_PKTS', '1.5'),
                                 ('FLOW_DURATION_MILLISECONDS', 'NaN'),
                                 ('L4_DST_PORT', '65536'), ('PROTOCOL', '256')):
                with self.subTest(field=field, value=value):
                    source, rows, options = csv_fixture(directory)
                    rows[2][field] = value
                    write_csv(source, [dict(row, Label=0) for row in rows], options['expected_columns'])
                    options['expected_sha256'] = digest(source)
                    with self.assertRaises(ValueError):
                        transfer.read_projected_reference(source, [2, 7], **options)

    def test_private_writes_refuse_overwrite_and_attempt_preflight_is_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / 'attempt.json'
            transfer.require_absent([path])
            transfer.write_private_new(path, {'attempt': 1})
            self.assertEqual(json.loads(path.read_text()), {'attempt': 1})
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                transfer.write_private_new(path, {'attempt': 2})
            with self.assertRaises(FileExistsError):
                transfer.require_absent([Path(temp) / 'absent.json', path])
            self.assertEqual(json.loads(path.read_text()), {'attempt': 1})

    def test_decision_seals_reject_tampering_missing_entries_and_opened_truth(self):
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp)
            transfer.write_private_new(directory / 'decisions.json', {'answer_ids': ['invented']})
            names = ('decisions.json',)
            seal = transfer.seal_files(directory, names, 'raw_reference_opened')
            transfer.verify_seal(directory, seal, names, 'raw_reference_opened')
            with self.assertRaises(ValueError):
                transfer.verify_seal(directory, dict(seal, raw_reference_opened=True),
                                     names, 'raw_reference_opened')
            with self.assertRaises(ValueError):
                transfer.verify_seal(directory, seal, names + ('plan.json',), 'raw_reference_opened')
            (directory / 'decisions.json').write_text('{"answer_ids": []}\n')
            with self.assertRaises(ValueError):
                transfer.verify_seal(directory, seal, names, 'raw_reference_opened')

    def test_controller_metrics_count_answered_undefined_truth_as_serious(self):
        queries, payload, _ = prediction_fixture()
        before = copy.deepcopy(payload)
        truth = [dict(query_id='all', truth=100, truth_defined=True, truth_support=2),
                 dict(query_id='empty', truth=None, truth_defined=False, truth_support=0)]
        result = runner.evaluate(queries, payload, truth, 2)
        candidate = result['new_cutoff']
        self.assertEqual(candidate['answered'], 2)
        self.assertEqual(candidate['serious_answered'], 1)
        self.assertEqual(candidate['answered_undefined_truth'], 1)
        self.assertEqual(candidate['within_tolerance'], 1)
        self.assertEqual(candidate['coverage'], 1.)
        self.assertEqual(candidate['mae_by_aggregate']['mean'], 20)
        self.assertEqual(result['old_cutoff']['serious_answered'], 0)
        self.assertEqual(payload, before)

    def test_existing_controller_attempt_refuses_before_source_or_cache_reads(self):
        with invented_controller() as fixture:
            transfer.write_private_new(runner.ATTEMPT, {'status': 'interrupted_do_not_repeat'})
            with patch.object(runner, 'read') as read, \
                 patch.object(runner, 'cached_predictions') as cached, \
                 patch.object(runner, 'read_projected_reference') as raw:
                with self.assertRaises(FileExistsError):
                    runner.run()
                read.assert_not_called()
                cached.assert_not_called()
                raw.assert_not_called()
            self.assertFalse(fixture['out'].exists())

    def test_full_invented_lifecycle_seals_before_raw_and_preserves_cached_predictions(self):
        with invented_controller() as fixture:
            before_cache = fixture['cache'].read_bytes()
            before_source = digest(fixture['source'])
            observed = []
            original_reader = runner.read_projected_reference
            original_labels = runner.labels
            def guarded_reader(*args, **kwargs):
                self.assertTrue((fixture['out'] / 'decision_seal.json').is_file())
                self.assertFalse((fixture['out'] / 'record_transfer_truth.json').exists())
                seal = runner.read(fixture['out'] / 'decision_seal.json')
                transfer.verify_seal(fixture['out'], seal, runner.SEAL_NAMES, 'reference_opened')
                observed.append('raw')
                return original_reader(*args, **kwargs)
            def ordered_labels(*args, **kwargs):
                self.assertEqual(observed, ['raw'])
                observed.append('truth')
                return original_labels(*args, **kwargs)
            with patch.object(runner, 'read_projected_reference', side_effect=guarded_reader) as raw, \
                 patch.object(runner, 'labels', side_effect=ordered_labels) as labels:
                runner.run()
                self.assertEqual(observed, ['raw', 'truth'])
                self.assertEqual(raw.call_count, 1)
                self.assertEqual(labels.call_count, 1)
                with self.assertRaises(FileExistsError):
                    runner.run()
                self.assertEqual(raw.call_count, 1)
                self.assertEqual(labels.call_count, 1)
            summary = runner.read(fixture['public'] / 'summary.json')
            self.assertTrue(summary['decisions_unchanged'])
            self.assertFalse(summary['inference_rerun'])
            self.assertFalse(summary['final_queries_evaluated'])
            self.assertEqual(summary['operating_points']['new_cutoff']['answered'], 2)
            self.assertEqual(summary['operating_points']['new_cutoff']['answered_undefined_truth'], 1)
            self.assertTrue((fixture['out'] / 'completed.json').is_file())
            self.assertEqual(fixture['cache'].read_bytes(), before_cache)
            self.assertEqual(digest(fixture['source']), before_source)
            self.assertNotIn('source_indices', summary)
            self.assertNotIn('labels', summary)
            for path in fixture['out'].iterdir():
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)

    def test_freeze_drift_after_cached_decisions_stops_before_raw_and_preserves_attempt(self):
        with invented_controller() as fixture:
            previous_cached = runner.cached_predictions
            def drift_after_cache(study):
                result = previous_cached(study)
                fixture['fixed'].write_text('{"model": "unexpected drift"}')
                return result
            with patch.object(runner, 'cached_predictions', side_effect=drift_after_cache), \
                 patch.object(runner, 'read_projected_reference') as raw, \
                 patch.object(runner, 'labels') as labels:
                with self.assertRaises(ValueError):
                    runner.run()
                raw.assert_not_called()
                labels.assert_not_called()
            self.assertTrue(runner.ATTEMPT.exists())
            self.assertTrue((fixture['out'] / 'decision_seal.json').exists())
            self.assertFalse((fixture['out'] / 'completed.json').exists())
            self.assertFalse(fixture['public'].exists())
            with self.assertRaises(FileExistsError):
                runner.run()


if __name__ == '__main__':
    unittest.main()
