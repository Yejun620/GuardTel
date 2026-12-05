import ast
from collections import defaultdict
import unittest
from scripts.paper_common import ROOT,read
from scripts.paper_ton_common import jobs,fresh_workload,native_source
from scripts.paper_ton_queue import eligible


class TonTrainingTests(unittest.TestCase):
    def test_profile_barrier_and_seed_budget(self):
        plan=jobs();self.assertEqual(len(plan),12)
        full=[j for j in plan if not j['profile']]
        self.assertEqual(len(full),10)
        for job in full:
            self.assertFalse(eligible(job,set()))
            self.assertFalse(eligible(job,{'profile_native'}))
            self.assertTrue(eligible(job,{'profile_native','profile_tvae'}))
            self.assertEqual(job['process_limit_mib'],1024)
            self.assertEqual(job['epochs'],200 if job['family']=='native' else 300)
        self.assertEqual({j['seed'] for j in full},{42,43,44,48,49})

    def test_fresh_context_blocks_and_no_old_predicates(self):
        queries=fresh_workload();blocks=defaultdict(set)
        for q in queries:blocks[q['block']].add(q['split'])
        self.assertEqual(len(queries),1728);self.assertEqual(len(blocks),96)
        self.assertTrue(all(len(v)==1 for v in blocks.values()))
        self.assertEqual(sum(q['split']=='evaluation' for q in queries),576)
        def predicate(q):return tuple(sorted((a['column'],a['operator'],a['value']) for a in q['predicates']))
        old=read(ROOT/'configs/paper_conditional_2026-12-04/queries.json')
        self.assertFalse({predicate(q) for q in old}&{predicate(q) for q in queries})

    def test_native_adaptation_changes_only_dataset_metadata(self):
        source=(ROOT/'scripts/run_prvtel_pilot.py').read_text();changed=native_source(source)
        self.assertEqual(changed.replace("'dataset': 'NF-ToN-IoT-v2'","'dataset': 'NF-UNSW-NB15-v2'"),source)
        self.assertEqual(len(ast.parse(source).body),len(ast.parse(changed).body))
        with self.assertRaises(ValueError):native_source('unexpected source')


if __name__=='__main__':unittest.main()
