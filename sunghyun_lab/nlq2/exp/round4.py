"""Round 4: knowledge anchor v2 (finer + new rules), old 20k model AND new 100k model.

  python sunghyun_lab/nlq2/exp/round4.py dev  POOLS.npz   # tune on round-1 DEV questions (re-runnable)
  python sunghyun_lab/nlq2/exp/round4.py test POOLS.npz   # fresh questions, graded ONCE, frozen params

Compared variants (both without ① model-file vocabulary, see newmodel.py):
  K3*  round-3 anchor: tiers + v1 rules + ② model profile + ③ public-doc hints
  K4   same, with the v1 rule check replaced by knowledge2 (R2b R4b R9 R10 R11 R12 C1 C2 C3)

Tuning score on dev (fixed before looking): a plain answer counts +1 if fine and -2 if seriously wrong,
a warned answer +0.5 / -1, an abstention 0. Summed over both models. Labels (real pilot) are used for
dev scoring and the one test grading only; the rules never read them.
"""
import itertools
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
from knowledge import HINTS_UNSW_DOCS, check, model_profile, named_tier  # noqa: E402
from knowledge2 import DEFAULT_PARAMS, check_v2, judge_v2  # noqa: E402
from labels import label  # noqa: E402
from newmodel import decide as decide_k3, new_model_batches  # noqa: E402
from round2 import named_ports  # noqa: E402
from signals import SEEDS, VOCAB_SEEDS, load_batches, signals  # noqa: E402

SEED4 = 20261130
FROZEN = HERE / 'frozen_round4.json'
OUT = HERE / 'graded_round4.json'
GRID = {'conc': [0.3, 0.5, 0.7, 1.01], 'boundary': [0.25, 0.5, 1.0, 1e9], 'tcp_noreply': [0.3, 0.5, 0.8, 1.01]}


def fresh_questions(per_family=30):
    old = {json.dumps(q['ir'], sort_keys=True) for q in json.loads((HERE / 'questions.json').read_text())}
    from round2 import fresh_questions as r2
    old |= {json.dumps(q['ir'], sort_keys=True) for q in r2()}
    r = random.Random(SEED4)
    seen, items = set(old), []
    for fam in Q.FAMILIES:
        n = tries = 0
        while n < per_family and tries < 5000:
            tries += 1
            ir = Q.make(fam, r)
            key = json.dumps(ir, sort_keys=True)
            if key in seen:
                continue
            assert not validate(ir)
            seen.add(key)
            items.append({'id': f'f{len(items):04d}', 'family': fam, 'in_anchor': Q.FAMILIES[fam], 'ir': ir})
            n += 1
    return items


def prepare(batches, items, real):
    """Signals, v1/v2 measurements and labels for every question (rules never see labels)."""
    pool = pd.concat([batches[s] for s in SEEDS + VOCAB_SEEDS], ignore_index=True)
    vocab_rows = {c: pool[c].drop_duplicates() for c in ('L4_DST_PORT', 'L4_SRC_PORT', 'PROTOCOL', 'DST_CATEGORY')}
    pooled = pd.concat([batches[s] for s in SEEDS], ignore_index=True)
    profile = model_profile(pool)
    out = []
    for it in items:
        s = signals(it['ir'], batches, vocab_rows)
        lab = label(it['ir'], s['est'], real)
        if lab['no_answer'] and s['est'] is None:
            continue
        ctx = {'profile': profile, 'check': check(pooled[mask(pooled, it['ir']['filters'])]),
               'v2': check_v2(pooled, it['ir'], mask)}
        out.append({**it, 's': s, 'lab': lab, 'ctx': ctx})
    return out


def decide_k4(s, ir, ctx, p):
    if s['est'] is None or (isinstance(s['est'], list) and not s['est']):
        return 'abstain', None, ['no answer']
    if s['spread'] is None or s['spread'] > 0.14:
        return 'abstain', None, ['spread']
    tier = named_tier(ir, HINTS_UNSW_DOCS)
    ports = named_ports(ir)
    if s['unseen'] and tier == 'A':
        return 'abstain', None, ['usual service never generated']
    verdict, reasons = judge_v2(ctx['v2'], p)
    if verdict == 'abstain':
        return 'abstain', None, reasons
    if s['unseen'] and tier == 'B':
        reasons.append('common service never generated')
    if tier == 'A' and ports and not s['unseen'] and sum(ctx['profile'].get(q, 0.0) for q in ports) < 0.001:
        reasons.append('② usual service barely generated')
    return ('warn' if reasons else 'answer'), s['est'], reasons


