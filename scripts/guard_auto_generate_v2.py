#!/usr/bin/env python3
"""Resume generation using exact adapter replay and audited roundoff checks.

No training or query labels. Original banks and unaffected output fields remain
bitwise unchanged. The original failed generator remains frozen for provenance.
"""
import argparse
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts import guard_auto_generate as original
from scripts.guard_automation_common import OUT,FLAGS,read,write,sha,item
from app.replay_roundoff import check_replay,RELATIVE_BUDGET,ABSOLUTE_BUDGET


class ReplayedJointSampler(original.JointSampler):
    last_instance=None

    def __init__(self,seed):
        super().__init__(seed);self.replay_checks=[];ReplayedJointSampler.last_instance=self

    def draw(self,draw_seed,native):
        import numpy as np
        import pandas as pd
        import torch
        from app.category_output_head import sample_categories
        features=[]
        def capture(module,args,value):features.append(value.detach().clone())
        hook=self.base.model.decoder.base_net.register_forward_hook(capture)
        try:
            records=self.base.sample(draw_seed,len(native['IN_BYTES']))
        finally:hook.remove()
        replayed={col:np.asarray([r[col] for r in records],dtype=np.int64) for col in native}
        checks=check_replay(native,replayed,self.base.pre['embedding_columns'])
        self.replay_checks.append(dict(draw_seed=draw_seed,columns=checks))
        h=torch.cat(features);n=len(native['IN_BYTES']);assert len(h)==n
        result={}
        # Identical head sampling, RNG offsets and batch sizes to frozen v1.
        for arm,head in self.heads.items():
            prng=torch.Generator(device=self.device).manual_seed(draw_seed+3100000)
            drng=torch.Generator(device=self.device).manual_seed(draw_seed+3200000)
            brng=torch.Generator(device=self.device).manual_seed(draw_seed+3300000)
            nrng=np.random.default_rng(draw_seed+3400000);ports=[];protocols=[];residual=[];components=[]
            with torch.inference_mode():
                for start in range(0,n,512):
                    shared=head.shared(h[start:start+512].to(self.device))
                    proto=sample_categories(head.protocol(shared),prng)
                    dst=sample_categories(head.destination(shared,proto),drng)
                    logits,loc,logs=head.byte(shared,proto,dst);comp=sample_categories(logits,brng)
                    row=torch.arange(len(comp),device=self.device)
                    norm=(loc[row,comp].cpu().numpy()+logs[row,comp].exp().cpu().numpy()*nrng.standard_normal(len(comp))).clip(-.99,.99)
                    ports.append(self.dst[dst.cpu().numpy()]);protocols.append(self.proto[proto.cpu().numpy()])
                    components.append(self.components[comp.cpu().numpy()]);residual.append(norm)
            coordinates=pd.DataFrame({'IN_BYTES.normalized':np.concatenate(residual),'IN_BYTES.component':np.concatenate(components)})
            values=np.rint(np.exp(self.gmm.reverse_transform(coordinates)['IN_BYTES'].to_numpy())-1e-6).clip(0)
            if not np.isfinite(values).all() or values.max(initial=0)>np.iinfo(np.int64).max:raise ValueError('Invalid byte range')
            result[arm]={**native,'PROTOCOL':np.concatenate(protocols),'L4_DST_PORT':np.concatenate(ports),'IN_BYTES':values.astype('int64')}
        return result


def main(stage,seed):
    original.JointSampler=ReplayedJointSampler
    original.main(stage,seed)
    if stage==10:
        instance=ReplayedJointSampler.last_instance
        write(OUT/f'stage10/seed{seed}/replay_verification.json',dict(
            generator=item(Path(__file__)),check_implementation=item(ROOT/'app/replay_roundoff.py'),
            absolute_budget=ABSOLUTE_BUDGET,relative_budget=float(RELATIVE_BUDGET),
            checks=instance.replay_checks,unaffected_fields_from_retained_bank=True,
            bitwise_replay_claimed=False,**FLAGS),True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--stage',type=int,choices=(9,10),required=True);p.add_argument('--seed',type=int,choices=(42,43,44),required=True)
    a=p.parse_args();main(a.stage,a.seed)
