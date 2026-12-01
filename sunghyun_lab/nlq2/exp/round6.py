"""Round 6: the validation run. Wider questions, bigger sample, frozen rules, graded ONCE.

  python sunghyun_lab/nlq2/exp/round6.py make                # 1. build + freeze the question set (no data read)
  python sunghyun_lab/nlq2/exp/round6.py test POOLS.npz      # 2. grade once, both models

Plan fixed BEFORE grading (nothing below is changed after seeing results):
  - questions: all 14 families, 50 each, seed 20261201; value lists widened with services and thresholds
    never used in rounds 1-5 (chosen from public port lists, not from data); every IR used before is excluded
  - main system: K6 (K3* + 'zero model rows -> no ✅, tell the user it may be 0 or a blind spot'), frozen
  - also reported: model alone, K3*
  - main numbers: share shown, serious among shown with a 95% Wilson interval, per model, per family
  - truth: the 20k pilot (scoring only); the 100k model is scored against it as an approximation
"""
import hashlib
import json
import math
import random
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent), str(ROOT), str(ROOT / 'src')]
import questions as Q  # noqa: E402
from ir import validate  # noqa: E402

SEED6 = 20261201
QFILE = HERE / 'questions_round6.json'
OUT = HERE / 'graded_round6.json'
PER_FAMILY = 50

NEW_SERVICES = {'http-alt': [8080], 'https-alt': [8443], 'proxy': [3128], 'bgp': [179], 'ipp': [631],
                'mssql': [1433], 'postgres': [5432], 'redis': [6379], 'mongodb': [27017], 'vnc': [5900],
                'nfs': [2049], 'rsync': [873], 'nntp': [119], 'tftp': [69], 'dhcp': [67, 68], 'ike': [500, 4500],
                'pptp': [1723], 'radius': [1812, 1813], 'kerberos': [88], 'ldaps': [636], 'syslog': [514],
                'smtps': [465, 587], 'pop3s': [995], 'irc': [6667], 'memcached': [11211], 'x11': [6000]}
WIDER = {'SIZE': [64, 256, 512, 2048, 4096, 16384, 131072], 'PKTS': [1, 3, 5, 8, 16, 50, 200, 1000],
         'INB': [64, 256, 512, 2048, 4096, 16384]}


def used_before():
    old = {json.dumps(q['ir'], sort_keys=True) for q in json.loads((HERE / 'questions.json').read_text())}
    from round2 import fresh_questions as r2
    from round4 import fresh_questions as r4
    old |= {json.dumps(q['ir'], sort_keys=True) for q in r2()}
    old |= {json.dumps(q['ir'], sort_keys=True) for q in r4()}
    return old


def make_questions():
    seen = used_before()                         # computed with the ORIGINAL value lists
    Q.SERVICES = dict(Q.SERVICES, **NEW_SERVICES)
    Q.SIZE, Q.PKTS, Q.INB = Q.SIZE + WIDER['SIZE'], Q.PKTS + WIDER['PKTS'], Q.INB + WIDER['INB']
    r = random.Random(SEED6)
    items = []
    for fam in Q.FAMILIES:
        n = tries = 0
        while n < PER_FAMILY and tries < 20000:
            tries += 1
            ir = Q.make(fam, r)
            key = json.dumps(ir, sort_keys=True)
            if key in seen:
                continue
            assert not validate(ir)
            seen.add(key)
            items.append({'id': f'v{len(items):04d}', 'family': fam, 'in_anchor': Q.FAMILIES[fam], 'ir': ir})
            n += 1
    return items


def wilson(k, n, z=1.96):
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def stats(df):
    sh = df[df.decision != 'abstain']
    k, n = int(sh.serious.sum()), len(sh)
    lo, hi = wilson(k, n)
    return {'questions': len(df), 'shown': n, 'shown_share': n / len(df) if len(df) else None,
            'serious': k, 'serious_rate': k / n if n else None, 'ci95': [lo, hi]}


def main():
    mode = sys.argv[1]
    if mode == 'make':
        if QFILE.exists():
            sys.exit(f'refusing: {QFILE.name} already exists (frozen).')
        items = make_questions()
        QFILE.write_text(json.dumps(items, indent=1))
        h = hashlib.sha256(QFILE.read_bytes()).hexdigest()
        by = pd.Series([q['family'] for q in items]).value_counts().to_dict()
        print(f'{len(items)} questions frozen -> {QFILE.name}  sha256 {h[:16]}')
        print(by)
        return
    if mode != 'test':
        sys.exit('mode: make | test')
    if OUT.exists():
        sys.exit(f'refusing: round 6 was already graded once ({OUT.name}).')
    from decide import serious
    from execute import ensure_derived
    from newmodel import new_model_batches
    from round4 import grade, prepare
    from round5 import grade6
    from signals import load_batches
    items = json.loads(QFILE.read_text())
    real = ensure_derived(pd.read_csv(ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'))  # scoring only
    res = {'questions_sha256': hashlib.sha256(QFILE.read_bytes()).hexdigest(), 'n_questions': len(items)}
    for m, b in (('old_20k', load_batches()), ('new_100k', new_model_batches(sys.argv[2]))):
        prep = prepare(b, items, real)
        alone = grade(prep, 'K3*').assign(decision='answer')
        alone['serious'] = [serious(it['ir'], it['s']['est'], it['lab']) if it['s']['est'] not in (None, []) else 1
                            for it in prep]
        gs = {'model alone': alone, 'K3*': grade(prep, 'K3*'), 'K6': grade6(prep)}
        res[m] = {v: stats(g) for v, g in gs.items()}
        res[m]['K6_by_family'] = {f: stats(g) for f, g in gs['K6'].groupby('family')}
        res[m]['alone_by_family'] = {f: stats(g) for f, g in alone.groupby('family')}
        res[m]['K6_zero_notices'] = int((gs['K6'].why != '').sum())
        print(f'\n[{m}] {len(prep)} of {len(items)} questions the model can compute (graded once)')
        for v in gs:
            s = res[m][v]
            print(f"  {v:12s} shown {s['shown']:4d} ({s['shown_share']:.0%})  serious {s['serious']:3d} = "
                  f"{s['serious_rate']:.1%}  95% CI {s['ci95'][0]:.1%}-{s['ci95'][1]:.1%}")
        print(f"  K6 zero notices (🔍): {res[m]['K6_zero_notices']}")
        print('  K6 by family:  ' + '  '.join(f"{f} {s['shown']}/{s['questions']}:{s['serious']}"
                                               for f, s in res[m]['K6_by_family'].items()))
    OUT.write_text(json.dumps(res, indent=1, default=float))


if __name__ == '__main__':
    main()
