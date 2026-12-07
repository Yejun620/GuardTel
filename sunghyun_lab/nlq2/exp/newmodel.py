"""Round 3: does the no-data knowledge anchor still hold on a DIFFERENT PrvTel model?  Graded ONCE.

  python sunghyun_lab/nlq2/exp/newmodel.py /path/to/generated_pools.npz

New model: Yejun's 100k-row PrvTel (training seed 42, same settings, 200 epochs), from
artifacts/serving/final_demo_v1/generated_pools.npz on yejun/team-integration-2026-11-21
(sha256 c388346f...). Weights are not in Git; only its generated pools are.

Same design as round 2, nothing re-tuned:
  - same 155 round-2 questions, same frozen th_hard and spread 0.14
  - 10 batches of 4,000 rows: the first 4,000 rows of pools 0-9 (0-4 = the 5 GuardTel batches,
    5-9 = the extra batches used only for the "model never makes this" check), estimates scaled to 20,000
  - truth = the 20k pilot (scoring only). The 100k training sample contains this pilot, so the
    pilot stands in for a 20k slice of it; that is an approximation and is reported as such.
  - ① model-file vocabulary is DROPPED: the new model's port file is not in Git, and the old model's
    file lists exactly the pilot's ports, which would leak the answer. So variants here are
    K0 (tiers + rules), K2* (+ ② model profile), K3* (+ ③ public-doc hints), all without ①.
The old 20k model is run through the same variants on the same questions, side by side.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent), str(ROOT), str(ROOT / 'src')]
from decide import serious  # noqa: E402
from execute import ensure_derived, mask  # noqa: E402
from knowledge import DEFAULT_HINTS, HINTS_UNSW_DOCS, check, model_profile, named_tier  # noqa: E402
from labels import label  # noqa: E402
from round2 import fresh_questions, named_ports  # noqa: E402
from signals import ROWS, SEEDS, VOCAB_SEEDS, load_batches, signals  # noqa: E402

OUT = HERE / 'graded_newmodel.json'
POOLS_SHA = 'c388346fd2ce761686c56d3016393d77a38573d6f29858b6cd2dc64dee6fd374'
COLS = ['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
        'FLOW_DURATION_MILLISECONDS']


def new_model_batches(npz_path):
    import hashlib
    if hashlib.sha256(Path(npz_path).read_bytes()).hexdigest() != POOLS_SHA:
        sys.exit('refusing: generated_pools.npz hash does not match the published one')
    z = np.load(npz_path, allow_pickle=False)
    per_pool = 20000
    out = {}
    for i, s in enumerate(SEEDS + VOCAB_SEEDS):
        df = pd.DataFrame({c: z[c][i * per_pool: i * per_pool + ROWS].astype('int64') for c in COLS})
        out[s] = ensure_derived(df)
    return out


def decide(variant, s, ir, ctx, th):
    """Round-2 rules with ① (model-file vocabulary) removed. Nothing else changed."""
    if s['est'] is None or (isinstance(s['est'], list) and not s['est']):
        return 'abstain', None
    if variant == 'model':
        return 'answer', s['est']
    if s['spread'] is None or s['spread'] > 0.14:
        return 'abstain', None
    if variant == 'spread':
        return 'answer', s['est']
    hints = HINTS_UNSW_DOCS if variant == 'K3*' else DEFAULT_HINTS
    tier = named_tier(ir, hints)
    k = ctx['check']
    ports = named_ports(ir)
    if s['unseen'] and tier == 'A':
        return 'abstain', None
    if k['hard'] > th:
        return 'abstain', None
    warn = (s['unseen'] and tier == 'B') or k['warn'] > 0.05
    if variant in ('K2*', 'K3*') and tier == 'A' and ports and not s['unseen'] and \
            sum(ctx['profile'].get(p, 0.0) for p in ports) < 0.001:
        warn = True
    return ('warn' if warn else 'answer'), s['est']


VARIANTS = {'model': 'model alone', 'spread': 'spread only', 'K0': 'knowledge anchor (K0)',
            'K2*': '+ ② model profile', 'K3*': '+ ③ public-doc hints'}


def grade(batches, items, real, th):
    pool = pd.concat([batches[s] for s in SEEDS + VOCAB_SEEDS], ignore_index=True)
    vocab_rows = {c: pool[c].drop_duplicates() for c in ('L4_DST_PORT', 'L4_SRC_PORT', 'PROTOCOL', 'DST_CATEGORY')}
    pooled = pd.concat([batches[s] for s in SEEDS], ignore_index=True)
    profile = model_profile(pool)
    rows = []
    for it in items:
        s = signals(it['ir'], batches, vocab_rows)
        lab = label(it['ir'], s['est'], real)
        if lab['no_answer'] and s['est'] is None:
            continue
        ctx = {'profile': profile, 'check': check(pooled[mask(pooled, it['ir']['filters'])])}
        for v in VARIANTS:
            d, shown = decide(v, s, it['ir'], ctx, th)
            rows.append({'id': it['id'], 'family': it['family'], 'in_anchor': it['in_anchor'], 'variant': v,
                         'decision': d, 'serious': serious(it['ir'], shown, lab) if shown is not None else None})
    return pd.DataFrame(rows)


def summarize(df):
    rep = []
    for v, name in VARIANTS.items():
        g = df[df.variant == v]
        sh, pl, wa = g[g.decision != 'abstain'], g[g.decision == 'answer'], g[g.decision == 'warn']
        rep.append({'variant': name, 'n': len(g), 'shown': len(sh) / len(g),
                    'serious_shown': float(sh.serious.mean()) if len(sh) else None,
                    'plain': len(pl), 'serious_plain': float(pl.serious.mean()) if len(pl) else None,
                    'warned': len(wa), 'serious_warned': float(wa.serious.mean()) if len(wa) else None})
    return rep


def main():
    if OUT.exists():
        sys.exit(f'refusing: the new model was already graded once ({OUT.name}).')
    th = json.loads((HERE / 'frozen_knowledge.json').read_text())['th_hard']
    items = fresh_questions()
    real = ensure_derived(pd.read_csv(ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'))  # scoring only
    result = {'th_hard': th, 'spread': 0.14, 'pools_sha256': POOLS_SHA}
    for key, batches in (('old_20k_model', load_batches()), ('new_100k_model', new_model_batches(sys.argv[1]))):
        df = grade(batches, items, real, th)
        result[key] = {'n_questions': int(df.id.nunique()), 'report': summarize(df),
                       'by_reach': {r: summarize(df[df.in_anchor == r]) for r in (True, False)}}
    OUT.write_text(json.dumps(result, indent=1, default=float))
    for key in ('old_20k_model', 'new_100k_model'):
        print(f"\n{key}: {result[key]['n_questions']} questions")
        print(f"{'variant':26s}{'shown':>7s}{'serious':>9s}{'plain':>7s}{'ser.plain':>10s}{'warned':>7s}{'ser.warn':>9s}")
        for x in result[key]['report']:
            print(f"{x['variant']:26s}{x['shown']:7.0%}{(x['serious_shown'] or 0):9.1%}{x['plain']:7d}"
                  f"{(x['serious_plain'] or 0):10.1%}{x['warned']:7d}{(x['serious_warned'] or 0):9.1%}")


if __name__ == '__main__':
    main()
