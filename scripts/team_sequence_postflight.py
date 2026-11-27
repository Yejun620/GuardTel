#!/usr/bin/env python3
"""CPU banks and audited public-suite evaluation for a completed sequence stage.

All training seeds are retained. No reserved/final queries are read or scored.
Serving finishes for all seeds before the offline raw query answers are opened.
"""
import argparse
from collections import defaultdict
import contextlib
import copy
import json
from pathlib import Path
import shutil
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'src'))
from scripts.team_scale_postflight import audited, digest, item, write


def package(run, expected, archive_sha):
    summary = json.loads((run / 'summary.json').read_text())
    progress = json.loads((run / 'progress.json').read_text())
    resolved = json.loads((run / 'resolved_config.json').read_text())
    if (summary['training_rows'] != 100000 or summary['epochs'] != expected['training']['epochs']
            or summary['source_sha256'] != archive_sha or summary['seed'] != expected['seed']
            or progress['state'] != 'completed' or not all(summary['checks'].values())):
        raise ValueError('Incomplete or mismatched training job')
    for key in ('seed', 'transforms', 'model', 'training', 'generation', 'embedding_columns', 'embedding_size'):
        if resolved[key] != expected[key]:
            raise ValueError('Scientific setting changed: ' + key)
    dim = expected['embedding_size']
    names = ['model.pth', 'model_init_params.pkl', 'preprocessors.pkl', 'resolved_config.json']
    names += [f'{kind}_dim{dim}_trees100_{suffix}' for kind in ('PORT', 'PROTOCOL')
              for suffix in ('ann.ann', 'idx_map.json')]
    manifest = dict(artifact_version=f'sequence_{run.parent.name}_seed{expected["seed"]}',
                    archive_sha256=archive_sha, privacy_guarantee_claimed=False,
                    paper_numerical_reproduction_claimed=False,
                    files={name: dict(sha256=digest(run / name), bytes=(run / name).stat().st_size)
                           for name in names})
    path = run / 'manifest.json'
    if path.exists():
        if json.loads(path.read_text()) != manifest:
            raise ValueError('Model bundle manifest changed')
    else:
        write(path, manifest)
    return digest(path)


def bank(stage, seed):
    specification = json.loads((stage / 'stage_manifest.json').read_text())
    job = specification['jobs'][str(seed)]
    cfg = json.loads((ROOT / job['config']).read_text())
    run = ROOT / job['out']
    sha = package(run, cfg, specification['archive_sha256'])
    from app.native_bundle import NativeBundleGenerator
    from guardtel.query import COLUMNS
    import torch
    torch.set_num_threads(1)
    with contextlib.redirect_stdout(sys.stderr):
        generator = NativeBundleGenerator(run, sha)
    target = stage / 'runtime' / f'seed{seed}'
    target.mkdir(parents=True, exist_ok=True)
    path = target / 'pools.npz'
    if path.exists():
        recorded = json.loads((target / 'pool_provenance.json').read_text())
        if recorded['sha256'] != digest(path) or recorded['model_manifest_sha256'] != sha:
            raise ValueError('Existing pool provenance changed')
        return
    blocks = []
    for draw in specification['contract']['pool_seeds']:
        records = generator.sample(draw, specification['contract']['per_pool_rows'])
        blocks.append(np.array([[row[column] for column in COLUMNS] for row in records], dtype=np.int64))
        write(target / 'progress.json', dict(state='generating', completed_draw=draw,
                                             final_queries_executed=0))
    data = np.concatenate(blocks)
    if data.min() < 0:
        raise ValueError('Negative generated field')
    dtype = np.int32 if data.max() <= np.iinfo(np.int32).max else np.int64
    with path.with_suffix('.npz.tmp').open('wb') as stream:
        np.savez(stream, **{column: data[:, i].astype(dtype) for i, column in enumerate(COLUMNS)})
    path.with_suffix('.npz.tmp').replace(path)
    write(target / 'pool_provenance.json', dict(sha256=digest(path), model_manifest_sha256=sha,
                                               rows=len(data), final_queries_executed=0))
    # Diagnostic: inverse the actual float32 training encoding, without any query suite.
    import pandas as pd
    encoded = pd.read_parquet(run / 'training.parquet')[generator.pre['encoded_columns']].astype('float32')
    decoded = encoded.copy()
    for transform in reversed(generator.pre['transforms']):
        decoded = transform.inverse_transform(decoded)
    raw = pd.read_csv(run / 'reference_input.csv')
    numeric = ['IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS']
    codec = {}
    for column in numeric:
        recovered = np.rint(decoded[column].to_numpy()).clip(0)
        actual = raw[column].to_numpy()
        if not np.isfinite(recovered).all():
            raise ValueError('Non-finite codec roundtrip')
        codec[column] = dict(sum_relative_error=float(abs(recovered.sum()-actual.sum()) / max(1, actual.sum())),
                             fraction_exact=float(np.mean(recovered == actual)))
    write(target / 'codec_roundtrip.json', dict(columns=codec, final_queries_executed=0,
                                               privacy_guarantee_claimed=False))
    write(target / 'progress.json', dict(state='completed', final_queries_executed=0))


