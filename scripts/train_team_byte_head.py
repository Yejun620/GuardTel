#!/usr/bin/env python3
"""GPU matched conditional/global byte heads. No allocator/group memory cap.

Trains on row-level native codec targets only, never reads query suites or query
truths. Fixed final epoch, identical initialization and batch order for both arms.
"""
import argparse
import copy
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
from app.context_byte_head import ContextByteHead,loss
from scripts.team_scale_postflight import digest,write


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--seed',type=int,required=True)
    p.add_argument('--epochs',type=int,default=30);p.add_argument('--batch-size',type=int,default=1024)
    args=p.parse_args()
    if args.seed not in (42,43,44):raise ValueError('Unrecognized source seed')
    source=ROOT/f'runs/team_scale100k_2026-11-21/native_seed{args.seed}'
    out=ROOT/f'runs/team_byte_head_2026-11-21/seed{args.seed}'
    if out.exists():raise FileExistsError('Existing head run preserved')
    if not torch.cuda.is_available():raise RuntimeError('CUDA unavailable')
    out.mkdir(parents=True);started=time.perf_counter()
    status=dict(pid=os.getpid(),state='running',phase='preparing',epochs=args.epochs,epoch=0,
        gpu_allocator_cap=None,gpu_group_budget=None,final_queries_executed=0)
    def progress(**fields):
        status.update(fields,elapsed_seconds=time.perf_counter()-started,
            peak_gpu_allocated_mib=torch.cuda.max_memory_allocated()/2**20)
        write(out/'progress.json',status)
    try:
        progress();raw=pd.read_csv(source/'reference_input.csv');encoded=pd.read_parquet(source/'training.parquet')
        original=json.loads((source/'summary.json').read_text())
        if digest(source/'reference_input.csv')!=original['training_reference_sha256'] or len(raw)!=100000:
            raise ValueError('Training input mismatch')
        columns=[c for c in encoded if c.startswith('IN_BYTES.component_')]
        destination=np.sort(raw['L4_DST_PORT'].unique());protocol=np.sort(raw['PROTOCOL'].unique())
        d=np.searchsorted(destination,raw['L4_DST_PORT'].to_numpy());pr=np.searchsorted(protocol,raw['PROTOCOL'].to_numpy())
        components=encoded[columns].to_numpy().argmax(axis=1);normal=encoded['IN_BYTES.normalized'].to_numpy(dtype='float32')
        if len(raw)!=len(encoded) or not np.isfinite(normal).all():raise ValueError('Encoded targets invalid')
        config=dict(version='native-context-byte-distribution-v1',seed=args.seed,epochs=args.epochs,batch_size=args.batch_size,
            learning_rate=.001,hidden=128,destination_vocab=destination.tolist(),protocol_vocab=protocol.tolist(),
            component_values=[int(float(c.split('_')[-1])) for c in columns],
            source_model_sha256=digest(source/'model.pth'),source_preprocessors_sha256=digest(source/'preprocessors.pkl'),
            training_input_sha256=digest(source/'reference_input.csv'),training_encoding_sha256=digest(source/'training.parquet'),
            likelihood='component cross entropy plus censored Gaussian residual at native +/-0.99 bounds',
            arms=['context','unconditional'],checkpoint_rule='fixed last epoch',
            matched_initialization=True,matched_batch_order=True,backbone_frozen=True,categories_unchanged=True,
            unknown_context_policy='Keep the original native byte value',
            resource_policy=dict(allocator_cap=None,group_budget=None,concurrency_cap=None),
            privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False,query_oracle_inputs=False,
            code_sha256={name:digest(ROOT/name) for name in ('scripts/train_team_byte_head.py','app/context_byte_head.py')})
        write(out/'head_config.json',config)
        torch.manual_seed(args.seed+9000);torch.cuda.manual_seed_all(args.seed+9000)
        torch.backends.cudnn.benchmark=False;torch.backends.cuda.matmul.allow_tf32=False
        torch.use_deterministic_algorithms(True)
        initial=ContextByteHead(len(destination),len(protocol),len(columns)).state_dict()
        dataset=[torch.as_tensor(a,device='cuda') for a in (d,pr,components,normal)]
        weights={};metrics={}
        for arm in config['arms']:
            head=ContextByteHead(len(destination),len(protocol),len(columns),arm=='context').cuda()
            head.load_state_dict(copy.deepcopy(initial));optimizer=torch.optim.Adam(head.parameters(),lr=.001)
            rng=torch.Generator().manual_seed(args.seed+9001);arm_metrics=[]
            for epoch in range(args.epochs):
                order=torch.randperm(len(raw),generator=rng).cuda();total=0.;seen=0
                for start in range(0,len(raw),args.batch_size):
                    index=order[start:start+args.batch_size];dst,proto,comp,norm=[a[index] for a in dataset]
                    optimizer.zero_grad(set_to_none=True);value=loss(head(dst,proto),comp,norm)
                    if not torch.isfinite(value):raise ValueError('Nonfinite training loss')
                    value.backward();torch.nn.utils.clip_grad_norm_(head.parameters(),5);optimizer.step()
                    total+=float(value.detach())*len(index);seen+=len(index)
                arm_metrics.append(dict(epoch=epoch+1,loss=total/seen))
                progress(phase=arm,epoch=epoch+1,last_loss=total/seen)
                write(out/f'{arm}_metrics.json',arm_metrics)
            weights[arm]={name:value.detach().cpu() for name,value in head.state_dict().items()}
            metrics[arm]=arm_metrics;del head,optimizer
        temporary=out/'head_weights.pt.tmp';torch.save(weights,temporary);temporary.replace(out/'head_weights.pt')
        if digest(source/'model.pth')!=config['source_model_sha256']:raise ValueError('Backbone changed')
        write(out/'manifest.json',dict(files={name:dict(sha256=digest(out/name),bytes=(out/name).stat().st_size)
            for name in ('head_config.json','head_weights.pt')},privacy_guarantee_claimed=False,
            paper_numerical_reproduction_claimed=False))
        progress(state='completed',phase='completed',epoch=args.epochs)
        print(json.dumps(dict(seed=args.seed,state='completed',seconds=time.perf_counter()-started)))
    except BaseException as error:
        progress(state='failed',error=f'{type(error).__name__}: {error}');raise


if __name__=='__main__':main()
