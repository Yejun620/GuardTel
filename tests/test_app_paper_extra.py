"""The component experiment changes loss coefficients, not architecture or data."""
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(ROOT/'external/PrvTel')]


class ExtraTests(unittest.TestCase):
    def test_only_two_correlation_terms_change_and_weights_stay_fixed(self):
        import torch
        from prvtel.models import VAE_corr
        from scripts.paper_corr_ablation import install_loss_ablation
        model=VAE_corr.VAE(11,5,[3,3],latent_dim=4,hidden_dim=16,device='cpu')
        weights={n:t.clone() for n,t in model.state_dict().items()}
        original=VAE_corr.VAE.loss
        try:
            _,proof=install_loss_ablation()
            self.assertEqual(set(proof['changed_terms']),{'cat_corr_penalty','corr_penalty'})
            self.assertTrue(all(torch.equal(t,model.state_dict()[n]) for n,t in weights.items()))
            x=torch.cat([torch.nn.functional.one_hot(torch.randint(3,(16,)),3).float(),
                         torch.nn.functional.one_hot(torch.randint(3,(16,)),3).float(),torch.randn(16,5)],dim=1)
            xhat,mu,sigma=model(x)
            torch.manual_seed(77);base=original(model,x,xhat,mu,sigma,.01)
            torch.manual_seed(77);off=model.loss(x,xhat,mu,sigma,.01)
            self.assertTrue(torch.allclose(base[2],off[2]))
            self.assertGreaterEqual(float(base[0].detach()),float(off[0].detach()))
            off[0].backward()
            self.assertTrue(all(torch.isfinite(t.grad).all() for t in model.parameters() if t.grad is not None))
        finally:VAE_corr.VAE.loss=original

    def test_independent_interval_certificate(self):
        from scripts.paper_extra_cpu import interval_certified
        self.assertTrue(interval_certified(100,120,110,.5,10))
        self.assertFalse(interval_certified(0,100,50,.5,10))
        self.assertTrue(interval_certified(0,0,0,.5,10))

    def test_leave_capacity_for_primary_tvae_queue(self):
        from scripts.paper_extra_queue import available
        p=dict(scheduling=dict(max_ablation_jobs=2,max_before_tvae_training_completion=1,
              own_exclusive_job_cap=4,shared_own_job_cap=2,min_free_mib=2048))
        s=dict(own_gpu_processes={1:4000,2:5000,3:342},all_gpu_memory={1:4000,2:5000,3:342},free_mib=14000)
        self.assertTrue(available(s,0,p,False));self.assertFalse(available(s,1,p,False))
        self.assertTrue(available(s,1,p,True))


if __name__=='__main__':unittest.main()
