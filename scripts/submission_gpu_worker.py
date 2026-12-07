"""Portable bounded GPU worker for the registered submission experiments."""
import argparse
import ast
import copy
import hashlib
import importlib.metadata
import inspect
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import textwrap
import time
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE/'upstream')]
from remote_base import checksum,save


def loss_coefficients(continuous,categorical):
    from prvtel.models import VAE_corr
    original=VAE_corr.VAE.loss
    tree=ast.parse(textwrap.dedent(inspect.getsource(original)));before=ast.dump(tree,include_attributes=False);changed=[]
    class Replace(ast.NodeTransformer):
        def visit_BinOp(self,node):
            self.generic_visit(node)
            if (isinstance(node.op,ast.Mult) and isinstance(node.left,ast.Constant) and node.left.value==10
                    and isinstance(node.right,ast.Name) and node.right.id in ('corr_penalty','cat_corr_penalty')):
                changed.append(node.right.id);node.left.value=continuous if node.right.id=='corr_penalty' else categorical
            return node
    tree=Replace().visit(tree);ast.fix_missing_locations(tree)
    if sorted(changed)!=['cat_corr_penalty','corr_penalty']:raise ValueError('Unexpected original loss')
    namespace=dict(original.__globals__);exec(compile(tree,'<registered-loss-components>','exec'),namespace)
    VAE_corr.VAE.loss=namespace['loss']
    return dict(continuous=continuous,categorical=categorical,source_ast_sha256=hashlib.sha256(before.encode()).hexdigest(),
                effective_ast_sha256=hashlib.sha256(ast.dump(tree,include_attributes=False).encode()).hexdigest())


