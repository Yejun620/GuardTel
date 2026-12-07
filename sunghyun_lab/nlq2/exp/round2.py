"""Round 2: does adding hints help the no-data GuardTel?  Fresh questions, graded ONCE.

  python sunghyun_lab/nlq2/exp/round2.py

New questions (new seed, none repeated from round 1), then four variants of the knowledge anchor,
all with the round-1 frozen threshold (no re-tuning):
  K0  knowledge anchor as in round 1 (tiers + protocol rules)
  K1  K0 + ① model-file port vocabulary   (a named port the model never saw in training -> 0 is right)
  K2  K1 + ② model profile                 (a tier-A service the model barely produces -> warn)
  K3  K2 + ③ operator hints from public UNSW-NB15 docs (http, ftp, ssh, smtp, dns present)
plus model alone and spread only, for reference. Labels (real pilot) are used only to score.
"""
import json
import random
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent), str(ROOT), str(ROOT / 'src')]
import questions as Q  # noqa: E402
from decide import serious  # noqa: E402
from execute import ensure_derived, mask  # noqa: E402
from ir import validate  # noqa: E402
from knowledge import (DEFAULT_HINTS, HINTS_UNSW_DOCS, check, model_profile, model_vocabulary,  # noqa: E402
                       named_tier)
from labels import label  # noqa: E402
from signals import SEEDS, VOCAB_SEEDS, load_batches, signals  # noqa: E402

SEED2 = 20261128
OUT = HERE / 'graded_round2.json'
ART = ROOT / 'runs/artifacts/native_nonprivate_seed42_v1'


def fresh_questions(per_family=30):
    old = {json.dumps(q['ir'], sort_keys=True) for q in json.loads((HERE / 'questions.json').read_text())}
    r = random.Random(SEED2)
    seen, items = set(old), []
    for fam in Q.FAMILIES:
        n = tries = 0
        while n < per_family and tries < 3000:
            tries += 1
            ir = Q.make(fam, r)
            key = json.dumps(ir, sort_keys=True)
            if key in seen:
                continue
            assert not validate(ir)
            seen.add(key)
            items.append({'id': f'r{len(items):04d}', 'family': fam, 'in_anchor': Q.FAMILIES[fam], 'ir': ir})
            n += 1
    return items


def named_ports(ir):
    out = []
    for x in ir['filters']:
        if x['field'] == 'L4_DST_PORT' and x['op'] in ('eq', 'in'):
            out += x['value'] if x['op'] == 'in' else [x['value']]
    return out


def decide(variant, s, ir, ctx, th):
    if s['est'] is None or (isinstance(s['est'], list) and not s['est']):
        return 'abstain', None
    if variant == 'model':
        return 'answer', s['est']
    if s['spread'] is None or s['spread'] > 0.14:
        return 'abstain', None
    if variant == 'spread':
        return 'answer', s['est']
    hints = HINTS_UNSW_DOCS if variant == 'K3' else DEFAULT_HINTS
    tier = named_tier(ir, hints)
    k = ctx['check']
    ports = named_ports(ir)
    never_in_training = variant != 'K0' and s['unseen'] and ports and all(p not in ctx['vocab'] for p in ports)
    if never_in_training:
        return 'answer', s['est']                       # ① the port never existed in training: 0 is right
    if s['unseen'] and tier == 'A':
        return 'abstain', None
    if k['hard'] > th:
        return 'abstain', None
    warn = (s['unseen'] and tier == 'B') or k['warn'] > 0.05
    if variant != 'K0' and s['unseen'] and tier == 'C':
        warn = True                                     # ① it existed in training, yet the model never makes it
    if variant in ('K2', 'K3') and tier == 'A' and ports and not s['unseen'] and \
            sum(ctx['profile'].get(p, 0.0) for p in ports) < 0.001:
        warn = True                                     # ② a usual service the model barely produces
    return ('warn' if warn else 'answer'), s['est']


def main():
    if OUT.exists():
        sys.exit(f'refusing: round 2 was already graded once ({OUT.name}).')
    th = json.loads((HERE / 'frozen_knowledge.json').read_text())['th_hard']
    items = fresh_questions()
    batches = load_batches()
    pool = pd.concat([batches[s] for s in SEEDS + VOCAB_SEEDS], ignore_index=True)
    vocab_rows = {c: pool[c].drop_duplicates() for c in ('L4_DST_PORT', 'L4_SRC_PORT', 'PROTOCOL', 'DST_CATEGORY')}
    pooled = pd.concat([batches[s] for s in SEEDS], ignore_index=True)
    ctx_all = {'vocab': model_vocabulary(ART), 'profile': model_profile(pool)}
    real = ensure_derived(pd.read_csv(ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'))   # scoring only

    rows = []
    for it in items:
        s = signals(it['ir'], batches, vocab_rows)
        lab = label(it['ir'], s['est'], real)
        if lab['no_answer'] and s['est'] is None:
            continue
        ctx = dict(ctx_all, check=check(pooled[mask(pooled, it['ir']['filters'])]))
        for v in ('model', 'spread', 'K0', 'K1', 'K2', 'K3'):
            d, shown = decide(v, s, it['ir'], ctx, th)
            rows.append({'id': it['id'], 'family': it['family'], 'in_anchor': it['in_anchor'], 'variant': v,
                         'decision': d, 'serious': serious(it['ir'], shown, lab) if shown is not None else None})
    df = pd.DataFrame(rows)
    names = {'model': 'model alone', 'spread': 'spread only', 'K0': 'knowledge anchor (round 1)',
             'K1': '+ ① model-file vocabulary', 'K2': '+ ② model profile', 'K3': '+ ③ hints from public docs'}
    report = []
    print(f"round 2: {df.id.nunique()} fresh questions the model can compute (graded once)\n")
    print(f"{'variant':30s}{'shown':>7s}{'serious':>9s}{'plain':>7s}{'ser.plain':>10s}{'warned':>7s}{'ser.warn':>9s}")
    for v in names:
        g = df[df.variant == v]
        sh = g[g.decision != 'abstain']
        pl, wa = g[g.decision == 'answer'], g[g.decision == 'warn']
        line = {'variant': names[v], 'n': len(g), 'shown': len(sh) / len(g), 'serious_shown': sh.serious.mean(),
                'plain': len(pl), 'serious_plain': pl.serious.mean() if len(pl) else None,
                'warned': len(wa), 'serious_warned': wa.serious.mean() if len(wa) else None}
        report.append(line)
        print(f"{names[v]:30s}{line['shown']:7.0%}{line['serious_shown']:9.1%}{len(pl):7d}"
              f"{(line['serious_plain'] or 0):10.1%}{len(wa):7d}{(line['serious_warned'] or 0):9.1%}")
    OUT.write_text(json.dumps({'th_hard': th, 'n_questions': int(df.id.nunique()), 'report': report}, indent=1,
                              default=float))


if __name__ == '__main__':
    main()
