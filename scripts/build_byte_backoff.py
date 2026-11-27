#!/usr/bin/env python3
"""Audited CPU generation of two OOV-only interventions on saved banks."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, choices=(42, 43, 44), required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    from scripts.backend_worker import install_boundary
    attempts = install_boundary()
    import numpy as np
    import pandas as pd
    import torch
    torch.set_num_threads(4)
    from app.byte_backoff import ByteBackoff
    from scripts.team_scale_postflight import digest, item, write
    from scripts.evaluate_team_byte_head import npz
    native = ROOT / f'runs/team_seed_stability_2026-11-21/100k/seed{args.seed}'
    head = ROOT / f'runs/team_byte_head_2026-11-21/seed{args.seed}'
    bundle = ROOT / f'runs/team_seed_stability_2026-11-21/100k/models/seed{args.seed}'
    index = json.loads((native / 'serving_index.json').read_text())
    pool = ROOT / index['pools']['path']
    if digest(pool) != index['pools']['sha256']:
        raise ValueError('Native pool changed')
    with np.load(pool, allow_pickle=False) as archive:
        source = {c: archive[c].astype(np.int64) for c in archive.files}
    corrector = ByteBackoff(head, bundle)
    reference_source = ROOT / f'runs/team_scale100k_2026-11-21/native_seed{args.seed}/synthetic.csv'
    reference_frame = pd.read_csv(reference_source)
    results = {}
    for old, new in (('context', 'context_backoff'), ('unconditional', 'unconditional_all')):
        prior = ROOT / f'runs/team_byte_head_2026-11-21/{old}/seed{args.seed}'
        old_index = json.loads((prior / 'serving_index.json').read_text())
        old_pool = ROOT / old_index['pools']['path']
        if digest(old_pool) != old_index['pools']['sha256']:
            raise ValueError('Matched baseline pool changed')
        with np.load(old_pool, allow_pickle=False) as archive:
            previous = {c: archive[c].astype(np.int64) for c in archive.files}
        for c in source:
            if c != 'IN_BYTES':
                assert np.array_equal(previous[c], source[c]), c
        arrays = {c: a.copy() for c, a in source.items()}
        target = args.out / new / f'seed{args.seed}'
        target.mkdir(parents=True, exist_ok=False)
        changes = []
        n = index['contract']['per_pool_rows']
        for i, draw_seed in enumerate(index['contract']['pool_seeds']):
            sl = slice(i*n, (i+1)*n)
            block = {c: a[sl] for c, a in source.items()}
            values, description = corrector.apply(block, previous['IN_BYTES'][sl], draw_seed)
            arrays['IN_BYTES'][sl] = values
            changes.append(description)
        npz(target / 'pools.npz', arrays)
        old_reference = prior / 'reference.csv'
        frame = pd.read_csv(old_reference)
        if len(frame) != len(reference_frame):
            raise ValueError('Reference size mismatch')
        for c in reference_frame.columns:
            if c != 'IN_BYTES':
                assert np.array_equal(frame[c].to_numpy(), reference_frame[c].to_numpy()), c
        values = {c: reference_frame[c].to_numpy() for c in reference_frame.columns}
        frame['IN_BYTES'], ref_change = corrector.apply(values, frame['IN_BYTES'].to_numpy(), 2000+args.seed)
        frame.to_csv(target / 'reference.csv', index=False)
        provenance = dict(seed=args.seed, arm=new, pools=item(target / 'pools.npz'),
                          reference=item(target / 'reference.csv'), pool_changes=changes,
                          reference_change=ref_change, source_pool_sha256=digest(pool),
                          matched_pool_sha256=digest(old_pool), matched_reference_sha256=digest(old_reference),
                          head_manifest_sha256=digest(head / 'manifest.json'),
                          new_training_runs=0, only_IN_BYTES_replaced=True, final_queries_executed=0,
                          privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False)
        write(target / 'provenance.json', provenance)
        results[new] = dict(pools=item(target / 'pools.npz'), reference=item(target / 'reference.csv'))
    # Identical independent OOV draws and bitwise unchanged known-context values.
    mask = corrector.unknown_mask(source)
    with np.load(args.out / 'context_backoff' / f'seed{args.seed}' / 'pools.npz') as a, \
            np.load(args.out / 'unconditional_all' / f'seed{args.seed}' / 'pools.npz') as b:
        assert np.array_equal(a['IN_BYTES'][mask], b['IN_BYTES'][mask])
    if attempts:
        raise AssertionError('Unexpected forbidden reads')
    print(json.dumps(dict(seed=args.seed, arms=results, oov_rows=int(mask.sum()),
                          rows=len(mask), forbidden_attempts=attempts)))


if __name__ == '__main__':
    main()
