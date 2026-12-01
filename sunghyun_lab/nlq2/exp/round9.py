"""Round 9: K9 = several PrvTel models as independent witnesses + K8 single-model checks. Fresh question shapes.

  python sunghyun_lab/nlq2/exp/round9.py make    # 1. build + freeze NEW-shape questions (no data read)
  python sunghyun_lab/nlq2/exp/round9.py smoke   # 2. verdict counts only, NO labels
  python sunghyun_lab/nlq2/exp/round9.py test    # 3. report card, graded ONCE

Models (witnesses): old 20k seed42, 100k seed42 (pools), 100k seed43, 100k seed44 (one 20k draw each, 5 x 4,000).
K9 (frozen before grading; numbers from the tolerance definition [T] and the models' own output [M]):
  1. fewer than 3 models can answer                                              -> 🚫
  2. witnesses disagree: some model is farther from the median than the allowed error
     (the same tolerance GuardTel uses: max(0.5 x |median|, floor); ratio 0.5 x |median|) [T]   -> 🚫
  3. witnesses agree and the median is 0                                         -> ✅ "0"
  4. witnesses agree on a non-zero value: show the median with ⚠️, unless 2+ models' own K8 check
     says hide (spread, broken rows, usual service missing, U, F)                 -> 🚫
Questions: 7 shapes never used in rounds 1-8 (three conditions, OUT_BYTES / IN_PKTS / OUT_PKTS measures,
conditional shares), 40 each, seed 20261203, all services and thresholds from the earlier public lists.
Report: serious-error rate per verdict, vs each single model alone and each model's K8.
"""
import hashlib
import json
import random
import statistics
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent), str(ROOT), str(ROOT / 'src')]
import questions as Q  # noqa: E402
from ir import f, query, validate  # noqa: E402

SEED9 = 20261203
QFILE = HERE / 'questions_round9.json'
OUT = HERE / 'graded_round9.json'
PER = 40


def value_lists():
    from round6 import NEW_SERVICES, WIDER
    from round7 import SERVICES_V7, WIDER_V7
    svc = dict(Q.SERVICES, **NEW_SERVICES, **SERVICES_V7)
    size = sorted(set(Q.SIZE + WIDER['SIZE'] + WIDER_V7['SIZE']))
    pkts = sorted(set(Q.PKTS + WIDER['PKTS'] + WIDER_V7['PKTS']))
    return svc, size, pkts


def make(shape, r, svc, size, pkts):
    def scope():
        k = r.choice(['proto', 'svc', 'svc', 'cat'])
        if k == 'proto':
            return [f('PROTOCOL', 'eq', r.choice([6, 17, 1]))]
        if k == 'svc':
            p = svc[r.choice(list(svc))]
            return [f('L4_DST_PORT', 'eq' if len(p) == 1 else 'in', p[0] if len(p) == 1 else p)]
        return [f('DST_CATEGORY', 'eq', r.choice(Q.CATS))]
    gl = lambda: r.choice(['gt', 'lt'])  # noqa: E731
    if shape == 'count3':
        return query(filters=scope() + [f('TOTAL_BYTES', gl(), r.choice(size)), f('TOTAL_PKTS', gl(), r.choice(pkts))])
    if shape == 'outbytes_sum':
        return query('sum', 'OUT_BYTES', scope())
    if shape == 'outbytes_mean_cond':
        return query('mean', 'OUT_BYTES', scope() + [f('TOTAL_PKTS', gl(), r.choice(pkts))])
    if shape == 'inpkts_count':
        return query(filters=scope() + [f('IN_PKTS', gl(), r.choice(pkts))])
    if shape == 'outpkts_count':
        return query(filters=scope() + [f('OUT_PKTS', gl(), r.choice(pkts))])
    if shape == 'share_cond':
        return query('share', filters=scope() + [f('TOTAL_BYTES', gl(), r.choice(size))], of=r.choice(['flows', 'bytes']))
    if shape == 'sum_cond':
        return query('sum', r.choice(['TOTAL_BYTES', 'TOTAL_PKTS']), scope() + [f('TOTAL_PKTS', gl(), r.choice(pkts))])
    raise ValueError(shape)


SHAPES = ['count3', 'outbytes_sum', 'outbytes_mean_cond', 'inpkts_count', 'outpkts_count', 'share_cond', 'sum_cond']


def make_questions():
    from round7 import used_before
    seen = used_before()
    seen |= {json.dumps(q['ir'], sort_keys=True) for q in json.loads((HERE / 'questions_round7.json').read_text())}
    svc, size, pkts = value_lists()
    r = random.Random(SEED9)
    items = []
    for sh in SHAPES:
        n = tries = 0
        while n < PER and tries < 20000:
            tries += 1
            ir = make(sh, r, svc, size, pkts)
            key = json.dumps(ir, sort_keys=True)
            if key in seen:
                continue
            assert not validate(ir), validate(ir)
            seen.add(key)
            items.append({'id': f'x{len(items):04d}', 'family': sh, 'in_anchor': False, 'ir': ir})
            n += 1
    return items


def witness_verdict(ir, per_model):
    """per_model: {model: (est, k8_verdict)}. Returns (verdict, shown_value, reason). Reads model output only."""
    from signals import tolerance
    ests = {m: e for m, (e, _) in per_model.items() if e is not None and not isinstance(e, list)}
    if len(ests) < 3:
        return 'abstain', None, '1 fewer than 3 models answer'
    med = statistics.median(ests.values())
    tol = max(0.5 * abs(med), 0.05) if ir['shape'] == 'ratio' else tolerance(med, ir)
    if any(abs(e - med) > tol for e in ests.values()):
        return 'abstain', None, '2 models disagree'
    if med == 0:
        return 'zero', 0.0, '3 all models agree: 0'
    hide = sum(1 for m in ests if per_model[m][1] == 'abstain')
    if hide >= 2:
        return 'abstain', None, '4 agree, but 2+ models fail their own checks'
    return 'warn', med, '4 models agree on a non-zero value'


