"""Pinned SDV TVAE training; UniformEncoder ports avoid a 72k-wide one-hot."""
import argparse
import os
from pathlib import Path
import random
import resource
import sys
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import FLAGS,read,write,sha,now
from scripts.paper_tvae_common import OUT,DEFS


def make_synth(frame,epochs,gpu=True):
    from sdv.metadata import SingleTableMetadata
    from sdv.single_table import TVAESynthesizer
    from rdt.transformers import UniformEncoder
    from app.paper_stats import COLUMNS
    metadata=SingleTableMetadata();metadata.detect_from_dataframe(frame)
    if metadata.primary_key is not None:metadata.remove_primary_key()
    for c in COLUMNS:
        metadata.update_column(column_name=c,sdtype='categorical' if c in COLUMNS[:3] else 'numerical')
    metadata.validate();metadata.validate_data(frame)
    synth=TVAESynthesizer(metadata,epochs=epochs,verbose=True,cuda=gpu,
        embedding_dim=128,compress_dims=(128,128),decompress_dims=(128,128),
        l2scale=1e-5,batch_size=500,loss_factor=2,
        enforce_min_max_values=True,enforce_rounding=True)
    synth.auto_assign_transformers(frame)
    synth.update_transformers({'L4_SRC_PORT':UniformEncoder(), 'L4_DST_PORT':UniformEncoder()})
    return synth,metadata


def run(seed,profile=False):
    import numpy as np
    import pandas as pd
    import torch
    from app.paper_stats import COLUMNS
    from scripts.paper_baselines import source
    from scripts.paper_tvae_common import verify
    p=read(DEFS/'protocol.json');verify(p)
    label='profile' if profile else f'seed{seed}'
    target=OUT/'models'/label
    if target.exists():raise FileExistsError('Preserve incomplete or completed training output: '+str(target))
    target.mkdir(parents=True)
    began=time.monotonic()
    def state(phase,**kwargs):
        write(target/'progress.json',dict(phase=phase,pid=os.getpid(),seed=seed,
              updated_utc=now(),elapsed_seconds=time.monotonic()-began,**kwargs))
    state('preprocessing')
    np.random.seed(seed);random.seed(seed);torch.manual_seed(seed);torch.set_num_threads(2)
    if not torch.cuda.is_available():raise RuntimeError('GPU requested, CUDA unavailable')
    torch.cuda.set_per_process_memory_fraction(4/23.46,device=0)
    torch.cuda.manual_seed_all(seed);torch.cuda.reset_peak_memory_stats()
    frame=source(p)
    epochs=p['profile_epochs'] if profile else p['epochs']
    synth,metadata=make_synth(frame,epochs,gpu=True)
    processed=synth.preprocess(frame)
    # Check the dimensional risk before asking ctgan to materialize one-hot.
    detector=synth._fit.__globals__['detect_discrete_columns']
    transformers=synth._data_processor._hyper_transformer.field_transformers
    discrete=detector(synth.metadata,processed,transformers)
    if any(c in discrete for c in ('L4_SRC_PORT','L4_DST_PORT')):
        raise ValueError('Port encoder did not remove the one-hot memory hazard')
    projected_width=sum(processed[c].nunique() if c in discrete else 11 for c in processed.columns)
    if projected_width>2048:raise MemoryError('Unexpected TVAE transformed dimensionality')
    preprocess_seconds=time.monotonic()-began
    state('training',epochs=epochs,projected_width=int(projected_width),discrete=discrete)
    fit_start=time.monotonic();synth.fit_processed_data(processed);fit_seconds=time.monotonic()-fit_start
    allocated=torch.cuda.max_memory_allocated()/2**20
    actual_width=int(synth._model.transformer.output_dimensions)
    if actual_width>2048:raise MemoryError('TVAE width exceeded declared guard')
    losses=synth.get_loss_values()
    if losses['Epoch'].nunique()!=epochs or not np.isfinite(losses['Loss']).all():
        raise ValueError('Training incomplete or nonfinite')
    losses.to_csv(target/'losses.csv',index=False)
    state('saving_cpu_model',epochs=epochs)
    synth._model.set_device('cpu');torch.cuda.empty_cache()
    synth.save(filepath=str(target/'model.pkl'))
    metadata.save_to_json(filepath=str(target/'metadata.json'))
    synth_metadata={c:type(t).__name__ if t is not None else None for c,t in synth.get_transformers().items()}
    state('sampling_cpu',epochs=epochs)
    arrays=[];draw_seeds=[];sample_start=time.monotonic()
    for batch in range(1 if profile else p['retained']['batches']):
        draw=p['retained']['latent_seed_base']+seed*10+batch
        draw_seeds.append(draw);synth._set_random_state(draw)
        sampled=synth.sample(num_rows=200 if profile else p['retained']['rows_per_batch'])
        values=sampled[list(COLUMNS)].to_numpy(dtype=float)
        if not np.isfinite(values).all() or np.any(values<0) or np.any(values>=2**63):
            raise ValueError('Invalid generated values; no silent clipping')
        arrays.append(np.rint(values).astype('int64'))
    bank=np.concatenate(arrays)
    np.savez_compressed(target/'bank.npz',values=bank)
    result=dict(status='completed',seed=seed,profile=profile,epochs=epochs,archive_sha256=p['archive']['sha256'],
        archive_rows=len(frame),generated_rows=len(bank),generation_seeds=draw_seeds,
        preprocess_seconds=preprocess_seconds,fit_seconds=fit_seconds,
        sampling_seconds=time.monotonic()-sample_start,total_seconds=time.monotonic()-began,
        peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,
        torch_peak_allocated_mib=allocated,transformed_width=actual_width,
        discrete_columns=discrete,transformers=synth_metadata,
        model_sha256=sha(target/'model.pkl'),bank_sha256=sha(target/'bank.npz'),
        model_bytes=(target/'model.pkl').stat().st_size,bank_bytes=(target/'bank.npz').stat().st_size,
        protocol_sha256=sha(DEFS/'protocol.json'),**FLAGS)
    write(target/'completed.json',result,exclusive=True);state('completed',epochs=epochs)
    print(result,flush=True)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--seed',type=int,required=True);parser.add_argument('--profile',action='store_true')
    args=parser.parse_args();run(args.seed,args.profile)
