"""Research harness (2026-12-06): judge many generators with the same GuardTel rules.

OFFLINE research code. The truth step reads the 20k pilot to grade answers; decision code
(app.witness_engine.Model / K9) never sees it. Per-question truth and every generated table
live in PRIVATE (outside the repo) and are never committed.

  python sunghyun_lab/research_1206/harness.py truth      # per-question truth -> PRIVATE/truth.json
  python sunghyun_lab/research_1206/harness.py answers    # every generator x question -> PRIVATE/answers.pkl
"""
import json
import math
import pickle
import statistics
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
import app.witness_engine as W  # noqa: E402

PRIVATE = Path('/home/claude/private')
PILOT = Path('/mnt/user-data/uploads/f1840816-pilot_selected.csv')
PILOT_SHA = 'f88246d65cc48dbb704a37c7aacebcb7a73c06e0bc5209b4aad875d6ec067d30'
EXP = ROOT / 'sunghyun_lab/nlq2/exp'
SETS = {'r6': EXP / 'questions_round6.json', 'r7': EXP / 'questions_round7.json',
        'r9': EXP / 'questions_round9.json'}
DEV = ROOT / 'examples/development_evaluation'
SERVING = ROOT / 'artifacts/serving/final_demo_v1'
OLD = ROOT / 'artifacts/witness_v1/old20k_batches.npz'
ROWS, NB = W.ROWS, W.NBATCH


# ------------------------------------------------------------------ questions
def questions():
    out = []
    for s, p in SETS.items():
        for q in json.loads(p.read_text()):
            if q['ir'].get('shape') == 'number':
                out.append({'set': s, 'id': q['id'], 'family': q['family'], 'ir': q['ir']})
    return out


# ------------------------------------------------------------------ generators (output tables only)
def split(df, n=NB):
    df = df[W.COLS].astype('int64').reset_index(drop=True)
    return [df.iloc[i * ROWS:(i + 1) * ROWS].reset_index(drop=True) for i in range(n)]


def from_csv(path):
    df = pd.read_csv(path)
    k = len(df) // ROWS
    b = split(df, k)
    return b[:NB], (b[NB:2 * NB] if k >= 2 * NB else b[:NB])


GENERATORS = {
    # PrvTel models used by the witness engine
    'prv_old20k': ('PrvTel', lambda: (W._old_batches(OLD, range(101, 106)), W._old_batches(OLD, range(201, 206)))),
    'prv_100k_s42': ('PrvTel', lambda: (W._pool_batches(SERVING / 'generated_pools.npz', 0, 5),
                                        W._pool_batches(SERVING / 'generated_pools.npz', 5, 5))),
    'prv_100k_s43': ('PrvTel', lambda: from_csv(SERVING / 'seed43.csv')),
    'prv_100k_s44': ('PrvTel', lambda: from_csv(SERVING / 'seed44.csv')),
    # PrvTel-like variants already in the repo (20k pilot, non-private 200 epochs / noise variant 100 epochs)
    'prv_nat_s42': ('PrvTel', lambda: from_csv(DEV / 'native_nonprivate_seed42.csv')),
    'prv_nat_s43': ('PrvTel', lambda: from_csv(DEV / 'native_nonprivate_seed43.csv')),
    'prv_nat_s44': ('PrvTel', lambda: from_csv(DEV / 'native_nonprivate_seed44.csv')),
    'prv_noise_s42': ('PrvTel+noise', lambda: from_csv(DEV / 'stage5_main_seed42_e100.csv')),
    'prv_noise_s43': ('PrvTel+noise', lambda: from_csv(DEV / 'stage6_repeat43_seed43_e100.csv')),
    'prv_noise_s44': ('PrvTel+noise', lambda: from_csv(DEV / 'stage6_repeat44_seed44_e100.csv')),
}
for fam in ('copula', 'tvae', 'ctgan', 'indep', 'bootstrap', 'prv_vae', 'prv_mmd', 'prv_small'):
    for s in (42, 43, 44):
        p = PRIVATE / 'gen' / f'{fam}_s{s}.csv'
        GENERATORS[f'{fam}_s{s}'] = (fam, (lambda p=p: from_csv(p)))


def available():
    out = {}
    for name, (fam, load) in GENERATORS.items():
        try:
            main, extra = load()
            if len(main) == NB and all(len(b) == ROWS for b in main):
                out[name] = (fam, main, extra)
        except FileNotFoundError:
            pass
    return out


# ------------------------------------------------------------------ truth (offline)
def pilot():
    import hashlib
    if hashlib.sha256(PILOT.read_bytes()).hexdigest() != PILOT_SHA:
        raise SystemExit('pilot hash mismatch')
    return W.add_derived(pd.read_csv(PILOT)[W.COLS])


def truth_all():
    real = pilot()
    out = {}
    for q in questions():
        ir = q['ir']
        sub = real[W.mask(real, ir['filters'])]
        out[q['set'] + ':' + q['id']] = W.measure(sub, real, ir['measure'], W.ARCHIVE / len(real))
    PRIVATE.mkdir(exist_ok=True)
    (PRIVATE / 'truth.json').write_text(json.dumps(out))
    print(len(out), 'truth values ->', PRIVATE / 'truth.json')


# ------------------------------------------------------------------ grading
def serious_contract(est, y, ir):
    """Team contract v1: |e - y| > max(0.5|y|, floor); y undefined & e defined -> serious."""
    if est is None:
        return None
    if y is None:
        return 1
    return int(abs(est - y) > W.tolerance(y, ir))


def serious_est(est, y, ir):
    """Historical witness grading: |e - y| > max(0.5|e|, floor)."""
    if est is None:
        return None
    if y is None:
        return 1
    return int(abs(est - y) > W.tolerance(est, ir))


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


# ------------------------------------------------------------------ answers for every generator
def answers_all():
    qs = questions()
    gens = available()
    print('generators:', ', '.join(gens))
    path = PRIVATE / 'answers.pkl'
    out = pickle.load(open(path, 'rb')) if path.exists() else {'questions': qs, 'gens': {}}
    for name, (fam, main, extra) in gens.items():
        if name in out['gens']:
            continue
        m = W.Model(name, name, main, extra)
        rows = []
        for q in qs:
            r = m.ask(q['ir'])
            rows.append({k: r[k] for k in ('estimate', 'spread', 'matching_rows', 'own_check', 'own_reason')})
        out['gens'][name] = {'family': fam, 'status': m.status(), 'rows': rows}
        print(f'  {name:16s} done', flush=True)
        with open(path, 'wb') as fh:
            pickle.dump(out, fh)


def k9(per, ir):
    """The frozen K9 decision over a list of per-model dicts (estimate, own_check)."""
    ests = [p['estimate'] for p in per if p['estimate'] is not None]
    if len(ests) < 3:
        return 'hidden', 'few_models', None
    med = statistics.median(ests)
    tol = W.tolerance(med, ir)
    if any(abs(e - med) > tol for e in ests):
        return 'hidden', 'disagree', med
    if med == 0:
        return 'zero', 'zero', 0.0
    if sum(1 for p in per if p['estimate'] is not None and p['own_check'] == 'abstain') >= 2:
        return 'hidden', 'own_checks', med
    return 'not_confirmed', 'not_confirmed', med


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'truth':
        truth_all()
    elif cmd == 'answers':
        answers_all()
    else:
        print(__doc__)
