"""Portable paired worker: original numerical functions, same remote environment."""
import argparse
import ast
import hashlib
import importlib.metadata
import inspect
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import textwrap
import time
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE/'upstream')]


def checksum(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(2**20),b''):h.update(block)
    return h.hexdigest()


def save(path,value):
    path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_suffix('.json.tmp')
    temp.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n');temp.replace(path)


def change_loss(coefficient):
    from prvtel.models import VAE_corr
    source=textwrap.dedent(inspect.getsource(VAE_corr.VAE.loss));tree=ast.parse(source)
    before=ast.dump(tree,include_attributes=False);changes=[]
    class Change(ast.NodeTransformer):
        def visit_BinOp(self,node):
            self.generic_visit(node)
            if (isinstance(node.op,ast.Mult) and isinstance(node.left,ast.Constant) and node.left.value==10
                    and isinstance(node.right,ast.Name) and node.right.id in ('corr_penalty','cat_corr_penalty')):
                changes.append(node.right.id);node.left.value=coefficient
            return node
    tree=Change().visit(tree);ast.fix_missing_locations(tree)
    if sorted(changes)!=['cat_corr_penalty','corr_penalty']:raise ValueError('Unexpected upstream loss')
    namespace=dict(VAE_corr.VAE.loss.__globals__);exec(compile(tree,'<paired-loss-coefficient>','exec'),namespace)
    VAE_corr.VAE.loss=namespace['loss']
    return dict(coefficient=coefficient,terms=changes,source_ast_sha256=hashlib.sha256(before.encode()).hexdigest(),
                effective_ast_sha256=hashlib.sha256(ast.dump(tree,include_attributes=False).encode()).hexdigest())


def main():
    p=json.loads((HERE/'protocol.json').read_text());parser=argparse.ArgumentParser();parser.add_argument('--id',required=True);args=parser.parse_args()
    job=next(j for j in p['jobs'] if j['id']==args.id)
    for name,expected in p['payload_files'].items():
        if checksum(HERE/name)!=expected:raise ValueError('Remote payload changed: '+name)
    uuid=subprocess.check_output(['nvidia-smi','--id=0','--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
    if uuid!=p['gpu_uuid']:raise RuntimeError('Unexpected remote GPU')
    output=HERE.parent/'out'/job['id']
    if output.exists():raise FileExistsError('Previous remote attempt preserved')
    output.mkdir(parents=True)
    pid=os.getpid();stat=Path(f'/proc/{pid}/stat').read_text();start=stat[stat.rindex(')')+2:].split()[19]
    save(output/'started.json',dict(job=job,pid=pid,proc_start=start,gpu_uuid=uuid,privacy_guarantee_claimed=False))
    began=time.monotonic()
    try:
        import numpy as np
        import torch
        from torch.utils.data import DataLoader,TensorDataset
        from native_runtime import init_model,vae_train_loop
        from prvtel_progress import RunProgress,ProgressLoader
        free,total=torch.cuda.mem_get_info()
        if free<1536*2**20:raise MemoryError('Remote GPU has insufficient free memory')
        torch.cuda.set_per_process_memory_fraction(.75*2**30/total)
        seed=job['seed'];random.seed(seed);np.random.seed(seed);torch.manual_seed(seed);torch.cuda.manual_seed_all(seed);torch.set_num_threads(1)
        values=np.load(HERE/f'inputs/seed{seed}.npz',allow_pickle=False)['values']
        if values.dtype!=np.float32 or values.shape[0]!=100000 or not np.isfinite(values).all():raise ValueError('Paired tensor invalid')
        params=json.loads((HERE/f'inputs/seed{seed}.params.json').read_text())
        proof=change_loss(job['coefficient'])
        model=init_model(**params,device='cuda')
        initial=hashlib.sha256()
        for name,t in model.state_dict().items():initial.update(name.encode());initial.update(t.detach().cpu().numpy().tobytes())
        progress=RunProgress(output,job['epochs']);progress.phase('training')
        loader=DataLoader(TensorDataset(torch.from_numpy(values)),batch_size=128,shuffle=True,drop_last=True,
                          generator=torch.Generator().manual_seed(seed),num_workers=0)
        torch.cuda.reset_peak_memory_stats()
        vae_train_loop(vae=model,dataloader=ProgressLoader(loader,progress),n_epochs=job['epochs'],logging_freq=1,
                       patience=job['epochs']+1,delta=0.,filepath=str(output/'model.pth'))
        state=torch.load(output/'model.pth',map_location='cpu',weights_only=True)
        if not all(torch.isfinite(t).all() for t in state.values()):raise ValueError('Nonfinite checkpoint')
        if progress.data['completed_epochs']!=job['epochs']:raise ValueError('Incomplete training')
        result=dict(status='completed',job=job,seconds=time.monotonic()-began,
            encoded_tensor_sha256=hashlib.sha256(values.tobytes()).hexdigest(),initial_state_sha256=initial.hexdigest(),
            checkpoint_sha256=checksum(output/'model.pth'),torch_peak_allocated_mib=torch.cuda.max_memory_allocated()/2**20,
            loss_proof=proof,environment={n:importlib.metadata.version(n) for n in ('torch','numpy','pandas','scipy','opacus','tqdm')},
            privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
        save(output/'completed.json',result);progress.complete()
    except BaseException as exc:
        save(output/'failed.json',dict(error=repr(exc),privacy_guarantee_claimed=False));raise


if __name__=='__main__':main()
