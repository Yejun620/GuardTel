"""Model-only signals: everything here is computed from PrvTel output alone (no raw data, no Anchor).

  python sunghyun_lab/nlq2/exp/signals.py      -> exp/signals.json (one row of signals per question)

Batches: the same 5 GuardTel batches (seeds 101-105, 4,000 rows each), plus 5 more (seeds 201-205)
pooled with them into a 40,000-row "vocabulary sample" that shows what the model can produce at all.

Signals per question
  est           answer: mean over the 5 batches (number / ratio) or ranking from the pooled batches (top)
  spread        how much the 5 batches wobble, divided by the allowed error (number, ratio)
  rank_jaccard  for top-k: average overlap of the top-k sets between batches (1 = always the same)
  n_defined     batches that gave an answer at all (an average of no rows gives none)
  support       share of rows that match the conditions (average over batches)
  zero_rows     no batch had a single matching row
  unseen        a value the question names (port, service, category, protocol) never appears in the
                40,000-row vocabulary sample -> the model cannot produce it
  impossible    share of matching rows that are physically impossible (reply bytes without reply
                packets or the reverse; bytes without packets; more than 65,535 bytes per packet)
  shape features: family-free description of the question (op, field kind, number of conditions...)
"""
import itertools
import json
import statistics
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent), str(ROOT), str(ROOT / 'src')]
from execute import ensure_derived, mask, run  # noqa: E402

SEEDS, VOCAB_SEEDS, ROWS, ARCHIVE = (101, 102, 103, 104, 105), (201, 202, 203, 204, 205), 4000, 20000
CACHE = HERE / 'batches'
FLOOR = {'count': 10.0, 'sum_bytes': 49368.737, 'sum_pkts': 10.0, 'stat_bytes': 10.0, 'stat_pkts': 1.0,
         'share': 0.005}


def floor_key(ir):
    m = ir['measure']
    op, fld = m['op'], m.get('field') or ''
    if op == 'count':
        return 'count'
    if op == 'share':
        return 'share'
    if op == 'sum':
        return 'sum_pkts' if 'PKTS' in fld else 'sum_bytes'
    return 'stat_pkts' if 'PKTS' in fld else 'stat_bytes'


def tolerance(value, ir):
    return max(0.5 * abs(value), FLOOR[floor_key(ir)])


def load_batches():
    """Generate once with the PrvTel model, then reuse from disk."""
    CACHE.mkdir(exist_ok=True)
    out = {}
    need = [s for s in SEEDS + VOCAB_SEEDS if not (CACHE / f'b{s}.pkl').exists()]
    if need:
        from studio.engine import Studio
        st = Studio()
        for s in need:
            st.batch(s, ROWS).to_pickle(CACHE / f'b{s}.pkl')
    for s in SEEDS + VOCAB_SEEDS:
        out[s] = ensure_derived(pd.read_pickle(CACHE / f'b{s}.pkl'))
    return out


def impossible_rows(df):
    return (((df.OUT_BYTES > 0) != (df.OUT_PKTS > 0)) | ((df.IN_BYTES > 0) != (df.IN_PKTS > 0))
            | (df.TOTAL_BYTES > 65535 * df.TOTAL_PKTS.clip(lower=1))).to_numpy()


def named_values(ir):
    """(column, value) pairs that the question names with = or in."""
    out = []
    for x in ir['filters']:
        if x['op'] in ('eq', 'in') and x['field'] in ('L4_DST_PORT', 'L4_SRC_PORT', 'PROTOCOL', 'DST_CATEGORY'):
            vals = x['value'] if x['op'] == 'in' else [x['value']]
            out += [(x['field'], v) for v in vals]
    return out


