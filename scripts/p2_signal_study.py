"""P2-6: single-signal study on the calibration suite (contract §7, §9, §11).

Serving side (ServingContext) computes estimates and signals; the offline part
then reads calibration truths and labels them. The final suite is not read.
The combined gate is NOT fitted here.
Usage: .conda-inference/bin/python scripts/p2_signal_study.py
"""
import json
import math
from pathlib import Path
import statistics
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.baselines import SIMPLE_BASELINES, score  # noqa: E402
from guardtel.contract import load_contract, sha256_file  # noqa: E402
from guardtel import metrics as M  # noqa: E402
from guardtel.oracle import support_bin  # noqa: E402
from guardtel.query import template_key  # noqa: E402
from guardtel.serving import ServingContext  # noqa: E402

OUT = ROOT / 'runs/p2'


def load_truths(contract):
    path = ROOT / 'runs/oracle/calibration_v1_truth.json'
    if sha256_file(path) != contract['suites']['calibration']['truth_sha256']:
        raise SystemExit('Calibration truth checksum mismatch.')
    return json.loads(path.read_text())['answers']


def rate(xs):
    xs = [x for x in xs if x is not None]
    return (sum(xs) / len(xs)) if xs else None


def signal_table(rows, labels, answerable, templates, contract):
    coverage = contract['metrics']['coverage']
    B, seed = contract['metrics']['bootstrap_resamples'], contract['metrics']['bootstrap_seed']
    lab = np.array([bool(x) for x in labels])
    ans = np.array(answerable)
    out = {}
    for policy in SIMPLE_BASELINES:
        s = np.array([score(policy, r) for r in rows])
        sr = M.selective_risk(s, lab, ans, coverage)
        au = M.auroc(s[ans], lab[ans])
        sub_s, sub_y, sub_t = s[ans], lab[ans], np.array(templates)[ans]
        boot = [M.auroc(sub_s[idx], sub_y[idx]) for idx in
                M.bootstrap_indices(len(sub_s), B, seed, clusters=sub_t)]
        out[policy] = {'auroc': au, 'auroc_ci_template_cluster': M.percentile_ci(boot),
                       'sr_at_coverage': sr['risk'], 'coverage': sr['coverage'],
                       'aurc': M.aurc(s, lab, ans)}
    base = rate(labels)
    n_ans = int(ans.sum())
    k = M.answer_count(len(labels), coverage)
    bad = int(lab[ans].sum())
    out['random'] = {'sr_at_coverage': base, 'auroc': 0.5}
    out['oracle'] = {'sr_at_coverage': max(0, bad - (n_ans - min(k, n_ans))) / min(k, n_ans)}
    return out


