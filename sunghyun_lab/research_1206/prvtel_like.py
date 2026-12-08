"""PrvTel-like generators for the GuardTel v2 check (OFFLINE). The team's non-private PrvTel pilot pipeline
(configs/nf_unsw_nb15_v2/pilot_nonprivate.json; upstream commit 8775033) on the 20k NF-UNSW-NB15-v2 pilot, CPU,
with one change each so the model is a close sibling of PrvTel rather than PrvTel itself:
  prv_vae  model 'vae' (no correlation module), KL regularizer
  prv_mmd  model 'vae_corr' (as PrvTel), MMD regularizer instead of KL
  prv_small model 'vae_corr', KL, smaller network (hidden 64, latent 8 instead of 128, 16)
No privacy. 200 epochs (as the native pilot runs), 40,000 rows -> /home/claude/private/gen/<variant>_s<seed>.csv
  PYTHONHASHSEED=<seed> <venv>/python prvtel_like.py <variant> <seed> [epochs]
"""
import copy, os, sys, time
from pathlib import Path
UP = Path('/home/claude/ext/PrvTel')
sys.path[:0] = [str(UP), str(UP / 'scripts/port2vec')]
for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[k] = '1'
import dask, dask.dataframe as dd
import numpy as np, pandas as pd, torch
from gensim.models import Word2Vec
from threadpoolctl import threadpool_limits
from torch.utils.data import DataLoader, TensorDataset
import port2vec
from prvtel.data.preprocessing import preprocess_large_data
from prvtel.ml.inference import _generate_chunk
from prvtel.ml.training import init_model, vae_train_loop

PILOT = Path('/mnt/user-data/uploads/f1840816-pilot_selected.csv')
OUT = Path('/home/claude/private/gen')
COLS = ['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
        'FLOW_DURATION_MILLISECONDS']
EMB = COLS[:3]
VARIANTS = {'prv_vae': ('vae', 'kl', 128, 16), 'prv_mmd': ('vae_corr', 'mmd', 128, 16),
            'prv_small': ('vae_corr', 'kl', 64, 8)}
TRANSFORMS = {'default': [{'method': 'standard'}],
              'custom': [{'method': 'GMM_log', 'columns': COLS[3:]}]}

def main(variant, seed, epochs):
    import random
    mtype, reg, hid, lat = VARIANTS[variant]
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed); torch.set_num_threads(1)
    frame = pd.read_csv(PILOT)[COLS].astype('int64')
    work = OUT / f'{variant}_s{seed}_work'
    work.mkdir(parents=True, exist_ok=True)
    wm = Word2Vec(sentences=frame[EMB].astype(str).values.tolist(), vector_size=10, window=5, min_count=1,
                  seed=seed, workers=1, epochs=5)
    nearest = port2vec.build_nn(wm.wv, output_dir=str(work), rebuild=True)
    tr = frame.drop(columns=EMB).copy()
    names = {}
    for c in EMB:
        nm = [f'{c}_{i}' for i in range(10)]
        tr[nm] = port2vec.get_embeddings(wm.wv, frame[c], nearest)
        names[c] = nm
    ann = {k: port2vec.build_ann_index(frame, wm.wv, col_type=k, target_cols=cols, embedding_size=10,
                                       ann_n_trees=100, output_dir=str(work), rebuild=True)
           for k, cols in (('PORT', EMB[:2]), ('PROTOCOL', EMB[2:]))}
    with dask.config.set(scheduler='synchronous'), threadpool_limits(limits=1):
        enc, transforms, nc, ncat = preprocess_large_data(dd.from_pandas(tr, npartitions=1), cont_cols=list(tr.columns),
                                                          cat_cols=[], pre_proc_config=copy.deepcopy(TRANSFORMS))
        enc = enc.compute().reset_index(drop=True)
    vals = enc.to_numpy(dtype='float32')
    cfg = {'type': mtype, 'model_kwargs': {'hidden_dim': hid, 'latent_dim': lat, 'use_beta': True,
                                           'regularizer_type': reg, 'lr': 0.001}}
    model = init_model(cfg, vals.shape[1], nc, ncat, device='cpu')
    loader = DataLoader(TensorDataset(torch.from_numpy(vals)), batch_size=128, shuffle=True, drop_last=True,
                        generator=torch.Generator().manual_seed(seed))
    ck = work / 'model.pth'
    t = time.time()
    with threadpool_limits(limits=1):
        vae_train_loop(vae=model, dataloader=loader, n_epochs=epochs, logging_freq=50, patience=epochs + 1,
                       delta=0.0, filepath=str(ck))
    model.load_state_dict(torch.load(ck, map_location='cpu', weights_only=True)); model.eval()
    with dask.config.set(scheduler='synchronous'), threadpool_limits(limits=1):
        gen = _generate_chunk(model, transforms, chunk_size=40000, max_batch_size=512,
                              reordered_cols=list(enc.columns), output_cols=list(tr.columns))
    res = gen.drop(columns=[n for v in names.values() for n in v]).copy()
    for c in EMB:
        a, vocab = ann['PROTOCOL' if c == 'PROTOCOL' else 'PORT']
        res[c] = port2vec.invert_embeddings(a, gen[names[c]].to_numpy(), vocab)
    out = pd.DataFrame({c: np.rint(res[c].astype(float)).clip(lower=0).astype('int64') for c in COLS})
    out.to_csv(OUT / f'{variant}_s{seed}.csv', index=False)
    print(variant, seed, epochs, f'{time.time() - t:.0f}s', flush=True)

if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 200)
