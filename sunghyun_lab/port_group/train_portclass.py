"""Port-group PrvTel variant (CPU). Same VAE / transforms / epochs as native_nonprivate_seed42,
but ports become categorical port-group labels (56 listed services + 4 buckets) and PROTOCOL a
categorical, instead of Word2Vec embeddings with nearest-neighbour inversion.
Offline experiment only: reads the pilot archive, writes a synthetic CSV and a summary."""
import argparse, copy, json, os, random, sys, time
from pathlib import Path
for n in ('OMP_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ.setdefault(n, '2')
G = Path(__file__).resolve().parents[2]   # repo root
sys.path[:0] = [str(G / 'external/PrvTel'), str(G)]
import dask, dask.dataframe as dd, numpy as np, pandas as pd, torch
from prvtel.data.preprocessing import preprocess_large_data
from prvtel.ml.inference import _generate_chunk
from prvtel.ml.training import init_model, vae_train_loop
from studio import ports as P

ap = argparse.ArgumentParser()
ap.add_argument('--seed', type=int, default=42); ap.add_argument('--epochs', type=int, default=200)
ap.add_argument('--out', type=Path, required=True)  # e.g. runs/sunghyun/portgroup_seed44; ap.add_argument('--rows', type=int, default=20000)
a = ap.parse_args()
cfg = json.loads((G / 'runs/artifacts/native_nonprivate_seed42_v1/resolved_config.json').read_text())
random.seed(a.seed); np.random.seed(a.seed); torch.manual_seed(a.seed)
torch.set_num_threads(2)
a.out.mkdir(parents=True, exist_ok=True)
real = pd.read_csv(G / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv').astype('int64')
cols = list(real.columns)
f = real.drop(columns=['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL']).copy()
cats = {'SRC_CLASS': real['L4_SRC_PORT'].map(P.port_class), 'DST_CLASS': real['L4_DST_PORT'].map(P.port_class),
        'PROTO_CAT': real['PROTOCOL'].astype(str)}
for k, v in cats.items():
    f[k] = v.astype(str)
cat_cols, cont_cols = list(cats), [c for c in f.columns if c not in cats]
t0 = time.perf_counter()
with dask.config.set(scheduler='synchronous'):
    enc, transforms, n_cont, n_cats = preprocess_large_data(dd.from_pandas(f, npartitions=1), cont_cols=cont_cols,
                                                            cat_cols=cat_cols, pre_proc_config=copy.deepcopy(cfg['transforms']))
    enc = enc.compute().reset_index(drop=True)
X = enc.to_numpy(dtype='float32')
model = init_model(copy.deepcopy(cfg['model']), X.shape[1], n_cont, n_cats, device='cpu')
g = torch.Generator().manual_seed(a.seed)
loader = torch.utils.data.DataLoader(torch.utils.data.TensorDataset(torch.from_numpy(X)), batch_size=128,
                                     shuffle=True, drop_last=True, generator=g)
ck = a.out / 'model.pth'
vae_train_loop(vae=model, dataloader=loader, n_epochs=a.epochs, logging_freq=max(1, a.epochs // 10),
               patience=a.epochs + 1, delta=0.0, filepath=str(ck))
model.load_state_dict(torch.load(ck, map_location='cpu', weights_only=True)); model.eval()
train_s = time.perf_counter() - t0
with dask.config.set(scheduler='synchronous'):
    gen = _generate_chunk(model, transforms, chunk_size=a.rows, max_batch_size=512,
                          reordered_cols=list(enc.columns), output_cols=list(f.columns))
rng = random.Random(a.seed)
out = pd.DataFrame({
    'L4_SRC_PORT': [P.class_to_port(c, rng) for c in gen['SRC_CLASS']],
    'L4_DST_PORT': [P.class_to_port(c, rng) for c in gen['DST_CLASS']],
    'PROTOCOL': gen['PROTO_CAT'].astype(float).astype(int)})
for c in cont_cols:
    out[c] = np.rint(gen[c].astype(float)).clip(lower=0).astype('int64')
out = out[cols]
out.to_csv(a.out / 'synthetic.csv', index=False)
summary = {'seed': a.seed, 'epochs': a.epochs, 'encoded_features': X.shape[1], 'num_continuous': n_cont,
           'categorical_sizes': n_cats, 'train_seconds': train_s, 'generated_rows': len(out),
           'checkpoint_bytes': ck.stat().st_size, 'device': 'cpu', 'privacy_guarantee_claimed': False}
(a.out / 'summary.json').write_text(json.dumps(summary, indent=2))
print(json.dumps(summary))
