"""One-command evaluator (contract §9-§12). P5 runs it once with --suite final.

  --suite calibration   dry run on the calibration suite (P3-6)
  --suite final         requires --release configs/release/release_v1.json; write-once
Serving computes estimates, signals and decisions; then the offline oracle labels them.
"""
import argparse
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import statistics
import sys
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel import gate as G  # noqa: E402
from guardtel import metrics as M  # noqa: E402
from guardtel.baselines import SIMPLE_BASELINES, finite, score  # noqa: E402
from guardtel.contract import load_contract, sha256_file  # noqa: E402
from guardtel.final_guard import load_final_suite, verify_release  # noqa: E402
from guardtel.offline import calibration_truths, label_records  # noqa: E402
from guardtel.oracle import truths as oracle_truths  # noqa: E402
from guardtel.serving import ServingContext  # noqa: E402

POLICIES = ('guardtel',) + SIMPLE_BASELINES


def policy_scores(records, gate_doc):
    out = {}
    for p in POLICIES:
        vals = []
        for r in records:
            if not r['answerable']:
                vals.append(math.inf)
            elif p == 'guardtel':
                vals.append(G.apply(gate_doc['params'], r['signal']['features']))
            else:
                vals.append(finite(score(p, r['signal'])))
        out[p] = np.array(vals)
    return out


def boot(fn, n, contract, strata=None, clusters=None):
    m = contract['metrics']
    vals = [fn(idx) for idx in M.bootstrap_indices(n, m['bootstrap_resamples'], m['bootstrap_seed'],
                                                   strata=strata, clusters=clusters)]
    return M.percentile_ci(vals, contract['decision']['ci_level'])


def deployment(scores, records, t):
    chosen = [r['answerable'] and s <= t for s, r in zip(scores, records)]
    answered = [r for r, c in zip(records, chosen) if c]
    return {'coverage': len(answered) / len(records), 'answered': len(answered),
            'risk': (sum(bool(r['serious']) for r in answered) / len(answered)) if answered else None,
            'decisions': chosen}