def main():
    mode = sys.argv[1]
    if mode == 'make':
        if QFILE.exists():
            sys.exit(f'refusing: {QFILE.name} already exists (frozen).')
        items = make_questions()
        QFILE.write_text(json.dumps(items, indent=1))
        print(f'{len(items)} questions frozen -> {QFILE.name}  sha256 '
              f'{hashlib.sha256(QFILE.read_bytes()).hexdigest()[:16]}')
        print(pd.Series([q['family'] for q in items]).value_counts().to_dict())
        return
    from execute import ensure_derived
    from round4 import prepare
    from round7 import add_k7_context, wilson
    from round8 import add_k8_context, decide_k8, models
    items = json.loads(QFILE.read_text())
    smoke = mode == 'smoke'
    if smoke:
        import round4
        round4.label = lambda ir, est, real: {'no_answer': 0, 'truth': None, 'serious': None}
        real = None
    elif mode == 'test':
        if OUT.exists():
            sys.exit(f'refusing: round 9 was already graded once ({OUT.name}).')
        real = ensure_derived(pd.read_csv(ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'))  # scoring
    else:
        sys.exit('mode: make | smoke | test')
    per = {}
    for m, load in models().items():
        b = load()
        prep = prepare(b, items, real)
        add_k7_context(b, prep)
        mc = add_k8_context(b, prep)
        for it in prep:
            per.setdefault(it['id'], {'it': it, 'm': {}})['m'][m] = (it['s']['est'], decide_k8(it, mc)[0])
    rows = []
    for qid, d in per.items():
        v, shown, why = witness_verdict(d['it']['ir'], d['m'])
        rows.append({'id': qid, 'family': d['it']['family'], 'verdict': v, 'why': why, 'shown': shown,
                     'it': d['it'], 'm': d['m']})
    if smoke:
        print(pd.Series([r['verdict'] for r in rows]).value_counts().to_dict(),
              pd.Series([r['why'] for r in rows]).value_counts().to_dict())
        return
    from decide import serious
    from labels import label
    lab_cache = {}

    def ser(it, value):
        key = it['id']
        if key not in lab_cache:
            lab_cache[key] = label(it['ir'], 0.0, real)
        lab = dict(lab_cache[key])
        return serious(it['ir'], value, lab)

    for r in rows:
        meds = [e for e, _ in r['m'].values() if e is not None and not isinstance(e, list)]
        r['serious_if_shown'] = ser(r['it'], statistics.median(meds)) if meds else None
    df = pd.DataFrame([{k: v for k, v in r.items() if k not in ('it', 'm')} for r in rows])
    res = {'questions_sha256': hashlib.sha256(QFILE.read_bytes()).hexdigest(), 'n': len(df), 'K9': {}}
    names = {'zero': '✅ "0" (all agree)', 'warn': '⚠️ agree non-zero', 'abstain': '🚫 hidden (if shown)'}
    print(f'{len(df)} fresh questions answered by at least one model (graded once)\n')
    for v, nm in names.items():
        g = df[(df.verdict == v) & df.serious_if_shown.notna()]
        k, n = int(g.serious_if_shown.sum()), len(g)
        ci = wilson(k, n)
        res['K9'][v] = {'n': int((df.verdict == v).sum()), 'serious': k, 'rate': k / n if n else None, 'ci95': ci}
        print(f"  {nm:24s} n {res['K9'][v]['n']:4d}  serious " +
              ('-' if not n else f"{k / n:5.1%}  CI {ci[0]:.0%}-{ci[1]:.0%}"))
    sh = df[(df.verdict != 'abstain') & df.serious_if_shown.notna()]
    ci = wilson(int(sh.serious_if_shown.sum()), len(sh))
    res['K9']['shown'] = {'n': len(sh), 'share': len(sh) / len(df), 'rate': float(sh.serious_if_shown.mean()), 'ci95': ci}
    print(f"  {'K9 all shown':24s} n {len(sh):4d} ({len(sh) / len(df):.0%})  serious {sh.serious_if_shown.mean():5.1%}"
          f"  CI {ci[0]:.0%}-{ci[1]:.0%}")
    print('  hidden by reason:', df[df.verdict == 'abstain'].groupby('why').serious_if_shown.agg(['count', 'mean'])
          .round(2).to_dict('index'))
    res['single'] = {}
    print('\n  single model, for comparison:')
    for m in models():
        alone, k8 = [], []
        for r in rows:
            if m not in r['m']:
                continue
            e, v = r['m'][m]
            if e is None or isinstance(e, list):
                continue
            s = ser(r['it'], e)
            alone.append(s)
            if v != 'abstain':
                k8.append(s)
        res['single'][m] = {'alone': {'n': len(alone), 'rate': sum(alone) / len(alone)},
                            'K8': {'n': len(k8), 'rate': sum(k8) / len(k8) if k8 else None}}
        print(f"   {m:12s} alone {len(alone):3d} q, serious {sum(alone) / len(alone):5.1%}   "
              f"K8 shown {len(k8):3d}, serious {(sum(k8) / len(k8) if k8 else 0):5.1%}")
    res['K9_by_family'] = {fam: g.groupby('verdict').serious_if_shown.agg(['count', 'mean']).to_dict('index')
                           for fam, g in df.groupby('family')}
    OUT.write_text(json.dumps(res, indent=1, default=float))


if __name__ == '__main__':
    main()
