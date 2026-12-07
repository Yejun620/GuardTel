#!/usr/bin/env python3
"""Offline summary-only diagnostics on the eight already public demo queries.

Reports raw-target error separately from clipped-target/noise error. No model,
Gate, final suite, or scale-specific serious-error threshold is used here.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.executor import ColumnarTable  # noqa: E402
from studio.guard3 import LAST_CLIP, Summary, fits  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--summary', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    summary = Summary(args.summary)
    digest = hashlib.sha256(args.input.read_bytes()).hexdigest()
    if digest != summary.meta['archive_sha256']:
        raise ValueError('Summary provenance does not match the selected archive')
    table = ColumnarTable.from_csv(args.input)
    if table.rows != summary.meta['archive_rows']:
        raise ValueError('Summary/archive row count mismatch')
    queries = json.loads((ROOT / 'app/team_demo_queries.json').read_text())['queries']
    results = []
    for query in queries:
        assert fits(query)
        estimate, sd = summary.answer(query, with_noise=True)
        raw = table.execute(query, table.rows)['estimate']
        if query['aggregate']['function'] == 'sum':
            values = table.arrays['IN_BYTES'][table.mask(query)]
            clipped = float(np.minimum(values, LAST_CLIP).sum())
        else:
            clipped = raw
        results.append(dict(query_id=query['id'], summary_estimate=estimate, noise_sd=sd,
            raw_target=raw, clipped_target=clipped,
            absolute_error_to_raw=abs(estimate - raw),
            relative_error_to_raw=abs(estimate - raw) / abs(raw) if raw else None,
            absolute_error_to_clipped=abs(estimate - clipped),
            clipping_bias=clipped - raw))
    report = dict(date='2026-11-21', scope='100k summary-only public development diagnostics',
        archive_rows=table.rows, archive_sha256=digest,
        summary_sha256=hashlib.sha256(args.summary.read_bytes()).hexdigest(),
        builder_sha256=hashlib.sha256((ROOT / 'scripts/build_team_summary.py').read_bytes()).hexdigest(),
        checker_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        retained_summary_bytes=args.summary.stat().st_size, boxes=len(summary.cells),
        model_or_gate_evaluated=False, final_queries_executed=0,
        privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False,
        serious_error_rate=None, note='100k calibration contract not yet frozen. No reliability claim; noise SD excludes clipping bias.',
        results=results)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
