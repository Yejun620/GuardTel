"""Exact invented-state checks; no seeded sampling and no real records."""
from fractions import Fraction
import importlib.util
import itertools
import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from guardtel import sum_mean_prototype as m


def exhaustive():
    """All tiny record states and public memberships, independent truth enumeration."""
    universe = list(itertools.product(range(2), repeat=3))
    noises = {(0,)*6, *itertools.product((-1, 1), repeat=6)}
    for i in range(6):
        for sign in (-1, 1):
            v = [0]*6;v[i] = sign;noises.add(tuple(v))
    histograms = regions = checks = accepted = 0
    for n in (0, 1, 2):
        grouped = {}
        for rows in itertools.combinations_with_replacement(universe, n):
            vectors = [[0, 0] for _ in range(3)]
            for cell, b, d in rows:
                for v, x in zip(vectors, (1, b, d)):v[cell] += x
            key = tuple(itertools.chain.from_iterable(vectors));grouped.setdefault(key, []).append(rows)
        for key, possible_rows in grouped.items():
            histograms += 1
            actual = [list(key[j:j+2]) for j in (0, 2, 4)]
            truths = {}
            for states in itertools.product((0, 1, 2), repeat=2):
                values = set()
                for rows in possible_rows:
                    options = [(0,) if states[cell] == 0 else (1,) if states[cell] == 2 else (0, 1) for cell, _, _ in rows]
                    for bits in itertools.product(*options):
                        values.add((sum(bits), sum(bit*r[1] for bit, r in zip(bits, rows)), sum(bit*r[2] for bit, r in zip(bits, rows))))
                truths[states] = values
            for noise in sorted(noises):
                observed = [[x+z for x, z in zip(v, noise[j:j+2])] for j, v in zip((0, 2, 4), actual)]
                r = m.region(observed, n, (1, 1), (1, 1, 1));regions += 1
                if not r['consistent']:raise AssertionError('True bounded-noise state lost')
                for states, values in truths.items():
                    bounds = m.query_bounds(r, states)
                    if bounds is None:raise AssertionError('True feasible query lost')
                    for c, b, d in values:
                        if not bounds['count'][0] <= c <= bounds['count'][1]:raise AssertionError('Count enclosure failed')
                        for observed_sum, limits in zip((b, d), bounds['sums']):
                            if not limits[0] <= observed_sum <= limits[1]:raise AssertionError('Sum enclosure failed')
                        for target, truth in (('sum_bytes', Fraction(b)), ('mean_duration', Fraction(d, c) if c else None)):
                            interval = m.truth_interval(bounds, target)
                            if interval is not None:
                                if truth is None or not interval[0] <= truth <= interval[1]:raise AssertionError('Mean enclosure/definedness failed')
                            results = {p:m.decide(bounds, target, p) for p in m.POLICIES}
                            if results['midpoint']['accepted'] and not results['adaptive']['accepted']:raise AssertionError('Adaptive containment failed')
                            for decision in results.values():
                                checks += 1
                                if decision['accepted']:
                                    accepted += 1
                                    if truth is None or abs(m.fraction(decision['answer'])-truth) > max(truth, 1)/2:raise AssertionError('False certificate')
    return dict(histograms=histograms, bounded_noise_regions=regions, decision_truth_checks=checks,
                accepted_checks=accepted, noise_patterns=len(noises), false_certificates=0, missed_feasible_truths=0)


