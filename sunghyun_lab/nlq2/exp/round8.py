"""Round 8: K8 = K7 + two wrong-answer patterns found in round 7, checked on models/questions not used to find them.

  python sunghyun_lab/nlq2/exp/round8.py smoke   # decision counts only, NO labels
  python sunghyun_lab/nlq2/exp/round8.py test    # report card, graded ONCE

Added rules (numbers from principles, frozen before grading):
  U  UDP carries small messages (DNS, NTP: one packet <= 1500 B) [S].
     If more than a quarter of the MODEL's UDP flows exceed one full packet (1500 B) [M], its UDP sizes are
     unrealistic -> hide questions about bytes or packets whose asked scope is mostly UDP (> half).
  F  Services the public UNSW-NB15 documents list (ftp 20/21, http 80, smtp 25, ssh 22, dns 53) [S], and the
     categories holding them, must exist. If the model generates < 0.1% of rows for it [M] -> hide
     (in K7 a barely generated port only warned, and categories were not checked).
Checks (each pair graded once):
  A  100k seed43 / seed44 models  x  round-7 questions   (new models; pattern questions)
  B  old 20k / 100k seed42 models x  round-6 questions   (same models; questions not used to find the patterns)
  C  100k seed43 / seed44 models  x  round-6 questions   (both new)
seed43/44: one 20,000-row draw each (artifacts/serving/final_demo_v1/seed4x.csv), split into 5 batches of 4,000.
"""
import json
import os
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent), str(ROOT), str(ROOT / 'src')]
from execute import ensure_derived, mask  # noqa: E402
from round7 import add_k7_context, decide_k7, wilson  # noqa: E402
from signals import SEEDS, VOCAB_SEEDS  # noqa: E402

OUT = HERE / 'graded_round8.json'
NM = Path(os.environ.get('GUARDTEL_WITNESSES', str(HERE / 'witnesses')))   # pools + seed43/44 CSVs
UDP_BIG_SHARE = 0.25
BARELY = 0.001
DOC_PORTS = [20, 21, 80, 25, 22, 53]
DOC_CATEGORIES = ['File transfer & sharing', 'Web', 'Email', 'Remote access & management',
                  'Name & network infrastructure']
SIZE_FIELDS = ('IN_BYTES', 'OUT_BYTES', 'TOTAL_BYTES', 'IN_PKTS', 'OUT_PKTS', 'TOTAL_PKTS')


def csv_batches(path):
    df = ensure_derived(pd.read_csv(path))
    out = {s: df.iloc[i * 4000:(i + 1) * 4000].reset_index(drop=True) for i, s in enumerate(SEEDS)}
    out.update({v: out[s] for v, s in zip(VOCAB_SEEDS, SEEDS)})
    return out


def models():
    from newmodel import new_model_batches
    from signals import load_batches
    return {'old_20k': load_batches, 'new100k_s42': lambda: new_model_batches(str(NM / 'generated_pools.npz')),
            's43': lambda: csv_batches(NM / 'seed43.csv'), 's44': lambda: csv_batches(NM / 'seed44.csv')}


def add_k8_context(batches, prep):
    pooled = pd.concat([batches[s] for s in SEEDS], ignore_index=True)
    udp = pooled[pooled.PROTOCOL == 17]
    model = {'udp_unreal': bool(len(udp) >= 50 and (udp.TOTAL_BYTES > 1500).mean() > UDP_BIG_SHARE),
             'port_share': pooled.L4_DST_PORT.value_counts(normalize=True).to_dict(),
             'cat_share': pooled.DST_CATEGORY.value_counts(normalize=True).to_dict()}
    for it in prep:
        ir = it['ir']
        scope = pooled[mask(pooled, [x for x in ir['filters']
                                     if x['field'] in ('L4_DST_PORT', 'PROTOCOL', 'DST_CATEGORY')])]
        m = ir['measure']
        about_size = any(x['field'] in SIZE_FIELDS for x in ir['filters']) or \
            (m.get('field') or '') in SIZE_FIELDS or (m['op'] == 'share' and m.get('of') == 'bytes')
        it['k8'] = {'udp_scope': float((scope.PROTOCOL == 17).mean()) if len(scope) else 0.0,
                    'about_size': about_size}
    return {'udp_unreal': model['udp_unreal'], 'model': model}


def decide_k8(it, mctx):
    d, est, why = decide_k7(it)
    if d == 'abstain':
        return d, est, why
    k = it['k8']
    if mctx['udp_unreal'] and k['about_size'] and k['udp_scope'] > 0.5:
        return 'abstain', None, 'U model UDP sizes unrealistic'
    for x in it['ir']['filters']:
        if x['op'] not in ('eq', 'in'):
            continue
        vals = x['value'] if x['op'] == 'in' else [x['value']]
        if x['field'] == 'L4_DST_PORT':
            doc = [v for v in vals if v in DOC_PORTS]
            if doc and sum(mctx['model']['port_share'].get(v, 0.0) for v in doc) < BARELY:
                return 'abstain', None, 'F documented service barely generated'
        if x['field'] == 'DST_CATEGORY':
            doc = [v for v in vals if v in DOC_CATEGORIES]
            if doc and sum(mctx['model']['cat_share'].get(v, 0.0) for v in doc) < BARELY:
                return 'abstain', None, 'F documented category barely generated'
    return d, est, why


