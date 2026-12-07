"""Conditional head/control contracts and boundary likelihood stability."""
import unittest
try:
    import torch
    from app.context_byte_head import ContextByteHead,censored_nll,loss
    HAVE=True
except ImportError:
    HAVE=False


@unittest.skipUnless(HAVE,'torch unavailable')
class ContextByteTests(unittest.TestCase):
    def test_matched_control_ignores_category_values(self):
        torch.manual_seed(1);head=ContextByteHead(3,3,2,False)
        a=head(torch.tensor([0]),torch.tensor([0]));b=head(torch.tensor([2]),torch.tensor([1]))
        for x,y in zip(a,b):self.assertTrue(torch.equal(x,y))

    def test_boundary_censoring_has_finite_gradients(self):
        location=torch.tensor([-2.,0.,2.],requires_grad=True);scale=torch.tensor([-.5,-2.,.3],requires_grad=True)
        value=censored_nll(location,scale,torch.tensor([-.99,.1,.99])).sum();value.backward()
        self.assertTrue(torch.isfinite(value));self.assertTrue(torch.isfinite(location.grad).all())
        self.assertTrue(torch.isfinite(scale.grad).all())

    def test_component_training_updates_finite_parameters(self):
        head=ContextByteHead(3,2,4);optimizer=torch.optim.Adam(head.parameters())
        value=loss(head(torch.tensor([0,1]),torch.tensor([0,1])),torch.tensor([1,3]),torch.tensor([-.99,.99]))
        value.backward();optimizer.step()
        self.assertTrue(all(torch.isfinite(p).all() for p in head.parameters()))

    def test_unknown_context_preserves_native_values_without_network_use(self):
        import numpy as np
        from app.context_byte_correction import ContextByteCorrection
        correction=ContextByteCorrection.__new__(ContextByteCorrection)
        correction.dst=np.array([53]);correction.proto=np.array([17])
        source={'L4_DST_PORT':np.array([80,443]),'PROTOCOL':np.array([6,6]),'IN_BYTES':np.array([100,200])}
        result,report=correction.apply(source,1)
        self.assertTrue(np.array_equal(result,source['IN_BYTES']))
        self.assertIsNot(result,source['IN_BYTES']);self.assertEqual(report['corrected_rows'],0)


if __name__=='__main__':unittest.main()