def shape_features(ir):
    m = ir['measure']
    fld = m.get('field') or ''
    fields = [x['field'] for x in ir['filters']]
    return {
        'op': m['op'], 'shape': ir['shape'],
        'is_count': int(m['op'] == 'count'), 'is_sum': int(m['op'] == 'sum'),
        'is_stat': int(m['op'] in ('mean', 'max', 'min', 'median', 'percentile')),
        'is_share': int(m['op'] == 'share'), 'is_top': int(ir['shape'] == 'top'),
        'is_ratio': int(ir['shape'] == 'ratio'),
        'on_bytes': int('BYTES' in fld or (m['op'] == 'share' and m.get('of') == 'bytes')),
        'on_pkts': int('PKTS' in fld),
        'n_filters': len(fields),
        'f_reply': int('OUT_PKTS' in fields), 'f_pkts': int('TOTAL_PKTS' in fields),
        'f_size': int(any(c in fields for c in ('TOTAL_BYTES', 'IN_BYTES'))),
        'f_port': int('L4_DST_PORT' in fields), 'f_proto': int('PROTOCOL' in fields),
        'f_cat': int('DST_CATEGORY' in fields),
    }


def signals(ir, batches, vocab):
    main = [batches[s] for s in SEEDS]
    res = [run(ir, b, ARCHIVE) for b in main]
    masks = [mask(b, ir['filters']) for b in main]
    rows = [int(m.sum()) for m in masks]
    sig = {'support': float(np.mean(rows) / ROWS), 'zero_rows': int(sum(rows) == 0)}
    # vocabulary: values the model never produces
    unseen = [(c, v) for c, v in named_values(ir) if not (vocab[c] == v).any()]
    sig['unseen'] = int(len(unseen) > 0)
    sig['unseen_frac'] = len(unseen) / max(1, len(named_values(ir)))
    # physically impossible matching rows (pooled)
    pooled_m = np.concatenate(masks)
    pooled_imp = np.concatenate([impossible_rows(b) for b in main])
    sig['impossible'] = float(pooled_imp[pooled_m].mean()) if pooled_m.any() else 0.0
    if ir['shape'] == 'top':
        tops = [[k for k, _ in r['top']] for r in res]
        k = ir['limit']
        jac = [len(set(a) & set(b)) / max(1, len(set(a) | set(b))) for a, b in itertools.combinations(tops, 2)]
        sig['rank_jaccard'] = float(np.mean(jac))
        sig['spread'] = 1.0 - sig['rank_jaccard']
        pooled = run(ir, pd.concat(main, ignore_index=True), ARCHIVE)
        sig['est'] = [k_ for k_, _ in pooled['top']][:k]
        sig['n_defined'] = sum(1 for t in tops if t)
    else:
        vals = [r['value'] for r in res]
        d = [v for v in vals if v is not None]
        sig['n_defined'] = len(d)
        if not d:
            sig['est'], sig['spread'] = None, None
        else:
            est = statistics.fmean(d)
            sig['est'] = est
            sd = statistics.stdev(d) if len(d) > 1 else 0.0
            tol = max(0.5 * abs(est), 0.05) if ir['shape'] == 'ratio' else tolerance(est, ir)
            sig['spread'] = sd / tol
    sig.update(shape_features(ir))
    return sig


def main():
    qs = json.loads((HERE / 'questions.json').read_text())
    batches = load_batches()
    pool = pd.concat([batches[s] for s in SEEDS + VOCAB_SEEDS], ignore_index=True)
    vocab = {c: pool[c].drop_duplicates() for c in ('L4_DST_PORT', 'L4_SRC_PORT', 'PROTOCOL', 'DST_CATEGORY')}
    out = []
    for q in qs:
        s = signals(q['ir'], batches, vocab)
        out.append({'id': q['id'], 'pile': q['pile'], 'family': q['family'], 'in_anchor': q['in_anchor'], **s})
    (HERE / 'signals.json').write_text(json.dumps(out, indent=1, default=float))
    print(f'{len(out)} questions -> signals.json  (vocabulary sample: {len(pool):,} model rows)')


if __name__ == '__main__':
    main()
