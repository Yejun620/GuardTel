"""Train time-conditioned generators on the ToN time pilot (OFFLINE). DAY, HOUR and ATTACK are ordinary
categorical columns, so a time window is a filter on generated rows. Outputs /home/claude/private/time/gen/<fam>_s<seed>.csv.
Settings match train_generators.py (TVAE 300 epochs, CTGAN 100, batch 500, top-200 dst ports + rare refill)."""
import sys, time
from pathlib import Path
import numpy as np, pandas as pd

PILOT = Path('/home/claude/private/time/ton_pilot.csv')
OUT = Path('/home/claude/private/time/gen')
NUM = ['L4_SRC_PORT', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS']
CAT = ['L4_DST_PORT', 'PROTOCOL', 'DAY', 'HOUR', 'ATTACK']
COLS = NUM + CAT
N, TOPK, SEEDS = 40000, 200, (42, 43, 44)

def fit_sample(fam, df, seed):
    import torch
    np.random.seed(seed); torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    if fam == 'indep':
        return pd.DataFrame({c: rng.choice(df[c].to_numpy(), N, replace=True) for c in COLS})
    if fam == 'bootstrap':
        return df.iloc[rng.integers(0, len(df), N)][COLS].reset_index(drop=True)
    from sdv.metadata import Metadata
    from sdv.single_table import CTGANSynthesizer, GaussianCopulaSynthesizer, TVAESynthesizer
    d = df[COLS].copy()
    rare = None
    if fam in ('tvae', 'ctgan'):
        top = set(df.L4_DST_PORT.value_counts().index[:TOPK])
        rare = df.L4_DST_PORT[~df.L4_DST_PORT.isin(top)].value_counts(normalize=True)
        d['L4_DST_PORT'] = d.L4_DST_PORT.where(d.L4_DST_PORT.isin(top), -1)
    for c in CAT:
        d[c] = d[c].astype(str)
    md = Metadata.detect_from_dataframes({'flows': d})
    for c in COLS:
        md.update_column(table_name='flows', column_name=c, sdtype='categorical' if c in CAT else 'numerical')
    kw = dict(enforce_min_max_values=True, enforce_rounding=True)
    if fam == 'copula':
        syn = GaussianCopulaSynthesizer(md, **kw)
    elif fam == 'tvae':
        syn = TVAESynthesizer(md, epochs=300, batch_size=500, embedding_dim=128, compress_dims=(128, 128),
                              decompress_dims=(128, 128), l2scale=1e-5, loss_factor=2, **kw)
    elif fam == 'ctgan':
        syn = CTGANSynthesizer(md, epochs=100, batch_size=500, **kw)
    syn.fit({'flows': d})
    syn._set_random_state(seed)
    out = syn.sample(num_rows=N)
    out = out['flows'] if isinstance(out, dict) else out
    for c in ['L4_DST_PORT', 'PROTOCOL', 'DAY', 'HOUR']:
        out[c] = pd.to_numeric(out[c], errors='coerce').fillna(-1).astype(int)
    if rare is not None:
        k = (out.L4_DST_PORT == -1).to_numpy()
        out.loc[k, 'L4_DST_PORT'] = rng.choice(rare.index.to_numpy(), k.sum(), p=rare.to_numpy())
    for c in NUM:
        out[c] = out[c].round().clip(df[c].min(), df[c].max()).astype(np.int64)
    return out[COLS]

if __name__ == '__main__':
    df = pd.read_csv(PILOT)
    OUT.mkdir(parents=True, exist_ok=True)
    for fam in sys.argv[1:]:
        for s in SEEDS:
            p = OUT / f'{fam}_s{s}.csv'
            if p.exists():
                continue
            t = time.time()
            fit_sample(fam, df, s).to_csv(p, index=False)
            print(fam, s, f'{time.time() - t:.0f}s', flush=True)
