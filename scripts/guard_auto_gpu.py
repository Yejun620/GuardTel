#!/usr/bin/env python3
"""Conditional GPU pilots with matched controls; training reads no query labels."""
import argparse
import contextlib
import copy
import json
import os
from pathlib import Path
import pickle
import sys
import time
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG',':4096:8')
from scripts.guard_automation_common import OUT,FLAGS,read,write,sha,item


def trained_path(stage,seed):return OUT/f'stage{stage}/seed{seed}'


def gpu_ready():
    import torch
    if not torch.cuda.is_available():raise RuntimeError('CUDA driver unavailable in this execution context')
    free,total=torch.cuda.mem_get_info()
    if free<1024**3:raise RuntimeError('Less than1GiB startup room on shared GPU; preserve other workloads')
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.benchmark=False
    torch.use_deterministic_algorithms(True)


def group_sum_loss(output,group,truth,means,stds):
    import numpy as np
    import torch
    # Fixed quadrature integrates the same clipped residual distribution used in serving.
    nodes,weights=np.polynomial.hermite.hermgauss(16)
    node=torch.as_tensor(nodes,device=truth.device,dtype=torch.float64)
    weight=torch.as_tensor(weights/np.sqrt(np.pi),device=truth.device,dtype=torch.float64)
    logits,loc,logs=output
    normal=(loc.double()[...,None]+logs.double().exp()[...,None]*np.sqrt(2)*node).clamp(-.99,.99)
    expected=((normal*4*stds[None,:,None]+means[None,:,None]).exp()*weight).sum(-1)
    predicted=(logits.double().softmax(-1)*expected).sum(-1)
    ids,inverse=torch.unique(group,return_inverse=True)
    membership=torch.nn.functional.one_hot(inverse,num_classes=len(ids)).double().T
    p=membership@predicted;t=membership@truth.double();n=membership.sum(1)
    return ((p.log1p()-t.log1p()).square()*n/n.sum()).sum()


