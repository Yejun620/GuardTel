from collections import defaultdict
import unittest
from scripts.paper_calibration_expand import workload,calibration_blocks,signature,ARMS
from scripts.paper_common import ROOT,read


class CalibrationExpansionTests(unittest.TestCase):
    def test_new_conditions_and_held_out_contexts(self):
        queries=workload();blocks=defaultdict(set)
        for q in queries:blocks[q['block']].add(q['split'])
        self.assertEqual(len(blocks),52);self.assertEqual(len(queries),7776)
        self.assertTrue(all(len(s)==1 for s in blocks.values()))
        self.assertEqual(len({q['id'] for q in queries}),len(queries))
        old=read(ROOT/'configs/paper_ton_models_2026-12-04/queries.json')+read(ROOT/'configs/paper_conditional_2026-12-04/queries.json')
        self.assertFalse({signature(q) for q in queries}&{signature(q) for q in old})

    def test_ladder_is_nested_and_excludes_every_evaluation_context(self):
        queries=workload();a,b,c=[calibration_blocks(queries,f) for f in ARMS.values()]
        self.assertTrue(a<b<c)
        evaluation={q['block'] for q in queries if q['split']=='evaluation'}
        self.assertFalse(c&evaluation)
        self.assertEqual(len(c),41);self.assertEqual(len(evaluation),11)


if __name__=='__main__':unittest.main()
