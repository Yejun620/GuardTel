"""PrvTel Studio (Sunghyun): Ask / Firewall what-if / Service map, on a retained PrvTel model.

Run:  PYTHONPATH=src:. streamlit run studio/app.py
Serving-only: reads the retained model artifact, never raw data, truths or the final suite.
"""
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / 'src'):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from studio import ports as P  # noqa: E402
from studio.engine import Studio  # noqa: E402
from studio.nlq import EXAMPLES, parse  # noqa: E402
from studio.service_map import category_table, coverage, top_services  # noqa: E402
from studio.whatif import simulate  # noqa: E402

st.set_page_config(page_title='PrvTel Studio', layout='wide')
BADGE = {'consistent': ('🟢', 'green'), 'unstable': ('🟠', 'orange'), 'thin': ('🟡', 'orange'), 'none': ('⚪', 'gray')}


# Saved model outputs that can be replayed in the sidebar (non-private synthetic CSVs only):
#   sunghyun_lab/port_group/outputs/<name>.csv   (shipped with the repo)
#   runs/studio_models/<name>/synthetic.csv       (local, git-ignored)
#   examples/development_evaluation/<name>.csv    (team saved outputs; truth file is never listed)
OUTPUT_SOURCES = [
    (ROOT / 'sunghyun_lab/port_group/outputs', '*.csv'),
    (ROOT / 'runs/studio_models', '*/synthetic.csv'),
    (ROOT / 'examples/development_evaluation', '*.csv'),
]
LIVE = 'native_nonprivate_seed42 (live model)'


def saved_outputs():
    found = {}
    for folder, pattern in OUTPUT_SOURCES:
        if folder.exists():
            for path in sorted(folder.glob(pattern)):
                name = path.parent.name if path.name == 'synthetic.csv' else path.stem
                found.setdefault(name, path)
    return found


@st.cache_resource(show_spinner='Loading the retained PrvTel model (decoder only)...')
def studio(choice=LIVE):
    if choice == LIVE:
        return Studio()
    from studio.engine import CsvReplay
    return Studio(generator=CsvReplay(saved_outputs()[choice]), archive_rows=20000)


def model_choices():
    return [LIVE] + list(saved_outputs())


def show_trust(trust):
    icon, color = BADGE[trust['level']]
    st.markdown(f"**Trust:** {icon} :{color}[**{trust['label']}**] — {trust['reason']}")
    with st.expander('Known limits for this question', expanded=trust['level'] != 'consistent'):
        for w in trust['warnings']:
            st.markdown(f'- {w}')


def fmt(x, f):
    if x is None:
        return 'undefined'
    if f == 'share':
        return f'{x:.2%}'
    if f == 'mean':
        return f'{x:,.1f}'
    return f'{x:,.0f}'


with st.sidebar:
    st.header('PrvTel Studio')
    st.caption('Questions are answered from a **retained generative model**, not from stored raw flows. '
               'Every answer comes with a trust badge.')
    model_choice = st.selectbox('Model', model_choices(),
                                help='Saved experiment outputs are replayed (subsampled), not freshly generated.')
    seeds = st.multiselect('Generated batches (seeds)', [101, 102, 103, 104, 105], default=[101, 102, 103])
    rows = st.select_slider('Rows per batch', [1000, 2000, 4000, 8000], value=4000)
    st.divider()
    st.caption('All models are non-private. Archive size: 20,000 flows. '
               'Trust badge = Sunghyun heuristic, not the team\'s calibrated GuardTel gate.')
if len(seeds) < 2:
    st.warning('Pick at least two batches so the app can measure agreement.')
    st.stop()
S = studio(model_choice)
if model_choice != LIVE:
    st.info(f'Replaying saved output of **{model_choice}** (fixed 20k rows, subsampled per batch; not fresh inference).')
seeds = tuple(sorted(seeds))

ask, whatif_tab, map_tab = st.tabs(['💬 Ask', '🧱 Firewall what-if', '🗺️ Service map'])

# ---------------------------------------------------------------- Ask
with ask:
    st.subheader('Ask your network history (English)')
    ex = st.selectbox('Examples', ['(type your own)'] + EXAMPLES)
    q = st.text_input('Question', value='' if ex == '(type your own)' else ex,
                      placeholder='e.g. How many DNS flows with no reply?')
    if q:
        parsed = parse(q)
        c1, c2 = st.columns([1, 1])
        with c1:
            st.markdown('**I understood:**')
            for u in parsed['understood']:
                st.markdown(f'- {u}')
            if parsed['ignored']:
                st.caption('Ignored words: ' + ', '.join(parsed['ignored']) +
                           ' — rephrase if they mattered.')
        if parsed['intent'] == 'whatif':
            r = simulate(S, parsed['rules'], seeds, rows)
            with c2:
                st.metric('Flows that would be blocked', f"{r['blocked_flows']:,.0f}",
                          help='Estimated over the 20,000-flow archive')
                st.caption(f"{r['flow_share']:.2%} of flows, {r['byte_share']:.2%} of bytes · range across batches "
                           f"{r['blocked_flows_range'][0]:,.0f}–{r['blocked_flows_range'][1]:,.0f}")
            show_trust(r['trust'])
        else:
            r = S.answer(parsed['query'], seeds, rows)
            f = parsed['query']['aggregate']['function']
            with c2:
                st.metric('Answer', fmt(r['estimate'], f),
                          delta=None if r['std'] is None else f"± {fmt(r['std'], f)} across batches",
                          delta_color='off')
                st.code(r['text'], language='sql')
            show_trust(r['trust'])
            with st.expander('Per-batch details'):
                st.dataframe(pd.DataFrame(r['per_batch']), hide_index=True)

