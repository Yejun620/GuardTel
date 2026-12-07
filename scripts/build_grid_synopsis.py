#!/usr/bin/env python3
"""Offline construction from raw records; no workload, oracle or final reads."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]
from guardtel.query import COLUMNS
from studio.ports import KNOWN_PORTS


def public_cuts(level):
    base = json.loads((ROOT/'configs/evaluation/contract_v1.json').read_text())['calibration']['grids']
    stride = dict(coarse=4, medium=2, fine=1)[level]
    result = {}
    for column in COLUMNS:
        values = list(base[column])
        if column == 'L4_DST_PORT':
            values += [p.port for p in KNOWN_PORTS]
        if column == 'IN_BYTES':
            values += [128, 1024, 8192, 65536]
        values = sorted(set(values))
        if column != 'PROTOCOL':
            values = sorted(set(values[::stride] + values[-1:]))
        result[column] = sorted({0, *values, *(v+1 for v in values)})
    return result


def build(frame, cuts, directory, source_sha256):
    directory = Path(directory)
    if directory.exists():
        raise FileExistsError('Preserve existing synopsis')
    values = frame[list(COLUMNS)].to_numpy(dtype=np.int64)
    if np.any(values < 0):
        raise ValueError('Nonnegative schema required')
    codes = np.column_stack([np.searchsorted(cuts[c], values[:, i], side='right')-1 for i, c in enumerate(COLUMNS)])
    unique, inverse, counts = np.unique(codes, axis=0, return_inverse=True, return_counts=True)
    sums = np.zeros(len(counts), np.int64)
    np.add.at(sums, inverse, values[:, list(COLUMNS).index('IN_BYTES')])
    if int(sum(map(int, sums))) != sum(map(int, values[:, list(COLUMNS).index('IN_BYTES')])):
        raise ValueError('SUM overflow')
    if unique.max() >= 65536:
        raise ValueError('Public bins exceed uint16 inventory')
    directory.mkdir(parents=True)
    np.savez(directory/'cells.npz', codes=unique.astype(np.uint16), counts=counts.astype(np.int32), sums=sums)
    metadata = dict(version='nonprivate-public-joint-grid-v1', columns=list(COLUMNS), cuts=cuts,
                    archive_rows=len(frame), archive_sha256=source_sha256, observed_cells=len(counts),
                    cells_sha256=hashlib.sha256((directory/'cells.npz').read_bytes()).hexdigest(),
                    constructor='Counts and nonnegative IN_BYTES totals per observed joint bin; no row IDs or workload answers',
                    grid_source='Previously frozen public literal grids plus public destination-service list; numeric comparison endpoints include v and v+1',
                    privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False)
    (directory/'metadata.json').write_text(json.dumps(metadata, indent=2)+'\n')
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--level', choices=['coarse', 'medium', 'fine'], required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if hashlib.sha256(args.input.read_bytes()).hexdigest() != args.sha256:
        raise ValueError('Archive changed')
    result = build(pd.read_csv(args.input), public_cuts(args.level), args.out, args.sha256)
    print(json.dumps(dict(cells=result['observed_cells'], rows=result['archive_rows'], level=args.level)))


if __name__ == '__main__':
    main()