def ctgan(job,p,output):
    import numpy as np
    import pandas as pd
    import torch
    from sdv.metadata import SingleTableMetadata
    from sdv.single_table import CTGANSynthesizer
    from rdt.transformers import UniformEncoder
    archive=Path(p['archive']['absolute_path'])
    if checksum(archive)!=p['archive']['sha256']:raise ValueError('CTGAN source changed')
    frame=pd.read_csv(archive);metadata=SingleTableMetadata();metadata.detect_from_dataframe(frame)
    if metadata.primary_key is not None:metadata.remove_primary_key()
    columns=list(frame.columns)
    for c in columns:metadata.update_column(column_name=c,sdtype='categorical' if c in ('L4_SRC_PORT','L4_DST_PORT','PROTOCOL') else 'numerical')
    synth=CTGANSynthesizer(metadata,epochs=job['epochs'],verbose=True,cuda=True,batch_size=500,
        embedding_dim=128,generator_dim=(256,256),discriminator_dim=(256,256),pac=10,
        enforce_min_max_values=True,enforce_rounding=True)
    synth.auto_assign_transformers(frame)
    synth.update_transformers({c:UniformEncoder() for c in ('L4_SRC_PORT','L4_DST_PORT')})
    processed=synth.preprocess(frame)
    detector=synth._fit.__globals__['detect_discrete_columns']
    discrete=detector(synth.metadata,processed,synth._data_processor._hyper_transformer.field_transformers)
    if any(c in discrete for c in ('L4_SRC_PORT','L4_DST_PORT')):raise ValueError('Port one-hot dimensionality hazard')
    projected=sum(processed[c].nunique() if c in discrete else 11 for c in processed)
    if projected>2048:raise MemoryError('Unexpected transformed width')
    save(output/'progress.json',dict(phase='ctgan_training',epochs=job['epochs'],projected_width=int(projected),pid=os.getpid()))
    synth.fit_processed_data(processed)
    losses=synth.get_loss_values()
    if losses['Epoch'].nunique()!=job['epochs']:raise ValueError('Incomplete CTGAN fit')
    numeric=losses.select_dtypes(include='number').to_numpy()
    if not np.isfinite(numeric).all():raise ValueError('Nonfinite CTGAN losses')
    losses.to_csv(output/'losses.csv',index=False)
    peak=torch.cuda.max_memory_allocated()/2**20
    synth._model.set_device('cpu');torch.cuda.empty_cache();synth.save(filepath=str(output/'model.pkl'))
    metadata.save_to_json(filepath=str(output/'metadata.json'))
    arrays=[]
    for b in range(1 if job['profile'] else 5):
        synth._set_random_state(202612020+job['seed']*10+b)
        sample=synth.sample(num_rows=200 if job['profile'] else 20000)
        values=sample[columns].to_numpy(dtype=float)
        if not np.isfinite(values).all() or np.any(values<0) or np.any(values>=2**63):raise ValueError('Invalid CTGAN generated values')
        arrays.append(np.rint(values).astype('int64'))
    np.savez_compressed(output/'bank.npz',values=np.concatenate(arrays))
    return dict(checkpoint_sha256=checksum(output/'model.pkl'),bank_sha256=checksum(output/'bank.npz'),
                generated_rows=sum(len(a) for a in arrays),torch_peak_allocated_mib=peak,projected_width=int(projected))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--id',required=True);args=parser.parse_args()
    p=json.loads((HERE/'protocol.json').read_text());job=next(j for j in p['jobs'] if j['id']==args.id)
    for name,expected in p['payload_files'].items():
        if checksum(HERE/name)!=expected:raise ValueError('Payload changed: '+name)
    if p['platform']=='local':
        sys.path.insert(0,'/home/yjlee/Main/Research/scheduling')
        from gpu_admission import wait_for_slot
        wait_for_slot(budget_mib=job['expected_gpu_mib'])
    uuid=subprocess.check_output(['nvidia-smi','--id=0','--query-gpu=uuid','--format=csv,noheader'],text=True).strip()
    if uuid!=p['gpu_uuid']:raise RuntimeError('GPU UUID mismatch')
    output=HERE.parent/'out'/job['id']
    if output.exists():raise FileExistsError('Previous worker output preserved')
    output.mkdir(parents=True);pid=os.getpid();stat=Path(f'/proc/{pid}/stat').read_text();start=stat[stat.rindex(')')+2:].split()[19]
    save(output/'started.json',dict(job=job,pid=pid,proc_start=start,gpu_uuid=uuid,utc=time.time()))
    began=time.monotonic()
    try:
        import numpy as np
        import torch
        random.seed(job['seed']);np.random.seed(job['seed']);torch.manual_seed(job['seed']);torch.cuda.manual_seed_all(job['seed']);torch.set_num_threads(1)
        free,total=torch.cuda.mem_get_info()
        if free<job['expected_gpu_mib']*2**20+512*2**20:raise MemoryError('GPU reserve unavailable')
        allocation=3072 if job['family']=='ctgan' else 768
        torch.cuda.set_per_process_memory_fraction(allocation*2**20/total);torch.cuda.reset_peak_memory_stats()
        if job['family']=='ctgan':result=ctgan(job,p,output)
        else:
            from torch.utils.data import DataLoader,TensorDataset
            import native_runtime as runtime
            from prvtel_progress import RunProgress,ProgressLoader
            values=np.load(HERE/f"inputs/seed{job['seed']}.npz",allow_pickle=False)['values']
            params=json.loads((HERE/f"inputs/seed{job['seed']}.params.json").read_text())
            params['config']['type']=job.get('model_type','vae_corr')
            params['config']['model_kwargs']['hidden_dim']=job.get('hidden_dim',512)
            proof=loss_coefficients(job.get('continuous',10),job.get('categorical',10)) if params['config']['type']=='vae_corr' else dict(type='unmodified_diagonal_vae')
            model=runtime.init_model(**params,device='cuda');initial=hashlib.sha256()
            for name,t in model.state_dict().items():initial.update(name.encode());initial.update(t.detach().cpu().numpy().tobytes())
            save(output/'model_params.json',params)
            old_log=runtime._log_metrics
            def log_and_snapshot(logger,epoch,metrics,is_graph):
                old_log(logger,epoch,metrics,is_graph)
                if epoch+1 in job.get('snapshots',[]):shutil.copyfile(output/'model.pth',output/f'checkpoint_epoch{epoch+1}.pth')
            runtime._log_metrics=log_and_snapshot
            progress=RunProgress(output,job['epochs']);progress.phase('training')
            loader=DataLoader(TensorDataset(torch.from_numpy(values)),batch_size=128,shuffle=True,drop_last=True,
                              generator=torch.Generator().manual_seed(job['seed']),num_workers=0)
            runtime.vae_train_loop(vae=model,dataloader=ProgressLoader(loader,progress),n_epochs=job['epochs'],logging_freq=1,
                patience=job['epochs']+1,delta=0.,filepath=str(output/'model.pth'))
            weights=torch.load(output/'model.pth',map_location='cpu',weights_only=True)
            if not all(torch.isfinite(t).all() for t in weights.values()):raise ValueError('Nonfinite checkpoint')
            if progress.data['completed_epochs']!=job['epochs']:raise ValueError('Incomplete training')
            result=dict(checkpoint_sha256=checksum(output/'model.pth'),torch_peak_allocated_mib=torch.cuda.max_memory_allocated()/2**20,
                initial_state_sha256=initial.hexdigest(),encoded_tensor_sha256=hashlib.sha256(values.tobytes()).hexdigest(),loss_proof=proof,
                snapshots={str(e):checksum(output/f'checkpoint_epoch{e}.pth') for e in job.get('snapshots',[])})
            progress.complete()
        result.update(status='completed',job=job,seconds=time.monotonic()-began,
            environment={n:importlib.metadata.version(n) for n in ('torch','numpy','pandas')},
            privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
        save(output/'completed.json',result)
    except BaseException as exc:save(output/'failed.json',dict(error=repr(exc),job=job));raise


if __name__=='__main__':main()