# ---------------------------------------------------------------- What-if
with whatif_tab:
    st.subheader('Firewall what-if: how much past traffic would a rule have hit?')
    st.caption('Rules combine with OR. "Either direction" blocks a flow if its source or destination port matches.')
    labels = {p.port: f'{p.port} {p.service}' for p in P.KNOWN_PORTS}
    n_rules = st.number_input('Number of rules', 1, 4, 1)
    rules = []
    for i in range(int(n_rules)):
        a, b, c, d = st.columns([3, 2, 1.5, 1.2])
        with a:
            pts = st.multiselect(f'Rule {i + 1}: services / ports', list(labels),
                                 default=[53] if i == 0 else [], format_func=labels.get, key=f'p{i}')
            extra = st.text_input('Other port numbers (comma separated)', key=f'x{i}')
            pts += [int(x) for x in extra.replace(' ', '').split(',') if x.isdigit() and int(x) <= 65535]
        with b:
            cat = st.selectbox('or a whole category', ['(none)'] + P.CATEGORY_ORDER[:-2], key=f'c{i}')
        with c:
            side = st.selectbox('Direction', ['any', 'dst', 'src'], key=f's{i}',
                                format_func={'any': 'Either', 'dst': 'Destination', 'src': 'Source'}.get)
        with d:
            proto = st.selectbox('Protocol', ['(any)', 'TCP', 'UDP', 'ICMP'], key=f'r{i}')
        rules.append({'ports': pts, 'category': None if cat == '(none)' else cat, 'side': side,
                      'protocol': None if proto == '(any)' else proto})
    if any(r['ports'] or r['category'] or r['protocol'] for r in rules):
        r = simulate(S, rules, seeds, rows)
        m1, m2, m3 = st.columns(3)
        m1.metric('Blocked flows', f"{r['blocked_flows']:,.0f}", f"{r['flow_share']:.2%} of all flows", delta_color='off')
        m2.metric('Blocked bytes', f"{r['blocked_bytes'] / 1e6:,.1f} MB", f"{r['byte_share']:.2%} of all bytes", delta_color='off')
        m3.metric('Range across batches', f"{r['blocked_flows_range'][0]:,.0f}–{r['blocked_flows_range'][1]:,.0f}")
        show_trust(r['trust'])
        st.dataframe(pd.DataFrame({'rule': r['rules'], 'flows hit (alone)': [f'{x:,.0f}' for x in r['per_rule_flows']]}),
                     hide_index=True)
    else:
        st.info('Choose at least one port, category or protocol.')

# ---------------------------------------------------------------- Service map
with map_tab:
    st.subheader('Service map: traffic by service category')
    side = st.radio('Group by', ['DST', 'SRC'], horizontal=True,
                    format_func={'DST': 'Destination port (server side)', 'SRC': 'Source port'}.get)
    table = category_table(S, side, seeds, rows)
    cov = coverage(S, seeds, rows)
    k1, k2, k3 = st.columns(3)
    k1.metric('Distinct ports generated', cov['distinct_ports'], help='Real archive: 5,764 distinct ports')
    k2.metric('Listed services the model can produce', f"{cov['listed_services_emitted']} / {cov['listed_services_total']}")
    k3.metric('Categories never generated', len(cov['missing_categories']))
    if cov['missing_categories']:
        st.warning('The model never produces: ' + ', '.join(cov['missing_categories']) +
                   '. Questions about these return 0 / no data — a model blind spot, not proof of no traffic.')
    chart = table.set_index('category')[['flow_share', 'byte_share']]
    st.bar_chart(chart, horizontal=True, stack=False)
    show = table.assign(**{
        'flow share': table['flow_share'].map('{:.1%}'.format),
        'batch range': [f'{a:.1%}–{b:.1%}' for a, b in zip(table['flow_share_min'], table['flow_share_max'])],
        'byte share': table['byte_share'].map('{:.1%}'.format),
        'est. flows': table['est_flows'].map('{:,.0f}'.format)})
    st.dataframe(show[['category', 'flow share', 'batch range', 'byte share', 'est. flows', 'listed_ports']],
                 hide_index=True)
    st.markdown('**Top services**')
    top = top_services(S, side, seeds, rows)
    top['flow_share'] = top['flow_share'].map('{:.1%}'.format)
    st.dataframe(top, hide_index=True)
