"""Round 5: REPAIR instead of hide. Old 20k model and new 100k model.

  python sunghyun_lab/nlq2/exp/round5.py dev  POOLS.npz   # tune on round-1 DEV questions (re-runnable)
  python sunghyun_lab/nlq2/exp/round5.py test POOLS.npz   # fresh round-4 questions, graded ONCE:
                                                          #   K3*, K4 and K5 side by side, frozen params

K5 = knowledge anchor with repair:
  1. drop every model row that breaks a physical hard rule (R1-R3, R2b, R5-R7, R9; knowledge2.hard_v2)
  2. recompute the answer and the 5-batch spread on the clean rows
       reweight: the broken rows were mis-drawn flows -> the clean rows stand for the whole table
       drop    : the broken rows stand for nothing  -> counts and sums shrink by the clean share
  3. if too many of the asked rows were broken (> th_drop) -> abstain; if any repair happened -> warn
  4. tiers, R4b, warn rules, C1, C2, ② profile, ③ public-doc hints as in K4 (frozen_round4.json)
Labels (real pilot) are used for dev scoring and the one test grading only.
"""
import itertools
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent), str(ROOT), str(ROOT / 'src')]
from execute import ensure_derived, mask  # noqa: E402
from knowledge import HINTS_UNSW_DOCS, model_profile, named_tier  # noqa: E402
from knowledge2 import check_v2, hard_v2, judge_v2  # noqa: E402
from round2 import named_ports  # noqa: E402
from round4 import FROZEN as FROZEN4, fresh_questions, grade, line, prepare, score, show  # noqa: E402
from newmodel import new_model_batches  # noqa: E402
from signals import SEEDS, VOCAB_SEEDS, load_batches, signals, tolerance  # noqa: E402
from decide import serious  # noqa: E402

FROZEN = HERE / 'frozen_round5.json'
OUT = HERE / 'graded_round5.json'
GRID = {'mode': ['reweight', 'drop'], 'th_drop': [0.1, 0.2, 0.4, 0.6, 1.01]}


def clean(batches):
    return {s: b[~hard_v2(b)].reset_index(drop=True) for s, b in batches.items()}


def prepare_repair(batches, prep):
    """Add repaired signals to already-prepared questions (same ids, same labels)."""
    cb = clean(batches)
    keep = {s: len(cb[s]) / len(batches[s]) for s in SEEDS}
    f_keep = sum(keep.values()) / len(keep)
    pool = pd.concat([cb[s] for s in SEEDS + VOCAB_SEEDS], ignore_index=True)
    vocab_rows = {c: pool[c].drop_duplicates() for c in ('L4_DST_PORT', 'L4_SRC_PORT', 'PROTOCOL', 'DST_CATEGORY')}
    pooled_raw = pd.concat([batches[s] for s in SEEDS], ignore_index=True)
    profile = model_profile(pool)
    for it in prep:
        s = signals(it['ir'], cb, vocab_rows)
        m = mask(pooled_raw, it['ir']['filters'])
        it['repair'] = {'s': s, 'broken_asked': float(hard_v2(pooled_raw[m]).mean()) if m.any() else 0.0,
                        'v2': it['ctx']['v2'], 'profile': profile, 'f_keep': f_keep}
    return f_keep


def repaired_est(it, mode):
    r = it['repair']
    s, ir = r['s'], it['ir']
    est, spread = s['est'], s['spread']
    if mode == 'drop' and est is not None and ir['shape'] == 'number' and ir['measure']['op'] in ('count', 'sum'):
        sd = spread * tolerance(est, ir) if spread is not None else None
        est = est * r['f_keep']
        spread = (sd * r['f_keep']) / tolerance(est, ir) if sd is not None else None
    return est, spread


def decide_k5(it, p):
    r = it['repair']
    s, ir = r['s'], it['ir']
    est, spread = repaired_est(it, p['mode'])
    if est is None or (isinstance(est, list) and not est):
        return 'abstain', None, ['no answer']
    if spread is None or spread > 0.14:
        return 'abstain', None, ['spread']
    tier = named_tier(ir, HINTS_UNSW_DOCS)
    ports = named_ports(ir)
    if s['unseen'] and tier == 'A':
        return 'abstain', None, ['usual service never generated']
    if r['broken_asked'] > p['th_drop']:
        return 'abstain', None, ['too many broken rows to repair']
    k = dict(r['v2'], hard=0.0, denominator_hard=0.0)          # hard rules are handled by the repair
    verdict, reasons = judge_v2(k, p)
    if verdict == 'abstain':
        return 'abstain', None, reasons
    if r['broken_asked'] > p['th_hard']:
        reasons.append('repaired (broken rows removed)')
    if s['unseen'] and tier == 'B':
        reasons.append('common service never generated')
    if tier == 'A' and ports and not s['unseen'] and sum(r['profile'].get(q, 0.0) for q in ports) < 0.001:
        reasons.append('② usual service barely generated')
    return ('warn' if reasons else 'answer'), est, reasons


