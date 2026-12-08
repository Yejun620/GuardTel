"""Publish one capture from the local retained-only PrvTel experiment format."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.temporal_guard import SCHEMA, TemporalArchive


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_counts(values):
    if values.dtype.kind not in 'ui' or np.any(values < 0) or np.any(values >= 2**62):
        raise ValueError('Expected retained integer counter data')
    return values.astype(np.int64)


def export(source, capture, anchors=None, estimates=None):
    meta_path = source / 'metadata.json'
    marginal_path = source / 'marginals.npz'
    meta = json.loads(meta_path.read_text())
    record = meta['captures'][capture]
    protocols = meta['protocols']
    if protocols != ['tcp', 'udp', 'other']:
        raise ValueError('The local archive adapter expects TCP/UDP/other columns')
    if meta.get('reference_rows', meta['archive_rows']) != meta['archive_rows']:
        raise ValueError('A sampled archive cannot certify full population counts')
    with np.load(marginal_path, allow_pickle=False) as saved:
        total = validate_counts(saved['counts'])
    if total.shape != (meta['bucket_count'], len(protocols)) or int(total.sum()) != meta['archive_rows']:
        raise ValueError('Metadata and retained count dimensions do not match')
    lo, count = record['offset'], record['bucket_count']
    if lo < 0 or count <= 0 or lo + count > len(total):
        raise ValueError('Capture outside the archived grid')
    span = slice(lo, lo + count)
    if int(total[span].sum()) != record['rows']:
        raise ValueError('Capture and retained count totals do not match')

    profiles = {}

    def set_bounds(key, lower, upper):
        profiles[key] = {'bounds': [[int(a), int(b)] for a, b in zip(lower, upper, strict=True)]}

    for j, protocol in enumerate(protocols):
        set_bounds(protocol, total[span, j], total[span, j])
    total_flows = total[span].sum(axis=1)
    set_bounds('all', total_flows, total_flows)
    set_bounds('icmp', np.zeros(count, dtype=int), total[span, 2])
    if anchors is not None:
        with np.load(anchors, allow_pickle=False) as saved:
            if (saved['metadata_hash'].item() != digest(meta_path)
                    or saved['marginals_hash'].item() != digest(marginal_path)
                    or saved['coarse_edges'].tolist() != [0, 1, 4, 8, 32]):
                raise ValueError('Packet anchors do not match the retained archive')
            coarse = validate_counts(saved['protocol_histogram'])
            mass = validate_counts(saved['protocol_short_mass'])
        if (coarse.shape != (*total.shape, 5) or mass.shape != total.shape
                or not np.array_equal(coarse.sum(axis=-1), total)
                or np.any(mass < coarse[..., 1]) or np.any(mass > 3 * coarse[..., 1])):
            raise ValueError('Packet anchors conflict with the retained archive')
        for j, protocol in enumerate(protocols):
            bucket = coarse[span, j]
            for name, values in (('1-3', bucket[:, 1]), ('8+', bucket[:, 3:].sum(axis=1)),
                                 ('32+', bucket[:, 4])):
                set_bounds(f'{protocol}:packets:{name}', values, values)
            set_bounds(f'{protocol}:packets:16+', bucket[:, 4], bucket[:, 3:].sum(axis=1))
            beyond_one = mass[span, j] - bucket[:, 1]
            four_plus = bucket[:, 2:].sum(axis=1)
            set_bounds(f'{protocol}:packets:2+', four_plus + (beyond_one + 1) // 2,
                       four_plus + np.minimum(beyond_one, bucket[:, 1]))

    step = meta['bucket_seconds']
    start = datetime.fromtimestamp(record['first_bucket_utc'] * step, timezone.utc).isoformat()
    binding = dict(capture=capture, metadata_sha256=digest(meta_path), marginals_sha256=digest(marginal_path))
    if estimates is not None:
        generated = json.loads(estimates.read_text())
        if generated['binding'] != binding:
            raise ValueError('Generated count series use a different archive or capture')
        for key, witnesses in generated['profiles'].items():
            profiles.setdefault(key, {})['witnesses'] = witnesses
    bundle = dict(schema=SCHEMA, archive=capture, start=start, step_seconds=step, bins=count,
                  privacy_guarantee_claimed=False, profiles=profiles, binding=binding)
    TemporalArchive(bundle)
    return bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Retained model/bundle directory')
    parser.add_argument('capture')
    parser.add_argument('output', type=Path)
    parser.add_argument('--anchors', type=Path, help='Retained protocol packet histogram')
    parser.add_argument('--estimates', type=Path, help='Bound, precomputed model count series')
    args = parser.parse_args()
    data = export(args.source, args.capture, args.anchors, args.estimates)
    with args.output.open('x', encoding='utf-8') as target:
        json.dump(data, target, allow_nan=False, separators=(',', ':'))
        target.write('\n')


if __name__ == '__main__':
    main()
