"""Scientific invariants for the versioned CPU follow-up, not a training test."""
import copy
import inspect
import unittest
from unittest.mock import patch
import numpy as np
from scripts.paper_cpu_extension_common import fresh_queries,signature,read,ROOT,evaluate_metric
from scripts.paper_cpu_extension_worker import choose_cut,select_arrays,bank_features


class CpuExtensionTests(unittest.TestCase):
    def test_fresh_workload_is_group_disjoint_and_never_reuses_old_conditions(self):
        qs=fresh_queries();groups={}
        for q in qs:groups.setdefault(q['block'],set()).add(q['split'])
        self.assertEqual(len(qs),2754);self.assertEqual(len(groups),51)
        self.assertTrue(all(len(v)==1 for v in groups.values()))
        used={signature(q) for name in ('paper_submission_cpu_2026-12-05','paper_conditional_2026-12-04','paper_calibration_expand_2026-12-05') for q in read(ROOT/'configs'/name/'queries.json')}
        self.assertFalse(used & {signature(q) for q in qs})

    def test_calibration_cannot_approve_zero_errors_without_enough_contexts(self):
        g=dict(calibration_quantiles=[.5,1.],min_calibration_answers=20,min_calibration_blocks=5,calibration_target=.05)
        r=choose_cut(np.zeros(40),np.zeros(40,dtype=bool),['one']*40,g)
        self.assertIsNone(r['chosen']['cutoff']);self.assertIn('insufficient_context_blocks',r['attempts'][0]['rejected_by'])
        r=choose_cut(np.zeros(40),np.zeros(40,dtype=bool),[str(i%5) for i in range(40)],g)
        self.assertEqual(r['chosen']['answers'],40)

    def test_calibration_does_not_raise_the_error_target_to_accept(self):
        g=dict(calibration_quantiles=[1.],min_calibration_answers=20,min_calibration_blocks=5,calibration_target=.05)
        wrong=np.zeros(40,dtype=bool);wrong[:3]=True
        r=choose_cut(np.ones(40),wrong,[str(i%5) for i in range(40)],g)
        self.assertIsNone(r['chosen']['cutoff']);self.assertIn('observed_risk_above_target',r['attempts'][0]['rejected_by'])

    def test_undefined_numeric_answer_and_false_empty_are_both_unsafe(self):
        truth=dict(point=np.array([np.nan,100.,10.]),support=np.array([0,5,2]),floor=np.array([1.,1.,1.]))
        r=evaluate_metric(np.array([0.,np.nan,30.]),np.array([1,2,1]),truth)
        self.assertEqual(r['unsafe_answers'],3);self.assertEqual(r['invalid_numeric_on_undefined'],1)
        self.assertEqual(r['numeric_risk'],1.)

    def test_scaled_count_and_sum_do_not_use_the_conditional_denominator(self):
        values=np.zeros((10,8),dtype='int64');values[:,3]=np.arange(10)
        q=[dict(family='count',predicates=[dict(column='IN_BYTES',operator='ge',value=5)]),
           dict(family='sum',predicates=[dict(column='IN_BYTES',operator='ge',value=5)])]
        r=bank_features(values,q,100,batches=False)
        self.assertEqual(r['point'].tolist(),[50.,350.]);self.assertEqual(r['support'].tolist(),[5,5])

    def test_model_agreement_does_not_override_missing_nonempty_proof(self):
        qs=[dict(family='quantile',fields=['IN_BYTES'],q=.5,predicates=[],split='calibration',block='x')]
        native=dict(point=np.array([17.]),support=np.array([5]),batch_point=np.full((1,5),17.),batch_support=np.ones((1,5),dtype=int))
        features={'42':dict(native=native,tvae=dict(point=np.array([17.])),copula=dict(point=np.array([17.])))}
        summary=[dict(point=None,certified=False,empty_certified=False,nonempty_certified=False,interval=[0.,100.])]
        p=dict(gates=dict(min_defined_batches=3,min_defined_native_peers=3,score_quantile=.75))
        rules={'42':{'quantile':dict(chosen=dict(cutoff=1.))}}
        with patch('scripts.paper_cpu_extension_worker.floor_array',return_value=np.ones(1)):
            r=select_arrays(qs,features,summary,rules,p,'histogram',False)
        for method in ('histogram_both','histogram_calibrated'):
            i=list(r['methods']).index(method);self.assertEqual(r['status'][0,i,0],0)

    def test_auxiliary_veto_preserves_the_primary_point(self):
        qs=[dict(family='count',predicates=[],split='calibration',block='x')]
        native=dict(point=np.array([17.]),support=np.array([5]),batch_point=np.full((1,5),17.),batch_support=np.ones((1,5),dtype=int))
        features={'42':dict(native=native,tvae=dict(point=np.array([18.])),copula=dict(point=np.array([100.])))}
        summary=[dict(point=None,certified=False,empty_certified=False,nonempty_certified=True,interval=[0.,100.])]
        p=dict(gates=dict(min_defined_batches=3,min_defined_native_peers=3,score_quantile=.75));rules={'42':{'count':dict(chosen=dict(cutoff=None))}}
        with patch('scripts.paper_cpu_extension_worker.floor_array',return_value=np.ones(1)):
            r=select_arrays(qs,features,summary,rules,p,'histogram',False)
        tv=list(r['methods']).index('histogram_tvae');both=list(r['methods']).index('histogram_both')
        self.assertEqual(r['points'][0,tv,0],17.);self.assertEqual(r['status'][0,both,0],0)


if __name__=='__main__':unittest.main()
