"""Paired PrvTel penalty ablation: same tensors/model, two coefficients 10 -> 0."""
import argparse
import ast
import copy
import hashlib
import inspect
from pathlib import Path
import pickle
import random
import shutil
import sys
import textwrap
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src'),str(ROOT/'external/PrvTel')]
from scripts.paper_extra_common import OUT,DEFS,BASE,BASE_DEFS,SEEDS,FLAGS,read,write,sha,verify


def install_loss_ablation():
    from prvtel.models import VAE_corr
    original=VAE_corr.VAE.loss
    source=textwrap.dedent(inspect.getsource(original));tree=ast.parse(source)
    before=ast.dump(tree,include_attributes=False);changes=[]
    class Coefficients(ast.NodeTransformer):
        def visit_BinOp(self,node):
            self.generic_visit(node)
            if (isinstance(node.op,ast.Mult) and isinstance(node.left,ast.Constant) and node.left.value==10
                    and isinstance(node.right,ast.Name) and node.right.id in ('corr_penalty','cat_corr_penalty')):
                changes.append(node.right.id);node.left.value=0
            return node
    tree=Coefficients().visit(tree);ast.fix_missing_locations(tree)
    if sorted(changes)!=['cat_corr_penalty','corr_penalty']:raise ValueError('Upstream loss AST changed unexpectedly')
    namespace=dict(original.__globals__);exec(compile(tree,'<explicit-correlation-penalty-off>','exec'),namespace)
    VAE_corr.VAE.loss=namespace['loss']
    return original,dict(changed_terms=changes,original_ast_sha256=hashlib.sha256(before.encode()).hexdigest(),
        modified_ast_sha256=hashlib.sha256(ast.dump(tree,include_attributes=False).encode()).hexdigest(),
        source_file_unchanged=True,architecture_unchanged=True,initialization_unchanged=True)


def train(seed,profile=False):
    import numpy as np
    import pandas as pd
    import torch
    from torch.utils.data import DataLoader,TensorDataset
    from threadpoolctl import threadpool_limits
    from scripts.prvtel_progress import RunProgress,ProgressLoader
    from prvtel.ml.training import init_model,vae_train_loop
    from app.native_bundle import NativeBundleGenerator
    from app.paper_stats import COLUMNS
    p=read(DEFS/'protocol.json');verify(p)
    label='profile' if profile else f'seed{seed}'
    root=OUT/'correlation'/label
    if root.exists():raise FileExistsError('Prior ablation output preserved')
    root.mkdir(parents=True);start=time.monotonic();epochs=p['profile_epochs'] if profile else p['epochs']
    progress=RunProgress(root,epochs)
    source=ROOT/p['sources'][str(seed)]['training'];bundle=ROOT/p['sources'][str(seed)]['bundle']
    if sha(source/'training.parquet')!=p['sources'][str(seed)]['encoded_sha256']:raise ValueError('Encoded training input changed')
    if sha(source/'preprocessors.pkl')!=p['sources'][str(seed)]['preprocessor_sha256']:raise ValueError('Preprocessor changed')
    values=pd.read_parquet(source/'training.parquet').to_numpy(dtype='float32')
    if values.shape[0]!=100000 or not np.isfinite(values).all():raise ValueError('Invalid paired input')
    files=read(bundle/'manifest.json')['files']
    for name in files:
        if name not in ('model.pth','resolved_config.json'):shutil.copyfile(bundle/name,root/name)
    config=read(bundle/'resolved_config.json')
    config['ablation']=dict(correlation_coefficients=0,source='Exact encoded data, initialization and optimizer recipe from paired baseline',seed=seed)
    write(root/'resolved_config.json',config)
    random.seed(seed);np.random.seed(seed);torch.manual_seed(seed);torch.cuda.manual_seed_all(seed);torch.set_num_threads(1)
    if not torch.cuda.is_available():raise RuntimeError('CUDA unavailable')
    free,total=torch.cuda.mem_get_info();torch.cuda.set_per_process_memory_fraction(.5*2**30/total)
    if free<1536*2**20:raise MemoryError('Shared GPU headroom insufficient')
    _,proof=install_loss_ablation();write(root/'loss_ablation.json',proof)
    with (root/'model_init_params.pkl').open('rb') as stream:params=pickle.load(stream)
    model=init_model(**params,device='cuda')
    h=hashlib.sha256()
    for name,tensor in model.state_dict().items():h.update(name.encode());h.update(tensor.detach().cpu().numpy().tobytes())
    initial_sha=h.hexdigest()
    loader=DataLoader(TensorDataset(torch.from_numpy(values)),batch_size=128,shuffle=True,
                      drop_last=True,generator=torch.Generator().manual_seed(seed),num_workers=0)
    progress.phase('training');torch.cuda.reset_peak_memory_stats()
    with threadpool_limits(limits=1):
        vae_train_loop(vae=model,dataloader=ProgressLoader(loader,progress),n_epochs=epochs,
                       logging_freq=1,patience=epochs+1,delta=0.,filepath=str(root/'model.pth'))
    if progress.data['completed_epochs']!=epochs:raise ValueError('Training incomplete')
    torch_peak=torch.cuda.max_memory_allocated()/2**20
    del model;torch.cuda.empty_cache()
    output_names=list(files)+['loss_ablation.json']
    manifest=dict(artifact_version=f'correlation_penalty_off_seed{seed}',
        archive_sha256=read(BASE_DEFS/'protocol.json')['archive']['sha256'],**FLAGS,
        files={n:dict(sha256=sha(root/n),bytes=(root/n).stat().st_size) for n in output_names})
    write(root/'manifest.json',manifest,exclusive=True)
    progress.phase('generation_cpu');arrays=[];generation_error=None
    try:
        generator=NativeBundleGenerator(root,sha(root/'manifest.json'))
        for batch in range(1 if profile else 5):
            rows=generator.sample(202612020+seed*10+batch,2000 if profile else 20000)
            array=np.asarray([[r[c] for c in COLUMNS] for r in rows],np.int64)
            if np.any(array<0):raise ValueError('Generated int64 overflow/negative value')
            arrays.append(array)
        np.savez_compressed(root/'bank.npz',values=np.concatenate(arrays))
    except Exception as exc:generation_error=repr(exc)
    result=dict(status='completed',seed=seed,profile=profile,epochs=epochs,
        encoded_input_sha256=p['sources'][str(seed)]['encoded_sha256'],
        encoded_tensor_sha256=hashlib.sha256(values.tobytes()).hexdigest(),
        preprocessor_sha256=sha(root/'preprocessors.pkl'),initial_state_sha256=initial_sha,
        generation_status='failed' if generation_error else 'passed',generation_error=generation_error,
        generated_rows=0 if generation_error else sum(len(a) for a in arrays),
        bank_sha256=None if generation_error else sha(root/'bank.npz'),
        torch_peak_allocated_mib=torch_peak,total_seconds=time.monotonic()-start,loss_proof=proof,**FLAGS)
    write(root/'completed.json',result,exclusive=True);progress.complete();return result


