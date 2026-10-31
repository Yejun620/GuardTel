"""Prepare a separate nested 100k sample without modifying the 20k pilot."""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

def main():
    base = ROOT / 'data/processed/nf_unsw_nb15_v2'
    dest = base / 'overnight_100k'
    if dest.exists():
        raise RuntimeError('100k destination exists; refusing to overwrite')
    columns = list(pd.read_csv(base / 'pilot_selected.csv', nrows=0).columns)
    source = ROOT / 'data/raw/nf_unsw_nb15_v2/NF-UNSW-NB15-v2.csv'
    manifest = json.loads((source.parent / 'manifest.json').read_text())
    sha = hashlib.sha256()
    with source.open('rb') as stream:
        for block in iter(lambda: stream.read(2**20), b''):
            sha.update(block)
    if sha.hexdigest() != manifest['csv_sha256']:
        raise RuntimeError('Raw input checksum mismatch')
    rng = np.random.default_rng(42)
    pool, priorities, offset = None, np.empty(0), 0
    for chunk in pd.read_csv(source, usecols=columns, chunksize=100000):
        keys = rng.random(len(chunk))
        k = min(100000, len(chunk))
        chosen = np.argpartition(keys, k-1)[:k]
        candidate = chunk.iloc[chosen].copy()
        candidate['_source_row'] = chosen + offset
        pool = candidate if pool is None else pd.concat([pool, candidate], ignore_index=True)
        priorities = np.concatenate([priorities, keys[chosen]])
        k = min(100000, len(pool))
        keep = np.argpartition(priorities, k-1)[:k]
        pool, priorities = pool.iloc[keep].reset_index(drop=True), priorities[keep]
        offset += len(chunk)
    pool = pool.sort_values('_source_row').reset_index(drop=True)
    indices = pool.pop('_source_row').to_numpy()
    prior = np.load(base / 'pilot_source_rows.npy')
    if len(pool) != 100000 or not np.isin(prior, indices).all():
        raise RuntimeError('Expected uniform nested 100k sample containing the existing 20k rows')
    values = pool[columns].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any() or not (values == np.floor(values)).all():
        raise RuntimeError('Invalid sampled input values')
    dest.mkdir()
    target = dest / 'selected.csv'
    pool[columns].astype('int64').to_csv(target, index=False)
    np.save(dest / 'source_rows.npy', indices)
    profile = {'rows': 100000, 'seed': 42, 'source_rows': offset, 'source_sha256': sha.hexdigest(),
               'selected_sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
               'contains_prior_20k': True, 'columns': columns,
               'sampling': 'Uniform bottom-k priorities over all source rows, nested with seed42 pilot'}
    (dest / 'profile.json').write_text(json.dumps(profile, indent=2) + '\n')
    print(json.dumps(profile, indent=2), flush=True)

if __name__ == '__main__':
    main()