def grade(prepared, variant, p=None):
    rows = []
    for it in prepared:
        if variant == 'K3*':
            d, shown = decide_k3('K3*', it['s'], it['ir'], it['ctx'], DEFAULT_PARAMS['th_hard'])
            why = []
        else:
            d, shown, why = decide_k4(it['s'], it['ir'], it['ctx'], p)
        rows.append({'id': it['id'], 'family': it['family'], 'in_anchor': it['in_anchor'], 'decision': d,
                     'serious': serious(it['ir'], shown, it['lab']) if shown is not None else None,
                     'why': '; '.join(why)})
    return pd.DataFrame(rows)


def score(df):
    pl, wa = df[df.decision == 'answer'], df[df.decision == 'warn']
    return float((1 - pl.serious).sum() - 2 * pl.serious.sum() + 0.5 * (1 - wa.serious).sum() - wa.serious.sum())


def line(df):
    sh, pl, wa = df[df.decision != 'abstain'], df[df.decision == 'answer'], df[df.decision == 'warn']
    f = lambda g: float(g.serious.mean()) if len(g) else None  # noqa: E731
    return {'n': len(df), 'shown': len(sh) / len(df), 'serious_shown': f(sh), 'plain': len(pl),
            'serious_plain': f(pl), 'warned': len(wa), 'serious_warned': f(wa), 'score': score(df)}


def show(title, d):
    pct = lambda x: '   -  ' if x is None else f'{x:6.1%}'  # noqa: E731
    print(f"  {title:28s} shown {d['shown']:4.0%}  serious(shown) {pct(d['serious_shown'])}  "
          f"✅ {d['plain']:3d} ({pct(d['serious_plain'])})  ⚠️ {d['warned']:3d} ({pct(d['serious_warned'])})"
          f"  score {d['score']:6.1f}")


def main():
    mode, npz = sys.argv[1], sys.argv[2]
    real = ensure_derived(pd.read_csv(ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'))  # scoring only
    models = {'old_20k': load_batches(), 'new_100k': new_model_batches(npz)}
    if mode == 'dev':
        items = [q for q in json.loads((HERE / 'questions.json').read_text()) if q['pile'] == 'dev']
        prep = {m: prepare(b, items, real) for m, b in models.items()}
        best = None
        for vals in itertools.product(*GRID.values()):
            p = dict(DEFAULT_PARAMS, **dict(zip(GRID, vals)))
            sc = sum(score(grade(prep[m], 'K4', p)) for m in models)
            if best is None or sc > best[0]:
                best = (sc, p)
        p = best[1]
        print('dev questions:', {m: len(v) for m, v in prep.items()})
        print('chosen on dev:', {k: p[k] for k in GRID})
        for m in models:
            print(f'\n[{m}]')
            show('K3* (round 3)', line(grade(prep[m], 'K3*')))
            show('K4 default params', line(grade(prep[m], 'K4', DEFAULT_PARAMS)))
            g = grade(prep[m], 'K4', p)
            show('K4 tuned on dev', line(g))
            fired = g[g.why != ''].assign(why=g.why.str.split('; ')).explode('why')
            print('    reasons fired (count, serious rate when shown):')
            for w, gg in fired.groupby('why'):
                shown = gg[gg.decision != 'abstain']
                print(f"      {w:42s} {len(gg):4d}   {shown.serious.mean() if len(shown) else float('nan'):.0%}")
        FROZEN.write_text(json.dumps(p, indent=1))
        print(f'\nfrozen -> {FROZEN.name}')
    elif mode == 'test':
        sys.exit('round 4 is graded together with K5 by round5.py test (one grading for both).')
        if OUT.exists():
            sys.exit(f'refusing: round 4 was already graded once ({OUT.name}).')
        p = json.loads(FROZEN.read_text())
        items = fresh_questions()
        res = {'params': p, 'n_fresh_questions': len(items)}
        for m, b in models.items():
            prep = prepare(b, items, real)
            k3, k4 = grade(prep, 'K3*'), grade(prep, 'K4', p)
            res[m] = {'n': len(prep), 'K3*': line(k3), 'K4': line(k4),
                      'K4_by_family': {f: line(g) for f, g in k4.groupby('family')},
                      'K3_by_family': {f: line(g) for f, g in k3.groupby('family')}}
            print(f'\n[{m}] {len(prep)} fresh questions (graded once)')
            show('K3* (round 3)', res[m]['K3*'])
            show('K4 (v2 rules, frozen)', res[m]['K4'])
        OUT.write_text(json.dumps(res, indent=1, default=float))
    else:
        sys.exit('mode: dev | test')


if __name__ == '__main__':
    main()
