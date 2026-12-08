"""Train non-PrvTel generators on the 20k pilot (OFFLINE) and save 40,000 generated rows each.

Outputs go to /home/claude/private/gen/<family>_s<seed>.csv (never committed).
Families:
  copula     SDV GaussianCopulaSynthesizer
  tvae       SDV TVAESynthesizer, 300 epochs, batch 500 (team settings except: L4_SRC_PORT numerical,
             top-200 destination ports + OTHER refilled from the rare-port table; CPU budget)
  ctgan      SDV CTGANSynthesizer, 100 epochs, batch 500, same port handling (CPU budget)
  indep      each column drawn independently from its pilot marginal (breaks every cross-column link)
  bootstrap  pilot rows resampled with replacement (a memorizing "perfect" generator; upper bound only)
Categorical: L4_DST_PORT, PROTOCOL. Numerical (rounded, clipped to the pilot range): the rest.
  python sunghyun_lab/research_1206/train_generators.py [family ...]
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

PILOT = Path('/mnt/user-data/uploads/f1840816-pilot_selected.csv')
OUT = Path('/home/claude/private/gen')
COLS = ['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
        'FLOW_DURATION_MILLISECONDS']
CAT = ['L4_DST_PORT', 'PROTOCOL']
N = 40000
TOPK = 200
EPOCHS_TVAE, EPOCHS_CTGAN = 300, 100
SEEDS = (42, 43, 44)


def metadata(df):
    from sdv.metadata import Metadata
    md = Metadata.detect_from_dataframes({'flows': df})
    for c in COLS:
        md.update_column(table_name='flows', column_name=c, sdtype='categorical' if c in CAT else 'numerical')
    return md


def fit_sample(fam, df, seed):
    import torch
    np.random.seed(seed)
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    if fam == 'indep':
        return pd.DataFrame({c: rng.choice(df[c].to_numpy(), N, replace=True) for c in COLS})
    if fam == 'bootstrap':
        return df.iloc[rng.integers(0, len(df), N)].reset_index(drop=True)
    from sdv.single_table import CTGANSynthesizer, GaussianCopulaSynthesizer, TVAESynthesizer
    d = df.copy()
    rare = None
    if fam in ('tvae', 'ctgan'):
        # CPU budget: top-200 destination ports as categories, the rest as OTHER, refilled after sampling
        # from the pilot's rare-port frequency table (a retained marginal; rare ports lose cross-field links).
        top = set(df.L4_DST_PORT.value_counts().index[:TOPK])
        rare = df.L4_DST_PORT[~df.L4_DST_PORT.isin(top)].value_counts(normalize=True)
        d['L4_DST_PORT'] = d.L4_DST_PORT.where(d.L4_DST_PORT.isin(top), -1)
    for c in CAT:
        d[c] = d[c].astype(str)
    md = metadata(d)
    if fam == 'copula':
        syn = GaussianCopulaSynthesizer(md, enforce_min_max_values=True, enforce_rounding=True)
    elif fam == 'tvae':
        syn = TVAESynthesizer(md, epochs=EPOCHS_TVAE, verbose=True, batch_size=500, embedding_dim=128, compress_dims=(128, 128),
                              decompress_dims=(128, 128), l2scale=1e-5, loss_factor=2,
                              enforce_min_max_values=True, enforce_rounding=True)
    elif fam == 'ctgan':
        syn = CTGANSynthesizer(md, epochs=EPOCHS_CTGAN, batch_size=500, verbose=True, enforce_min_max_values=True, enforce_rounding=True)
    else:
        raise ValueError(fam)
    syn.fit({'flows': d})
    syn._set_random_state(seed)   # SDV otherwise samples with a fixed random state for every seed
    out = syn.sample(num_rows=N)
    if isinstance(out, dict):
        out = out['flows']
    for c in CAT:
        out[c] = pd.to_numeric(out[c], errors='coerce').fillna(0)
    if rare is not None:
        k = out.L4_DST_PORT == -1
        out.loc[k, 'L4_DST_PORT'] = rng.choice(rare.index.to_numpy(), int(k.sum()), p=rare.to_numpy())
    return out


def main(fams):
    df = pd.read_csv(PILOT)[COLS]
    OUT.mkdir(parents=True, exist_ok=True)
    log = OUT / 'train_log.json'
    rec = json.loads(log.read_text()) if log.exists() else {}
    for fam in fams:
        for s in SEEDS:
            key = f'{fam}_s{s}'
            if (OUT / f'{key}.csv').exists():
                continue
            t0 = time.time()
            g = fit_sample(fam, df, s)
            g = g[COLS].round().astype('int64')
            for c in COLS:
                g[c] = g[c].clip(df[c].min(), df[c].max())
            g.to_csv(OUT / f'{key}.csv', index=False)
            rec[key] = {'seconds': round(time.time() - t0, 1), 'rows': len(g)}
            log.write_text(json.dumps(rec, indent=1))
            print(key, rec[key], flush=True)


if __name__ == '__main__':
    main(sys.argv[1:] or ['indep', 'bootstrap', 'copula', 'tvae', 'ctgan'])
