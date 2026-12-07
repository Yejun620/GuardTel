"""Search for patterns that separate right from wrong NON-ZERO answers, using only signals GuardTel can
compute without original data. Labels (real pilot) are used only as the answer key of this offline study.

  python sunghyun_lab/nlq2/exp/patterns.py build   # features for every graded question x 4 models -> patterns_rows.pkl
  python sunghyun_lab/nlq2/exp/patterns.py search  # find patterns on rounds 1-7, check them on round 9

Unit = one question; the answer is the median of the 4 models (what K9 would show).
Only questions whose models agree enough to be shown are not the point here: ALL non-zero medians are studied.
"""
import json
import statistics
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent), str(ROOT), str(ROOT / 'src')]
ROWS = HERE / 'patterns_rows.pkl'      # contains per-question truth-derived labels: never commit


def question_sets():
    from round2 import fresh_questions as r2
    from round4 import fresh_questions as r4
    load = lambda n: json.loads((HERE / n).read_text())  # noqa: E731
    return {'r1': load('questions.json'), 'r2': r2(), 'r4': r4(), 'r6': load('questions_round6.json'),
            'r7': load('questions_round7.json'), 'r9': load('questions_round9.json')}


def build():
    from decide import serious
    from execute import ensure_derived
    from knowledge import HINTS_UNSW_DOCS, named_tier
    from labels import label
    from round4 import prepare
    from round7 import add_k7_context
    from round8 import add_k8_context, decide_k8, models
    from signals import tolerance
    real = ensure_derived(pd.read_csv(ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'))
    sets = question_sets()
    per = {}
    for m, load in models().items():
        b = load()
        for sname, items in sets.items():
            items = [dict(q, id=f"{sname}:{q['id']}") for q in items]
            prep = prepare(b, items, real)
            add_k7_context(b, prep)
            mc = add_k8_context(b, prep)
            for it in prep:
                d = per.setdefault(it['id'], {'it': it, 'set': sname, 'm': {}})
                d['m'][m] = {'est': it['s']['est'], 'spread': it['s']['spread'], 'support': it['s']['support'],
                             'unseen': it['s']['unseen'], 'hard': it['k7']['hard'], 'k8': decide_k8(it, mc)[0],
                             'udp_unreal': mc['udp_unreal']}
        print('done', m, flush=True)
    rows = []
    for qid, d in per.items():
        it, ms = d['it'], d['m']
        if it['ir']['shape'] != 'number':
            continue
        ests = [x['est'] for x in ms.values() if x['est'] is not None]
        if len(ests) < 3:
            continue
        med = statistics.median(ests)
        if med == 0:
            continue
        ir = it['ir']
        tol = tolerance(med, ir)
        fs = ir['filters']
        fields = [x['field'] for x in fs]
        m_ = ir['measure']
        lab = label(ir, med, real)
        rows.append({
            'id': qid, 'set': d['set'], 'family': it['family'],
            'serious': serious(ir, med, lab),
            # ---- label-free features
            'agree_ratio': max(abs(e - med) for e in ests) / tol,
            'cv': float(np.std(ests) / abs(med)),
            'n_models': len(ests), 'n_nonzero': sum(1 for e in ests if e != 0),
            'n_k8_pass': sum(1 for x in ms.values() if x['k8'] != 'abstain'),
            'spread_max': max((x['spread'] or 9) for x in ms.values()),
            'support_med': float(np.median([x['support'] for x in ms.values()])),
            'hard_med': float(np.median([x['hard'] for x in ms.values()])),
            'n_unseen': sum(x['unseen'] for x in ms.values()),
            'op': m_['op'], 'is_count': int(m_['op'] == 'count'), 'is_sum': int(m_['op'] == 'sum'),
            'is_mean_stat': int(m_['op'] in ('mean', 'median', 'max', 'percentile')),
            'is_share': int(m_['op'] == 'share'),
            'on_bytes': int('BYTES' in (m_.get('field') or '') or m_.get('of') == 'bytes'),
            'has_threshold': int(any(x['op'] in ('gt', 'ge', 'lt', 'le') for x in fs)),
            'n_filters': len(fs),
            'scope_proto': int('PROTOCOL' in fields), 'scope_port': int('L4_DST_PORT' in fields),
            'scope_cat': int('DST_CATEGORY' in fields),
            'udp': int(any(x['field'] == 'PROTOCOL' and x['value'] == 17 for x in fs)),
            'tcp': int(any(x['field'] == 'PROTOCOL' and x['value'] == 6 for x in fs)),
            'tier': {'A': 1, 'B': 2, 'C': 3, None: 0}[named_tier(ir, HINTS_UNSW_DOCS)],
            'log_med': float(np.log10(abs(med) + 1)),
        })
    pd.DataFrame(rows).to_pickle(ROWS)
    print(len(rows), 'non-zero questions ->', ROWS.name)


FEATURES = ['agree_ratio', 'cv', 'n_nonzero', 'n_k8_pass', 'spread_max', 'support_med', 'hard_med', 'n_unseen',
            'is_count', 'is_sum', 'is_mean_stat', 'is_share', 'on_bytes', 'has_threshold', 'n_filters',
            'scope_proto', 'scope_port', 'scope_cat', 'udp', 'tcp', 'tier', 'log_med']


def search():
    from sklearn.tree import DecisionTreeClassifier, export_text
    df = pd.read_pickle(ROWS)
    disc, check = df[df.set != 'r9'], df[df.set == 'r9']
    print(f'non-zero answers: discovery (rounds 1-7) {len(disc)}, serious {disc.serious.mean():.0%};  '
          f'check (round 9) {len(check)}, serious {check.serious.mean():.0%}\n')
    print('one feature at a time (discovery): serious rate by quartile')
    for f in FEATURES:
        try:
            q = pd.qcut(disc[f], 4, duplicates='drop')
        except ValueError:
            q = disc[f]
        g = disc.groupby(q, observed=True).serious.agg(['count', 'mean'])
        if g['mean'].max() - g['mean'].min() >= 0.25:
            print(f'  {f:14s}', '  '.join(f'{str(k)}: {int(r["count"])}/{r["mean"]:.0%}' for k, r in g.iterrows()))
    tree = DecisionTreeClassifier(max_depth=3, min_samples_leaf=25, random_state=0).fit(disc[FEATURES], disc.serious)
    print('\ntree found on rounds 1-7:\n' + export_text(tree, feature_names=FEATURES, show_weights=True))
    leaf_d, leaf_c = tree.apply(disc[FEATURES]), tree.apply(check[FEATURES])
    print('leaf   discovery n / serious     round-9 check n / serious')
    for lf in sorted(set(leaf_d)):
        a, b = disc[leaf_d == lf], check[leaf_c == lf]
        print(f'  {lf:3d}   {len(a):4d} / {a.serious.mean():4.0%}            {len(b):4d} / '
              + (f'{b.serious.mean():4.0%}' if len(b) else '  - '))
    df.assign(leaf=tree.apply(df[FEATURES])).to_pickle(HERE / 'patterns_leaves.pkl')


if __name__ == '__main__':
    {'build': build, 'search': search}[sys.argv[1]]()
