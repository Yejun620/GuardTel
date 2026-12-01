"""Round 7: K7, a GuardTel rule set whose every number comes from principles, not from original data.

  python sunghyun_lab/nlq2/exp/round7.py make              # 1. build + freeze fresh questions (no data read)
  python sunghyun_lab/nlq2/exp/round7.py smoke POOLS.npz   # 2. decision counts only, NO labels (code check)
  python sunghyun_lab/nlq2/exp/round7.py test  POOLS.npz   # 3. report card, graded ONCE

K7 (written and frozen before any grading; nothing tuned on labels):
  where every number comes from:  [S] network standards   [T] the tolerance definition   [M] the model's own rows
  1. no answer from the model                                             -> 🚫
  2. spread: 2 x batch std must fit inside the allowed error (95%)  [T]   spread > 0.5 -> 🚫
  3. a tier-A service (DNS, HTTP, HTTPS, NTP + public-doc services) the model never generates [S] -> 🚫
  4. broken rows (bytes without packets, < 20 B or > 1500 B per packet, big DNS/NTP, wrong port/protocol) [S]
       the asked rows are broken clearly MORE than the model's own average  [M]:
       rate > p0 + 2*sqrt(p0(1-p0)/n), or more than half of them broken       -> 🚫
  5. warnings (shown with ⚠️):
       a. TCP without reply clearly more than the model's own TCP average [S][M] (same 2-sigma test)
       b. UDP flows mostly big (median > 4 KB) [S]
       c. a tier-B service the model never generates [S]
       d. a tier-A service the model barely generates (< 0.1% of rows) [S][M]
  6. the model generated NO matching row -> show 0 with 🔍 'the model never made this: 0 or a blind spot'
  7. otherwise ✅
Report card (labels from the 20k pilot, used once): serious-error rate per verdict (✅ ⚠️ 🔍) and for the
answers K7 hid (🚫), had they been shown. Rules that separate right from wrong give ✅ << 🚫.
"""
import hashlib
import json
import math
import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(HERE.parent), str(ROOT), str(ROOT / 'src')]
import questions as Q  # noqa: E402
from ir import validate  # noqa: E402

SEED7 = 20261202
QFILE = HERE / 'questions_round7.json'
OUT = HERE / 'graded_round7.json'
PER_FAMILY = 40
SPREAD_MAX = 0.5          # [T] 2 sd <= tolerance
Z = 2.0                   # [T] 2-sigma test against the model's own average

SERVICES_V7 = {'echo': [7], 'daytime': [13], 'finger': [79], 'ident': [113], 'msrpc': [135], 'slp': [427],
               'rexec': [512], 'rlogin': [513], 'lpd': [515], 'rip': [520], 'afp': [548], 'rtsp': [554],
               'socks': [1080], 'openvpn': [1194], 'oracle': [1521], 'upnp': [5000], 'xmpp': [5222],
               'pcanywhere': [5631], 'http-8000': [8000], 'http-8888': [8888], 'jetdirect': [9100],
               'webmin': [10000], 'dns+http': [53, 80], 'mail-any': [25, 110, 143], 'web-any': [80, 443, 8080]}
WIDER_V7 = {'SIZE': [100, 300, 700, 1500, 3000, 10000, 50000, 500000],
            'PKTS': [6, 12, 20, 64, 500], 'INB': [100, 300, 700, 1500, 3000, 10000, 50000]}


def used_before():
    from round6 import used_before as u6
    old = u6()
    old |= {json.dumps(q['ir'], sort_keys=True) for q in json.loads((HERE / 'questions_round6.json').read_text())}
    return old


def make_questions():
    seen = used_before()
    from round6 import NEW_SERVICES, WIDER
    Q.SERVICES = dict(Q.SERVICES, **NEW_SERVICES, **SERVICES_V7)
    Q.SIZE = Q.SIZE + WIDER['SIZE'] + WIDER_V7['SIZE']
    Q.PKTS = Q.PKTS + WIDER['PKTS'] + WIDER_V7['PKTS']
    Q.INB = Q.INB + WIDER['INB'] + WIDER_V7['INB']
    r = random.Random(SEED7)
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
            items.append({'id': f'w{len(items):04d}', 'family': fam, 'in_anchor': Q.FAMILIES[fam], 'ir': ir})
            n += 1
    return items


