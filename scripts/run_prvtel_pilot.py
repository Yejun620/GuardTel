"""Single-GPU pilot using pinned PrvTel preprocessing, covariance VAE, loss, training loop and generation."""
import argparse
import copy
import hashlib
import json
import logging
import os
from pathlib import Path
import pickle
import random
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
UPSTREAM = ROOT / 'external/PrvTel'
sys.dont_write_bytecode = True
for name in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[name] = '1'
os.environ.setdefault('MPLCONFIGDIR', str(ROOT / 'runs/matplotlib'))
sys.path[:0] = [str(UPSTREAM), str(UPSTREAM / 'scripts/port2vec')]

import dask
import dask.dataframe as dd
from gensim.models import Word2Vec
import numpy as np
import pandas as pd
from threadpoolctl import threadpool_limits
import torch
from torch.utils.data import DataLoader, TensorDataset
from prvtel_progress import RunProgress, ProgressLoader

import port2vec
from prvtel.data.preprocessing import preprocess_large_data
from prvtel.ml.inference import _generate_chunk
from prvtel.ml.training import init_model, save_model_init_params, vae_train_loop

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def query_diagnostics(real, synthetic):
    tests = {
        'all_flows': lambda d: np.ones(len(d), dtype=bool),
        'tcp': lambda d: d.PROTOCOL.eq(6),
        'udp': lambda d: d.PROTOCOL.eq(17),
        'destination_port_443': lambda d: d.L4_DST_PORT.eq(443),
        'udp_destination_53': lambda d: d.PROTOCOL.eq(17) & d.L4_DST_PORT.eq(53),
        'tcp_destination_443': lambda d: d.PROTOCOL.eq(6) & d.L4_DST_PORT.eq(443),
        'udp_in_bytes_under_1024': lambda d: d.PROTOCOL.eq(17) & d.IN_BYTES.lt(1024),
    }
    rows = []
    scale = len(real) / len(synthetic)
    for name, predicate in tests.items():
        truth = int(np.asarray(predicate(real)).sum())
        estimate = float(np.asarray(predicate(synthetic)).sum()) * scale
        rows.append({'query': name, 'kind': 'count', 'true': truth, 'estimate': estimate,
                     'absolute_error': abs(estimate-truth),
                     'relative_error': abs(estimate-truth)/truth if truth else None})
    truth = float(real.IN_BYTES.sum())
    estimate = float(synthetic.IN_BYTES.sum()) * scale
    rows.append({'query': 'sum_in_bytes', 'kind': 'sum', 'true': truth, 'estimate': estimate,
                 'absolute_error': abs(estimate-truth), 'relative_error': abs(estimate-truth)/truth if truth else None})
    return rows

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=ROOT / 'configs/nf_unsw_nb15_v2/pilot_nonprivate.json')
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--epochs', type=int)
    parser.add_argument('--limit-rows', type=int)
    parser.add_argument('--generate-rows', type=int)
    args = parser.parse_args()
    cfg = json.loads(args.config.read_text())
    if args.epochs is not None:
        cfg['training']['epochs'] = args.epochs
    if args.generate_rows is not None:
        cfg['generation']['rows'] = args.generate_rows
    cfg['limit_rows'] = args.limit_rows
    if cfg['training']['epochs'] <= 0 or cfg['generation']['rows'] < 2:
        raise ValueError('Epochs must be positive and generation requires at least two rows.')
    privacy_mode = cfg.get('privacy')
    privacy_manifest = None
    blocked_raw_access = []
    if privacy_mode == 'audited_postprocessing':
        from privacy_boundary import check_postprocessing_input, install_boundary
        privacy_path, privacy_manifest = check_postprocessing_input(cfg, ROOT / cfg['input'])
        blocked_raw_access = install_boundary(privacy_path, args.out)
    elif privacy_mode != 'none':
        raise RuntimeError('Use the non-private pilot or the explicitly reviewed postprocessing variant.')
    if args.out.exists():
        raise RuntimeError('Output directory already exists; choose a new --out to preserve prior runs.')
    if not torch.cuda.is_available():
        raise RuntimeError('CUDA is unavailable. Activate cse310 and run on the GPU server.')
    free, total = torch.cuda.mem_get_info()
    if free < 1536 * 2**20:
        raise RuntimeError('Less than 1.5 GiB GPU memory is free; rerun when the shared GPU has room.')
    args.out.mkdir(parents=True)
    logging.basicConfig(level=logging.INFO, force=True,
                        handlers=[logging.StreamHandler(), logging.FileHandler(args.out / 'train.log')],
                        format='%(asctime)s %(levelname)s %(message)s')
    progress = RunProgress(args.out, cfg['training']['epochs'])
    seed = int(cfg['seed'])
    if os.environ.get('PYTHONHASHSEED') != str(seed):
        logging.warning('For repeatable Word2Vec initialization, set PYTHONHASHSEED=%s before starting Python.', seed)
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed); torch.cuda.manual_seed_all(seed)
    torch.set_num_threads(1)
    torch.cuda.set_per_process_memory_fraction(cfg['training']['gpu_memory_gib'] * 2**30 / total)
    source = ROOT / cfg['input']
    frame = pd.read_csv(source)
    if args.limit_rows:
        frame = frame.sample(n=min(args.limit_rows, len(frame)), random_state=seed).sort_index().reset_index(drop=True)
    frame = frame.astype('int64')
    assert len(frame) >= 128 and not frame.isna().any().any()
    frame.to_csv(args.out / 'reference_input.csv', index=False)
    (args.out / 'resolved_config.json').write_text(json.dumps(cfg, indent=2) + '\n')
    epochs = cfg['training']['epochs']
    start = time.perf_counter()

    # The upstream Word2Vec trainer defaults to multiple CPU workers and set-based
    # field order. Supply a fixed sentence order, one worker and explicit seed here.
    embedding_cols = cfg['embedding_columns']
    word_model = Word2Vec(sentences=frame[embedding_cols].astype(str).values.tolist(),
                          vector_size=cfg['embedding_size'], window=5, min_count=1,
                          seed=seed, workers=1, epochs=5)
    word_model.wv.save(str(args.out / 'word2vec.wv'))
    nearest = port2vec.build_nn(word_model.wv, output_dir=str(args.out), rebuild=True)
    transformed = frame.drop(columns=embedding_cols).copy()
    embedding_names = {}
    for column in embedding_cols:
        names = [f'{column}_{i}' for i in range(cfg['embedding_size'])]
        transformed[names] = port2vec.get_embeddings(word_model.wv, frame[column], nearest)
        embedding_names[column] = names
    ann_map = {}
    for kind, columns in (('PORT', embedding_cols[:2]), ('PROTOCOL', embedding_cols[2:])):
        ann_map[kind] = port2vec.build_ann_index(frame, word_model.wv, col_type=kind,
                                                target_cols=columns, embedding_size=cfg['embedding_size'],
                                                ann_n_trees=100, output_dir=str(args.out), rebuild=True)

    with dask.config.set(scheduler='synchronous'), threadpool_limits(limits=1):
        ddf = dd.from_pandas(transformed, npartitions=1)
        encoded, transforms, num_conts, num_cats = preprocess_large_data(
            ddf, cont_cols=list(transformed.columns), cat_cols=[],
            pre_proc_config=copy.deepcopy(cfg['transforms']))
        encoded_frame = encoded.compute().reset_index(drop=True)
    values = encoded_frame.to_numpy(dtype='float32')
    if not np.isfinite(values).all():
        raise RuntimeError('Preprocessing produced non-finite input.')
    encoded_frame.to_parquet(args.out / 'training.parquet', index=False)
    with (args.out / 'preprocessors.pkl').open('wb') as handle:
        pickle.dump({'transforms': transforms, 'encoded_columns': list(encoded_frame.columns),
                     'embedding_columns': embedding_cols, 'source_columns': list(frame.columns),
                     'num_continuous': num_conts, 'num_categories': num_cats,
                     'privacy': privacy_mode}, handle)
    model = init_model(copy.deepcopy(cfg['model']), values.shape[1], num_conts, num_cats, device='cuda')
    save_model_init_params(cfg['model'], values.shape[1], num_conts, num_cats,
                           str(args.out / 'model_init_params.pkl'))
    checkpoint = args.out / 'model.pth'
    generator = torch.Generator().manual_seed(seed)
    loader = DataLoader(TensorDataset(torch.from_numpy(values)), batch_size=cfg['training']['batch_size'],
                        shuffle=True, drop_last=True, generator=generator, num_workers=0)
    loader = ProgressLoader(loader, progress)
    progress.phase('training')
    with threadpool_limits(limits=1):
        vae_train_loop(vae=model, dataloader=loader, n_epochs=epochs, logging_freq=1,
                       patience=epochs+1, delta=0.0, filepath=str(checkpoint))
    if not checkpoint.exists():
        raise RuntimeError('Training did not produce a checkpoint.')
    model.load_state_dict(torch.load(checkpoint, map_location='cuda', weights_only=True))
    model.eval()
    progress.phase('generation')
    n_generated = cfg['generation']['rows']
    with dask.config.set(scheduler='synchronous'), threadpool_limits(limits=1):
        generated = _generate_chunk(model, transforms, chunk_size=n_generated,
                                    max_batch_size=cfg['generation']['batch_size'],
                                    reordered_cols=list(encoded_frame.columns), output_cols=list(transformed.columns))
    result = generated.drop(columns=[name for names in embedding_names.values() for name in names]).copy()
    for column in embedding_cols:
        ann, vocab = ann_map['PROTOCOL' if column == 'PROTOCOL' else 'PORT']
        # Keep floating-point embeddings; the upstream CLI casts them to int before
        # inversion, which loses embedding information. Source code stays unchanged.
        result[column] = port2vec.invert_embeddings(ann, generated[embedding_names[column]].to_numpy(), vocab)
    result = result[list(frame.columns)]
    if not np.isfinite(result.to_numpy(dtype=float)).all():
        raise RuntimeError('Generation produced non-finite decoded values.')
    for column in result:
        result[column] = np.rint(result[column]).clip(lower=0).astype('int64')
    result.to_csv(args.out / 'synthetic.csv', index=False)
    diagnostics = query_diagnostics(frame, result)
    pd.DataFrame(diagnostics).to_csv(args.out / 'query_diagnostics.csv', index=False)
    pin = subprocess.run(['git', '-C', str(UPSTREAM), 'rev-parse', 'HEAD'],
                          check=True, capture_output=True, text=True).stdout.strip()
    summary = {
        'dataset': 'NF-UNSW-NB15-v2', 'upstream_commit': pin, 'source_sha256': sha256(source),
        'training_reference_sha256': sha256(args.out / 'reference_input.csv'),
        'seed': seed, 'privacy': privacy_mode, 'privacy_guarantee_claimed': False,
        'postprocessing_manifest_sha256': sha256(privacy_path) if privacy_manifest else None,
        'blocked_raw_access_attempts': blocked_raw_access,
        'diagnostics_reference': 'privatized input only' if privacy_manifest else 'training archive',
        'python_hash_seed': os.environ.get('PYTHONHASHSEED'), 'command': sys.argv,
        'training_rows': len(frame), 'training_columns': list(frame.columns),
        'encoded_features': values.shape[1], 'num_continuous': num_conts, 'categorical_sizes': num_cats,
        'epochs': epochs, 'generated_rows': len(result), 'parameters': sum(p.numel() for p in model.parameters()),
        'gpu': torch.cuda.get_device_name(), 'torch': torch.__version__,
        'gpu_peak_allocated_mib': torch.cuda.max_memory_allocated()/2**20,
        'elapsed_seconds': time.perf_counter()-start,
        'checkpoint_bytes': checkpoint.stat().st_size,
        'checks': {'finite_training_input': True, 'checkpoint_reload': True, 'finite_decoded_output': True,
                   'generated_schema_matches_reference': list(result.columns) == list(frame.columns)},
        'query_diagnostics': diagnostics,
        'scope': ('Internal public-schema PrivBayes variant followed by native PrvTel VAE; no certified DP claim; diagnostics here compare to privatized input.' if privacy_manifest else 'Single-GPU wrapper around native PrvTel modules; reduced-field non-private smoke/pilot only. Diagnostics use the training archive, not held-out GuardTel evaluation.'),
        'wrapper_changes': ['Single-process DataLoader instead of upstream Dask/DDP entry point',
                            'Seeded one-worker Word2Vec with fixed field order',
                            'Preserve float embeddings during nearest-neighbor inversion',
                            'Eight selected fields, reduced model and training size'],
    }
    (args.out / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    progress.complete()
    print(json.dumps({k: summary[k] for k in ('privacy', 'training_rows', 'encoded_features', 'epochs',
                                              'generated_rows', 'gpu_peak_allocated_mib', 'elapsed_seconds', 'checks')}, indent=2))

if __name__ == '__main__':
    try:
        main()
    except BaseException as error:
        if RunProgress.active is not None:
            RunProgress.active.fail(error)
        raise
