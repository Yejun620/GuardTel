"""GuardTel offline evaluator view (P4-4). OFFLINE: shows true errors, so it runs as a SEPARATE
process from the serving dashboard and reads only evaluator outputs (runs/p5/, runs/p4/).

Run:  .conda-inference/bin/streamlit run app/evaluator_view.py --server.port 8502
"""
import json
from pathlib import Path
import sys

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel import metrics as M  # noqa: E402

POLICIES = ['guardtel', 'disagreement_seed', 'variance_only', 'disagreement_all', 'support_only']
LABELS = {'guardtel': 'GuardTel (G2)', 'disagreement_seed': 'Seed disagreement (primary comparator)',
          'variance_only': 'Sampling variation', 'disagreement_all': 'All-model disagreement', 'support_only': 'Support only'}


def load(suite):
    base = ROOT / 'runs/p5' / suite
    return json.loads((base / 'report.json').read_text()), json.loads((base / 'per_query.json').read_text())


def curves(rows):
    lab = [bool(r['serious']) for r in rows]
    ans = [r['estimate'] is not None for r in rows]
    frame = {}
    for p in POLICIES:
        cov, risk = M.risk_coverage_curve([r['scores'][p] for r in rows], lab, ans)
        frame[LABELS[p]] = pd.Series(risk, index=cov.round(4))
    oc, orisk = M.risk_coverage_curve([float(x) for x in lab], lab, ans)
    frame['Oracle (best possible)'] = pd.Series(orisk, index=oc.round(4))
    df = pd.DataFrame(frame)
    df.index.name = 'coverage'
    return df


def main():
    st.set_page_config(page_title='GuardTel evaluator', layout='wide')
    suites = [s for s in ('final', 'calibration') if (ROOT / 'runs/p5' / s / 'report.json').exists()]
    if not suites:
        st.error('No evaluator output yet. Run scripts/p5_final_eval.py --suite calibration.')
        return
    suite = st.sidebar.radio('Suite', suites)
    report, rows = load(suite)
    st.title('GuardTel — offline evaluator (uses true answers; not part of serving)')
    if suite == 'calibration':
        st.warning('Calibration dry run: the gate was fitted on these queries. In-sample numbers, NOT evidence.')
    else:
        st.success(f"Final suite, evaluated once (release commit `{(report.get('release_commit') or '?')[:7]}`).")

    h2, h1, h3 = report['H2'], report['H1'], report['H3']
    c = st.columns(4)
    c[0].metric('H2 outcome', h2['outcome'])
    c[1].metric('GuardTel serious rate @70%', f"{report['policies']['guardtel']['sr_at_coverage']:.3f}")
    c[2].metric('Comparator serious rate @70%', f"{report['policies'][h2['comparator']]['sr_at_coverage']:.3f}",
                delta=f"{h2['relative_reduction'] * 100:.0f}% reduction" if h2['relative_reduction'] is not None else None)
    c[3].metric('Decision latency p95', f"{h3['decision_latency_seconds']['p95'] * 1000:.0f} ms")
    st.caption(f"Δ = {h2['delta']:.3f}, 95% CI {[round(x, 3) for x in h2['ci']] if h2['ci'] else '—'} "
               f"(column-set cluster CI {[round(x, 3) for x in h2['ci_cluster_column_set']] if h2['ci_cluster_column_set'] else '—'}) · "
               f"H1 supported: {h1['supported']} · forced abstentions: {report['forced_abstentions']} · "
               'non-private model, no DP claim')

    st.subheader('Risk–coverage: serious-error rate among answered queries')
    st.line_chart(curves(rows), x_label='coverage (share of queries answered)', y_label='serious-error rate')

    st.subheader('Policies at 70% coverage')
    pol = report['policies']
    st.dataframe(pd.DataFrame([{
        'policy': LABELS[p], 'serious rate @70%': pol[p]['sr_at_coverage'], 'AUROC': pol[p]['auroc'],
        'false reassurance': pol[p]['false_reassurance'],
        'deployed threshold → coverage': pol[p]['deployment']['coverage'],
        'deployed threshold → serious rate': pol[p]['deployment']['risk']} for p in POLICIES]
        + [{'policy': 'Answer everything', 'serious rate @70%': pol['answer_all']['risk']},
           {'policy': 'Random', 'serious rate @70%': pol['random']['sr_at_coverage']},
           {'policy': 'Oracle', 'serious rate @70%': pol['oracle']['sr_at_coverage']}]), width='stretch')

    st.subheader('GuardTel decisions by stratum (deployed threshold)')
    for key, table in pol['guardtel']['deployment_strata'].items():
        st.write(f'**{key}**')
        st.dataframe(pd.DataFrame(table).T, width='stretch')

    demo_truth = ROOT / 'runs/p4/demo_truth.json'
    if demo_truth.exists():
        st.subheader('Demo queries: what the serving system could not see')
        demo = json.loads((ROOT / 'app/demo_queries.json').read_text())['queries']
        truth = json.loads(demo_truth.read_text())['demo']
        st.dataframe(pd.DataFrame([{'key': d['key'], 'query': d['query'], 'decision': d['expected_decision'],
                                    'estimate': truth[d['key']]['estimate'], 'true answer': truth[d['key']]['truth'],
                                    'serious if answered': truth[d['key']].get('serious')} for d in demo]),
                     width='stretch')


main()
