#!/usr/bin/env python3
"""Generate matched retained banks from conditional GPU pilots; no raw records."""
import argparse
import contextlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.guard_automation_common import OUT,FLAGS,read,write,sha,item


def byte_adapter(stage,seed,arm):
    import torch
    d=OUT/f'stage{stage}/seed{seed}';target=d/'adapters'/arm;target.mkdir(parents=True,exist_ok=False)
    config=read(d/'head_config.json');write(target/'head_config.json',config,True)
    states=torch.load(d/'head_weights.pt',map_location='cpu',weights_only=True)
    prior=torch.load(ROOT/f'runs/team_byte_head_2026-11-21/seed{seed}/head_weights.pt',map_location='cpu',weights_only=True)
    torch.save(dict(context=states[arm],unconditional=prior['unconditional']),target/'head_weights.pt')
    write(target/'manifest.json',dict(files={name:dict(sha256=sha(target/name)) for name in ('head_config.json','head_weights.pt')}),True)
    return target


class JointSampler:
    def __init__(self,seed):
        import numpy as np
        import torch
        from app.native_bundle import NativeBundleGenerator
        from app.guard_joint_head import JointOutputHead
        d=OUT/f'stage10/seed{seed}';self.config=read(d/'head_config.json')
        for name,v in read(d/'manifest.json')['files'].items():assert sha(d/name)==v['sha256']
        bundle=ROOT/f'runs/team_seed_stability_2026-11-21/100k/models/seed{seed}'
        with contextlib.redirect_stdout(sys.stderr):self.base=NativeBundleGenerator(bundle,sha(bundle/'manifest.json'))
        assert sha(bundle/'model.pth')==self.config['source_model_sha256']
        self.dst=np.asarray(self.config['destination_vocab']);self.proto=np.asarray(self.config['protocol_vocab'])
        self.components=np.asarray(self.config['component_values'])
        self.gmm=next(t for t in self.base.pre['transforms'] if type(t).__name__=='DaskGMM').gmm_transforms['IN_BYTES']
        self.heads={};states=torch.load(d/'head_weights.pt',map_location='cpu',weights_only=True)
        self.device='cuda' if torch.cuda.is_available() else 'cpu'
        for arm in ('independent','joint'):
            head=JointOutputHead(self.config['feature_dim'],len(self.dst),len(self.proto),len(self.components),arm=='joint').to(self.device)
            head.load_state_dict(states[arm]);head.eval();self.heads[arm]=head

    def draw(self,draw_seed,native):
        import numpy as np
        import pandas as pd
        import torch
        from threadpoolctl import threadpool_limits
        from app.category_output_head import sample_categories
        features=[];encoded=[];n=len(native['IN_BYTES'])
        def capture(module,args,value):features.append(value.detach().clone())
        hook=self.base.model.decoder.base_net.register_forward_hook(capture)
        try:
            with torch.random.fork_rng(devices=[]),torch.inference_mode(),threadpool_limits(limits=1):
                torch.manual_seed(draw_seed)
                for start in range(0,n,512):encoded.append(self.base.model.generate(min(512,n-start)))
        finally:hook.remove()
        frame=pd.DataFrame(torch.cat(encoded).numpy(),columns=self.base.pre['encoded_columns'])
        for transform in reversed(self.base.pre['transforms']):frame=transform.inverse_transform(frame)
        for col in self.base.columns:
            if col not in self.base.pre['embedding_columns']:
                assert np.array_equal(native[col],np.rint(frame[col]).clip(0).to_numpy(dtype='int64')),col
        h=torch.cat(features);result={}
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
    from scripts.guard_auto_boundary import generation_boundary
    attempts=generation_boundary()
    import numpy as np
    import pandas as pd
    import torch
    torch.set_num_threads(2)
    from app.context_byte_correction import ContextByteCorrection
    from app.byte_backoff import ByteBackoff
    from scripts.evaluate_team_byte_head import npz
    d=OUT/f'stage{stage}/seed{seed}';config=read(d/'head_config.json')
    assert read(d/'progress.json')['state']=='completed'
    for name,v in read(d/'manifest.json')['files'].items():assert sha(d/name)==v['sha256']
    source=ROOT/f'runs/team_seed_stability_2026-11-21/100k/seed{seed}';index=read(source/'serving_index.json')
    pool=ROOT/index['pools']['path'];assert sha(pool)==index['pools']['sha256']
    with np.load(pool,allow_pickle=False) as bank:native={c:bank[c].astype('int64') for c in bank.files}
    bundle=ROOT/f'runs/team_seed_stability_2026-11-21/100k/models/seed{seed}'
    arms=config['arms'];arrays={arm:{c:v.copy() for c,v in native.items()} for arm in arms}
    if stage==9:
        correctors={arm:ContextByteCorrection(byte_adapter(stage,seed,arm),bundle) for arm in arms}
        backoff=ByteBackoff(ROOT/f'runs/team_byte_head_2026-11-21/seed{seed}',bundle)
    else:sampler=JointSampler(seed)
    n=index['contract']['per_pool_rows']
    for i,s in enumerate(index['contract']['pool_seeds']):
        sl=slice(i*n,(i+1)*n);block={c:v[sl] for c,v in native.items()}
        if stage==9:
            sampled={}
            for arm,corrector in correctors.items():
                known,_=corrector.apply(block,s);values,_=backoff.apply(block,known,s);sampled[arm]={**block,'IN_BYTES':values}
        else:sampled=sampler.draw(s,block)
        for arm,values in sampled.items():
            for col in arrays[arm]:arrays[arm][col][sl]=values[col]
    for arm,values in arrays.items():
        target=d/'runtime'/arm;target.mkdir(parents=True,exist_ok=False);npz(target/'pools.npz',values)
        old=read(ROOT/f'runs/team_strengthening_2026-11-27/context_backoff/seed{seed}/serving_index.json')
        # Frozen, identical peer references and cutoff for the matched pair.
        write(target/'serving_index.json',dict(old,pools=item(target/'pools.npz')),True)
        preserved=[c for c in native if c not in ('IN_BYTES','L4_DST_PORT','PROTOCOL') or stage==9 and c!='IN_BYTES']
        for c in preserved:assert np.array_equal(native[c],values[c]),c
    assert not attempts
    write(d/'generation.json',dict(source_pool=item(pool),arm_pools={arm:item(d/'runtime'/arm/'pools.npz') for arm in arms},
        unchanged_fields=preserved,matched_peer_references=True,gate_recalibrated=False,forbidden_attempts=attempts,**FLAGS),True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--stage',type=int,choices=(9,10),required=True);p.add_argument('--seed',type=int,choices=(42,43,44),required=True)
    a=p.parse_args();main(a.stage,a.seed)