def strata_table(records, decisions, contract):
    out = {}
    for key in ('complexity', 'aggregate', 'support_bin'):
        groups = {}
        for r, d in zip(records, decisions):
            groups.setdefault(str(r[key]), []).append((r, d))
        table = {}
        for g, items in sorted(groups.items()):
            answered = [r for r, d in items if d]
            row = {'n': len(items), 'answered': len(answered),
                   'forced_abstentions': sum(not r['answerable'] for r, _ in items),
                   'serious_answered': sum(bool(r['serious']) for r in answered)}
            if len(items) >= contract['metrics']['min_stratum_for_rates']:
                row['coverage'] = len(answered) / len(items)
                row['risk'] = row['serious_answered'] / len(answered) if answered else None
            table[g] = row
        out[key] = table
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--suite', choices=('calibration', 'final'), required=True)
    ap.add_argument('--release', help='release manifest (required for final)')
    ap.add_argument('--out', help='output directory (default runs/p5/<suite>)')
    args = ap.parse_args()
    contract = load_contract(require_frozen=True)
    cov = contract['metrics']['coverage']
    release = None
    if args.suite == 'final':
        if not args.release:
            raise SystemExit('--suite final requires --release')
        release, queries = load_final_suite(args.release)
    else:
        if args.release:
            release = verify_release(args.release)
        queries = json.loads((ROOT / contract['suites']['calibration']['path']).read_text())['queries']
    out = Path(args.out or ROOT / 'runs/p5' / args.suite)
    if args.suite == 'final' and out.exists():
        raise SystemExit(f'{out} exists: P5 runs once (contract §13).')
    gate_doc = json.loads((ROOT / 'configs/release/gate_v1.json').read_text())

    # Serving side: estimates, signals, decisions, latency.
    t0 = time.perf_counter()
    ctx = ServingContext(contract)
    load_seconds = time.perf_counter() - t0
    signals, latency = [], []
    for q in queries:
        t1 = time.perf_counter()
        s = ctx.describe(q)
        G.decide(gate_doc['params'], gate_doc['threshold'], s)
        latency.append(time.perf_counter() - t1)
        signals.append(s)

    # Offline side.
    truths = calibration_truths(contract) if args.suite == 'calibration' else oracle_truths(queries, contract)
    records = label_records(queries, signals, truths, contract)
    n = len(records)
    lab = np.array([bool(r['serious']) for r in records])
    ans = np.array([r['answerable'] for r in records])
    comp = gate_doc['primary_comparator']
    S = policy_scores(records, gate_doc)
    strata = [r['complexity'] for r in records]
    clusters = [r['column_set'] for r in records]
    serious_total = int(lab[ans].sum())

    pol = {}
    for p, s in S.items():
        sr = M.selective_risk(s, lab, ans, cov)
        k = sr['answered']
        threshold = gate_doc['threshold'] if p == 'guardtel' else gate_doc['baseline_thresholds'][p]
        dep = deployment(s, records, threshold)
        pol[p] = {'sr_at_coverage': sr['risk'], 'answered': k, 'coverage': sr['coverage'], 'coverage_feasible': sr['feasible'],
                  'false_reassurance': (sr['expected_serious'] / serious_total) if serious_total else None,
                  'aurc': M.aurc(s, lab, ans), 'auroc': M.auroc(s[ans], lab[ans]),
                  'deployment': {kk: v for kk, v in dep.items() if kk != 'decisions'},
                  'deployment_strata': strata_table(records, dep['decisions'], contract),
                  'tau_sensitivity_sr': {}}
        for tr in contract['serious_error']['sensitivity_tau_rel']:
            alt = np.array([bool(M.serious(r['estimate'], r['truth'], r['query'], contract, tau_rel=tr)) for r in records])
            pol[p]['tau_sensitivity_sr'][str(tr)] = M.selective_risk(s, alt, ans, cov)['risk']
    n_ans, k = int(ans.sum()), M.answer_count(n, cov)
    pol['random'] = {'sr_at_coverage': serious_total / n_ans if n_ans else None}
    pol['oracle'] = {'sr_at_coverage': max(0, serious_total - (n_ans - min(k, n_ans))) / min(k, n_ans)}
    pol['answer_all'] = {'coverage': n_ans / n, 'risk': serious_total / n_ans if n_ans else None}

    # H2 (primary) and H1.
    g, c = S['guardtel'], S[comp]
    def delta(idx):
        a = M.selective_risk(g[idx], lab[idx], ans[idx], cov)['risk']
        b = M.selective_risk(c[idx], lab[idx], ans[idx], cov)['risk']
        return None if a is None or b is None else a - b
    d_point = pol['guardtel']['sr_at_coverage'] - pol[comp]['sr_at_coverage']
    rel = 1 - pol['guardtel']['sr_at_coverage'] / pol[comp]['sr_at_coverage'] if pol[comp]['sr_at_coverage'] else None
    ci = boot(delta, n, contract, strata=strata)
    ci_cluster = boot(delta, n, contract, clusters=clusters)
    if ci and ci[1] < 0 and rel is not None and rel >= contract['decision']['h2_min_relative_reduction']:
        outcome = 'SUPPORTED'
    elif d_point < 0:
        outcome = 'PARTIAL'
    else:
        outcome = 'NOT SUPPORTED'
    var = S['variance_only']
    def auroc_delta(idx):
        a = ans[idx]
        x, y = M.auroc(g[idx][a], lab[idx][a]), M.auroc(var[idx][a], lab[idx][a])
        return None if x is None or y is None else x - y
    h1_point = (pol['guardtel']['auroc'] or 0) - (pol['variance_only']['auroc'] or 0)
    h1_ci = boot(auroc_delta, n, contract, strata=strata)

    sizes = {'model_bundle': sum(f.stat().st_size for f in (ROOT / 'runs/artifacts' / contract['estimation']['deployed_model']).iterdir()),
             'pool_cache': (ROOT / 'runs/pools' / ctx.pool_manifest['file']).stat().st_size,
             'reference_outputs': sum((ROOT / 'examples/development_evaluation' / r['file']).stat().st_size
                                      for r in json.loads((ROOT / 'examples/development_evaluation/manifest.json').read_text())['runs']
                                      if r['id'] in contract['estimation']['reference_outputs']),
             'gate_params': (ROOT / 'configs/release/gate_v1.json').stat().st_size}
    added = sizes['pool_cache'] + sizes['reference_outputs'] + sizes['gate_params']
    lat = sorted(latency)
    report = {
        'suite': args.suite, 'queries': n, 'created_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'release_manifest_sha256': sha256_file(args.release) if args.release else None,
        'release_commit': release.get('git_commit') if release else None,
        'gate': {k: gate_doc[k] for k in ('params', 'threshold', 'primary_comparator')},
        'forced_abstentions': int((~ans).sum()), 'serious_total': serious_total,
        'policies': pol,
        'H2': {'comparator': comp, 'delta': d_point, 'relative_reduction': rel, 'ci': ci,
               'ci_cluster_column_set': ci_cluster, 'outcome': outcome},
        'H1': {'auroc_delta_vs_variance': h1_point, 'ci': h1_ci,
               'supported': bool(h1_ci and h1_ci[0] > 0)},
        'H3': {'decision_latency_seconds': {'p50': lat[len(lat) // 2], 'p95': lat[min(len(lat) - 1, int(0.95 * len(lat)))]},
               'context_load_seconds': load_seconds, 'retained_bytes': sizes, 'added_retained_bytes': added,
               'within_planning_limits': lat[min(len(lat) - 1, int(0.95 * len(lat)))] <= contract['decision']['h3_planning']['p95_decision_seconds']
                                         and added <= contract['decision']['h3_planning']['max_added_retained_bytes'],
               'gpu_hours_new': 0},
        'shared_bias_serious_with_d_seed_le_0.25': int(sum(1 for r in records if r['serious'] and r['signal']['d_seed'] <= 0.25)),
        'privacy_guarantee_claimed': False}
    out.mkdir(parents=True, exist_ok=args.suite != 'final')
    (out / 'report.json').write_text(json.dumps(report, indent=2, default=float) + '\n')
    per_query = [{k: v for k, v in r.items() if k not in ('signal', 'query')} |
                 {'scores': {p: float(S[p][i]) for p in S}, 's_var': r['signal']['s_var'],
                  'd_seed': r['signal']['d_seed'], 'd_all': r['signal']['d_all']} for i, r in enumerate(records)]
    (out / 'per_query.json').write_text(json.dumps(per_query, indent=1, default=float) + '\n')
    plot(S, lab, ans, records, out, cov, args.suite)
    print(json.dumps({'H2': report['H2'], 'H1': report['H1'],
                      'sr_at_coverage': {p: pol[p]['sr_at_coverage'] for p in pol if 'sr_at_coverage' in pol[p]},
                      'deployment': {p: pol[p]['deployment'] for p in POLICIES},
                      'H3': {k: report['H3'][k] for k in ('decision_latency_seconds', 'added_retained_bytes', 'within_planning_limits')}},
                     indent=1, default=float))


def plot(S, lab, ans, records, out, cov, suite):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    for p, s in S.items():
        c, r = M.risk_coverage_curve(s, lab, ans)
        ax.plot(c, r, lw=2.2 if p == 'guardtel' else 1.2, label=p.replace('_', ' '))
    c, r = M.risk_coverage_curve(lab.astype(float), lab, ans)
    ax.plot(c, r, 'k:', label='oracle')
    ax.axhline(lab[ans].mean(), color='grey', ls='--', lw=1, label='random')
    ax.axvline(cov, color='grey', lw=0.8)
    ax.set_xlabel('coverage'); ax.set_ylabel('serious-error rate among answered')
    ax.set_title(f'Risk–coverage ({suite})'); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(out / 'risk_coverage.png', dpi=130)


if __name__ == '__main__':
    main()