def main():
    contract = load_contract(require_frozen=True)
    calibration = json.loads((ROOT / contract['suites']['calibration']['path']).read_text())['queries']
    ctx = ServingContext(contract)
    rows = [ctx.describe(q) for q in calibration]

    truths = load_truths(contract)
    labels, per_query = [], []
    for q, r in zip(calibration, rows):
        t = truths[q['id']]
        y = M.serious(r['estimate'], t['truth'], q, contract)
        labels.append(y)
        err = None if r['estimate'] is None or t['truth'] is None else abs(r['estimate'] - t['truth'])
        per_query.append({
            'id': q['id'], 'template': template_key(q), 'complexity': len(q['predicates']),
            'aggregate': q['aggregate']['function'], 'support_bin': support_bin(t['true_support'], contract),
            'true_support': t['true_support'], 'truth': t['truth'], 'estimate': r['estimate'],
            'synthetic_support': r['support'], 'abs_error': err,
            'rel_error': (err / abs(t['truth'])) if err is not None and t['truth'] else None,
            'serious': y, 's_var': r['s_var'], 'd_seed': r['d_seed'], 'd_all': r['d_all'],
            'features': r['features']})
    answerable = [r['answerable'] for r in rows]
    templates = [p['template'] for p in per_query]
    report = {'suite': 'calibration', 'queries': len(calibration),
              'forced_abstentions': answerable.count(False),
              'final_queries_read': False, 'combined_gate_fitted': False,
              'privacy_guarantee_claimed': False, 'pool_sha256': ctx.pool_manifest['sha256']}

    # Base rates (answer-all) overall and by stratum, plus tau sensitivity.
    report['base_rate'] = rate(labels)
    strata = {}
    for key in ('complexity', 'aggregate', 'support_bin'):
        groups = {}
        for p in per_query:
            groups.setdefault(str(p[key]), []).append(p)
        strata[key] = {g: {'n': len(ps), 'answerable': sum(p['serious'] is not None for p in ps),
                           'serious_rate': rate([p['serious'] for p in ps]),
                           'median_abs_error': statistics.median([p['abs_error'] for p in ps if p['abs_error'] is not None] or [math.nan]),
                           'median_rel_error': statistics.median([p['rel_error'] for p in ps if p['rel_error'] is not None] or [math.nan])}
                       for g, ps in sorted(groups.items())}
    report['strata'] = strata
    report['tau_sensitivity_base_rate'] = {
        str(tr): rate([M.serious(r['estimate'], truths[q['id']]['truth'], q, contract, tau_rel=tr)
                       for q, r in zip(calibration, rows)])
        for tr in contract['serious_error']['sensitivity_tau_rel']}

    # Single signals.
    table = signal_table(rows, labels, answerable, templates, contract)
    report['signals'] = table
    best = min(SIMPLE_BASELINES, key=lambda p: (table[p]['sr_at_coverage'], table[p]['aurc'], SIMPLE_BASELINES.index(p)))
    report['primary_comparator'] = best
    by_complexity = {}
    for k in (1, 2, 3):
        idx = [i for i, p in enumerate(per_query) if p['complexity'] == k and answerable[i]]
        by_complexity[str(k)] = {pol: M.auroc([score(pol, rows[i]) for i in idx], [bool(labels[i]) for i in idx])
                                 for pol in SIMPLE_BASELINES}
    report['auroc_by_complexity'] = by_complexity
    report['shared_bias_serious_with_d_seed_le_0.25'] = sum(
        1 for p in per_query if p['serious'] and p['d_seed'] <= 0.25)
    report['serious_total'] = sum(1 for p in per_query if p['serious'])

    # Checkpoint (contract §11).
    ck = contract['decision']['checkpoint']
    passing = [p for p in SIMPLE_BASELINES
               if table[p]['auroc_ci_template_cluster'] and table[p]['auroc_ci_template_cluster'][0] > ck['auroc_ci_above']]
    base_ok = ck['min_base_rate'] <= report['base_rate'] <= ck['max_base_rate']
    report['checkpoint'] = {'signals_with_auroc_ci_above_0.5': passing, 'base_rate_in_range': base_ok,
                            'decision': 'GO' if passing and base_ok else 'PIVOT'}

    # Development sanity (offline; development truths are already inspected).
    dev = json.loads((ROOT / contract['suites']['development']['path']).read_text())
    dev_truth = json.loads((ROOT / 'examples/development_evaluation/development_truth.json').read_text())['answers']
    dq = {q['id']: q for q in dev['queries']}
    errs = {i: abs(ctx.describe(dq[i])['estimate'] - dev_truth[i]) / dev_truth[i] for i in dev['primary_score_queries']}
    report['development_sanity'] = {'pooled_primary_score': statistics.mean(errs.values()), 'per_query': errs}

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'signal_study.json').write_text(json.dumps(report, indent=2, default=float) + '\n')
    (OUT / 'calibration_per_query.json').write_text(json.dumps(per_query, indent=1, default=float) + '\n')
    plot(rows, labels, answerable, per_query, contract)
    summary = {k: report[k] for k in ('base_rate', 'forced_abstentions', 'primary_comparator', 'checkpoint',
                                      'tau_sensitivity_base_rate', 'development_sanity')}
    summary['signals'] = {p: {k: v for k, v in table[p].items()} for p in table}
    print(json.dumps(summary, indent=1, default=float))


def plot(rows, labels, answerable, per_query, contract):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    lab = np.array([bool(x) for x in labels]); ans = np.array(answerable)
    fig, axes = plt.subplots(1, 4, figsize=(18, 4.2), sharey=True)
    panels = [('all', np.ones(len(rows), bool))] + [(f'complexity {k}', np.array([p['complexity'] == k for p in per_query])) for k in (1, 2, 3)]
    for ax, (title, sel) in zip(axes, panels):
        for policy in SIMPLE_BASELINES:
            s = np.array([score(policy, r) for r in rows])[sel]
            cov, risk = M.risk_coverage_curve(s, lab[sel], ans[sel])
            ax.plot(cov, risk, label=policy.replace('_', ' '))
        cov, risk = M.risk_coverage_curve(lab[sel].astype(float), lab[sel], ans[sel])
        ax.plot(cov, risk, 'k:', label='oracle')
        ax.axhline(rate(list(np.array(labels, dtype=object)[sel])), color='grey', ls='--', lw=1, label='random')
        ax.axvline(contract['metrics']['coverage'], color='grey', lw=0.8)
        ax.set_title(f'Calibration — {title}'); ax.set_xlabel('coverage')
    axes[0].set_ylabel('serious-error rate among answered'); axes[0].legend(fontsize=8)
    fig.tight_layout(); fig.savefig(OUT / 'risk_coverage_calibration.png', dpi=130)


if __name__ == '__main__':
    main()