class ExactSoundness(unittest.TestCase):
    def test_every_tiny_record_state_public_membership_and_extreme_noise(self):
        report = exhaustive();self.assertGreater(report['decision_truth_checks'], 100000)
        self.assertEqual(report['noise_patterns'], 77)

    def test_positive_sum_can_prove_count_positive_and_empty_mean_abstains(self):
        r = m.region([[1, 1], [1, 0], [0, 0]], 2, (1, 1), (1, 0, 0))
        b = m.query_bounds(r, (2, 0));self.assertEqual(b['count'][0], 1)
        self.assertTrue(m.decide(b, 'mean_duration', 'adaptive')['accepted'])
        empty = m.query_bounds(r, (0, 0));self.assertFalse(m.decide(empty, 'mean_duration', 'adaptive')['accepted'])
        self.assertEqual(m.fraction(m.decide(empty, 'sum_bytes', 'adaptive')['answer']), 0)

    def test_inconsistent_and_unretained_states_fail_closed(self):
        r = m.region([[-10, -10], [0, 0], [0, 0]], 2, (1, 1), (1, 1, 1))
        self.assertFalse(r['consistent']);self.assertIsNone(m.query_bounds(r, (2, 0)))
        self.assertTrue(m.decide(m.query_bounds(r, (0, 0)), 'sum_bytes', 'midpoint')['accepted'])
        r = m.region([[2, 0], [2, 0], [2, 0]], 2, (1, 1), (0, 0, 0))
        self.assertIsNone(m.truth_interval(m.query_bounds(r, (1, 0)), 'mean_duration'))

    def test_total_encoding_clipping_and_malformed_values(self):
        from guardtel.count_privacy_contract import encode_record
        row = dict(PROTOCOL='6', L4_DST_PORT='443', IN_BYTES=str(10*m.CAPS[0]), FLOW_DURATION_MILLISECONDS='1.9')
        encoded = encode_record(row);self.assertEqual((encoded[3], encoded[7]), (m.CAPS[0], 1))
        self.assertEqual(encode_record(dict(IN_BYTES=True, FLOW_DURATION_MILLISECONDS='NaN')), (0,)*8)

    def test_catalogue_and_shapes_have_identical_declared_statistics(self):
        cases = m.catalogue();self.assertEqual(len(cases), 92);self.assertEqual(sum(c['variant'] == 'aligned' for c in cases), 84)
        self.assertEqual(sum(len(m.queries(c)) for c in cases), 186)
        for a, b in zip(cases[:84:2], cases[1:84:2]):
            va, vb = m.exact_vectors(m.invented_records(a)), m.exact_vectors(m.invented_records(b))
            self.assertEqual(va, vb);self.assertEqual(sum(va[0]), m.N)
            for j, cap in enumerate(m.CAPS, 1):self.assertEqual(sum(va[j]), int(a['support']*Fraction(a['theta'])*cap))

    def test_public_membership_never_uses_unknown_fraction_as_certainty(self):
        for case in m.catalogue()[84:]:
            states = m.membership(m.queries(case)[0]['query']);self.assertIn(1, states);self.assertNotIn(2, states)
        states = m.membership(m.queries(m.catalogue()[0])[0]['query']);self.assertEqual(states.count(2), 1)

    def test_public_empty_mean_and_exact_rational_boundary(self):
        b = dict(count=(1, 1), sums=((1, 3), (1, 3)), public_empty=False, n=1, caps=(3, 3))
        d = m.decide(b, 'mean_duration', 'adaptive');self.assertTrue(d['accepted']);self.assertEqual(m.fraction(d['answer']), Fraction(3, 2))
        b['sums'] = ((1, 4), (1, 4));b['caps'] = (4, 4);self.assertFalse(m.decide(b, 'mean_duration', 'adaptive')['accepted'])

    def test_subunit_means_keep_exact_rational_arithmetic(self):
        b = dict(count=(3, 3), sums=((1, 2), (1, 2)), public_empty=False, n=3, caps=(1, 1))
        d = m.decide(b, 'mean_duration', 'adaptive');self.assertEqual(m.fraction(d['answer']), Fraction(1, 2))

    def test_clipping_diagnostics_do_not_call_encoded_truth_original_truth(self):
        a, b, invalid, missing = m.encoding_diagnostics()
        self.assertEqual(m.fraction(a['original_sum_bytes']), 10*a['encoded_sum_bytes'])
        self.assertEqual(m.fraction(a['original_mean_duration']), 2*m.fraction(a['encoded_mean_duration']))
        self.assertNotEqual(b['original_mean_duration'], b['encoded_mean_duration'])
        self.assertTrue(invalid['original_truth_unavailable'] and missing['original_truth_unavailable'])


