"""Compare four ways to decide, on the same questions.

  python sunghyun_lab/nlq2/exp/decide.py dev      # look, and pick the one threshold, on dev only
  python sunghyun_lab/nlq2/exp/decide.py test     # graded ONCE; a second run is refused

  P1 model alone        answer everything the model can compute
  P2 spread only        abstain when the 5 batches wobble (team-style gate)
  P3 knowledge anchor   P2 + tiers + protocol rules  -> needs NO original data and NO Anchor table
  P4 real Anchor        P2 + Anchor table with rule R1 (current GuardTel), for questions it can check

Decisions: answer / warn (answer shown with a warning) / abstain. "Shown" = answer + warn.
Labels (labels.json) are used only to score, never to decide.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent), str(ROOT), str(ROOT / 'src')]
from execute import mask  # noqa: E402
from knowledge import check, named_tier  # noqa: E402
from signals import SEEDS, load_batches, tolerance  # noqa: E402

SPREAD = 0.14            # frozen earlier on GuardTel practice questions; not re-tuned here
GRID = [0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 1.01]


def knowledge_features(qs, batches):
    pooled = pd.concat([batches[s] for s in SEEDS], ignore_index=True)
    out = {}
    for q in qs:
        rows = pooled[mask(pooled, q['ir']['filters'])]
        c = check(rows)
        out[q['id']] = {'tier': named_tier(q['ir']), 'hard': c['hard'], 'warn': c['warn'], 'broken': c['broken']}
    return out


def anchor_answer(ir, summary):
    """Current GuardTel's Anchor (cheat sheet) answer for questions it can check, else None."""
    from studio.guard3 import fits
    m = ir['measure']
    if ir['shape'] != 'number' or m['op'] not in ('count', 'sum', 'mean'):
        return None
    q = {'aggregate': {'function': m['op'], 'column': m.get('field')},
         'predicates': [{'column': x['field'], 'operator': x['op'], 'value': x['value']} for x in ir['filters']]}
    if not fits(q):
        return None
    return summary.answer(q, with_noise=True)


def decide(policy, s, k, anc, ir, th_hard):
    spread_bad = s['spread'] is None or s['spread'] > SPREAD
    if s['est'] is None or (isinstance(s['est'], list) and not s['est']):
        return 'abstain', None
    if policy == 'P1':
        return 'answer', s['est']
    if policy == 'P4' and anc is not None and anc[0] is not None:
        a, sd = anc
        gap = abs(s['est'] - a)
        if gap > tolerance(a, ir) and gap > 2 * (sd or 0):         # R1: blind spot -> Anchor answer
            return 'answer', a
        if spread_bad:
            return 'answer', a                                       # risky, but the Anchor can answer
        return 'answer', s['est']
    if spread_bad:
        return 'abstain', None
    if policy in ('P2', 'P4'):
        return 'answer', s['est']
    # P3 knowledge anchor
    if s['unseen'] and k['tier'] == 'A':
        return 'abstain', None
    if k['hard'] > th_hard:
        return 'abstain', None
    if (s['unseen'] and k['tier'] == 'B') or k['warn'] > 0.05:
        return 'warn', s['est']
    return 'answer', s['est']


def serious(ir, shown, lab):
    t = lab['truth']
    if ir['shape'] == 'top':
        return int(len(set(shown) & set(t)) / len(shown) < 0.5) if t is not None else 1
    if t is None:
        return 1
    if ir['shape'] == 'ratio':
        return int(abs(shown - t) > 0.5 * abs(shown))
    return int(abs(shown - t) > tolerance(shown, ir))


def evaluate(policy, items, th_hard=0.2):
    rows = []
    for it in items:
        d, shown = decide(policy, it['s'], it['k'], it['anc'], it['ir'], th_hard)
        rows.append({'decision': d, 'serious': serious(it['ir'], shown, it['lab']) if shown is not None else None,
                     'in_anchor': it['in_anchor'], 'family': it['family'],
                     'missed': int(d != 'abstain' and shown == 0 and it['lab']['truth'] not in (None, 0)
                                   and not isinstance(it['lab']['truth'], list)
                                   and it['lab']['truth'] > tolerance(0, it['ir']))})
    return pd.DataFrame(rows)


