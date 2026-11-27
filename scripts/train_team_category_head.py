#!/usr/bin/env python3
"""GPU categorical output repair. Only training rows; frozen native VAE.

No query definitions/truths, no final reads, no allocator/group/concurrency cap.
Two posterior feature draws per row; fixed last epoch, cross entropy labels.
"""
import argparse
import contextlib
import json
import os
from pathlib import Path
import sys
import time

os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG',':4096:8')
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import numpy as np
import pandas as pd
import torch
from app.native_bundle import NativeBundleGenerator
from app.category_output_head import CategoryOutputHead
from scripts.team_scale_postflight import digest,write


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seed',type=int,required=True)
    p.add_argument('--epochs',type=int,default=30);p.add_argument('--batch-size',type=int,default=512);args=p.parse_args()
    if args.seed not in (42,43,44):raise ValueError('Unknown source seed')
    out=ROOT/f'runs/team_category_head_2026-11-21/seed{args.seed}'
    if out.exists():raise FileExistsError('Existing category run preserved')
    if not torch.cuda.is_available():raise RuntimeError('CUDA unavailable')
    out.mkdir(parents=True);started=time.perf_counter()
    status=dict(pid=os.getpid(),state='running',phase='features',epoch=0,epochs=args.epochs,
        gpu_allocator_cap=None,gpu_group_budget=None,final_queries_executed=0)
    def update(**values):
        status.update(values,elapsed_seconds=time.perf_counter()-started,
            peak_gpu_allocated_mib=torch.cuda.max_memory_allocated()/2**20);write(out/'progress.json',status)
    try:
        update();source=ROOT/f'runs/team_scale100k_2026-11-21/native_seed{args.seed}'
        bundle=ROOT/f'runs/team_seed_stability_2026-11-21/100k/models/seed{args.seed}'
        with contextlib.redirect_stdout(sys.stderr):generator=NativeBundleGenerator(bundle,digest(bundle/'manifest.json'))
        model=generator.model.cuda();model.device='cuda';model.eval();model.requires_grad_(False)
        raw=pd.read_csv(source/'reference_input.csv');encoded=pd.read_parquet(source/'training.parquet')
        original=json.loads((source/'summary.json').read_text())
        if len(raw)!=100000 or len(raw)!=len(encoded) or digest(source/'reference_input.csv')!=original['training_reference_sha256']:
            raise ValueError('Native training input mismatch')
        d_vocab,d=np.unique(raw['L4_DST_PORT'].to_numpy(),return_inverse=True)
        p_vocab,pr=np.unique(raw['PROTOCOL'].to_numpy(),return_inverse=True)
        x=torch.from_numpy(encoded.to_numpy(dtype='float32'))
        noise=torch.Generator(device='cuda').manual_seed(args.seed+14000)
        parts=[]
        with torch.inference_mode():
            for draw in range(2):
                for start in range(0,len(x),1024):
                    batch=x[start:start+1024].cuda();mean,logsd=model.encoder(batch)
                    z=mean+logsd.exp()*torch.randn(mean.shape,device='cuda',generator=noise)
                    parts.append(model.decoder.base_net(z).cpu())
        features=torch.cat(parts).clone().cuda();del parts
        destination=torch.from_numpy(np.tile(d,2)).cuda();protocol=torch.from_numpy(np.tile(pr,2)).cuda()
        if not torch.isfinite(features).all():raise ValueError('Nonfinite frozen features')
        config=dict(version='native-category-output-v1',seed=args.seed,epochs=args.epochs,batch_size=args.batch_size,
            learning_rate=.001,hidden=128,feature_dim=features.shape[1],posterior_draws=2,
            feature_source='frozen decoder.base_net(encoder posterior sample)',
            destination_vocab=d_vocab.tolist(),protocol_vocab=p_vocab.tolist(),
            inference='categorical sampling, explicit RNG streams; no argmax selection',
            checkpoint_rule='fixed last epoch',backbone_frozen=True,
            source_model_sha256=digest(source/'model.pth'),source_preprocessors_sha256=digest(source/'preprocessors.pkl'),
            training_encoding_sha256=digest(source/'training.parquet'),training_input_sha256=digest(source/'reference_input.csv'),
            resource_policy=dict(allocator_cap=None,group_budget=None,concurrency_cap=None),
            privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False,query_oracle_inputs=False,
            code_sha256={name:digest(ROOT/name) for name in ('scripts/train_team_category_head.py','app/category_output_head.py')})
        write(out/'head_config.json',config)
        torch.manual_seed(args.seed+15000);torch.cuda.manual_seed_all(args.seed+15000)
        torch.backends.cuda.matmul.allow_tf32=False;torch.use_deterministic_algorithms(True)
        head=CategoryOutputHead(features.shape[1],len(d_vocab),len(p_vocab)).cuda()
        optimizer=torch.optim.Adam(head.parameters(),lr=.001);rng=torch.Generator().manual_seed(args.seed+15001)
        metrics=[]
        for epoch in range(args.epochs):
            order=torch.randperm(len(features),generator=rng).cuda();total=0.;seen=0
            for start in range(0,len(features),args.batch_size):
                index=order[start:start+args.batch_size];optimizer.zero_grad(set_to_none=True)
                dst_logits,proto_logits=head(features[index])
                value=torch.nn.functional.cross_entropy(dst_logits,destination[index])+torch.nn.functional.cross_entropy(proto_logits,protocol[index])
                if not torch.isfinite(value):raise ValueError('Nonfinite category loss')
                value.backward();torch.nn.utils.clip_grad_norm_(head.parameters(),5);optimizer.step()
                total+=float(value.detach())*len(index);seen+=len(index)
            metrics.append(dict(epoch=epoch+1,loss=total/seen));write(out/'metrics.json',metrics)
            update(phase='training',epoch=epoch+1,last_loss=total/seen)
        temporary=out/'head_weights.pt.tmp';torch.save({k:v.detach().cpu() for k,v in head.state_dict().items()},temporary);temporary.replace(out/'head_weights.pt')
        if digest(source/'model.pth')!=config['source_model_sha256']:raise ValueError('Frozen backbone changed')
        write(out/'manifest.json',dict(files={name:dict(sha256=digest(out/name),bytes=(out/name).stat().st_size)
            for name in ('head_config.json','head_weights.pt')},privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False))
        update(state='completed',phase='completed',epoch=args.epochs)
    except BaseException as error:update(state='failed',error=f'{type(error).__name__}: {error}');raise


if __name__=='__main__':main()
