#!/usr/bin/env python3
"""Offline builder: preserve box noise and add NON-PRIVATE byte tail sums."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.build_team_summary import build_cells
from studio import ports as P
from studio.guard3 import EDGES, LAST_CLIP, PROTO_GROUPS, proto_group


def build(frame, historical, source_sha256):
    if len(frame) != historical['meta']['archive_rows']:
        raise ValueError('Archive sizes differ')
    if build_cells(frame) != historical['cells']:
        raise ValueError('Historical box values/noise do not match this input')
    tail = {f'{protocol}|{port}|{len(EDGES)}': 0 for protocol in PROTO_GROUPS for port in P.CLASS_LABELS}
    for protocol, port, size in frame[['PROTOCOL', 'L4_DST_PORT', 'IN_BYTES']].itertuples(index=False, name=None):
        if size > LAST_CLIP:
            key = f'{proto_group(protocol)}|{P.port_class(port)}|{len(EDGES)}'
            tail[key] += int(size) - LAST_CLIP
    meta = {**historical['meta'], 'version': 'team-tail-summary-nonprivate-v1',
        'archive_sha256': source_sha256, 'last_clip': LAST_CLIP,
        'tail_correction': 'Exact excess over LAST_CLIP per protocol/service; non-private added state',
        'privacy_guarantee_claimed': False, 'paper_numerical_reproduction_claimed': False,
        'note': 'Exact tail release is NON-PRIVATE; historical box noise is unchanged. No DP claim.'}
    return dict(meta=meta, cells=historical['cells'], tail_excess=tail)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--sha256', required=True)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    actual = hashlib.sha256(args.input.read_bytes()).hexdigest()
    if actual != args.sha256:
        raise ValueError('Input checksum mismatch')
    result = build(pd.read_csv(args.input), json.loads(args.base.read_text()), actual)
    result['meta']['base_summary_sha256'] = hashlib.sha256(args.base.read_bytes()).hexdigest()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('x') as stream:
        json.dump(result, stream, separators=(',', ':'), allow_nan=False)
        stream.write('\n')
    print(json.dumps(dict(path=str(args.out), bytes=args.out.stat().st_size,
        tail_bytes_retained=sum(result['tail_excess'].values()), privacy_guarantee_claimed=False)))


if __name__ == '__main__':
    main()
