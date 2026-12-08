"""Aggregate analysis over PRIVATE/answers.pkl + PRIVATE/truth.json (OFFLINE). Prints aggregates only.

  python sunghyun_lab/research_1206/analyze.py sanity     # reproduce the historical round-9 K9 numbers
  python sunghyun_lab/research_1206/analyze.py single     # each generator alone vs with its own K8 check
  python sunghyun_lab/research_1206/analyze.py ensembles  # K9 over groups of generators
  python sunghyun_lab/research_1206/analyze.py rules      # what each K8 rule hides and what it costs
  python sunghyun_lab/research_1206/analyze.py all        # everything -> PRIVATE/results.json (aggregates)
"""
import json
import pickle
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harness as H  # noqa: E402

A = pickle.load(open(H.PRIVATE / 'answers.pkl', 'rb'))
T = json.loads((H.PRIVATE / 'truth.json').read_text())
Q = A['questions']
KEY = [q['set'] + ':' + q['id'] for q in Q]
GRADE = {'contract': H.serious_contract, 'est': H.serious_est}


def rate(flags):
    flags = [f for f in flags if f is not None]
    k, n = sum(flags), len(flags)
    lo, hi = H.wilson(k, n)
    return {'n': n, 'serious': k, 'rate': (k / n if n else None), 'ci95': [lo, hi]}


def subset(sel):
    """sel: 'all' | 'zero' | 'nonzero' | a set name."""
    out = []
    for i, q in enumerate(Q):
        y = T[KEY[i]]
        if sel == 'all' or sel == q['set'] or (sel == 'zero' and y == 0) or (sel == 'nonzero' and y not in (0, None)):
            out.append(i)
    return out


def single(name, idx, grade):
    g = A['gens'][name]['rows']
    alone, shown, ans = [], [], 0
    for i in idx:
        r, ir, y = g[i], Q[i]['ir'], T[KEY[i]]
        if r['estimate'] is None:
            continue
        ans += 1
        s = GRADE[grade](r['estimate'], y, ir)
        alone.append(s)
        if r['own_check'] != 'abstain':
            shown.append(s)
    return {'alone': rate(alone), 'alone_coverage': ans / len(idx),
            'k8': rate(shown), 'k8_coverage': len(shown) / len(idx)}


def ensemble(names, idx, grade):
    by = defaultdict(list)
    lost = 0
    for i in idx:
        per = [A['gens'][n]['rows'][i] for n in names]
        v, why, val = H.k9(per, Q[i]['ir'])
        y = T[KEY[i]]
        s = GRADE[grade](val, y, Q[i]['ir']) if val is not None else None
        by[v].append(s)
        by['why:' + why].append(s)
        if v == 'hidden' and val is not None and s == 0:
            lost += 1
    shown = by['zero'] + by['not_confirmed']
    hidden_if = [s for s in by['hidden'] if s is not None]
    return {'n': len(idx), 'shown': rate(shown), 'coverage': len(shown) / len(idx),
            'zero': rate(by['zero']), 'not_confirmed': rate(by['not_confirmed']),
            'hidden': {'n': len(by['hidden']), 'would_be_serious': rate(hidden_if), 'correct_lost': lost},
            'by_reason': {k[4:]: rate(v) | {'count': len(v)} for k, v in by.items() if k.startswith('why:')},
            'zero_only': rate(by['zero']), 'zero_coverage': len(by['zero']) / len(idx)}


def fams():
    out = defaultdict(list)
    for n, g in A['gens'].items():
        out[g['family']].append(n)
    return dict(out)


GROUPS = {
    'witness_original': ['prv_old20k', 'prv_100k_s42', 'prv_100k_s43', 'prv_100k_s44'],
    'prv_native_3seeds': ['prv_nat_s42', 'prv_nat_s43', 'prv_nat_s44'],
    'prv_noise_3seeds': ['prv_noise_s42', 'prv_noise_s43', 'prv_noise_s44'],
}


def groups():
    g = dict(GROUPS)
    f = fams()
    for fam in ('copula', 'tvae', 'ctgan', 'indep', 'bootstrap'):
        if fam in f:
            g[fam + '_3seeds'] = sorted(f[fam])
    mixed = [n for n in ('prv_old20k', 'copula_s42', 'tvae_s42', 'ctgan_s42') if n in A['gens']]
    if len(mixed) >= 3:
        g['mixed_families'] = mixed
    return g