def card(rows):
    df = pd.DataFrame(rows)
    out = {}
    for v in ('answer', 'warn', 'zero', 'abstain'):
        g = df[(df.verdict == v) & df.s.notna()]
        k, n = int(g.s.sum()), len(g)
        out[v] = {'n': int((df.verdict == v).sum()), 'serious': k, 'rate': k / n if n else None, 'ci95': wilson(k, n)}
    sh = df[(df.verdict != 'abstain') & df.s.notna()]
    out['shown'] = {'n': len(sh), 'share': len(sh) / len(df), 'serious': int(sh.s.sum()),
                    'rate': float(sh.s.mean()) if len(sh) else None, 'ci95': wilson(int(sh.s.sum()), len(sh))}
    return out, df


def main():
    mode = sys.argv[1]
    from round4 import prepare
    plan = [('A', 's43', 'questions_round7.json'), ('A', 's44', 'questions_round7.json'),
            ('B', 'old_20k', 'questions_round6.json'), ('B', 'new100k_s42', 'questions_round6.json'),
            ('C', 's43', 'questions_round6.json'), ('C', 's44', 'questions_round6.json')]
    loaders, cache = models(), {}
    if mode == 'smoke':
        import round4
        round4.label = lambda ir, est, real: {'no_answer': 0, 'truth': None, 'serious': None}
        for chk, m, qf in plan:
            b = cache.setdefault(m, loaders[m]())
            prep = prepare(b, json.loads((HERE / qf).read_text()), None)
            add_k7_context(b, prep)
            mctx = add_k8_context(b, prep)
            c7 = pd.Series([decide_k7(it)[0] for it in prep]).value_counts().to_dict()
            c8 = pd.Series([decide_k8(it, mctx)[0] for it in prep]).value_counts().to_dict()
            print(chk, m, 'udp_unreal', mctx['udp_unreal'], 'K7', c7, 'K8', c8)
        return
    if mode != 'test':
        sys.exit('mode: smoke | test')
    if OUT.exists():
        sys.exit(f'refusing: round 8 was already graded once ({OUT.name}).')
    from decide import serious
    real = ensure_derived(pd.read_csv(ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'))  # scoring only
    res = {}
    for chk, m, qf in plan:
        b = cache.setdefault(m, loaders[m]())
        prep = prepare(b, json.loads((HERE / qf).read_text()), real)
        add_k7_context(b, prep)
        mctx = add_k8_context(b, prep)
        r7, r8, alone = [], [], []
        for it in prep:
            raw = it['s']['est']
            s = serious(it['ir'], raw, it['lab']) if raw is not None and not (isinstance(raw, list) and not raw) else None
            for rows, fn in ((r7, lambda: decide_k7(it)), (r8, lambda: decide_k8(it, mctx))):
                d, _, why = fn()
                rows.append({'verdict': d, 'why': why, 's': s, 'family': it['family']})
            alone.append(s)
        c7, _ = card(r7)
        c8, d8 = card(r8)
        al = pd.Series([x for x in alone if x is not None])
        new_hidden = pd.DataFrame(r8)[(pd.DataFrame(r8).verdict == 'abstain') & (pd.DataFrame(r7).verdict != 'abstain')]
        res[f'{chk}:{m}'] = {'questions': qf, 'n': len(prep), 'udp_unreal': mctx['udp_unreal'],
                             'model_alone': {'n': len(al), 'rate': float(al.mean()), 'ci95': wilson(int(al.sum()), len(al))},
                             'K7': c7, 'K8': c8,
                             'newly_hidden_by_K8': {w: {'n': len(g), 'serious': int(g.s.sum())}
                                                    for w, g in new_hidden.groupby('why')}}
        x = res[f'{chk}:{m}']
        print(f"\n[{chk}] {m:12s} {qf}  n={len(prep)}  udp_unreal={mctx['udp_unreal']}")
        print(f"   model alone  serious {x['model_alone']['rate']:.1%}")
        for k in ('K7', 'K8'):
            c = x[k]
            fmt = lambda v: '  -  ' if c[v]['rate'] is None else f"{c[v]['n']:3d}/{c[v]['rate']:4.0%}"  # noqa: E731
            print(f"   {k}  shown {c['shown']['share']:4.0%} serious {c['shown']['rate']:5.1%} "
                  f"(CI {c['shown']['ci95'][0]:.0%}-{c['shown']['ci95'][1]:.0%})  ✅ {fmt('answer')}  ⚠️ {fmt('warn')}"
                  f"  🔍 {fmt('zero')}  🚫 {fmt('abstain')}")
        print('   newly hidden by K8:', x['newly_hidden_by_K8'])
    OUT.write_text(json.dumps(res, indent=1, default=float))


if __name__ == '__main__':
    main()
