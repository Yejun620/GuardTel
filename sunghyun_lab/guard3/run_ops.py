"""Operator question set (Sunghyun's types) with v1 and v2+R1. Rules: RULES.md, "Version 2".

  python sunghyun_lab/guard3/make_questions.py --seed 20261117 --out questions_v2.json --prefix g3v2
  python sunghyun_lab/guard3/offline.py truth questions_v2.json truth_v2.json     # offline grader only
  python sunghyun_lab/guard3/run_v2.py signals    # serving-side, no raw data, no truth
  python sunghyun_lab/guard3/run_v2.py practice   # sanity check only (nothing is tuned)
  python sunghyun_lab/guard3/run_v2.py test       # graded ONCE
"""
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run as R  # noqa: E402

ART = HERE / 'artifacts'
R.QUESTIONS = HERE / 'questions_ops.json'
R.OUT = R.ROOT / 'runs/guard3/ops'


def v1_params():
    fz = json.loads((ART / 'frozen.json').read_text())
    return fz, {'lambda': float(fz['three_way']['lambda']), 'threshold': float(fz['three_way']['threshold'])}


def signals():
    R.OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy(ART / 'summary_table.json', R.OUT / 'summary_table.json')
    R.collect_signals()


def load(pile):
    truth = R.OUT / 'truth.json'
    if not truth.exists():
        shutil.copy(R.ROOT / 'runs/guard3/truth_ops.json', truth)
    return R.load_all(pile)


def compare(pile):
    fz, p1 = v1_params()
    rows = load(pile)
    res = {'answer_all': R.score(rows, R.policy('answer_all', {})),
           'spread_only': R.score(rows, R.policy('spread_only', fz['spread_only'])),
           'v1_three_way': R.score(rows, R.policy('three_way', p1)),
           'v2_three_way_R1': R.score(rows, R.policy('three_way', dict(p1, direct_check=True))),
           'summary_only': R.score(rows, R.policy('summary_only', {}))}
    # how often R1 fired, and how often its cheat-sheet answer was right
    from studio.guard3 import direct_disagreement
    fired = right = 0
    for q, s, t in rows:
        if not s['undefined'] and direct_disagreement(s, q['aggregate']['function']):
            fired += 1
            right += not R.serious(s['summary_answer'], t['truth'], q['aggregate']['function'], t['support'])
    res['R1_fired'] = {'fired': fired, 'cheat_sheet_right': right}
    return res


def show(res):
    for k, r in res.items():
        if k == 'R1_fired':
            print(f"R1 fired on {r['fired']} questions; cheat sheet right on {r['cheat_sheet_right']}")
            continue
        print(f"{k:16s} shown {r['coverage']:.3f}  serious {r['serious_rate'] or 0:.3f}  missed {r['missed']:2d}  "
              f"phantom {r['phantom']:2d}  stable-bias avoided {r['stable_bias_caught']}/{r['stable_bias_total']}  "
              f"by {r['by']}")


def practice():
    show(compare('practice'))


def test():
    marker = R.ROOT / 'runs/guard3/ops/test_graded.json'
    shipped = ART / 'ops_test_graded.json'
    if marker.exists() or shipped.exists():
        raise SystemExit('The operator test pile was already graded once; refusing a second run.')
    res = compare('test')
    marker.write_text(json.dumps(res, indent=1, default=str))
    show(res)


if __name__ == '__main__':
    {'signals': signals, 'practice': practice, 'test': test}[sys.argv[1]]()