def controller():
    s = importlib.util.spec_from_file_location('sum_mean_runner', ROOT/'scripts/run_sum_mean_prototype.py')
    module = importlib.util.module_from_spec(s);s.loader.exec_module(module);return module


class Boundaries(unittest.TestCase):
    def test_spent_attempt_refused_before_any_simulation(self):
        c = controller()
        with tempfile.TemporaryDirectory() as tmp:
            attempt = Path(tmp)/'attempt';attempt.write_text('{}')
            with patch.object(c, 'ATTEMPT', attempt), patch.object(c, 'OUT', Path(tmp)/'out'), patch.object(m, 'simulate', side_effect=AssertionError('No draw allowed')):
                with self.assertRaises(FileExistsError):c.execute('0'*40)

    def test_scoring_counts_undefined_answers_and_error_boundary(self):
        c = controller()
        def d(x):return dict(accepted=True, answer=m.rational(x), interval=None, reason='invented')
        result = c.score([(d(Fraction(3, 2)), Fraction(1), True), (d(1), None, True), (d(151), Fraction(100), False)])
        self.assertEqual((result['answered'], result['serious'], result['undefined_answered']), (3, 2, 1))
        self.assertEqual(result['answered_defined'], 2)

    def test_tampered_seal_refuses_before_invented_reference_batch(self):
        c = controller()
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp);c.write(out/'decision_seal.json', dict(stage='all_ten_batches_sealed_before_invented_labels', sources={'src/guardtel/query_spec.py':'wrong'}, files={}))
            with patch.object(c, 'OUT', out):
                with self.assertRaises(ValueError):c.report({}, {}, {}, {}, {}, '0'*40, 0)
            self.assertFalse((out/'invented_labels_started.json').exists())

    def test_weighted_vector_replacement_sensitivities_are_attained(self):
        vectors = []
        for port, b, d in itertools.product((53, 443), (0, m.CAPS[0]), (0, m.CAPS[1])):
            row = dict(PROTOCOL=6, L4_DST_PORT=port, IN_BYTES=b, FLOW_DURATION_MILLISECONDS=d)
            vectors.append(m.exact_vectors([(dict(PROTOCOL=17, L4_DST_PORT=53), m.N-1), (row, 1)]))
        maximum = [0, 0, 0]
        for a, b in itertools.product(vectors, repeat=2):
            for j in range(3):maximum[j] = max(maximum[j], sum(abs(x-y) for x,y in zip(a[j], b[j])))
        self.assertEqual(maximum, [2, 2*m.CAPS[0], 2*m.CAPS[1]])

    def test_fresh_worker_accepts_only_noisy_inputs_without_case_metadata(self):
        c = controller()
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp);vectors = [[0]*m.CELLS for _ in range(3)];vectors[0][0] = m.N
            state = dict(id='invented', vectors=vectors, queries=m.queries(m.catalogue()[0]))
            c.write(bundle/'input.json', dict(axis='full', states=[state]))
            c.write(bundle/'manifest.json', dict(scope='invented_sum_mean_v1', sources={p:c.digest(ROOT/p) for p in c.SOURCES}, input_sha256=c.digest(bundle/'input.json')))
            result = subprocess.run([sys.executable, '-B', '-S', str(ROOT/'src/guardtel/sum_mean_worker.py'), '--bundle', str(bundle)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            p = json.loads((bundle/'predictions.json').read_text());self.assertFalse(p['reference_labels_read']);self.assertEqual(len(p['decisions']), 4)


if __name__ == '__main__':unittest.main()