def model_baselines(pooled):
    """[M] the model's own averages, from its rows only."""
    from knowledge import check
    tcp = pooled[pooled.PROTOCOL == 6]
    return {'p0_hard': check(pooled)['hard'], 'p0_noreply': float((tcp.OUT_PKTS == 0).mean())}


def clearly_more(rate, p0, n):
    if n == 0:
        return False
    return rate > p0 + Z * math.sqrt(max(p0 * (1 - p0), 1e-6) / n)


def add_k7_context(batches, prep):
    from execute import mask
    from knowledge import check
    from signals import SEEDS
    pooled = pd.concat([batches[s] for s in SEEDS], ignore_index=True)
    base = model_baselines(pooled)
    for it in prep:
        m = mask(pooled, it['ir']['filters'])
        rows = pooled[m]
        scope = pooled[mask(pooled, [x for x in it['ir']['filters']
                                     if x['field'] in ('L4_DST_PORT', 'PROTOCOL', 'DST_CATEGORY')])]
        tcp = scope[scope.PROTOCOL == 6]
        udp = rows[rows.PROTOCOL == 17]
        it['k7'] = {'n': int(m.sum()), 'hard': check(rows)['hard'] if len(rows) else 0.0,
                    'n_tcp': len(tcp), 'noreply': float((tcp.OUT_PKTS == 0).mean()) if len(tcp) else 0.0,
                    'udp_big': bool(len(udp) >= 20 and udp.TOTAL_BYTES.median() > 4096), **base}
    return base