def grade5(prep, p):
    rows = []
    for it in prep:
        d, shown, why = decide_k5(it, p)
        rows.append({'id': it['id'], 'family': it['family'], 'in_anchor': it['in_anchor'], 'decision': d,
                     'serious': serious(it['ir'], shown, it['lab']) if shown is not None else None,
                     'why': '; '.join(why)})
    return pd.DataFrame(rows)


def grade6(prep):
    """K6 = K3* + a plain answer that comes from ZERO model rows is not shown as ✅ (chosen on dev: abstain,
    shown to the user as 'the model never generated this: 0 or a blind spot')."""
    from newmodel import decide as decide_k3
    rows = []
    for it in prep:
        d, shown = decide_k3('K3*', it['s'], it['ir'], it['ctx'], 0.02)
        why = ''
        if d == 'answer' and it['s']['zero_rows']:
            d, shown, why = 'abstain', None, 'zero model rows: 0 or blind spot'
        rows.append({'id': it['id'], 'family': it['family'], 'in_anchor': it['in_anchor'], 'decision': d,
                     'serious': serious(it['ir'], shown, it['lab']) if shown is not None else None, 'why': why})
    return pd.DataFrame(rows)


def main():
    mode, npz = sys.argv[1], sys.argv[2]
    real = ensure_derived(pd.read_csv(ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'))  # scoring only
    models = {'old_20k': load_batches(), 'new_100k': new_model_batches(npz)}
    p4 = json.loads(FROZEN4.read_text())
    if mode == 'dev':
        items = [q for q in json.loads((HERE / 'questions.json').read_text()) if q['pile'] == 'dev']
        prep = {m: prepare(b, items, real) for m, b in models.items()}
        keep = {m: prepare_repair(models[m], prep[m]) for m in models}
        print('clean share of model rows:', {m: round(v, 3) for m, v in keep.items()})
        res = []
        for vals in itertools.product(*GRID.values()):
            p = dict(p4, **dict(zip(GRID, vals)))
            res.append((sum(score(grade5(prep[m], p)) for m in models), vals, p))
        for sc, vals, _ in res:
            print(f'  {str(vals):22s} dev score {sc:6.1f}')
        p = max(res, key=lambda x: x[0])[2]
        print('chosen on dev:', {k: p[k] for k in GRID})
        for m in models:
            print(f'\n[{m}]')
            show('K3* (round 3)', line(grade(prep[m], 'K3*')))
            show('K4 (v2 rules, hide)', line(grade(prep[m], 'K4', p4)))
            g = grade5(prep[m], p)
            show('K5 (repair)', line(g))
        FROZEN.write_text(json.dumps(p, indent=1))
        print(f'\nfrozen -> {FROZEN.name}')
    elif mode == 'test':
        if OUT.exists():
            sys.exit(f'refusing: round 5 was already graded once ({OUT.name}).')
        p = json.loads(FROZEN.read_text())
        items = fresh_questions()
        res = {'params': p, 'params_round4': p4, 'n_fresh_questions': len(items)}
        for m, b in models.items():
            prep = prepare(b, items, real)
            prepare_repair(b, prep)
            gs = {'K3*': grade(prep, 'K3*'), 'K4': grade(prep, 'K4', p4), 'K5': grade5(prep, p),
                  'K6': grade6(prep)}
            gs['model alone'] = grade(prep, 'K3*').assign(decision='answer')
            gs['model alone']['serious'] = [serious(it['ir'], it['s']['est'], it['lab'])
                                            if it['s']['est'] not in (None, []) else 1 for it in prep]
            res[m] = {'n': len(prep), **{v: line(g) for v, g in gs.items()},
                      'by_family': {v: {f: line(gg) for f, gg in g.groupby('family')} for v, g in gs.items()},
                      'by_reach': {v: {str(r): line(gg) for r, gg in g.groupby('in_anchor')} for v, g in gs.items()}}
            print(f'\n[{m}] {len(prep)} fresh questions (graded once)')
            for v in gs:
                show(v, res[m][v])
        OUT.write_text(json.dumps(res, indent=1, default=float))
    else:
        sys.exit('mode: dev | test')


if __name__ == '__main__':
    main()