def evaluate():
    import numpy as np
    import pandas as pd
    from app.paper_stats import COLUMNS
    from scripts.paper_upstream import evaluator
    from scripts.paper_evaluate import finite,automatic_bins_safe
    from scripts.paper_baselines import source
    p=read(BASE_DEFS/'protocol.json');raw=source(p);upstream=evaluator();results=[]
    for seed in SEEDS:
        completed=read(OUT/f'correlation/seed{seed}/completed.json')
        if completed['generation_status']!='passed':
            results.append(dict(seed=seed,available=False,reason=completed['generation_error']));continue
        path=OUT/f'correlation/seed{seed}/bank.npz'
        if sha(path)!=completed['bank_sha256']:raise ValueError('Ablation bank changed')
        generated=pd.DataFrame(np.load(path,allow_pickle=False)['values'],columns=COLUMNS)
        if len(generated)!=len(raw):raise ValueError('Unequal fidelity row budget')
        safe=[c for c in COLUMNS if all(x[c].nunique()<=10 or automatic_bins_safe(x[c].to_numpy()) for x in (raw,generated))]
        entropy=upstream.calculate_entropy_difference(raw[safe],generated[safe]) if safe else pd.Series(dtype=float)
        results.append(finite(dict(method='PrvTel correlation-penalty OFF',seed=seed,available=True,
            upstream_entropy=entropy.to_dict(),entropy_unavailable=[c for c in COLUMNS if c not in safe],
            upstream_ks=upstream.calculate_ks_test(raw,generated).to_dict(),
            upstream_mean_cdf_distance=upstream.calculate_mean_quantile_error(raw,generated).to_dict(),
            upstream_cross_dim=upstream.calculate_cross_dim_metrics(raw,generated).to_dict())))
    baseline=[r for r in read(BASE/'evaluation/official_fidelity.json')['results'] if r['method']=='native' and r['seed'] in SEEDS]
    write(OUT/'correlation/results.json',dict(status='completed',ablation=results,matched_baseline=baseline,
        interpretation='Supplemental component study; does not re-evaluate the primary gate or establish fresh final performance.',**FLAGS),exclusive=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--seed',type=int);p.add_argument('--profile',action='store_true');p.add_argument('--evaluate',action='store_true')
    args=p.parse_args()
    if args.evaluate:evaluate()
    else:train(args.seed,args.profile)