def decide_k7(it):
    """('answer' | 'warn' | 'zero' | 'abstain', estimate, reason). Reads model output only."""
    from knowledge import HINTS_UNSW_DOCS, named_tier
    from round2 import named_ports
    s, ir, k, prof = it['s'], it['ir'], it['k7'], it['ctx']['profile']
    est = s['est']
    if est is None or (isinstance(est, list) and not est):
        return 'abstain', None, '1 no answer'
    if s['spread'] is None or s['spread'] > SPREAD_MAX:
        return 'abstain', None, '2 batches disagree'
    tier = named_tier(ir, HINTS_UNSW_DOCS)
    ports = named_ports(ir)
    if s['unseen'] and tier == 'A':
        return 'abstain', None, '3 usual service never generated'
    if k['n'] and (k['hard'] > 0.5 or clearly_more(k['hard'], k['p0_hard'], k['n'])):
        return 'abstain', None, '4 asked rows more broken than usual'
    if s['zero_rows']:
        return 'zero', est, '6 model never made this'
    reasons = []
    if k['n_tcp'] and clearly_more(k['noreply'], k['p0_noreply'], k['n_tcp']):
        reasons.append('5a TCP without reply')
    if k['udp_big']:
        reasons.append('5b UDP mostly big')
    if s['unseen'] and tier == 'B':
        reasons.append('5c common service never generated')
    if tier == 'A' and ports and not s['unseen'] and sum(prof.get(p, 0.0) for p in ports) < 0.001:
        reasons.append('5d usual service barely generated')
    return ('warn' if reasons else 'answer'), est, '; '.join(reasons)


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, c - h), min(1.0, c + h)]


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
    from newmodel import new_model_batches
    from round4 import prepare
    from signals import load_batches
    items = json.loads(QFILE.read_text())
    models = {'old_20k': load_batches(), 'new_100k': new_model_batches(sys.argv[2])}
    if mode == 'smoke':                                   # no labels: decisions only
        import labels as L
        L.label = lambda ir, est, real: {'no_answer': 0, 'truth': None, 'serious': None}
        import round4
        round4.label = L.label
        for m, b in models.items():
            prep = prepare(b, items, None)
            base = add_k7_context(b, prep)
            d = pd.Series([decide_k7(it)[0] for it in prep]).value_counts().to_dict()
            print(m, {k: round(v, 3) for k, v in base.items()}, d)
        return
    if mode != 'test':
        sys.exit('mode: make | smoke | test')
    if OUT.exists():
        sys.exit(f'refusing: round 7 was already graded once ({OUT.name}).')
    from decide import serious
    real = ensure_derived(pd.read_csv(ROOT / 'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'))  # scoring only
    res = {'questions_sha256': hashlib.sha256(QFILE.read_bytes()).hexdigest(), 'n_questions': len(items),
           'spread_max': SPREAD_MAX, 'z': Z}
    for m, b in models.items():
        prep = prepare(b, items, real)
        res[m] = {'baselines': add_k7_context(b, prep)}
        rows = []
        for it in prep:
            d, est, why = decide_k7(it)
            raw = it['s']['est']
            ok_raw = raw is not None and not (isinstance(raw, list) and not raw)
            rows.append({'family': it['family'], 'verdict': d, 'why': why,
                         'serious_if_shown': serious(it['ir'], raw, it['lab']) if ok_raw else None})
        df = pd.DataFrame(rows)
        card = {}
        for v in ('answer', 'warn', 'zero', 'abstain'):
            g = df[(df.verdict == v) & df.serious_if_shown.notna()]
            k, n = int(g.serious_if_shown.sum()), len(g)
            card[v] = {'n': int((df.verdict == v).sum()), 'graded': n, 'serious': k,
                       'rate': k / n if n else None, 'ci95': wilson(k, n)}
        shown = df[df.verdict.isin(['answer', 'warn', 'zero'])]
        allg = df[df.serious_if_shown.notna()]
        card['all shown (✅⚠️🔍)'] = {'n': len(shown), 'serious': int(shown.serious_if_shown.sum()),
                                     'rate': float(shown.serious_if_shown.mean()),
                                     'ci95': wilson(int(shown.serious_if_shown.sum()), len(shown))}
        card['model alone'] = {'n': len(allg), 'serious': int(allg.serious_if_shown.sum()),
                               'rate': float(allg.serious_if_shown.mean()),
                               'ci95': wilson(int(allg.serious_if_shown.sum()), len(allg))}
        reasons = df[df.verdict == 'abstain'].groupby('why').serious_if_shown.agg(['count', 'mean'])
        warn_r = df[df.verdict == 'warn'].assign(why=lambda x: x.why.str.split('; ')).explode('why') \
            .groupby('why').serious_if_shown.agg(['count', 'mean'])
        res[m].update(card=card, abstain_reasons=reasons.to_dict('index'), warn_reasons=warn_r.to_dict('index'),
                      by_family={f: g.groupby('verdict').serious_if_shown.agg(['count', 'mean']).to_dict('index')
                                 for f, g in df.groupby('family')})
        print(f'\n[{m}] {len(prep)} of {len(items)} questions')
        names = {'answer': '✅ shown', 'warn': '⚠️ warned', 'zero': '🔍 zero', 'abstain': '🚫 hidden (if shown)'}
        for v, nm in names.items():
            c = card[v]
            r = '  -  ' if c['rate'] is None else f"{c['rate']:5.1%}  CI {c['ci95'][0]:.0%}-{c['ci95'][1]:.0%}"
            print(f"  {nm:22s} n {c['n']:4d}  serious {r}")
        for k_ in ('all shown (✅⚠️🔍)', 'model alone'):
            c = card[k_]
            print(f"  {k_:22s} n {c['n']:4d}  serious {c['rate']:5.1%}  CI {c['ci95'][0]:.0%}-{c['ci95'][1]:.0%}")
        print('  hidden, by reason:', {w: (int(x['count']), round(x['mean'], 2)) for w, x in reasons.iterrows()})
        print('  warned, by reason:', {w: (int(x['count']), round(x['mean'], 2)) for w, x in warn_r.iterrows()})
    OUT.write_text(json.dumps(res, indent=1, default=float))


if __name__ == '__main__':
    main()