def summary_line(df, name):
    n = len(df)
    shown = df[df.decision != 'abstain']
    warned = df[df.decision == 'warn']
    plain = df[df.decision == 'answer']
    return {'policy': name, 'n': n, 'shown': len(shown), 'shown_pct': len(shown) / n,
            'serious_shown': shown.serious.mean() if len(shown) else float('nan'),
            'serious_plain': plain.serious.mean() if len(plain) else float('nan'),
            'warned': len(warned), 'serious_warned': warned.serious.mean() if len(warned) else float('nan'),
            'missed': int(df.missed.sum())}


def main():
    pile = sys.argv[1] if len(sys.argv) > 1 else 'dev'
    graded = HERE / 'graded_test.json'
    if pile == 'test' and graded.exists():
        sys.exit('refusing: the test pile was already graded once (graded_test.json).')
    qs = [q for q in json.loads((HERE / 'questions.json').read_text()) if q['pile'] == pile]
    sig = {s['id']: s for s in json.loads((HERE / 'signals.json').read_text())}
    lab = json.loads((HERE / 'labels.json').read_text())
    batches = load_batches()
    kf = knowledge_features(qs, batches)
    from studio.guard3 import Summary
    summary = Summary(ROOT / 'sunghyun_lab/guard3/artifacts/summary_table.json')
    items = [{'ir': q['ir'], 's': sig[q['id']], 'k': kf[q['id']], 'lab': lab[q['id']],
              'anc': anchor_answer(q['ir'], summary), 'in_anchor': q['in_anchor'], 'family': q['family']}
             for q in qs]
    items = [it for it in items if it['lab']['no_answer'] == 0 or it['s']['est'] is not None]

    if pile == 'dev':
        print('choosing the one knowledge threshold (share of rule-breaking rows) on dev:')
        best = None
        for th in GRID:
            df = evaluate('P3', items, th)
            sh = df[df.decision != 'abstain']
            score = int((sh.serious == 0).sum()) - 2 * int((sh.serious == 1).sum())
            print(f'  th={th:<5} shown {len(sh):3d}  serious {sh.serious.mean():.1%}  score {score}')
            if best is None or score > best[1]:
                best = (th, score)
        th = best[0]
        (HERE / 'frozen_knowledge.json').write_text(json.dumps({'th_hard': th, 'spread': SPREAD}))
        print(f'frozen: th_hard = {th}')
    else:
        th = json.loads((HERE / 'frozen_knowledge.json').read_text())['th_hard']

    lines = []
    for scope_name, keep in (('ALL', lambda it: True), ('inside Anchor reach', lambda it: it['in_anchor']),
                             ('outside Anchor reach', lambda it: not it['in_anchor'])):
        sub = [it for it in items if keep(it)]
        for p, name in (('P1', 'model alone'), ('P2', 'spread only'), ('P3', 'knowledge anchor (no data)'),
                        ('P4', 'real Anchor (R1)')):
            line = summary_line(evaluate(p, sub, th), name)
            line['scope'] = scope_name
            lines.append(line)
    print(f'\npile={pile}  th_hard={th}')
    print(f"{'scope':22s}{'policy':28s}{'n':>4s}{'shown':>7s}{'serious':>9s}{'warned':>8s}{'ser.warn':>9s}{'missed':>7s}")
    for L in lines:
        print(f"{L['scope']:22s}{L['policy']:28s}{L['n']:4d}{L['shown_pct']:7.0%}{L['serious_shown']:9.1%}"
              f"{L['warned']:8d}{L['serious_warned']:9.1%}{L['missed']:7d}")
    if pile == 'test':
        graded.write_text(json.dumps({'th_hard': th, 'lines': lines}, indent=1, default=float))


if __name__ == '__main__':
    main()
