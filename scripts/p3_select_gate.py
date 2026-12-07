"""P3-2..P3-4: select, refit and threshold the combined gate on calibration only.

- 5-fold CV grouped by template over every G1 C and G2 (d, lambda); criterion mean
  out-of-fold SR@70; one-standard-error rule preferring G2, then smaller C/lambda.
- Refit on all calibration; t* = score of the k-th lowest answerable query, k = round(0.7 n).
- Transfer diagnostics (report only): out-of-fold coverage drift at a train-fold t*,
  and complexity-held-out checks.
Writes configs/release/gate_v1.json and runs/p3/cv_report.json. Final suite not read.
"""
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel import gate as G  # noqa: E402
from guardtel import metrics as M  # noqa: E402
from guardtel.baselines import SIMPLE_BASELINES, finite, score  # noqa: E402
from guardtel.contract import load_contract, sha256_file  # noqa: E402
from guardtel.offline import calibration_truths, fold_assignment, suite_records  # noqa: E402
from guardtel.serving import ServingContext  # noqa: E402


def configs(contract):
    g = contract['gate']
    out = [('G1', {'C': c}) for c in g['G1']['C']]
    out += [('G2', {'disagreement': d, 'lambda': lam}) for d in g['G2']['disagreement'] for lam in g['G2']['lambda']]
    return out


def fit(family, cfg, records):
    if family == 'G2':
        return G.fit_g2(cfg['disagreement'], cfg['lambda'])
    train = [r for r in records if r['answerable']]
    return G.fit_g1([r['signal']['features'] for r in train], [bool(r['serious']) for r in train], cfg['C'])


def scores(params, records):
    return np.array([G.apply(params, r['signal']['features']) if r['answerable'] else math.inf for r in records])


def threshold(score_values, records, coverage):
    ans = np.array([r['answerable'] for r in records])
    k = min(M.answer_count(len(records), coverage), int(ans.sum()))
    return float(np.sort(score_values[ans])[k - 1])


def evaluate(score_values, records, coverage):
    lab = np.array([bool(r['serious']) for r in records])
    ans = np.array([r['answerable'] for r in records])
    return M.selective_risk(score_values, lab, ans, coverage)['risk']


def at_threshold(score_values, records, t):
    ans = np.array([r['answerable'] for r in records])
    chosen = ans & (score_values <= t)
    bad = sum(bool(r['serious']) for r, c in zip(records, chosen) if c)
    return {'coverage': float(chosen.mean()), 'risk': bad / chosen.sum() if chosen.sum() else None}


