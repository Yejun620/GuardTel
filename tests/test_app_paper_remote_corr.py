import ast
import unittest
from scripts.paper_common import ROOT
from scripts.paper_remote_corr import runtime_source,planned_jobs,ablation_queries


class RemotePairTests(unittest.TestCase):
    def test_new_time_conditions_do_not_mutate_shared_predicate_objects(self):
        from scripts.paper_ton_common import fresh_workload
        queries=ablation_queries();old=fresh_workload()
        self.assertEqual(len(queries),1728)
        self.assertEqual({a['value'] for q in queries for a in q['predicates'] if a['column']=='FLOW_DURATION_MILLISECONDS'},{1,555,1889})
        self.assertEqual({a['value'] for q in old for a in q['predicates'] if a['column']=='FLOW_DURATION_MILLISECONDS'},{0,250,911})
        self.assertFalse({q['id'] for q in queries}&{q['id'] for q in old})

    def test_numerical_training_functions_are_unchanged(self):
        source=(ROOT/'external/PrvTel/prvtel/ml/training.py').read_text()
        runtime=runtime_source(source)
        original={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(source).body if isinstance(n,ast.FunctionDef)}
        extracted={n.name:ast.dump(n,include_attributes=False) for n in ast.parse(runtime).body if isinstance(n,ast.FunctionDef)}
        self.assertEqual(len(extracted),5)
        self.assertTrue(all(value==original[name] for name,value in extracted.items()))

    def test_both_conditions_are_retrained_under_one_environment(self):
        jobs=planned_jobs();self.assertEqual(len(jobs),8)
        for seed in (42,43,44):
            pair=[j for j in jobs if not j['profile'] and j['seed']==seed]
            self.assertEqual({j['coefficient'] for j in pair},{0,10})
            self.assertTrue(all(j['epochs']==200 for j in pair))
        self.assertEqual(sum(j['profile'] for j in jobs),2)


if __name__=='__main__':unittest.main()
