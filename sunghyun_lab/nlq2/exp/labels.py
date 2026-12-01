"""OFFLINE ONLY: was the model's answer seriously wrong? Uses the real 20k pilot, for evaluation.

  python sunghyun_lab/nlq2/exp/labels.py       -> exp/labels.json

serious, by answer shape
  number : |est - truth| > max(0.5*|est|, floor)          (same rule as the rest of GuardTel)
           est given but truth undefined -> serious;  est undefined -> 'no_answer'
  ratio  : |r - r_true| > 0.5*|r|  (r undefined -> 'no_answer')
  top-k  : fewer than half of the model's top-k are in the real top-k (k=1: wrong winner)
Nothing here is read by the decision rules; it is only the answer key for scoring them.
"""
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE.parent), str(ROOT), str(ROOT / 'src')]
from execute import ensure_derived, run  # noqa: E402
from signals import tolerance  # noqa: E402


def label(ir, est, real):
    t = run(ir, real, 20000)
    if ir['shape'] == 'top':
        true_top = [k for k, _ in t['top']]
        if not est:
            return {'serious': None, 'no_answer': 1, 'truth': true_top}
        hit = len(set(est) & set(true_top)) / len(est)
        return {'serious': int(hit < 0.5), 'no_answer': 0, 'truth': true_top, 'overlap': hit}
    tv = t['value']
    if est is None:
        return {'serious': None, 'no_answer': 1, 'truth': tv}
    if tv is None:
        return {'serious': 1, 'no_answer': 0, 'truth': None}
    if ir['shape'] == 'ratio':
        return {'serious': int(abs(est - tv) > 0.5 * abs(est)), 'no_answer': 0, 'truth': tv}
    return {'serious': int(abs(est - tv) > tolerance(est, ir)), 'no_answer': 0, 'truth': tv,
            'missed': int(est == 0 and tv > tolerance(0, ir))}


def main():
    qs = {q['id']: q for q in json.loads((HERE / 'questions.json').read_text())}
    sig = json.loads((HERE / 'signals.json').read_text())
    real = ensure_derived(pd.read_csv(ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'))
    out = {s['id']: label(qs[s['id']]['ir'], s['est'], real) for s in sig}
    (HERE / 'labels.json').write_text(json.dumps(out, indent=1, default=float))
    print(f'{len(out)} labels -> labels.json')


if __name__ == '__main__':
    main()
