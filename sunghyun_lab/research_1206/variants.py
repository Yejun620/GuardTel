"""Compare GuardTel-R policy variants (OFFLINE, aggregates only).
  python sunghyun_lab/research_1206/variants.py dev        # rounds 6/7/9: choose the final policy here
  python sunghyun_lab/research_1206/variants.py test NAME  # round 10: run ONCE for the frozen policy
"""
import json
import pickle
import sys
from collections import defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harness as H  # noqa: E402
import guardtel_r as R  # noqa: E402

VARIANTS = {
    'base': {},
    'min3': {'min_broken': 3},
    'warn_hide': {'warn_as_hide': True},
    'veto_first': {'veto_before_zero': True},
    'zero_svc': {'zero_needs_no_svc0': True},
    'min3+veto_first': {'min_broken': 3, 'veto_before_zero': True},
    'min3+veto_first+warn_hide': {'min_broken': 3, 'veto_before_zero': True, 'warn_as_hide': True},
}
VARIANTS['guardtel_r_final'] = {'min_broken': 3, 'veto_before_zero': True, 'warn_as_hide': True}
for r in ('R-STAB', 'R-SVC0', 'R-ROWS', 'R-UDP', 'R-F', 'R-TCP', 'R-UDPB', 'R-SVCB', 'R-BARE'):
    VARIANTS['off:' + r] = {'rules_off': (r,)}


def cfg(v):
    return dict(R.BASE, **VARIANTS[v])


def load(which):
    F = pickle.load(open(H.PRIVATE / f'flags_{which}.pkl', 'rb'))
    T = json.loads((H.PRIVATE / f'truth{"" if which == "dev" else "_test"}.json').read_text())
    keys = [q['set'] + ':' + q['id'] for q in F['questions']]
    return F, T, keys


def groups(F):
    fam = defaultdict(list)
    for n, g in F['gens'].items():
        fam[g['family']].append(n)
    out = {'witness_original': ['prv_old20k', 'prv_100k_s42', 'prv_100k_s43', 'prv_100k_s44']}
    names = {'PrvTel': None, 'PrvTel+noise': 'prv_noise', 'copula': 'copula', 'tvae': 'tvae', 'ctgan': 'ctgan',
             'indep': 'indep', 'bootstrap': 'bootstrap'}
    out['prv_native'] = [n for n in fam.get('PrvTel', []) if n.startswith('prv_nat')]
    for f, label in names.items():
        if label and f in fam:
            out[label] = sorted(fam[f])
    # witness diversity (fixed before round-10 grading): 4 witnesses from different families vs 4 PrvTel
    mixed = [n for n in ('prv_old20k', 'copula_s42', 'tvae_s42', 'ctgan_s42') if n in F['gens']]
    if len(mixed) == 4:
        out['mixed_families'] = mixed
    half = [n for n in ('prv_old20k', 'prv_100k_s42', 'copula_s42', 'tvae_s42') if n in F['gens']]
    if len(half) == 4:
        out['mixed_prv2_other2'] = half
    return out


def evaluate(F, T, keys, c, sel):
    qs = F['questions']
    idx = [i for i in range(len(qs)) if sel == 'all' or (sel == 'nonzero' and T[keys[i]] not in (0, None))]
    res = {}
    for g, names in groups(F).items():
        shown, wrong, lost, hid_wrong, hid = 0, 0, 0, 0, 0
        for i in idx:
            v, why, val = R.k9([F['gens'][n]['flags'][i] for n in names], qs[i]['ir'], c)
            s = H.serious_contract(val, T[keys[i]], qs[i]['ir']) if val is not None else None
            if v in ('zero', 'not_confirmed'):
                shown += 1
                wrong += s or 0
            else:
                hid += 1
                if s is not None:
                    hid_wrong += s
                    lost += 1 - s
        res[g] = {'n': len(idx), 'coverage': shown / len(idx), 'shown': shown, 'wrong': wrong,
                  'error': wrong / shown if shown else None, 'hidden': hid, 'hidden_wrong': hid_wrong,
                  'correct_lost': lost}
    # single-model K8 by family
    for g, names in groups(F).items():
        if g in ('witness_original', 'mixed_families'):
            continue
        sh = wr = 0
        tot = 0
        for n in names:
            for i in idx:
                fl = F['gens'][n]['flags'][i]
                d, _ = R.k8(fl, c)
                tot += 1
                if d != 'abstain' and fl['estimate'] is not None:
                    sh += 1
                    wr += H.serious_contract(fl['estimate'], T[keys[i]], qs[i]['ir']) or 0
        res['k8:' + g] = {'coverage': sh / tot, 'error': wr / sh if sh else None, 'shown': sh, 'wrong': wr}
    return res


def table(which, vnames):
    F, T, keys = load(which)
    out = {}
    for sel in ('all', 'nonzero'):
        print(f'\n== {which} [{sel}]  coverage / error  (K9 groups, then single-model K8 by family)')
        gnames = None
        for v in vnames:
            r = evaluate(F, T, keys, cfg(v), sel)
            out[f'{v}|{sel}'] = r
            if gnames is None:
                gnames = list(r)
                print(f"  {'variant':28s}" + ''.join(f'{g[:13]:>15s}' for g in gnames))
            print(f'  {v:28s}' + ''.join(
                f"{r[g]['coverage']:6.1%}/{(r[g]['error'] or 0):5.1%}  " for g in gnames))
    return out


if __name__ == '__main__':
    which = sys.argv[1]
    if which == 'dev':
        res = table('dev', list(VARIANTS))
        (H.PRIVATE / 'variants_dev.json').write_text(json.dumps(res, indent=1))
    elif which == 'test':
        name = sys.argv[2]
        flag = H.PRIVATE / 'test_done.json'
        done = json.loads(flag.read_text()) if flag.exists() else {}
        if name in done:
            sys.exit(f'refusing: round 10 already graded for {name}')
        res = table('test', ['base', name])
        done[name] = True
        flag.write_text(json.dumps(done))
        (H.PRIVATE / f'variants_test_{name}.json').write_text(json.dumps(res, indent=1))