def main():
    contract = load_contract(require_frozen=True)
    cov = contract['metrics']['coverage']
    queries = json.loads((ROOT / contract['suites']['calibration']['path']).read_text())['queries']
    ctx = ServingContext(contract)
    records = suite_records(queries, ctx, contract, calibration_truths(contract))
    folds = np.array(fold_assignment(records, contract))
    K = contract['gate']['cv_folds']

    cv = []
    for family, cfg in configs(contract):
        fold_risk, drift = [], []
        for f in range(K):
            train = [r for r, ff in zip(records, folds) if ff != f]
            test = [r for r, ff in zip(records, folds) if ff == f]
            params = fit(family, cfg, train)
            fold_risk.append(evaluate(scores(params, test), test, cov))
            t = threshold(scores(params, train), train, cov)
            drift.append(at_threshold(scores(params, test), test, t))
        cv.append({'family': family, **cfg, 'fold_sr': fold_risk, 'mean_sr': float(np.mean(fold_risk)),
                   'se_sr': float(np.std(fold_risk, ddof=1) / math.sqrt(K)), 'oof_threshold_transfer': drift})
    best = min(cv, key=lambda c: c['mean_sr'])
    within = [c for c in cv if c['mean_sr'] <= best['mean_sr'] + best['se_sr']]
    chosen = min(within, key=lambda c: (c['family'] != 'G2', c.get('lambda', c.get('C')), c.get('disagreement', '')))

    # Same CV for the simple baselines (reference only; they need no fitting).
    baseline_cv = {}
    for policy in SIMPLE_BASELINES:
        s = np.array([finite(score(policy, r['signal'])) if r['answerable'] else math.inf for r in records])
        baseline_cv[policy] = [evaluate(s[folds == f], [r for r, ff in zip(records, folds) if ff == f], cov)
                               for f in range(K)]

    family = chosen['family']
    cfg = {k: chosen[k] for k in (('C',) if family == 'G1' else ('disagreement', 'lambda'))}
    params = fit(family, cfg, records)
    s_all = scores(params, records)
    t_star = threshold(s_all, records, cov)

    # Complexity-held-out check (report only).
    held_out = {}
    for k in (1, 2, 3):
        train = [r for r in records if r['complexity'] != k]
        test = [r for r in records if r['complexity'] == k]
        p = fit(family, cfg, train)
        held_out[str(k)] = {'sr_at_coverage': evaluate(scores(p, test), test, cov),
                            'at_train_threshold': at_threshold(scores(p, test), test, threshold(scores(p, train), train, cov))}

    baseline_thresholds = {}
    for policy in SIMPLE_BASELINES:
        s = np.array([finite(score(policy, r['signal'])) if r['answerable'] else math.inf for r in records])
        baseline_thresholds[policy] = threshold(s, records, cov)

    gate_doc = {'version': 1, 'contract_sha256': sha256_file(ROOT / 'configs/evaluation/contract_v1.json'),
                'calibration_sha256': contract['suites']['calibration']['sha256'],
                'pool_sha256': ctx.pool_manifest['sha256'], 'params': params, 'threshold': t_star,
                'threshold_rule': 'score of the round(0.7*n)-th lowest answerable calibration query; ANSWER iff score <= threshold',
                'calibration_in_sample': {'sr_at_coverage': evaluate(s_all, records, cov), **at_threshold(s_all, records, t_star)},
                'baseline_thresholds': baseline_thresholds, 'primary_comparator': 'disagreement_seed',
                'primary_comparator_source': 'docs/reports/20_SIGNAL_STUDY.md §4 (calibration SR@70 tie broken by AURC)',
                'privacy_guarantee_claimed': False,
                'raw_derived_parameters': 'Fitted on calibration labels computed from the raw archive (non-private).'}
    out = ROOT / 'configs/release/gate_v1.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(gate_doc, indent=2) + '\n')
    report = {'chosen': chosen, 'one_se_candidates': [(c['family'], c.get('C', c.get('lambda')), c.get('disagreement')) for c in within],
              'best_by_mean': {k: best[k] for k in best if k != 'oof_threshold_transfer'},
              'cv': cv, 'baseline_cv': {p: {'fold_sr': v, 'mean_sr': float(np.mean(v)),
                                            'se_sr': float(np.std(v, ddof=1) / math.sqrt(K))} for p, v in baseline_cv.items()},
              'fold_sizes': np.bincount(folds).tolist(), 'complexity_held_out': held_out,
              'final_suite_read': False}
    (ROOT / 'runs/p3').mkdir(parents=True, exist_ok=True)
    (ROOT / 'runs/p3/cv_report.json').write_text(json.dumps(report, indent=2, default=float) + '\n')
    print(json.dumps({'chosen': {k: v for k, v in chosen.items() if k != 'oof_threshold_transfer'},
                      'top5': sorted(((c['mean_sr'], c['se_sr'], c['family'], c.get('C', c.get('lambda')), c.get('disagreement'))
                                      for c in cv))[:5],
                      'baseline_cv_mean': {p: report['baseline_cv'][p]['mean_sr'] for p in baseline_cv},
                      'threshold': t_star, 'in_sample': gate_doc['calibration_in_sample'],
                      'oof_transfer': chosen['oof_threshold_transfer'], 'complexity_held_out': held_out,
                      'params': params}, indent=1, default=float))


if __name__ == '__main__':
    main()
