"""Studio tests on invented rows only (no model, no raw data, no truth files)."""
import ast
import random
import unittest
from pathlib import Path

from studio.engine import Studio, describe, evaluate
from studio.nlq import EXAMPLES, parse
from studio.service_map import category_table, coverage
from studio.whatif import simulate

COLS = ['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
        'FLOW_DURATION_MILLISECONDS']


class FakeGen:
    def sample(self, seed, n):
        r = random.Random(seed)
        rows = []
        for _ in range(n):
            dst = r.choice([53, 53, 445, 22, 50000, 3389])
            rows.append(dict(zip(COLS, [r.randint(1024, 65535), dst, 17 if dst == 53 else 6,
                                        r.randint(40, 5000), r.choice([0, 100, 2000]), r.randint(1, 5),
                                        r.choice([0, 1, 3]), 0])))
        return rows


def studio():
    return Studio(generator=FakeGen(), archive_rows=20000)


class StudioTests(unittest.TestCase):
    def test_count_scales_to_archive(self):
        df = studio().batch(1, 1000)
        est, n = evaluate(df, {'aggregate': {'function': 'count', 'column': None},
                               'predicates': [{'column': 'L4_DST_PORT', 'operator': 'eq', 'value': 53}]}, 20000)
        self.assertEqual(est, n * 20)

    def test_share_and_category(self):
        s = studio()
        r = s.answer({'aggregate': {'function': 'share', 'column': None},
                      'predicates': [{'column': 'DST_CATEGORY', 'operator': 'eq', 'value': 'Name & network infrastructure'}]},
                     seeds=(1, 2), rows=600)
        self.assertAlmostEqual(r['estimate'], 1 / 3, delta=0.08)
        self.assertIn(r['trust']['level'], {'consistent', 'unstable'})

    def test_empty_gives_no_data_badge(self):
        r = studio().answer({'aggregate': {'function': 'mean', 'column': 'IN_BYTES'},
                             'predicates': [{'column': 'L4_DST_PORT', 'operator': 'eq', 'value': 80}]}, seeds=(1, 2), rows=300)
        self.assertIsNone(r['estimate'])
        self.assertEqual(r['trust']['level'], 'none')

    def test_whatif_any_direction_and_or(self):
        s = studio()
        one = simulate(s, [{'ports': [445], 'side': 'any'}], seeds=(1, 2), rows=600)
        two = simulate(s, [{'ports': [445], 'side': 'any'}, {'ports': [3389], 'side': 'any'}], seeds=(1, 2), rows=600)
        self.assertGreater(two['blocked_flows'], one['blocked_flows'])
        self.assertAlmostEqual(two['blocked_flows'], sum(two['per_rule_flows']), delta=1e-6)  # disjoint rules

    def test_service_map_shares_sum_to_one(self):
        t = category_table(studio(), 'DST', seeds=(1, 2), rows=500)
        self.assertAlmostEqual(t['flow_share'].sum(), 1.0, places=6)
        self.assertIn('Web', coverage(studio(), seeds=(1,), rows=200)['missing_categories'])

    def test_parser_examples(self):
        self.assertEqual(parse('How many DNS flows were there?')['query']['predicates'][0]['value'], 53)
        w = parse('What if we block SMB and RDP?')
        self.assertEqual((w['intent'], w['rules'][0]['ports']), ('whatif', [445, 3389]))
        q = parse('How many TCP flows larger than 1 MB?')['query']
        self.assertIn({'column': 'TOTAL_BYTES', 'operator': 'gt', 'value': 1048576.0}, q['predicates'])
        self.assertEqual(parse('show me martian packets')['ignored'], ['martian'])
        for e in EXAMPLES:
            describe(parse(e).get('query') or {'aggregate': {'function': 'count'}, 'predicates': []})

    def test_serving_boundary(self):
        """studio/ must not import evaluators or open raw/truth/final files."""
        banned = ('guardtel.oracle', 'guardtel.offline', 'evaluator', 'data/', 'runs/oracle',
                  'final_queries', 'development_truth', 'pilot_selected')
        for f in Path('studio').glob('*.py'):
            src = f.read_text()
            tree = ast.parse(src)
            mods = [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
            mods += [n.module or '' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
            for b in banned:
                self.assertFalse(any(b in m for m in mods), f'{f}: imports {b}')
                self.assertNotIn(b, src, f'{f}: mentions {b}')


if __name__ == '__main__':
    unittest.main()
