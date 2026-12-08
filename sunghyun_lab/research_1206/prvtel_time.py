"""PrvTel-T: the team's non-private PrvTel pilot pipeline (scripts/run_prvtel_pilot.py, upstream commit 8775033),
run on CPU on the ToN time pilot with time as ordinary fields. Port/protocol columns use port2vec embeddings as
in the pilot; DAY and HOUR are extra continuous fields (rounded and clipped back); ATTACK is one-hot encoded as
0/1 continuous fields and decoded by argmax. No privacy. Output /home/claude/private/time/gen/prvtel_s<seed>.csv.
  PYTHONHASHSEED=<seed> python prvtel_time.py <seed> [epochs] [cont|onehot]
mode onehot (output prvtel_oh_s<seed>.csv) encodes DAY and HOUR as 0/1 fields too, decoded by argmax, because the
continuous DAY collapsed toward the middle days in the first run (a generated-marginal check; no truth read).
"""
import copy, os, sys, time
from pathlib import Path
UP = Path('/home/claude/ext/PrvTel')
sys.path[:0] = [str(UP), str(UP / 'scripts/port2vec'), '/home/claude/yejun620/guardtel/scripts']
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

PILOT = Path('/home/claude/private/time/ton_pilot.csv')
OUT = Path('/home/claude/private/time/gen')
EMB = ['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL']
CFG = {'embedding_size': 10,
       'transforms': {'default': [{'method': 'standard'}],
                      'custom': [{'method': 'GMM_log', 'columns': ['IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
                                                                   'FLOW_DURATION_MILLISECONDS']}]},
       'model': {'type': 'vae_corr', 'model_kwargs': {'hidden_dim': 128, 'latent_dim': 16, 'use_beta': True,
                                                      'regularizer_type': 'kl', 'lr': 0.001}},
       'batch_size': 128}

def main(seed, epochs, mode='cont'):
    import random
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed); torch.set_num_threads(1)
    raw = pd.read_csv(PILOT)
    attacks = sorted(raw.ATTACK.unique())
    frame = raw[['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
                 'FLOW_DURATION_MILLISECONDS', 'DAY', 'HOUR']].astype('int64').copy()
    for a in attacks:
        frame[f'ATK_{a}'] = (raw.ATTACK == a).astype('int64')
    days, hours = sorted(raw.DAY.unique()), list(range(24))
    if mode == 'onehot':
        for d in days:
            frame[f'DAY_{d}'] = (raw.DAY == d).astype('int64')
        for h in hours:
            frame[f'HOUR_{h}'] = (raw.HOUR == h).astype('int64')
        frame = frame.drop(columns=['DAY', 'HOUR'])
    name = 'prvtel' if mode == 'cont' else 'prvtel_oh'
    work = OUT / f'{name}_s{seed}_work'
    work.mkdir(parents=True, exist_ok=True)
    wm = Word2Vec(sentences=frame[EMB].astype(str).values.tolist(), vector_size=CFG['embedding_size'], window=5,
                  min_count=1, seed=seed, workers=1, epochs=5)
    nearest = port2vec.build_nn(wm.wv, output_dir=str(work), rebuild=True)
    tr = frame.drop(columns=EMB).copy()
    names = {}
    for c in EMB:
        nm = [f'{c}_{i}' for i in range(CFG['embedding_size'])]
        tr[nm] = port2vec.get_embeddings(wm.wv, frame[c], nearest)
        names[c] = nm
    ann = {k: port2vec.build_ann_index(frame, wm.wv, col_type=k, target_cols=cols, embedding_size=CFG['embedding_size'],
                                       ann_n_trees=100, output_dir=str(work), rebuild=True)
           for k, cols in (('PORT', EMB[:2]), ('PROTOCOL', EMB[2:]))}
    with dask.config.set(scheduler='synchronous'), threadpool_limits(limits=1):
        enc, transforms, nc, ncat = preprocess_large_data(dd.from_pandas(tr, npartitions=1), cont_cols=list(tr.columns),
                                                          cat_cols=[], pre_proc_config=copy.deepcopy(CFG['transforms']))
        enc = enc.compute().reset_index(drop=True)
    vals = enc.to_numpy(dtype='float32')
    model = init_model(copy.deepcopy(CFG['model']), vals.shape[1], nc, ncat, device='cpu')
    loader = DataLoader(TensorDataset(torch.from_numpy(vals)), batch_size=CFG['batch_size'], shuffle=True,
                        drop_last=True, generator=torch.Generator().manual_seed(seed))
    ck = work / 'model.pth'
    t = time.time()
    with threadpool_limits(limits=1):
        vae_train_loop(vae=model, dataloader=loader, n_epochs=epochs, logging_freq=10, patience=epochs + 1, delta=0.0,
                       filepath=str(ck))
    model.load_state_dict(torch.load(ck, map_location='cpu', weights_only=True)); model.eval()
    with dask.config.set(scheduler='synchronous'), threadpool_limits(limits=1):
        gen = _generate_chunk(model, transforms, chunk_size=40000, max_batch_size=512, reordered_cols=list(enc.columns),
                              output_cols=list(tr.columns))
    res = gen.drop(columns=[n for v in names.values() for n in v]).copy()
    for c in EMB:
        a, vocab = ann['PROTOCOL' if c == 'PROTOCOL' else 'PORT']
        res[c] = port2vec.invert_embeddings(a, gen[names[c]].to_numpy(), vocab)
    atk = res[[f'ATK_{a}' for a in attacks]].to_numpy()
    out = pd.DataFrame({c: np.rint(res[c].astype(float)).clip(lower=0).astype('int64') for c in
                        ['L4_SRC_PORT', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS']})
    out['L4_DST_PORT'] = np.rint(res.L4_DST_PORT.astype(float)).astype('int64')
    out['PROTOCOL'] = np.rint(res.PROTOCOL.astype(float)).astype('int64')
    if mode == 'onehot':
        out['DAY'] = np.array(days)[res[[f'DAY_{d}' for d in days]].to_numpy().argmax(1)]
        out['HOUR'] = np.array(hours)[res[[f'HOUR_{h}' for h in hours]].to_numpy().argmax(1)]
    else:
        out['DAY'] = np.rint(res.DAY.astype(float)).clip(0, max(days)).astype('int64')
        out['HOUR'] = np.rint(res.HOUR.astype(float)).clip(0, 23).astype('int64')
    out['ATTACK'] = np.array(attacks)[atk.argmax(1)]
    out.to_csv(OUT / f'{name}_s{seed}.csv', index=False)
    print(name, seed, epochs, f'{time.time() - t:.0f}s train+gen', flush=True)

if __name__ == '__main__':
    main(int(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 20, sys.argv[3] if len(sys.argv) > 3 else 'cont')
