import ast
from collections import defaultdict
import unittest
from unittest.mock import patch
from scripts.paper_common import ROOT, read
from scripts.paper_cic_gpu_common import jobs, eligible, native_source, DRAW_BASE, generation_seeds


class CicTransferTests(unittest.TestCase):
    def test_finite_profile_barrier(self):
        plan = jobs(); self.assertEqual(len(plan), 8)
        full = [j for j in plan if not j['profile']]
        self.assertEqual(len(full), 6)
        self.assertEqual({j['seed'] for j in full}, {42, 43, 44})
        for j in full:
            self.assertFalse(eligible(j, set()))
            self.assertFalse(eligible(j, {'profile_native'}))
            self.assertTrue(eligible(j, {'profile_native', 'profile_tvae'}))
            self.assertEqual(j['epochs'], 200 if j['family'] == 'native' else 300)

    def test_metadata_only_native_change(self):
        source = (ROOT / 'scripts/run_prvtel_pilot.py').read_text()
        changed = native_source(source)
        self.assertEqual(changed.replace("'dataset': 'NF-CSE-CIC-IDS2018-v2'",
            "'dataset': 'NF-UNSW-NB15-v2'"), source)
        ast.parse(changed)
        with self.assertRaises(ValueError): native_source('unexpected')

    def test_distinct_draws_and_public_split(self):
        draws = [DRAW_BASE + seed * 10 + batch for seed in (42, 43, 44) for batch in range(5)]
        self.assertEqual(len(set(draws)), 15)
        for job in jobs():
            self.assertTrue(all(0 <= value < 2**32 for value in generation_seeds(job['seed'])))
        with self.assertRaises(ValueError): generation_seeds(2**32)
        qs = read(ROOT / 'configs/paper_cpu_extension_2026-12-06_v1/fresh_queries.json')
        blocks = defaultdict(set)
        for q in qs: blocks[q['block']].add(q['split'])
        self.assertTrue(all(len(x) == 1 for x in blocks.values()))
        self.assertEqual(sum(q['split'] == 'evaluation' for q in qs), 864)

    def test_actual_policy_adapter_separates_raw_and_calibration(self):
        from scripts.paper_cic_gpu_evaluate import adapter
        from scripts.paper_cic_gpu_common import OUT, DEFS
        module = adapter()
        self.assertEqual(module.OUT, OUT)
        self.assertEqual(module.DEFS, OUT / 'evaluation_config')
        with patch('scripts.paper_cic_gpu_evaluate.read', return_value=['sentinel']) as reader:
            self.assertEqual(module.queries('transfer'), ['sentinel'])
            reader.assert_called_once_with(DEFS / 'queries.json')
        import scripts.paper_cpu_extension_worker as original
        self.assertNotEqual(original.OUT, OUT)


if __name__ == '__main__': unittest.main()