def aggregate(reports, suite):
    result = {}
    for policy in ('answer_all', 'g2', 'summary_only', 'hybrid'):
        result[policy] = {}
        for key in ('answered', 'serious_errors', 'coverage', 'serious_rate_among_answers'):
            values = [r['suites'][suite]['overall'][policy][key] for r in reports.values()]
            defined = [v for v in values if v is not None]
            result[policy][key] = dict(mean=float(np.mean(defined)) if defined else None,
                                      defined_seeds=len(defined), total_seeds=len(values),
                                      seed_sample_sd=float(np.std(defined, ddof=1)) if len(defined) > 1 else None)
    return result


def evaluate(stage):
    from scripts.check_team_integration import summarize
    specification = json.loads((stage / 'stage_manifest.json').read_text())
    contract = specification['contract']
    suites = {}
    for name in ('development', 'calibration'):
        spec = contract['suites'][name]
        if digest(ROOT / spec['path']) != spec['sha256']:
            raise ValueError('Public query suite changed')
        suites[name] = json.loads((ROOT / spec['path']).read_text())['queries']
    queries = suites['development'] + suites['calibration']
    all_rows = {}
    for seed in specification['seeds']:
        target = stage / 'runtime' / f'seed{seed}'
        references = {f'seed{other}': item(ROOT / specification['jobs'][str(other)]['out'] / 'synthetic.csv')
                      for other in specification['seeds'] if other != seed}
        index = dict(contract=contract, pools=item(target / 'pools.npz'), references=references,
                     summary=item(ROOT / specification['summary']), threshold=None,
                     privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False)
        write(target / 'serving_index.json', index)
        cal = audited(target, suites['calibration'], describe=True)
        scores = np.array([row['g2_score'] for row in cal])
        if not np.isfinite(scores).all():
            raise ValueError('Non-finite calibration signals')
        index['threshold'] = float(np.quantile(scores, .7, method='inverted_cdf'))
        write(target / 'serving_index.json', index)
        all_rows[seed] = audited(target, queries)
        write(target / 'predictions.json', all_rows[seed])
    # Separate offline evaluator phase: every serving decision above is fixed.
    from guardtel.executor import ColumnarTable
    from guardtel.metrics import serious
    from scripts.analyze_team_uncertainty import paired_bootstrap
    if digest(ROOT / contract['archive_path']) != contract['archive_sha256']:
        raise ValueError('Archive changed')
    table = ColumnarTable.from_csv(ROOT / contract['archive_path'])
    labels = {q['id']: dict(truth=table.execute(q, table.rows)['estimate']) for q in queries}
    total_bytes = float(table.arrays['IN_BYTES'].sum())
    reports = {}
    for seed, rows in all_rows.items():
        report = dict(seed=seed, suites={}, final_queries_executed=0,
                      threshold_uses_oracle_labels=False, privacy_guarantee_claimed=False,
                      paper_numerical_reproduction_claimed=False)
        split = len(suites['development'])
        for name, subset in [('development', rows[:split]), ('calibration', rows[split:])]:
            error = dict(count=[], sum=[])
            for row in subset:
                function = row['query']['aggregate']['function']
                denominator = table.rows if function == 'count' else total_bytes
                error[function].append(abs(row['model_estimate']-labels[row['query']['id']]['truth']) / denominator)
            report['suites'][name] = dict(
                overall=summarize(subset, labels, contract),
                strata={s: summarize([r for r in subset if r['query']['stratum'] == s], labels, contract)
                        for s in ('operator', 'general')},
                normalized_model_error={f: float(np.mean(v)) for f, v in error.items()})
        counts = defaultdict(lambda: np.zeros(4, int))
        strata = {}
        for row in rows[:split]:
            q = row['query']; truth = labels[q['id']]['truth']
            a = row['g2_decision'] == 'ANSWER'; b = row['estimate'] is not None
            counts[q['group']] += np.array([a, bool(serious(row['model_estimate'], truth, q, contract)) if a else False,
                                          b, bool(serious(row['estimate'], truth, q, contract)) if b else False], int)
            strata[q['group']] = q['stratum']
        report['development_group_bootstrap'] = paired_bootstrap(
            list(counts.values()), [strata[g] for g in counts], 10000, seed=20261124)
        write(stage / 'runtime' / f'seed{seed}' / 'evaluation.json', report)
        reports[str(seed)] = report
    result = dict(scope='Exploratory development/calibration replication after previous final; no new final claim',
                  seeds=reports, aggregate={s: aggregate(reports, s) for s in suites},
                  all_seeds_reported=True, best_seed_selected=False, automatically_promoted=False,
                  final_queries_executed=0, forbidden_attempts=[], offline_modules_imported=[],
                  privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False)
    # Compare to the already archived original 100k development results only.
    baseline = ROOT / 'runs/team_seed_stability_2026-11-21/100k/comparison.json'
    original = json.loads(baseline.read_text())
    result['original_development_baseline'] = original['aggregate']['development']
    if stage.name == 'stage1_seed_extension':
        combined = {f'old_{s}': r for s, r in original['seeds'].items()}
        combined.update({f'new_{s}': r for s, r in reports.items()})
        result['combined_six_seed_development'] = aggregate(combined, 'development')
    write(stage / 'comparison.json', result)
    print(json.dumps(dict(state='completed', stage=stage.name, aggregate=result['aggregate']), indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', type=Path, required=True)
    parser.add_argument('--bank-seed', type=int)
    args = parser.parse_args()
    if args.bank_seed is None:
        evaluate(args.stage.resolve())
    else:
        bank(args.stage.resolve(), args.bank_seed)


if __name__ == '__main__':
    main()
