"""V3-1/V3-2: negative controls on the calibration suite (runbook §6.1). Final suite not read.

V3-1 label shuffle: permute serious labels among answerable queries and rerun the FULL
     selection (all G1/G2 configs, same template folds, one-SE rule). The chosen config's
     out-of-fold SR@70 should collapse to the random level.
V3-2 signal shuffle: permute only the log_d_seed feature and evaluate the frozen G2 config.
V3-3 oracle: the oracle policy reaches the computed floor.
Usage: .conda-inference/bin/python scripts/v3_negative_controls.py [--shuffles 1000]
"""
import argparse
import copy
import importlib.util
import json
import math
from pathlib import Path
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel import metrics as M  # noqa: E402
from guardtel.contract import load_contract  # noqa: E402
from guardtel.features import FEATURE_NAMES  # noqa: E402
from guardtel.offline import calibration_truths, fold_assignment, suite_records  # noqa: E402
from guardtel.serving import ServingContext  # noqa: E402

spec = importlib.util.spec_from_file_location('p3', ROOT / 'scripts/p3_select_gate.py')
P3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P3)


def cv_select(records, folds, contract):
    """Same rule as p3_select_gate: mean OOF SR@70, one-SE, prefer G2 then smaller C/lambda."""
    cov, K = contract['metrics']['coverage'], contract['gate']['cv_folds']
    results = []
    for family, cfg in P3.configs(contract):
        risks = []
        for f in range(K):
            train = [r for r, ff in zip(records, folds) if ff != f]
            test = [r for r, ff in zip(records, folds) if ff == f]
            params = P3.fit(family, cfg, train)
            risks.append(P3.evaluate(P3.scores(params, test), test, cov))
        results.append({'family': family, **cfg, 'mean': float(np.mean(risks)),
                        'se': float(np.std(risks, ddof=1) / math.sqrt(K))})
    best = min(results, key=lambda c: c['mean'])
    within = [c for c in results if c['mean'] <= best['mean'] + best['se']]
    return min(within, key=lambda c: (c['family'] != 'G2', c.get('lambda', c.get('C')), c.get('disagreement', '')))


def fixed_g2_cv(records, folds, contract, lam=4, disagreement='d_seed'):
    cov, K = contract['metrics']['coverage'], contract['gate']['cv_folds']
    params = P3.fit('G2', {'disagreement': disagreement, 'lambda': lam}, records)
    return float(np.mean([P3.evaluate(P3.scores(params, [r for r, ff in zip(records, folds) if ff == f]),
                                      [r for r, ff in zip(records, folds) if ff == f], cov) for f in range(K)]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--shuffles', type=int, default=1000)
    args = ap.parse_args()
    contract = load_contract(require_frozen=True)
    queries = json.loads((ROOT / contract['suites']['calibration']['path']).read_text())['queries']
    records = suite_records(queries, ServingContext(contract), contract, calibration_truths(contract))
    folds = np.array(fold_assignment(records, contract))
    answerable = [i for i, r in enumerate(records) if r['answerable']]
    labels = np.array([bool(records[i]['serious']) for i in answerable])

    started = time.perf_counter()
    real = cv_select(records, folds, contract)
    base_rate = float(labels.mean())

    rng = np.random.default_rng(20261109)
    shuffled_sr, chosen = [], {}
    for _ in range(args.shuffles):
        perm = rng.permutation(labels)
        recs = [dict(r) for r in records]
        for i, y in zip(answerable, perm):
            recs[i]['serious'] = bool(y)
        c = cv_select(recs, folds, contract)
        shuffled_sr.append(c['mean'])
        key = f"{c['family']}:{c.get('C', c.get('lambda'))}:{c.get('disagreement', '')}"
        chosen[key] = chosen.get(key, 0) + 1
    shuffled_sr = np.array(shuffled_sr)

    # V3-2 signal shuffle (fixed frozen config).
    i_d = FEATURE_NAMES.index('log_d_seed')
    signal_sr = []
    for _ in range(args.shuffles):
        recs = copy.deepcopy(records)
        vals = rng.permutation([recs[i]['signal']['features'][i_d] for i in answerable])
        for i, v in zip(answerable, vals):
            recs[i]['signal']['features'][i_d] = float(v)
        signal_sr.append(fixed_g2_cv(recs, folds, contract))
    signal_sr = np.array(signal_sr)

    # V3-3 oracle floor.
    lab = np.array([bool(r['serious']) for r in records])
    ans = np.array([r['answerable'] for r in records])
    oracle = M.selective_risk(lab.astype(float), lab, ans, contract['metrics']['coverage'])['risk']

    q01 = float(np.quantile(shuffled_sr, 0.01))
    result = {
        'shuffles': args.shuffles, 'seconds': round(time.perf_counter() - started, 1),
        'real_selection': real, 'real_cv_sr': real['mean'], 'base_rate': base_rate,
        'label_shuffle': {'median': float(np.median(shuffled_sr)), 'q01': q01,
                          'min': float(shuffled_sr.min()), 'p_value': float((1 + (shuffled_sr <= real['mean']).sum()) / (1 + len(shuffled_sr))),
                          'chosen_configs': chosen},
        'signal_shuffle': {'median': float(np.median(signal_sr)), 'min': float(signal_sr.min()),
                           'frozen_unshuffled': fixed_g2_cv(records, folds, contract)},
        'oracle_sr': oracle,
        'checks': {
            'label_shuffle_median_near_random': abs(float(np.median(shuffled_sr)) - base_rate) <= 0.05,
            'real_below_shuffle_q01': real['mean'] < q01,
            'signal_shuffle_median_ge_0.25': float(np.median(signal_sr)) >= 0.25,
            'oracle_matches_0.052': abs(oracle - 0.05204460966542751) < 1e-12},
        'final_suite_read': False}
    result['passed'] = all(result['checks'].values())
    out = ROOT / 'runs/v3'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'negative_controls.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'real_selection'}, indent=1))
    sys.exit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
