#!/usr/bin/env python3
"""Offline construction of non-private Bilol retained evidence for the 100k archive.

Only this preparation process reads records. The serving bundle contains no raw
rows, query labels, neural weights, or historical query catalogues.
"""
import argparse
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]


def build(destination):
    from app.bilol_backend import digest, verify_sources
    from app.bilol_vendor.calibration.retained_evidence import build, save
    source_hash = verify_sources()
    index = json.loads((ROOT/'artifacts/serving/final_demo_v1/serving_index.json').read_text())
    contract = index['contract']
    archive = ROOT/contract['archive_path']
    if digest(archive) != contract['archive_sha256']:
        raise ValueError('Unexpected preparation archive')
    with archive.open(newline='') as stream:
        rows = [{k: int(v) for k, v in row.items()} for row in csv.DictReader(stream)]
    if len(rows) != contract['archive_rows']:
        raise ValueError('Preparation row-count mismatch')
    evidence = build(rows)
    fine = 'artifacts/research/guard_refinement_v1/synopsis'
    config = dict(version='bilol-integration-v1', archive_rows=len(rows),
                  archive_sha256=contract['archive_sha256'],
                  upstream_manifest_sha256=source_hash, fine_synopsis=fine,
                  fine_metadata_sha256=digest(ROOT/fine/'metadata.json'),
                  transferred_policy=dict(name='combined', min_support=0, max_relative_se=.02),
                  threshold_refitted=False, calibrated_for_current_archive=False,
                  model_weights_modified=False, privacy_guarantee_claimed=False,
                  scope='Selected serving kernels; not a complete branch merge or source benchmark reproduction')
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    size = save(evidence, destination/'coarse.bin')
    (destination/'integration.json').write_text(json.dumps(config, indent=2)+'\n')
    files = {p.name: dict(sha256=digest(p), bytes=p.stat().st_size)
             for p in (destination/'coarse.bin', destination/'integration.json')}
    manifest = dict(version=1, files=files, preparation_only_raw_access=True,
                    privacy_guarantee_claimed=False, raw_rows_retained=False,
                    notes='Binary holds counts, byte sums, duration sums/maxima in 4352 public cells; exact and non-private')
    (destination/'manifest.json').write_text(json.dumps(manifest, indent=2)+'\n')
    return dict(bundle=str(destination), coarse_bytes=size, archive_rows=len(rows),
                upstream_manifest_sha256=source_hash)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'artifacts/integration/bilol_v1')
    print(json.dumps(build(parser.parse_args().output)))
