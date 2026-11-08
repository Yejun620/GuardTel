"""GuardTel serving dashboard (P4-3). Serving only: it never reads raw data or truths.

Run:  .conda-inference/bin/streamlit run app/dashboard.py
With the raw archive hidden (demo):  bash scripts/p4_demo_boundary.sh
"""
import json
import os
from pathlib import Path
import sys

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
import app  # noqa: E402,F401
from app.decision_log import DecisionLog  # noqa: E402
from app.query_dsl import QueryError, parse, render  # noqa: E402
from app.service import GuardTelService  # noqa: E402

AGGREGATES = {'COUNT(*)': 'count', 'SUM(IN_BYTES)': 'sum IN_BYTES', 'MEAN(FLOW_DURATION_MILLISECONDS)': 'mean FLOW_DURATION_MILLISECONDS'}
COLUMNS = ['PROTOCOL', 'L4_DST_PORT', 'L4_SRC_PORT', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS']
OPS = ['=', '!=', '<', '<=', '>', '>=']
RAW_PROBE = ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'


@st.cache_resource
def service():
    return GuardTelService(log=DecisionLog(), source='dashboard')


def demo_queries():
    return json.loads((ROOT / 'app/demo_queries.json').read_text())['queries']


def signal_table(record):
    s = record['signals']
    fmt = lambda x: '∞' if x is None else f'{x:.3g}'  # noqa: E731
    return [
        {'signal': 'Estimated support (synthetic rows that match)', 'value': f"{s['support']:,.1f}",
         'meaning': 'how much generated data matches the query'},
        {'signal': 'Sampling variation (tolerance units)', 'value': fmt(s['s_var']),
         'meaning': 'spread across 20 generated batches; > 1 is near the serious-error boundary'},
        {'signal': 'Seed disagreement (tolerance units)', 'value': fmt(s['d_seed']),
         'meaning': 'largest gap to models trained with other seeds; used by the gate'},
        {'signal': 'All-model disagreement', 'value': fmt(s['d_all']),
         'meaning': 'gap to all five reference models (shown, not used by the gate)'},
        {'signal': 'Value the model cannot emit', 'value': 'yes' if s['oov'] else 'no',
         'meaning': 'the queried port/protocol never appears in generated data'},
    ]


def main():
    st.set_page_config(page_title='GuardTel', layout='wide')
    svc = service()
    st.title('GuardTel — should we trust this historical answer?')
    st.caption(f"Release `{(svc.release.get('git_commit') or '?')[:7]}` · gate {svc.gate['params']['family']} "
               f"(support + {svc.gate['params']['lambda']}× seed disagreement) · threshold {svc.gate['threshold']:.3f} · "
               'non-private research model, no differential-privacy claim')

    ask, recent, boundary = st.tabs(['Ask a query', 'Recent decisions', 'Raw-data boundary'])
    with ask:
        left, right = st.columns([1, 1])
        with left:
            st.subheader('Query')
            demo = demo_queries()
            choice = st.selectbox('Predeclared demo query', ['(build my own)'] + [f"{d['key']} — {d['title']}" for d in demo])
            if choice != '(build my own)':
                text = next(d for d in demo if choice.startswith(d['key']))['query']
            else:
                agg = st.selectbox('Aggregate', list(AGGREGATES))
                conds = []
                for i in range(3):
                    c1, c2, c3 = st.columns([3, 1, 2])
                    col = c1.selectbox(f'Condition {i + 1}', ['—'] + COLUMNS, key=f'c{i}')
                    op = c2.selectbox('op', OPS, key=f'o{i}', label_visibility='collapsed' if i else 'visible')
                    val = c3.number_input('value', value=0, step=1, key=f'v{i}', label_visibility='collapsed' if i else 'visible')
                    if col != '—':
                        conds.append(f'{col} {op} {int(val)}')
                text = AGGREGATES[agg] + (' where ' + ' and '.join(conds) if conds else '')
            text = st.text_input('Query text (editable)', value=text)
            go = st.button('Ask GuardTel', type='primary')
        with right:
            if go:
                try:
                    record = svc.ask(parse(text))
                except QueryError as exc:
                    st.error(f'Unsupported query: {exc}')
                    return
                st.subheader(render(record['query']))
                if record['decision'] == 'ANSWER':
                    st.success(f"ANSWER — {record['estimate']:,.1f}" if record['estimate'] is not None else 'ANSWER')
                else:
                    st.error('ABSTAIN — not enough evidence to give this number')
                    if record['estimate'] is not None:
                        st.caption(f"(withheld estimate: {record['estimate']:,.1f})")
                score = record['score']
                st.write(f"**Reason:** {record['reason']}  ·  risk score "
                         f"{'∞' if score is None else f'{score:.3f}'} vs threshold {record['threshold']:.3f}  ·  {record['latency_ms']} ms")
                st.table(signal_table(record))
                st.caption('True answers are never shown here: the serving system cannot see the raw records. '
                           'See the separate offline evaluator for errors.')
    with recent:
        rows = DecisionLog().tail(25)[::-1]
        st.dataframe([{'time': r['ts'], 'decision': r['decision'], 'query': render(r['query']),
                       'estimate': r['estimate'], 'score': r['score'], 'ms': r['latency_ms']} for r in rows],
                     width='stretch')
    with boundary:
        st.subheader('Can this process read the original records?')
        visible = sorted(os.listdir(ROOT / 'data')) if (ROOT / 'data').exists() else []
        st.write(f"`data/` entries visible to this process: **{visible or 'none'}**")
        try:
            with open(RAW_PROBE, 'rb') as stream:
                stream.read(16)
            st.warning('The raw archive IS readable from this process (normal development mode). '
                       'Start the demo with scripts/p4_demo_boundary.sh to hide it.')
        except OSError as exc:
            st.success(f'Raw archive not readable: {type(exc).__name__}. Answers come only from the retained model state.')


main()
