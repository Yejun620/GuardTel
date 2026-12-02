"""Backtest semantics and safeguards on invented records only."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from guardtel import backtest as B


class WorkloadTests(unittest.TestCase):
    def test_deterministic_paired_balanced_workload(self):
        qs=B.make_queries(200,set())
        self.assertEqual(qs,B.make_queries(200,set()))
        self.assertEqual(len(qs),200)
        self.assertEqual(len({q['pair'] for q in qs}),100)
        for grid in ('public_literals','midpoint_literals'):
            for scope in ('operator','general'):
                self.assertEqual(sum(q['grid']==grid and q['scope']==scope for q in qs),50)
        for q in qs:
            if q['grid']=='midpoint_literals':
                self.assertTrue(any(p['column'] in B.NUMERIC and p['value'] not in B.GRIDS[p['column']]
                                    for p in q['predicates']))

    def test_500_queries_without_unpaired_or_lost_queries(self):
        qs=B.make_queries(500,set())
        self.assertEqual(len(qs),500)
        B.validate_queries(qs)

    def test_excludes_history_and_complement_siblings(self):
        before=B.make_queries(200,set())
        blocked={B.canonical(q['predicates']) for q in before}
        for atoms in list(blocked):
            blocked.update(B.siblings(atoms))
        after=B.make_queries(200,blocked)
        self.assertTrue(all(B.canonical(q['predicates']) not in blocked for q in after))

    def test_operator_normalization_and_ir_history(self):
        p=lambda op,v:[dict(column='IN_BYTES',operator=op,value=v)]
        self.assertEqual(B.canonical(p('gt',9)),B.canonical(p('ge',10)))
        self.assertEqual(B.canonical(p('le',9)),B.canonical(p('lt',10)))
        old={'measure':{'op':'count','field':None},'filters':[{'field':'PROTOCOL','op':'eq','value':6}]}
        parsed=list(B.query_objects(old))
        self.assertEqual(B.canonical(parsed[0]['predicates']),(('PROTOCOL','eq',6),))

    def test_rejects_odd_count_and_invalid_pair(self):
        with self.assertRaises(ValueError):B.make_queries(201,set())
        qs=B.make_queries(8,set())
        qs[1]['pair']='broken'
        with self.assertRaises(ValueError):B.validate_queries(qs)


class GradingTests(unittest.TestCase):
    contract={'tau_rel':.5,'tau_abs':{'count':10,'sum:IN_BYTES':49368.737}}
    def r(self,e,decision='ANSWER',status='ok'):
        return dict(estimate=e,decision=decision,status=status)

    def test_exact_vs_acceptable_and_strict_boundary(self):
        exact=B.grade(self.r(100),100,'count',self.contract)
        near=B.grade(self.r(150),100,'count',self.contract)
        wrong=B.grade(self.r(150.01),100,'count',self.contract)
        self.assertTrue(exact['exact'])
        self.assertFalse(near['exact'])
        self.assertEqual(near['outcome'],'acceptable')
        self.assertEqual(wrong['outcome'],'incorrect')

    def test_zero_floors_and_summary_answers(self):
        self.assertFalse(B.grade(self.r(10),0,'count',self.contract)['serious'])
        self.assertTrue(B.grade(self.r(10.1),0,'count',self.contract)['serious'])
        self.assertFalse(B.grade(self.r(49368.737,'SUMMARY'),0,'sum',self.contract)['serious'])
        self.assertTrue(B.grade(self.r(49369,'SUMMARY'),0,'sum',self.contract)['serious'])

    def test_abstention_is_not_incorrect_or_runtime_failure(self):
        self.assertEqual(B.grade(self.r(None,'ABSTAIN'),100,'count',self.contract)['outcome'],'abstained')
        self.assertEqual(B.grade(self.r(None,'UNAVAILABLE','runtime_failure'),100,'count',self.contract)['outcome'],'runtime_failure')
        with self.assertRaises(ValueError):B.grade(self.r(12,'ABSTAIN'),100,'count',self.contract)
        with self.assertRaises(ValueError):B.grade(self.r(float('nan')),100,'count',self.contract)

    def test_denominators_include_all_queries(self):
        rows=[]
        for e,d,status in [(100,'ANSWER','ok'),(1000,'SUMMARY','ok'),(None,'ABSTAIN','ok'),(None,'UNAVAILABLE','runtime_failure')]:
            r=self.r(e,d,status)
            rows.append(dict(r,**B.grade(r,100,'count',self.contract)))
        c=B.counters(rows)
        self.assertEqual((c['queries'],c['answered'],c['serious_errors'],c['abstained'],c['runtime_failures']),(4,2,1,1,1))
        self.assertEqual((c['coverage'],c['serious_error_rate'],c['useful_coverage']),(.5,.5,.25))
        only=B.counters([rows[2]])
        self.assertIsNone(only['serious_error_rate'])


class BoundaryAndOracleTests(unittest.TestCase):
    def test_write_once_and_closed_scoring(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'once.json'
            B.write_new(path,{'value':1})
            with self.assertRaises(FileExistsError):B.write_new(path,{'value':2})
            B.write_new(Path(d)/'scoring_started.json',{})
            with self.assertRaises(FileExistsError):B.score_once(d)
            self.assertEqual(B.read(path),{'value':1})

    def test_sealed_prediction_tampering_rejected_before_archive_access(self):
        with tempfile.TemporaryDirectory() as d:
            out=Path(d)
            B.write_new(out/'manifest.json',{})
            B.write_new(out/'prediction_seal.json',{'predictions_sha256':'wrong'})
            B.write_new(out/'predictions.json',{'changed':True})
            with self.assertRaisesRegex(ValueError,'Sealed artifact changed'):
                B.score_once(out)
            self.assertFalse((out/'scoring_started.json').exists())

    def test_two_exact_oracles_on_empty_and_nonempty_matches(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'invented.csv'
            import csv
            rows=[(1,53,17,100,0,1,0,5),(2,443,6,700,10,2,1,10),(3,443,6,300,0,1,0,3)]
            with path.open('w',newline='') as f:
                w=csv.writer(f);w.writerow(B.COLUMNS);w.writerows(rows)
            qs=[]
            for port in (443,999):
                for fn in ('count','sum'):
                    qs.append(dict(id=str(port)+fn,aggregate=dict(function=fn,column=None if fn=='count' else 'IN_BYTES'),
                        predicates=[dict(column='L4_DST_PORT',operator='eq',value=port)]))
            result=B.oracle(path,qs,3)
            self.assertEqual(result['443count']['truth'],2)
            self.assertEqual(result['443sum']['truth'],1000)
            self.assertEqual(result['999sum']['truth'],0)
            with self.assertRaises(ValueError):B.oracle(path,qs,4)


if __name__=='__main__':unittest.main()