def train(stage,seed):
    import numpy as np
    import pandas as pd
    import torch
    from app.context_byte_head import ContextByteHead,loss
    from app.guard_joint_head import JointOutputHead,joint_loss
    from app.native_bundle import NativeBundleGenerator
    gpu_ready();torch.set_num_threads(2)
    d=trained_path(stage,seed);d.mkdir(parents=True,exist_ok=False);started=time.perf_counter()
    progress=dict(state='running',pid=os.getpid(),stage=stage,seed=seed,epoch=0,epochs=30,allocator_cap=None,**FLAGS)
    def update(**extra):
        progress.update(extra,elapsed_seconds=time.perf_counter()-started,peak_gpu_allocated_mib=torch.cuda.max_memory_allocated()/2**20)
        write(d/'progress.json',progress)
    try:
        update(phase='inputs')
        source=ROOT/f'runs/team_scale100k_2026-11-21/native_seed{seed}'
        bundle=ROOT/f'runs/team_seed_stability_2026-11-21/100k/models/seed{seed}'
        raw=pd.read_csv(source/'reference_input.csv');encoded=pd.read_parquet(source/'training.parquet')
        original=read(source/'summary.json');assert sha(source/'reference_input.csv')==original['training_reference_sha256']
        assert len(raw)==len(encoded)==100000
        oldhead=ROOT/f'runs/team_byte_head_2026-11-21/seed{seed}';config=read(oldhead/'head_config.json')
        dst=np.asarray(config['destination_vocab']);proto=np.asarray(config['protocol_vocab'])
        di=np.searchsorted(dst,raw['L4_DST_PORT']);pi=np.searchsorted(proto,raw['PROTOCOL'])
        cols=[c for c in encoded if c.startswith('IN_BYTES.component_')]
        components=encoded[cols].to_numpy().argmax(1);normal=encoded['IN_BYTES.normalized'].to_numpy(dtype='float32')
        torch.manual_seed(seed+29000);torch.cuda.manual_seed_all(seed+29000)
        if stage==9:
            head=ContextByteHead(len(dst),len(proto),len(cols));initial=torch.load(oldhead/'head_weights.pt',map_location='cpu',weights_only=True)['context']
            sys.path.insert(0,str(ROOT/'external/PrvTel'))
            with (bundle/'preprocessors.pkl').open('rb') as stream:pre=pickle.load(stream)
            gmm=next(t for t in pre['transforms'] if type(t).__name__=='DaskGMM').gmm_transforms['IN_BYTES']
            means=gmm._bgm_transformer.means_.reshape(-1)[gmm.valid_component_indicator]
            stds=np.sqrt(gmm._bgm_transformer.covariances_.reshape(-1))[gmm.valid_component_indicator]
            values=np.asarray(config['component_values']);means=torch.as_tensor(means[values],device='cuda',dtype=torch.float64)
            stds=torch.as_tensor(stds[values],device='cuda',dtype=torch.float64)
            group=pi*len(dst)+di
            data=[torch.as_tensor(x,device='cuda') for x in (di,pi,components,normal,group,raw['IN_BYTES'].to_numpy(dtype='float32'))]
            arms=('continued_nll','sum_aware');lr=.0001;batch_size=1024
        else:
            with contextlib.redirect_stdout(sys.stderr):generator=NativeBundleGenerator(bundle,sha(bundle/'manifest.json'))
            model=generator.model.cuda();model.device='cuda';model.eval();model.requires_grad_(False)
            x=torch.from_numpy(encoded.to_numpy(dtype='float32'));parts=[]
            noise=torch.Generator(device='cuda').manual_seed(seed+24000)
            with torch.inference_mode():
                for draw in range(2):
                    for start in range(0,len(x),1024):
                        mean,logs=model.encoder(x[start:start+1024].cuda())
                        z=mean+logs.exp()*torch.randn(mean.shape,device='cuda',generator=noise)
                        parts.append(model.decoder.base_net(z).cpu())
            h=torch.cat(parts).clone();del parts,generator,model
            data=[h.cuda(),*[torch.as_tensor(np.tile(v,2),device='cuda') for v in (pi,di,components,normal)]]
            torch.manual_seed(seed+29000);torch.cuda.manual_seed_all(seed+29000)
            head=JointOutputHead(h.shape[1],len(dst),len(proto),len(cols));initial=copy.deepcopy(head.state_dict())
            config=dict(config,feature_dim=h.shape[1],posterior_draws=2)
            arms=('independent','joint');lr=.001;batch_size=512
        config=dict(config,version=f'guard-auto-stage{stage}-v1',seed=seed,epochs=30,arms=arms,learning_rate=lr,
            batch_size=batch_size,checkpoint_rule='fixed last epoch',matched_initialization=True,matched_batch_order=True,
            source_model_sha256=sha(bundle/'model.pth'),source_preprocessors_sha256=sha(bundle/'preprocessors.pkl'),
            training_input=item(source/'reference_input.csv'),training_encoded=item(source/'training.parquet'),
            group_sum_weight=.1 if stage==9 else None,query_labels_used_in_training=False,
            code={name:sha(ROOT/name) for name in ('scripts/guard_auto_gpu.py','app/guard_joint_head.py')},**FLAGS)
        write(d/'head_config.json',config,True);weights={}
        for arm in arms:
            if stage==9:head=ContextByteHead(len(dst),len(proto),len(cols))
            else:head=JointOutputHead(config['feature_dim'],len(dst),len(proto),len(cols),arm=='joint')
            head.load_state_dict(copy.deepcopy(initial));head=head.cuda();head.train()
            optimizer=torch.optim.Adam(head.parameters(),lr=lr);rng=torch.Generator().manual_seed(seed+29001);history=[]
            for epoch in range(30):
                order=torch.randperm(len(data[0]),generator=rng).cuda();total=0.;seen=0
                for start in range(0,len(order),batch_size):
                    ids=order[start:start+batch_size];batch=[x[ids] for x in data];optimizer.zero_grad(set_to_none=True)
                    if stage==9:
                        di_,pi_,co,no,gr,by=batch;output=head(di_,pi_);value=loss(output,co,no)
                        if arm=='sum_aware':value=value+.1*group_sum_loss(output,gr,by,means,stds)
                    else:
                        h,pi_,di_,co,no=batch;value=joint_loss(head(h,pi_,di_),pi_,di_,co,no)
                    if not torch.isfinite(value):raise ValueError('Nonfinite training objective')
                    value.backward();torch.nn.utils.clip_grad_norm_(head.parameters(),5);optimizer.step()
                    total+=float(value.detach())*len(ids);seen+=len(ids)
                history.append(dict(epoch=epoch+1,loss=total/seen));write(d/(arm+'_metrics.json'),history)
                update(phase=arm,epoch=epoch+1,last_loss=total/seen)
            weights[arm]={k:v.detach().cpu() for k,v in head.state_dict().items()};del head,optimizer
        torch.save(weights,d/'head_weights.pt')
        write(d/'manifest.json',dict(files={n:dict(sha256=sha(d/n),bytes=(d/n).stat().st_size) for n in ('head_config.json','head_weights.pt')},**FLAGS),True)
        update(state='completed',phase='completed')
    except BaseException as e:update(state='failed',error=f'{type(e).__name__}: {e}');raise


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--stage',type=int,choices=(9,10),required=True);p.add_argument('--seed',type=int,choices=(42,43,44),required=True)
    a=p.parse_args();train(a.stage,a.seed)
