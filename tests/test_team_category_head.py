"""Independent category dimensions and reproducible distribution sampling."""
import unittest
try:
    import torch
    from app.category_output_head import CategoryOutputHead,sample_categories
    HAVE=True
except ImportError:
    HAVE=False


@unittest.skipUnless(HAVE,'torch unavailable')
class CategoryHeadTests(unittest.TestCase):
    def test_category_dimensions_are_independent(self):
        head=CategoryOutputHead(5,7,3);d,p=head(torch.zeros(4,5))
        self.assertEqual(tuple(d.shape),(4,7));self.assertEqual(tuple(p.shape),(4,3))

    def test_sampling_is_reproducible_without_argmax_collapse(self):
        logits=torch.zeros(100,4)
        a=sample_categories(logits,torch.Generator().manual_seed(2))
        b=sample_categories(logits,torch.Generator().manual_seed(2))
        self.assertTrue(torch.equal(a,b));self.assertGreater(len(a.unique()),1)

    def test_category_loss_has_finite_gradients(self):
        head=CategoryOutputHead(5,7,3);d,p=head(torch.randn(4,5))
        value=torch.nn.functional.cross_entropy(d,torch.tensor([0,1,2,3]))+torch.nn.functional.cross_entropy(p,torch.tensor([0,1,2,0]))
        value.backward();self.assertTrue(all(torch.isfinite(parameter.grad).all() for parameter in head.parameters()))

    def test_field_projection_stays_inside_destination_vocabulary(self):
        import numpy as np
        from app.category_output_sampler import nearest_destination
        result=nearest_destination(np.array([[1.,0.],[0.,1.],[-1.,0.]]),np.eye(2),np.array([53,80]))
        self.assertEqual(result.tolist(),[53,80,80])

    def test_field_projection_is_invariant_to_vector_magnitude(self):
        import numpy as np
        from app.category_output_sampler import nearest_destination
        candidates=np.array([[10.,0.],[0.,.1]])
        result=nearest_destination(np.array([[.2,0.],[0.,5.]]),candidates,np.array([53,80]))
        self.assertEqual(result.tolist(),[53,80])


if __name__=='__main__':unittest.main()