def rules(idx, grade, names):
    """For each K8 abstain reason: how often it fires and how often the hidden answer was seriously wrong."""
    acc = defaultdict(lambda: {'fires': 0, 'serious': 0, 'graded': 0})
    for n in names:
        g = A['gens'][n]['rows']
        for i in idx:
            r = g[i]
            if r['estimate'] is None:
                continue
            key = r['own_reason'] if r['own_check'] == 'abstain' else ('(shown) ' + r['own_check'])
            s = GRADE[grade](r['estimate'], T[KEY[i]], Q[i]['ir'])
            a = acc[key]
            a['fires'] += 1
            if s is not None:
                a['graded'] += 1
                a['serious'] += s
    return {k: v | {'serious_rate': v['serious'] / v['graded'] if v['graded'] else None} for k, v in acc.items()}


def sanity():
    idx = subset('r9')
    e = ensemble(GROUPS['witness_original'], idx, 'est')
    print('round 9, original witnesses, estimate-relative grading')
    print(f"  questions {e['n']}  shown {e['shown']['n']} ({e['coverage']:.1%})  serious {e['shown']['serious']} "
          f"({e['shown']['rate']:.1%})  zero {e['zero']['n']}/{e['zero']['serious']}  "
          f"not_confirmed {e['not_confirmed']['n']}/{e['not_confirmed']['serious']}  hidden {e['hidden']['n']}")
    defined = [i for i in idx if T[KEY[i]] is not None]
    e2 = ensemble(GROUPS['witness_original'], defined, 'est')
    print(f"  truth-defined only: questions {e2['n']}  shown {e2['shown']['n']}  serious {e2['shown']['serious']} "
          f"({e2['shown']['rate']:.1%})")


def pct(x):
    return '  -  ' if x is None else f'{x:5.1%}'


def show_single(sel, grade):
    idx = subset(sel)
    print(f'\n[{sel}] {len(idx)} questions, grading={grade}')
    print(f"  {'generator':16s} {'alone cov':>9s} {'alone err':>9s}   {'K8 cov':>7s} {'K8 err':>7s}")
    for n in A['gens']:
        r = single(n, idx, grade)
        print(f"  {n:16s} {pct(r['alone_coverage']):>9s} {pct(r['alone']['rate']):>9s}   "
              f"{pct(r['k8_coverage']):>7s} {pct(r['k8']['rate']):>7s}")


def show_ensembles(sel, grade):
    idx = subset(sel)
    print(f'\n[{sel}] {len(idx)} questions, grading={grade}')
    print(f"  {'group':20s} {'cov':>6s} {'err':>6s} {'zero n/err':>12s} {'nc n/err':>10s} {'hid would-err':>14s} {'lost':>5s}")
    for gname, names in groups().items():
        e = ensemble(names, idx, grade)
        print(f"  {gname:20s} {pct(e['coverage']):>6s} {pct(e['shown']['rate']):>6s} "
              f"{e['zero']['n']:5d}/{pct(e['zero']['rate'])} {e['not_confirmed']['n']:4d}/{pct(e['not_confirmed']['rate'])} "
              f"{e['hidden']['n']:5d}/{pct(e['hidden']['would_be_serious']['rate'])} {e['hidden']['correct_lost']:5d}")


def show_rules(sel, grade, family=None):
    idx = subset(sel)
    names = [n for n, g in A['gens'].items() if family is None or g['family'] == family]
    print(f'\n[{sel}] K8 reasons over {len(names)} generators ({family or "all"}), grading={grade}')
    for k, v in sorted(rules(idx, grade, names).items(), key=lambda kv: -kv[1]['fires']):
        print(f"  {k[:58]:58s} fires {v['fires']:6d}  wrong-if-shown {pct(v['serious_rate'])}")


def everything():
    res = {'single': {}, 'ensembles': {}, 'rules': {}}
    for sel in ('all', 'nonzero', 'zero', 'r6', 'r7', 'r9'):
        idx = subset(sel)
        for grade in GRADE:
            res['single'][f'{sel}|{grade}'] = {n: single(n, idx, grade) for n in A['gens']}
            res['ensembles'][f'{sel}|{grade}'] = {g: ensemble(ns, idx, grade) for g, ns in groups().items()}
            res['rules'][f'{sel}|{grade}'] = {fam: rules(idx, grade, ns) for fam, ns in fams().items()}
    res['families'] = fams()
    res['groups'] = groups()
    (H.PRIVATE / 'results.json').write_text(json.dumps(res, indent=1, default=float))
    print('-> results.json')


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'sanity'
    sel = sys.argv[2] if len(sys.argv) > 2 else 'all'
    grade = sys.argv[3] if len(sys.argv) > 3 else 'contract'
    {'sanity': sanity, 'single': lambda: show_single(sel, grade), 'ensembles': lambda: show_ensembles(sel, grade),
     'rules': lambda: show_rules(sel, grade), 'all': everything}[cmd]()
