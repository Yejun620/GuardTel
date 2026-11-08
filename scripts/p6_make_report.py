"""P6: build figures, tables and the results report from evaluator output (no hand transcription).

  --suite calibration  -> runs/p6/calibration/ (dry run; in-sample, not evidence)
  --suite final        -> docs/reports/40_FINAL_RESULTS.md + docs/reports/figures/40_*.png
Reads runs/p5/<suite>/{report,per_query}.json, configs/release/*.json and the contract.
Also writes runs/p6/<suite>/summary.json (machine-readable numbers for claims.json / V6).
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel import metrics as M  # noqa: E402

POLICIES = ['guardtel', 'disagreement_seed', 'variance_only', 'disagreement_all', 'support_only']
LABEL = {'guardtel': 'GuardTel (G2)', 'disagreement_seed': 'Seed disagreement', 'variance_only': 'Sampling variation',
         'disagreement_all': 'All-model disagreement', 'support_only': 'Support only'}
# Reference categorical palette, slots 1-5 in fixed order (dataviz skill, references/palette.md).
COLOR = {'guardtel': '#2a78d6', 'disagreement_seed': '#eb6834', 'variance_only': '#1baf7a',
         'disagreement_all': '#eda100', 'support_only': '#e87ba4'}
STYLE = {'guardtel': '-', 'disagreement_seed': '--', 'variance_only': '-.', 'disagreement_all': ':', 'support_only': (0, (5, 1, 1, 1))}
INK, INK2, MUTED, SURFACE, GRID = '#0b0b0b', '#52514e', '#8a8984', '#fcfcfb', '#e4e3df'
CATEGORIES = ['phantom', 'missed', 'stable_bias', 'small_group', 'value_magnitude', 'large_group_count']
BINS = ['0-0', '1-9', '10-99', '100+']


def classify(r):
    """docs/reports/40_FAILURE_TAXONOMY.md, first match wins (serious queries only)."""
    agg = r['aggregate']
    if (agg in ('count', 'sum') and r['truth'] == 0) or (agg == 'mean' and r['true_support'] == 0):
        return 'phantom'
    if agg in ('count', 'sum') and r['true_support'] >= 10 and r['estimate'] == 0:
        return 'missed'
    if r['d_seed'] <= 0.25 and r['s_var'] <= 0.25:
        return 'stable_bias'
    if 1 <= r['true_support'] <= 99:
        return 'small_group'
    if agg in ('sum', 'mean'):
        return 'value_magnitude'
    return 'large_group_count'


def style_axes(ax, title):
    ax.set_facecolor(SURFACE)
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    for side in ('left', 'bottom'):
        ax.spines[side].set_color(MUTED)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.grid(True, color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.set_title(title, color=INK, fontsize=11, loc='left')


def figures(report, rows, gate, out, prefix, suite):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size': 9, 'axes.labelcolor': INK2, 'figure.facecolor': SURFACE})
    lab = np.array([bool(r['serious']) for r in rows])
    ans = np.array([r['estimate'] is not None for r in rows])
    cov_target = 0.7
    paths = {}
    tag = ' (calibration dry run — in-sample)' if suite == 'calibration' else ' (final suite)'

    fig, ax = plt.subplots(figsize=(7.2, 4.4))
    for p in POLICIES:
        c, r = M.risk_coverage_curve([x['scores'][p] for x in rows], lab, ans)
        ax.plot(c, r, color=COLOR[p], ls=STYLE[p], lw=2.6 if p == 'guardtel' else 1.6, label=LABEL[p])
    c, r = M.risk_coverage_curve(lab.astype(float), lab, ans)
    ax.plot(c, r, color=INK, ls=(0, (1, 2)), lw=1.4, label='Oracle (best possible)')
    ax.axhline(lab[ans].mean(), color=MUTED, ls='--', lw=1, label='Random / answer everything')
    ax.axvline(cov_target, color=MUTED, lw=0.8)
    ax.text(cov_target + 0.01, ax.get_ylim()[1] * 0.95, '70% coverage', color=INK2, fontsize=8, va='top')
    ax.set_xlabel('coverage (share of queries answered)')
    ax.set_ylabel('serious-error rate among answered')
    style_axes(ax, 'Risk–coverage' + tag)
    ax.legend(fontsize=8, frameon=False, loc='upper left')
    fig.tight_layout(); paths['risk_coverage'] = out / f'{prefix}risk_coverage.png'; fig.savefig(paths['risk_coverage'], dpi=160); plt.close(fig)

    pol = report['policies']
    fig, ax = plt.subplots(figsize=(7.2, 3.9))
    names = POLICIES[::-1]
    vals = [pol[p]['sr_at_coverage'] for p in names]
    ax.barh([LABEL[p] for p in names], vals, color=[COLOR[p] for p in names], height=0.6, edgecolor=SURFACE, linewidth=2)
    for y, v in enumerate(vals):
        ax.text(v + 0.004, y, f'{v:.3f}', va='center', color=INK, fontsize=8)
    ax.axvline(pol['random']['sr_at_coverage'], color=MUTED, ls='--', lw=1, label=f"Random / answer everything ({pol['random']['sr_at_coverage']:.3f})")
    ax.axvline(pol['oracle']['sr_at_coverage'], color=INK, ls=(0, (1, 2)), lw=1, label=f"Oracle ({pol['oracle']['sr_at_coverage']:.3f})")
    ax.legend(fontsize=8, frameon=False, loc='upper center', bbox_to_anchor=(0.45, -0.2), ncol=2)
    ax.set_xlim(0, max(vals) * 1.12)
    ax.set_xlabel('serious-error rate among answered at 70% coverage (lower is better)')
    style_axes(ax, 'Serious errors at matched coverage' + tag)
    fig.tight_layout(); paths['sr70'] = out / f'{prefix}sr70_bars.png'; fig.savefig(paths['sr70'], dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    width = 0.38
    comp = gate['primary_comparator']
    for j, p in enumerate(['guardtel', comp]):
        t = gate['threshold'] if p == 'guardtel' else gate['baseline_thresholds'][p]
        rates, ns = [], []
        for b in BINS:
            sel = [x for x in rows if x['support_bin'] == b and x['estimate'] is not None and x['scores'][p] <= t]
            ns.append(len(sel))
            rates.append(sum(bool(x['serious']) for x in sel) / len(sel) if sel else 0)
        xs = np.arange(len(BINS)) + (j - 0.5) * width
        ax.bar(xs, rates, width=width - 0.02, color=COLOR[p], label=LABEL[p] + ' (deployed threshold)', edgecolor=SURFACE, linewidth=2)
        for x0, r0, n0 in zip(xs, rates, ns):
            ax.text(x0, r0 + 0.01, f'n={n0}', ha='center', color=INK2, fontsize=7)
    ax.set_xticks(range(len(BINS)), [f"true support {'0' if b == '0-0' else b}" for b in BINS])
    ax.set_ylabel('serious rate among answered')
    style_axes(ax, 'Where answered errors remain, by true support' + tag)
    ax.legend(fontsize=8, frameon=False)
    fig.tight_layout(); paths['support_bins'] = out / f'{prefix}support_bins.png'; fig.savefig(paths['support_bins'], dpi=160); plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    contract = json.loads((ROOT / 'configs/evaluation/contract_v1.json').read_text())
    floors = contract['serious_error']['tau_abs']
    for answered, color, name in ((True, COLOR['guardtel'], 'answered by GuardTel'), (False, COLOR['disagreement_seed'], 'abstained')):
        xs, ys = [], []
        for x in rows:
            if x['estimate'] is None or x['abs_error'] is None:
                continue
            if (x['scores']['guardtel'] <= gate['threshold']) != answered:
                continue
            floor = floors['count'] if x['aggregate'] == 'count' else floors['sum:IN_BYTES'] if x['aggregate'] == 'sum' else floors['mean:FLOW_DURATION_MILLISECONDS']
            tol = max(contract['serious_error']['tau_rel'] * abs(x['truth']), floor)
            xs.append(math.log1p(min(x['d_seed'], 1000)))
            ys.append(max(x['abs_error'] / tol, 1e-3))
        ax.scatter(xs, ys, s=22, color=color, alpha=0.75, edgecolors=SURFACE, linewidths=0.6, label=name)
    ax.axhline(1, color=INK, lw=1)
    ax.text(ax.get_xlim()[1], 1.15, 'serious-error boundary', ha='right', color=INK2, fontsize=8)
    ax.set_yscale('log')
    ax.set_xlabel('log(1 + seed disagreement)  [signal available after deletion]')
    ax.set_ylabel('error / tolerance  [known only offline]')
    style_axes(ax, 'Disagreement vs actual error' + tag)
    ax.legend(fontsize=8, frameon=False, loc='lower right')
    fig.tight_layout(); paths['scatter'] = out / f'{prefix}disagreement_vs_error.png'; fig.savefig(paths['scatter'], dpi=160); plt.close(fig)
    return paths


def taxonomy(rows, gate):
    out = {}
    for p in ('guardtel', gate['primary_comparator']):
        t = gate['threshold'] if p == 'guardtel' else gate['baseline_thresholds'][p]
        counts = {c: {'answered': 0, 'abstained': 0} for c in CATEGORIES}
        for r in rows:
            if not r['serious'] or r['estimate'] is None:
                continue
            counts[classify(r)]['answered' if r['scores'][p] <= t else 'abstained'] += 1
        out[p] = counts
    return out


OUTCOME_KO = {
    'SUPPORTED': '결합 게이트가 가장 강한 단순 게이트보다 70% 응답률에서 심각 오류를 {rel:.0%} 줄였다 (Δ 95% CI {ci}).',
    'PARTIAL': '모두 답변 대비 {vs_all:.0%}, 지지도 게이트 대비 {vs_sup:.0%} 줄였지만, 가장 강한 단순 게이트(seed 간 불일치) 대비로는 {failed}. 이득의 대부분은 불일치 신호에서 온다.',
    'NOT SUPPORTED': '신호 결합의 추가 이득은 없었다 (주 비교 대상 대비 Δ = {delta:+.3f}). 최선은 불일치 단일 신호이고, 지지도 규칙은 무작위보다 나쁘다는 것이 주요 발견이다.',
}


def fmt(x, d=3):
    return '—' if x is None else (f'{x:.{d}f}' if isinstance(x, float) else str(x))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--suite', choices=('calibration', 'final'), required=True)
    args = ap.parse_args()
    src = ROOT / 'runs/p5' / args.suite
    report = json.loads((src / 'report.json').read_text())
    rows = json.loads((src / 'per_query.json').read_text())
    gate = json.loads((ROOT / 'configs/release/gate_v1.json').read_text())
    if args.suite == 'final':
        out_doc, fig_dir, prefix = ROOT / 'docs/reports/40_FINAL_RESULTS.md', ROOT / 'docs/reports/figures', '40_'
    else:
        out_doc, fig_dir, prefix = ROOT / 'runs/p6/calibration/RESULTS_DRYRUN.md', ROOT / 'runs/p6/calibration', ''
    fig_dir.mkdir(parents=True, exist_ok=True)
    out_doc.parent.mkdir(parents=True, exist_ok=True)
    paths = figures(report, rows, gate, fig_dir, prefix, args.suite)
    pol, h2, h1, h3 = report['policies'], report['H2'], report['H1'], report['H3']
    comp = h2['comparator']
    tax = taxonomy(rows, gate)
    worst = sorted([r for r in rows if r['serious'] and r['estimate'] is not None and r['scores']['guardtel'] <= gate['threshold']],
                   key=lambda r: -(r['abs_error'] or 0) / max(abs(r['truth'] or 0), 1))[:10]
    vs_all = 1 - pol['guardtel']['sr_at_coverage'] / pol['answer_all']['risk']
    vs_sup = 1 - pol['guardtel']['sr_at_coverage'] / pol['support_only']['sr_at_coverage']
    ci = '[' + ', '.join(f'{x:.3f}' for x in h2['ci']) + ']' if h2['ci'] else '—'
    reasons = []
    if (h2['relative_reduction'] or 0) < 0.3:
        reasons.append(f"감소율 {h2['relative_reduction'] or 0:.0%}로 30% 기준에 못 미쳤다")
    if not (h2['ci'] and h2['ci'][1] < 0):
        reasons.append(f"Δ의 95% 신뢰구간 {ci}이 0을 포함했다")
    failed = ', '.join(reasons) if reasons else '판정 기준을 충족하지 못했다'
    sentence = OUTCOME_KO[h2['outcome']].format(rel=h2['relative_reduction'] or 0, ci=ci, vs_all=vs_all, vs_sup=vs_sup,
                                                delta=h2['delta'], failed=failed)
    report_sha = hashlib.sha256((src / 'report.json').read_bytes()).hexdigest()
    rel = lambda p: str(Path(p).relative_to(out_doc.parent)) if Path(p).is_relative_to(out_doc.parent) else str(p)  # noqa: E731

    L = []
    title = '40 — Final results (P5, evaluated once)' if args.suite == 'final' else 'DRY RUN — calibration suite (in-sample, NOT evidence)'
    L += [f'# {title}', '',
          f"- Generated by `scripts/p6_make_report.py --suite {args.suite}` from `runs/p5/{args.suite}/report.json` (sha256 `{report_sha[:16]}…`).",
          f"- Release commit `{(report.get('release_commit') or '—')}` · gate {gate['params']['family']} (d={gate['params'].get('disagreement')}, λ={gate['params'].get('lambda')}) · t* = {gate['threshold']:.5f}.",
          f"- Queries: {report['queries']} · forced abstentions: {report['forced_abstentions']} · serious (answerable): {report['serious_total']}.",
          '- Non-private model; no differential-privacy claim; not a reproduction of PrvTel paper numbers.', '',
          '## 한국어 요약', '', f"**H2 판정: {h2['outcome']}.** {sentence}", '',
          f"- GuardTel SR@70 {fmt(pol['guardtel']['sr_at_coverage'])} vs 주 비교 대상({comp}) {fmt(pol[comp]['sr_at_coverage'])}, 모두 답변 {fmt(pol['answer_all']['risk'])}, 오라클 {fmt(pol['oracle']['sr_at_coverage'])}.",
          f"- H1(변동 단독보다 AUROC 높음): {'지지됨' if h1['supported'] else '지지되지 않음'} (Δ AUROC {h1['auroc_delta_vs_variance']:+.3f}).",
          f"- 배치 임계값 적용 시 실제 응답률 {pol['guardtel']['deployment']['coverage']:.1%}, 심각 오류율 {fmt(pol['guardtel']['deployment']['risk'])}.",
          f"- 결정 지연 p95 {h3['decision_latency_seconds']['p95'] * 1000:.0f} ms, 추가 저장 {h3['added_retained_bytes'] / 1e6:.1f} MB.", '',
          '## H1 / H2 / H3', '', '| Hypothesis | Result |', '|---|---|',
          f"| H2 (primary): SR@70 GuardTel < {comp} | **{h2['outcome']}** · Δ = {h2['delta']:+.4f} · relative reduction {fmt(h2['relative_reduction'])} · 95% CI {ci} · column-set cluster CI {h2['ci_cluster_column_set'] and '[' + ', '.join(f'{x:.3f}' for x in h2['ci_cluster_column_set']) + ']'} |",
          f"| H1: AUROC GuardTel > variance-only | {'supported' if h1['supported'] else 'not supported'} · Δ = {h1['auroc_delta_vs_variance']:+.4f} · 95% CI {h1['ci'] and '[' + ', '.join(f'{x:.3f}' for x in h1['ci']) + ']'} |",
          f"| H3: cost | p50 {h3['decision_latency_seconds']['p50'] * 1000:.1f} ms · p95 {h3['decision_latency_seconds']['p95'] * 1000:.1f} ms · added retained {h3['added_retained_bytes']:,} B · within planning limits: {h3['within_planning_limits']} |", '',
          '## Policies at 70% coverage', '',
          '| Policy | SR@70 | answered | coverage feasible | AUROC | AURC | false reassurance | deployed coverage | deployed risk |',
          '|---|---|---|---|---|---|---|---|---|']
    for p in POLICIES:
        q = pol[p]
        L.append(f"| {LABEL[p]} | {fmt(q['sr_at_coverage'])} | {q['answered']} | {q.get('coverage_feasible')} | {fmt(q['auroc'])} | {fmt(q['aurc'])} | {fmt(q['false_reassurance'])} | {q['deployment']['coverage']:.3f} | {fmt(q['deployment']['risk'])} |")
    L += [f"| Answer everything | {fmt(pol['answer_all']['risk'])} | | | | | | {pol['answer_all']['coverage']:.3f} | |",
          f"| Random | {fmt(pol['random']['sr_at_coverage'])} | | | 0.5 | | | | |",
          f"| Oracle | {fmt(pol['oracle']['sr_at_coverage'])} | | | | | | | |", '',
          f"![risk-coverage]({rel(paths['risk_coverage'])})", '', f"![sr70]({rel(paths['sr70'])})", '',
          '## τ sensitivity (secondary)', '', '| Policy | τ_rel 0.25 | τ_rel 0.5 (primary) | τ_rel 1.0 |', '|---|---|---|---|']
    for p in POLICIES:
        s = pol[p]['tau_sensitivity_sr']
        L.append(f"| {LABEL[p]} | {fmt(s.get('0.25'))} | {fmt(pol[p]['sr_at_coverage'])} | {fmt(s.get('1.0'))} |")
    L += ['', '## GuardTel by stratum (deployed threshold)', '']
    for key, table in pol['guardtel']['deployment_strata'].items():
        L += [f'**{key}**', '', '| group | n | answered | forced abstentions | serious answered | coverage | risk |', '|---|---|---|---|---|---|---|']
        for g, row in table.items():
            L.append(f"| {g} | {row['n']} | {row['answered']} | {row['forced_abstentions']} | {row['serious_answered']} | {fmt(row.get('coverage'))} | {fmt(row.get('risk'))} |")
        L.append('')
    L += [f"![support]({rel(paths['support_bins'])})", '',
          '## Failure taxonomy (rules fixed in 40_FAILURE_TAXONOMY.md before P5)', '',
          f'| Category | GuardTel answered (missed) | GuardTel abstained (caught) | {comp} answered | {comp} abstained |', '|---|---|---|---|---|']
    for c in CATEGORIES:
        a, b = tax['guardtel'][c], tax[comp][c]
        L.append(f"| {c} | {a['answered']} | {a['abstained']} | {b['answered']} | {b['abstained']} |")
    L += ['', f"Shared bias (serious with d_seed ≤ 0.25): {report['shared_bias_serious_with_d_seed_le_0.25']}.", '',
          f"![scatter]({rel(paths['scatter'])})", '',
          '## Worst answered errors (GuardTel, deployed threshold)', '',
          '| id | aggregate | complexity | true support | truth | estimate | d_seed | s_var | category |', '|---|---|---|---|---|---|---|---|---|']
    for r in worst:
        L.append(f"| {r['id']} | {r['aggregate']} | {r['complexity']} | {r['true_support']} | {fmt(r['truth'], 1)} | {fmt(r['estimate'], 1)} | {fmt(r['d_seed'])} | {fmt(r['s_var'])} | {classify(r)} |")
    L += ['', '## Cost', '', '| Item | Bytes |', '|---|---|']
    for k, v in h3['retained_bytes'].items():
        L.append(f'| {k} | {v:,} |')
    L += [f"| added by GuardTel (pools + references + gate) | {h3['added_retained_bytes']:,} |", '', f"New GPU hours: {h3['gpu_hours_new']}.", '']
    out_doc.write_text('\n'.join(L) + '\n')

    summary = {'suite': args.suite, 'report_sha256': report_sha, 'outcome': h2['outcome'], 'sentence_ko': sentence,
               'sr70': {p: pol[p]['sr_at_coverage'] for p in POLICIES}, 'answer_all_risk': pol['answer_all']['risk'],
               'oracle_sr70': pol['oracle']['sr_at_coverage'], 'random_sr70': pol['random']['sr_at_coverage'],
               'reduction_vs_answer_all': vs_all, 'reduction_vs_support_only': vs_sup,
               'h2': h2, 'h1': h1, 'deployment': {p: pol[p]['deployment'] for p in POLICIES}, 'taxonomy': tax,
               'figures': {k: str(v.relative_to(ROOT)) for k, v in paths.items()}, 'document': str(out_doc.relative_to(ROOT))}
    (ROOT / 'runs/p6' / args.suite).mkdir(parents=True, exist_ok=True)
    (ROOT / 'runs/p6' / args.suite / 'summary.json').write_text(json.dumps(summary, indent=2, default=float) + '\n')
    print(json.dumps({k: summary[k] for k in ('outcome', 'sentence_ko', 'document', 'figures')}, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
