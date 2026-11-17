import itertools
import importlib.util
import json
import shutil
import tempfile
from unittest import mock
from fractions import Fraction as F
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from guardtel import ton_sum_mean_design as m
from guardtel.query_spec import canonical


class DesignTests(unittest.TestCase):
    def test_design_only_freeze_reservation_tamper_and_repeat_protection(self):
        root = Path(__file__).resolve().parents[1]
        spec = importlib.util.spec_from_file_location('design_freezer_fixture', root/'scripts/freeze_ton_sum_mean.py')
        freezer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(freezer)
        prior_sources = json.loads((root/'configs/evaluation/integer_utility_v1/freeze.json').read_text())['sources']
        inputs = {*prior_sources, 'src/guardtel/ton_sum_mean_design.py', 'scripts/freeze_ton_sum_mean.py',
                  'tests/test_ton_sum_mean_design.py', 'configs/evaluation/integer_utility_v1/freeze.json',
                  'configs/evaluation/ton_sum_mean_v1/plan.json', 'docs/studies/28_ton_sum_mean_design/PROTOCOL.md',
                  'docs/studies/27_deployment_accounting/data/deployment_contract.json'}
        files, _ = freezer.collect_exclusions()
        inputs.update(files)
        with tempfile.TemporaryDirectory() as td:
            fixture = Path(td)
            for name in inputs:
                dest = fixture/name
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(root/name, dest)
            config = fixture/'configs/evaluation/ton_sum_mean_v1'
            private = fixture/'runs/new-design'
            prior = fixture/'runs/fake-source-metadata'
            prior.mkdir(parents=True)
            positions = prior/'selected_source_positions.json'
            positions.write_text(json.dumps(dict(indexing='zero_based_data_records_excluding_header', positions=list(range(20000)))))
            (prior/'completion.json').write_text(json.dumps(dict(source_uuid='a4ad7080-ef9c-11ed-a964-b70596e96ad5',
                source_rows=16940496, selected_rows=20000,
                selected_positions_sha256=freezer.digest(positions),
                archive_sha256='69dd3b8bd59e23f0718dfc69b2757cb6ca08fe2c4c1d4fd126b8bbd204bbbad2',
                data_sha256='7751fb955ca50a2c113ec455eddd39ca23fcfa99eb1ab488c4526c43c2a20081', data_member='invented-metadata-only.csv')))
            with mock.patch.multiple(freezer, ROOT=fixture, CONFIG=config, PRIVATE=private, PRIOR=prior):
                freezer.prepare()
                freezer.verify()
                self.assertEqual(json.loads((private/'selection_binding.json').read_text())['positions'], list(range(20000, 40000)))
                self.assertFalse(any(fixture.rglob('*.csv')))
                with self.assertRaises(FileExistsError):
                    freezer.prepare()
                (private/'selection_binding.json').write_text('{}')
                with self.assertRaises(ValueError):
                    freezer.verify()

    def test_public_queries_paired_and_exclude_old_predicates_across_aggregates(self):
        first = m.public_workload([])
        self.assertEqual(len(first), 360)
        self.assertEqual(len({canonical(r['query']) for r in first}), 360)
        self.assertEqual(len({m.predicate_key(r['query']) for r in first}), 180)
        old = first[0]['query']
        later = m.public_workload([old])
        self.assertTrue(all(m.predicate_key(r['query']) != m.predicate_key(old) for r in later))
        for section in ('aligned', 'partial_other', 'unretained_src'):
            for target, _, _ in m.TARGETS:
                self.assertEqual(sum(r['slice'] == section and r['target'] == target for r in later), 60)
        self.assertEqual(later, m.public_workload([old]))

    def test_source_position_reservation_no_values_or_random_resampling(self):
        self.assertEqual(m.reserve_positions([1, 3, 8], 10, 5), [0, 2, 4, 5, 6])
        for values, total, n in [([1, 1], 10, 5), ([-1], 10, 5), ([True], 10, 5), ([0, 1], 2, 1)]:
            with self.assertRaises(ValueError):
                m.reserve_positions(values, total, n)

    def check_kkt(self, vectors, n, caps=(2, 3), scales=(2, 8, 12)):
        projected, multiplier = m.consistent_wls(vectors, n, caps, scales)
        self.assertEqual(sum(projected[0]), n)
        for i, c in enumerate(projected[0]):
            self.assertGreaterEqual(c, 0)
            derivative = (c-vectors[0][i])/F(scales[0]**2)
            for j, cap in enumerate(caps, 1):
                z = F(vectors[j][i])
                value = projected[j][i]
                self.assertEqual(value, min(max(z, 0), cap*c))
                self.assertTrue(0 <= value <= cap*c)
                # Independently differentiate the reduced convex objective.
                if z > cap*c:
                    derivative += cap*(cap*c-z)/F(scales[j]**2)
            if c > 0:
                self.assertEqual(derivative+multiplier, 0)
            else:
                self.assertGreaterEqual(derivative+multiplier, 0)
        return projected

    def test_joint_projection_exact_kkt_across_negative_zero_and_tied_breakpoints(self):
        for z in itertools.product((-3, 0, 5), repeat=3):
            self.check_kkt([list(z), [6, -2, 10], [9, 0, 15]], 4)
            self.check_kkt([list(z), [-6, -2, 0], [0, -9, -3]], 2)

    def test_joint_projection_identity_and_permutation_equivariance(self):
        exact = [[1, 2, 0], [2, 3, 0], [1, 6, 0]]
        self.assertEqual(self.check_kkt(exact, 3), exact)
        vectors = [[-4, 7, 0], [40, -1, 8], [1, 50, -3]]
        projected = self.check_kkt(vectors, 7)
        permuted = self.check_kkt([list(reversed(v)) for v in vectors], 7)
        self.assertEqual(projected, [list(reversed(v)) for v in permuted])

    def test_joint_projection_rejects_wrong_native_types(self):
        for vectors in [[[True], [0], [0]], [[1.0], [0], [0]], [[2**63], [0], [0]], [[0], [], [0]]]:
            with self.assertRaises(ValueError):
                m.consistent_wls(vectors, 1, (2, 3), (2, 8, 12))

    def test_consistent_control_uses_only_certificate_acceptance(self):
        vectors = [[0]*4352 for _ in range(3)]
        projected, _ = m.consistent_wls(vectors, 20000, m.fixed.CAPS, (2, 4*m.fixed.CAPS[0], 4*m.fixed.CAPS[1]))
        query = dict(id='manual-empty', aggregate=dict(function='sum', column='IN_BYTES'),
                     predicates=[dict(column='PROTOCOL', operator='eq', value=258)])
        region = m.fixed.region(vectors, 20000, m.fixed.CAPS, m.fixed.AXES['full'])
        decision = m.consistent_decision(projected, region, query, 'sum_bytes')
        self.assertEqual(decision, dict(accepted=True, answer=dict(numerator=0, denominator=1)))
        query = dict(query, aggregate=dict(function='mean', column='FLOW_DURATION_MILLISECONDS'))
        self.assertFalse(m.consistent_decision(projected, region, query, 'mean_duration')['accepted'])


if __name__ == '__main__':
    unittest.main()
