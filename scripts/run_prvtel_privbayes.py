"""CPU launcher for the pinned PrvTel PrivBayes stage, with audited import repair.

Positive epsilon exercises the noise path; this is not a whole-system DP release.
Outputs include raw-derived intermediate files and belong only in local runs/.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import shutil
import sys
import time
from types import SimpleNamespace

sys.dont_write_bytecode = True
for setting in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
    os.environ[setting] = '1'

from prvtel_privbayes_runtime import ROOT, load_runtime, sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path, help='A new directory inside local runs/. Never overwritten.')
    parser.add_argument('--epsilon', type=float, default=2.0, help='Upstream epsilon argument; not an audited total budget.')
    parser.add_argument('--ip-cols', nargs='*', default=[], help='IP address columns; empty for the selected NF-UNSW schema.')
    parser.add_argument('--drop-cols', nargs='*', default=[])
    parser.add_argument('--workers', type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    if not math.isfinite(args.epsilon) or args.epsilon <= 0:
        parser.error('--epsilon must be finite and positive; zero disables upstream noise.')
    source, output = args.input.resolve(), args.out.resolve()
    if not source.is_file():
        parser.error(f'Input CSV does not exist: {source}')
    if not output.is_relative_to((ROOT / 'runs').resolve()) or output == (ROOT / 'runs').resolve():
        parser.error('--out must be a new subdirectory inside this project\'s ignored runs/ directory.')
    if output.exists():
        parser.error('Output already exists; choose a new --out to preserve prior runs.')
    entry, provenance = load_runtime(args.workers)
    import numpy as np
    import pandas as pd
    from threadpoolctl import threadpool_limits
    frame = pd.read_csv(source)
    if len(frame) < 2 or len(frame.columns) < 2:
        parser.error('PrivBayes requires at least two rows and two retained non-key attributes.')
    unknown = set(args.ip_cols + args.drop_cols) - set(frame.columns)
    if unknown or set(args.ip_cols) & set(args.drop_cols):
        parser.error(f'Unknown or conflicting IP/drop columns: {sorted(unknown or set(args.ip_cols) & set(args.drop_cols))}')
    expected_columns = [c for c in frame.columns if c not in args.drop_cols]
    if len(expected_columns) < 2:
        parser.error('At least two retained attributes are required.')
    output.mkdir(parents=True, exist_ok=False)
    local_input = output / 'input.csv'
    shutil.copyfile(source, local_input)
    report = dict(status='running', created_at=datetime.now(timezone.utc).isoformat(),
                  input_path=str(source), input_sha256=sha256(source), input_rows=len(frame),
                  parameters=dict(epsilon_argument=args.epsilon, ip_columns=args.ip_cols,
                                  drop_columns=args.drop_cols, bayesian_degree=1,
                                  categorical_threshold=10, histogram_bins=100,
                                  describer_seed=0, generator_seed=0, cpu_workers=args.workers),
                  runtime=provenance, privacy_guarantee_validated=False,
                  scope='CPU dependency/compatibility validation of native PrivBayes; no VAE training or private serving release.',
                  privacy_review_pending=['Total privacy-budget composition',
                                          'Public vs data-derived domains, ranges, row count and metadata',
                                          'Native fixed seeds and release randomness',
                                          'Raw-derived intermediate artifacts must not enter serving'])
    manifest = output / 'manifest.json'
    def save():
        manifest.write_text(json.dumps(report, indent=2) + '\n')
    save()
    started = time.perf_counter()
    try:
        with threadpool_limits(limits=1):
            entry.apply_privbayes_noise(SimpleNamespace(
                input_data=str(local_input), processed_data_path=str(output / 'processed.csv'),
                synthetic_data_path=str(output / 'synthetic.csv'), epsilon=args.epsilon,
                ip_cols=args.ip_cols, drop_cols=args.drop_cols or None))
        synthetic = pd.read_csv(output / 'synthetic.csv')
        if len(synthetic) != len(frame) or list(synthetic.columns) != expected_columns:
            raise RuntimeError('Generated row count or schema differs from the retained input.')
        # This reduced telemetry launcher expects complete finite numeric fields
        # plus explicitly declared IPv4 strings, as used by the smoke checks.
        numeric = synthetic.drop(columns=args.ip_cols).select_dtypes(include='number')
        if synthetic.isna().any().any() or not np.isfinite(numeric.to_numpy()).all():
            raise RuntimeError('Generated data contains missing or non-finite values.')
        report.update(status='completed', generated_rows=len(synthetic), columns=list(synthetic.columns),
                      checks=dict(row_count=True, schema=True, finite_numeric=True, no_missing=True),
                      elapsed_seconds=time.perf_counter()-started,
                      artifacts={p.name:dict(bytes=p.stat().st_size, sha256=sha256(p))
                                 for p in sorted(output.iterdir()) if p.is_file() and p != manifest})
    except Exception as error:
        report.update(status='failed', error=f'{type(error).__name__}: {error}',
                      elapsed_seconds=time.perf_counter()-started)
        save()
        raise
    save()
    print(json.dumps(dict(status=report['status'], manifest=str(manifest), rows=len(synthetic),
                          privacy_guarantee_validated=False)))


if __name__ == '__main__':
    main()
