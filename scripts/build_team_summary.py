#!/usr/bin/env python3
"""Build a provenance-stamped research summary for a selected archive.

Offline only. Mirrors Sunghyun's count/clipped-IN_BYTES box layout and noise.
The fixed public research seed provides reproducibility, NOT a privacy guarantee.
No existing or frozen summary is overwritten; no query suites are read.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from studio import ports as P  # noqa: E402
from studio.guard3 import EDGES, LAST_CLIP, PROTO_GROUPS, bucket_clip, byte_bucket, proto_group  # noqa: E402


def build_cells(frame, seed=20261116, epsilon_count=0.5, epsilon_sum=0.5):
    """Same all-box support and clipping as the historical GuardTel-3 table."""
    if epsilon_count <= 0 or epsilon_sum <= 0:
        raise ValueError('Noise scale parameters must be positive')
    counts, sums = {}, {}
    for protocol, port, size in frame[['PROTOCOL', 'L4_DST_PORT', 'IN_BYTES']].itertuples(index=False, name=None):
        if any(not np.isfinite(v) or int(v) != v for v in (protocol, port, size)):
            raise ValueError('Flow fields must contain finite integers')
        if size < 0 or not 0 <= port <= 65535 or not 0 <= protocol <= 255:
            raise ValueError('Flow fields out of range')
        bucket = byte_bucket(size)
        key = f'{proto_group(protocol)}|{P.port_class(port)}|{bucket}'
        counts[key] = counts.get(key, 0) + 1
        sums[key] = sums.get(key, 0) + min(int(size), bucket_clip(bucket))
    rng = np.random.default_rng(seed)
    cells = {}
    for protocol in PROTO_GROUPS:
        for port in P.CLASS_LABELS:
            for bucket in range(len(EDGES) + 1):
                key = f'{protocol}|{port}|{bucket}'
                n = counts.get(key, 0) + rng.laplace(0, 1 / epsilon_count)
                s = sums.get(key, 0) + rng.laplace(0, bucket_clip(bucket) / epsilon_sum)
                cells[key] = [round(float(n), 2), round(float(s), 1)]
    return cells


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--rows', type=int, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error('Output already exists; choose a new development artifact path')
    actual = hashlib.sha256(args.input.read_bytes()).hexdigest()
    if actual != args.sha256:
        raise ValueError('Input checksum mismatch')
    frame = pd.read_csv(args.input)
    if len(frame) != args.rows or args.rows <= 0:
        raise ValueError('Input row count mismatch')
    cells = build_cells(frame)
    meta = dict(version='team-summary-research-v1', archive_rows=len(frame),
        archive_sha256=actual, epsilon_total=1.0, epsilon_count=0.5, epsilon_sum=0.5,
        mechanism='Laplace box noise with a fixed public seed, for research reproducibility',
        noise_seed=20261116, boxes=len(cells), edges_in_bytes=EDGES, last_clip=LAST_CLIP,
        clipping='SUM target is bucket-clipped IN_BYTES; raw SUM may have systematic clipping bias',
        privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False,
        note='Public fixed noise seed and non-private model: no DP guarantee claimed')
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as stream:
        json.dump(dict(meta=meta, cells=cells), stream, separators=(',', ':'), allow_nan=False)
        stream.write('\n')
    print(json.dumps(dict(path=str(args.out), rows=len(frame), boxes=len(cells),
        bytes=args.out.stat().st_size, sha256=hashlib.sha256(args.out.read_bytes()).hexdigest(),
        privacy_guarantee_claimed=False), indent=2))


if __name__ == '__main__':
    main()
