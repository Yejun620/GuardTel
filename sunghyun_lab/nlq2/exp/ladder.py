"""Every round's frozen GuardTel rules, applied to ONE common question set: the round-9 questions.

  python sunghyun_lab/nlq2/exp/ladder.py POOLS_DIR    # writes ladder.csv (aggregates only)

Why round-9 questions: the hardest set (one model alone ~34% seriously wrong), and no rule of any
round was designed by looking at them. Nothing is re-tuned here; each round's rules run as frozen.
Rounds 1-8 run on our 20k model (the model those rounds were built on); round 9 compares four models.
This is a comparison on a set already graded once for K9, not a new blind test.
"""
import json
import statistics
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent), str(ROOT), str(ROOT / 'src')]
from decide import serious  # noqa: E402
from execute import ensure_derived  # noqa: E402
from knowledge import model_vocabulary  # noqa: E402
from round2 import decide as decide_r2  # noqa: E402
from round4 import grade as grade_r4, prepare  # noqa: E402
from round5 import grade5, grade6, prepare_repair  # noqa: E402
from round7 import add_k7_context, decide_k7  # noqa: E402
from round8 import add_k8_context, decide_k8, models  # noqa: E402
from round9 import witness_verdict  # noqa: E402

OUT = HERE / 'ladder.csv'


def score(rows):
    df = pd.DataFrame(rows, columns=['d', 's'])
    sh = df[df.d != 'abstain']
    return len(df), len(sh), int(sh.s.sum()), (float(sh.s.mean()) if len(sh) else None)


def main():
    real = ensure_derived(pd.read_csv(ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'))  # scoring only
    items = json.loads((HERE / 'questions_round9.json').read_text())
    loaders = models()
    old = loaders['old_20k']()
    prep = prepare(old, items, real)
    vocab = model_vocabulary(ROOT / 'runs/artifacts/native_nonprivate_seed42_v1')
    p4 = json.loads((HERE / 'frozen_round4.json').read_text())
    p5 = json.loads((HERE / 'frozen_round5.json').read_text())
    th = json.loads((HERE / 'frozen_knowledge.json').read_text())['th_hard']

    def ser(it, v):
        return serious(it['ir'], v, it['lab']) if v is not None else None

    res = []

    def add(step, label, rows):
        n, shown, wrong, rate = score(rows)
        res.append({'step': step, 'rules': label, 'questions': n, 'shown': shown, 'seriously_wrong': wrong,
                    'seriously_wrong_pct': round(100 * rate, 1) if rate is not None else None,
                    'answered_pct': round(100 * shown / n, 1)})

    add(0, 'One model alone', [('answer', ser(it, it['s']['est'])) if it['s']['est'] not in (None, []) else ('answer', 1)
                               for it in prep])
    for step, lab, var in ((1, 'R1 network common sense', 'K0'), (2, 'R2 + ports seen in training', 'K1'),
                           (3, 'R3 + public-doc hints', 'K3')):
        rows = []
        for it in prep:
            d, shown = decide_r2(var, it['s'], it['ir'], dict(it['ctx'], vocab=vocab), th)
            rows.append((d, ser(it, shown)))
        add(step, lab, rows)
    g4 = grade_r4(prep, 'K4', p4)
    add(4, 'R4 stricter physical rules', list(zip(g4.decision, g4.serious)))
    prepare_repair(old, prep)
    g5 = grade5(prep, p5)
    add(5, 'R5 repair broken rows', list(zip(g5.decision, g5.serious)))
    g6 = grade6(prep)
    add(6, 'R6 do not show a 0 the model never made', list(zip(g6.decision, g6.serious)))
    add_k7_context(old, prep)
    rows = []
    for it in prep:
        d, est, _ = decide_k7(it)
        rows.append((d, ser(it, est) if d != 'abstain' else None))
    add(7, 'R7 thresholds from principles only', rows)
    mc = add_k8_context(old, prep)
    rows = []
    for it in prep:
        d, est, _ = decide_k8(it, mc)
        rows.append((d, ser(it, est) if d != 'abstain' else None))
    add(8, 'R8 + UDP and documented-service rules', rows)

    per = {it['id']: {'it': it, 'm': {'old_20k': (it['s']['est'], decide_k8(it, mc)[0])}} for it in prep}
    for m in ('new100k_s42', 's43', 's44'):
        b = loaders[m]()
        pm = prepare(b, items, real)
        add_k7_context(b, pm)
        mcm = add_k8_context(b, pm)
        for it in pm:
            per.setdefault(it['id'], {'it': it, 'm': {}})['m'][m] = (it['s']['est'], decide_k8(it, mcm)[0])
    rows = []
    for d in per.values():
        v, shown, _ = witness_verdict(d['it']['ir'], d['m'])
        rows.append((v, ser(d['it'], shown) if v != 'abstain' else None))
    add(9, 'R9 four models as witnesses', rows)

    df = pd.DataFrame(res)
    df.to_csv(OUT, index=False)
    print(df.to_string(index=False))


if __name__ == '__main__':
    main()
