import copy
import unittest
from unittest.mock import patch
import numpy as np

from app.conditional_guard import answer
from scripts.fit_conditional_guard import check_fixed,grouped_oof
from scripts.run_guard_automation import needs_gpu9,needs_gpu10,pilot_pass


class ConditionalCalibrationTests(unittest.TestCase):
    def test_fixed_calibration_never_searches_for_better_cutoff(self):
        result=check_fixed(.8,[.1]*128+[.7]*128,[False]*128+[True]*128)
        self.assertIsNone(result['threshold'])
        self.assertEqual(result['candidate'],.8)
        self.assertEqual(result['accepted'],256)
        self.assertEqual(result['errors'],128)

    def test_more_independent_cases_can_pass_screen(self):
        self.assertFalse(check_fixed(.5,[.2]*32,[False]*32)['passed'])
        self.assertTrue(check_fixed(.5,[.2]*256,[False]*256)['passed'])

    def test_model_replicas_stay_out_of_each_others_oof_training(self):
        groups=np.repeat(np.arange(20),3);x=groups[:,None];y=groups%2
        def training(a,b):return {'seen':set(a[:,0])}
        def prediction(a,model):
            self.assertTrue(set(a[:,0]).isdisjoint(model['seen']))
            return np.zeros(len(a))
        with patch('scripts.fit_conditional_guard.train',side_effect=training),patch('scripts.fit_conditional_guard.probabilities',side_effect=prediction):
            _,values=grouped_oof(x,y,groups)
        self.assertEqual(len(values),60)

    def test_disabled_model_extension_abstains_in_gap(self):
        row=dict(summary=dict(estimate=None,interval=[10,20]),model_estimate=100,g2_score=-3)
        self.assertIsNone(answer(row,{},'g2',None))
        self.assertEqual(answer(row,{},'g2',0),20)
        row['summary']['estimate']=15
        self.assertEqual(answer(row,{},'g2',None),15)


class ConditionalQueueTests(unittest.TestCase):
    def setUp(self):
        self.design=dict(gpu9_need=dict(sum_nae_min=.05,sum_serious_fraction_min=.10),
            gpu10_need=dict(invalid_joint_mass_min=.05,category_error_fraction_min=.10),
            gpu11_pilot_pass=dict(sum_error_reduction_min=.10))

    def test_gpu_pilots_require_both_evidence_conditions(self):
        self.assertFalse(needs_gpu9(dict(sum_nae=.10,sum_serious_fraction=.01),self.design))
        self.assertTrue(needs_gpu9(dict(sum_nae=.10,sum_serious_fraction=.15),self.design))
        self.assertFalse(needs_gpu10(dict(invalid_joint_mass=.02,category_error_fraction=.9),self.design))
        self.assertTrue(needs_gpu10(dict(invalid_joint_mass=.20,category_error_fraction=.9),self.design))

    def test_repetition_requires_error_and_answer_improvement_together(self):
        control=dict(sum_nae=.2,serious_errors=10,acceptable_answers=90)
        candidate=dict(sum_nae=.15,serious_errors=11,acceptable_answers=89)
        self.assertFalse(pilot_pass(control,candidate,self.design)['passed'])
        candidate.update(serious_errors=9,acceptable_answers=91)
        self.assertTrue(pilot_pass(control,candidate,self.design)['passed'])


class MatchedGPUObjectiveTests(unittest.TestCase):
    def test_group_sum_objective_has_finite_gradients_and_matching_zero(self):
        import torch
        from scripts.guard_auto_gpu import group_sum_loss
        logits=torch.zeros((4,1),requires_grad=True);loc=torch.zeros((4,1),requires_grad=True)
        logs=torch.full((4,1),-20.,requires_grad=True)
        loss=group_sum_loss((logits,loc,logs),torch.tensor([0,0,1,1]),torch.full((4,),5.),torch.tensor([np.log(5.)]),torch.tensor([.2]))
        loss.backward()
        self.assertLess(float(loss),1e-12)
        self.assertTrue(torch.isfinite(loc.grad).all())

    def test_independent_control_cannot_use_teacher_forced_categories(self):
        import torch
        from app.guard_joint_head import JointOutputHead
        torch.manual_seed(1);h=torch.randn(4,5);p=torch.tensor([0,1,0,1]);d=torch.tensor([0,1,2,0])
        control=JointOutputHead(5,3,2,2,False);joint=JointOutputHead(5,3,2,2,True)
        joint.load_state_dict(copy.deepcopy(control.state_dict()))
        a=control(h,p,d);b=control(h,1-p,(d+1)%3)
        for v,w in zip((a[0],a[1],*a[2]),(b[0],b[1],*b[2])):self.assertTrue(torch.equal(v,w))
        self.assertFalse(torch.equal(joint(h,p,d)[1],joint(h,1-p,d)[1]))


if __name__=='__main__':unittest.main()
