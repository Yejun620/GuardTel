"""GuardTel v2: the consolidated criteria, tested once on round 11 against v1 (guardtel_r_final),
on PrvTel, three new PrvTel siblings, and the other generator families (OFFLINE).

  python guardtel_v2.py flags    # GuardTel-R flags for every generator on round 11 (generated tables only)
  python guardtel_v2.py freeze   # record sha256 of this file and of questions_round11.json
  python guardtel_v2.py grade    # truth on the pilot, v1 vs v2, every witness set; refuses a second run

What v2 changes, and why (all decided on rounds 6/7/9 and 10, before round 11 existed):
  1. Card admission. A card stays only if its source is stated, it breaks <= 0.1% of real rows (row cards),
     and the answers it hides were seriously wrong more often than the base rate on development rounds.
     R-SVCB (12% vs 22% base) and R-BARE (28%, weak) fail the last test and are dropped.
  2. Family diversity (D-FAM). Seeds of one family share errors (phi 0.69-0.90 vs 0.49 across families), and
     same-family witnesses agreed on wrong numbers for CTGAN (RQ2) and PrvTel-T (RQ3). So a non-zero answer is
     shown only if the agreeing, un-vetoed witnesses come from at least two families. A family is a training
     pipeline: every PrvTel-pipeline model (any architecture, regularizer, size or added noise) is one family,
     PrvTel; Copula, TVAE, CTGAN, independent marginals and bootstrap are one family each.
  Unchanged from v1: K8 order, R-ROWS needs >= 3 broken rows, veto before zero, warnings hide.
"""
import hashlib
import json
import pickle
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harness as H  # noqa: E402
import guardtel_r as R  # noqa: E402

QFILE = HERE / 'questions_round11.json'
P = H.PRIVATE
V1 = dict(R.BASE, min_broken=3, veto_before_zero=True, warn_as_hide=True)
V2 = dict(V1, rules_off=('R-SVCB', 'R-BARE'), d_fam=True)
SIBS = ('prv_vae', 'prv_mmd', 'prv_small')


def pipeline(name):
    return 'PrvTel' if name.startswith('prv_') else name.rsplit('_s', 1)[0]


def groups(names):
    fam = defaultdict(list)
    for n in names:
        key = 'prv_100k' if n.startswith('prv_100k') or n == 'prv_old20k' else n.rsplit('_s', 1)[0]
        fam[key].append(n)
    out = {'PrvTel (deployed 4)': ['prv_old20k', 'prv_100k_s42', 'prv_100k_s43', 'prv_100k_s44'],
           'PrvTel native': fam['prv_nat'], 'PrvTel + noise': fam['prv_noise']}
    for s in SIBS:
        out[f'sibling {s}'] = fam[s]
    for f in ('copula', 'tvae', 'ctgan', 'indep', 'bootstrap'):
        out[f] = fam[f]
    out['PrvTel siblings mixed (4 PrvTel-pipeline models)'] = ['prv_100k_s42', 'prv_vae_s42', 'prv_mmd_s42',
                                                              'prv_small_s42']
    for lead in ('prv_old20k', 'prv_vae_s42', 'prv_mmd_s42', 'prv_small_s42'):
        out[f'4 families, PrvTel member {lead}'] = [lead, 'copula_s42', 'tvae_s42', 'ctgan_s42']
    out['PrvTel x2 + Copula + TVAE'] = ['prv_old20k', 'prv_100k_s42', 'copula_s42', 'tvae_s42']
    return {k: v for k, v in out.items() if v and all(n in names for n in v)}


def k9v(names, fls, ir, cfg):
    v, why, val = R.k9(fls, ir, cfg)
    if cfg.get('d_fam') and v == 'not_confirmed':
        fams = {pipeline(n) for n, f in zip(names, fls)
                if f['estimate'] is not None and R.k8(f, cfg)[0] != 'abstain'}
        if len(fams) < 2:
            return 'hidden', 'one_family', val
    return v, why, val


def flags():
    qs = [{'set': 'r11', 'id': q['id'], 'family': q['family'], 'ir': q['ir']} for q in json.loads(QFILE.read_text())]
    path = P / 'flags_r11.pkl'
    out = pickle.load(open(path, 'rb')) if path.exists() else {'questions': qs, 'gens': {}}
    for name, (fam, main, extra) in H.available().items():
        if name in out['gens']:
            continue
        m = R.FlagModel(name, name, main, extra)
        out['gens'][name] = {'family': fam, 'flags': [m.flags(q['ir']) for q in qs]}
        pickle.dump(out, open(path, 'wb'))
        print(' ', name, flush=True)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def grade():
    done = P / 'r11_graded.json'
    if done.exists():
        sys.exit('round 11 already graded; refusing a second run')
    fr = json.loads((P / 'r11_freeze.json').read_text())
    assert fr['policy_sha256'] == sha(__file__) and fr['questions_sha256'] == sha(QFILE), 'frozen files changed'
    F = pickle.load(open(P / 'flags_r11.pkl', 'rb'))
    qs = F['questions']
    real = H.pilot()
    T = []
    for q in qs:
        ir = q['ir']
        sub = real[H.W.mask(real, ir['filters'])]
        T.append(H.W.measure(sub, real, ir['measure'], H.W.ARCHIVE / len(real)))
    (P / 'truth_r11.json').write_text(json.dumps(T))
    names = list(F['gens'])
    G = groups(names)
    rows = []
    for pol, cfg in (('v1', V1), ('v2', V2)):
        for g, ms in G.items():
            for i, q in enumerate(qs):
                v, why, val = k9v(ms, [F['gens'][n]['flags'][i] for n in ms], q['ir'], cfg)
                shown = v in ('zero', 'not_confirmed')
                rows.append(dict(policy=pol, set=g, stage='witness', q=i, y=T[i], verdict=v, why=why, shown=shown,
                                 wrong=int(bool(shown and H.serious_contract(val, T[i], q['ir'])))))
        for n in names:
            for i, q in enumerate(qs):
                fl = F['gens'][n]['flags'][i]
                d, why = R.k8(fl, cfg)
                for stage, shown in (('alone', fl['estimate'] is not None),
                                     ('rules', fl['estimate'] is not None and d != 'abstain')):
                    if pol == 'v2' and stage == 'alone':
                        continue
                    rows.append(dict(policy=pol, set=n, stage=stage, q=i, y=T[i], verdict=d, why=why, shown=shown,
                                     wrong=int(bool(shown and H.serious_contract(fl['estimate'], T[i], q['ir'])))))
    import pandas as pd
    df = pd.DataFrame(rows)
    df['nz'] = df.y.map(lambda y: y not in (0, None))
    df.to_csv(P / 'r11_rows.csv', index=False)
    out = {}
    for (pol, stage, s), g in df.groupby(['policy', 'stage', 'set']):
        for scope, gg in (('all', g), ('nonzero', g[g.nz])):
            sh = gg[gg.shown]
            out[f'{pol}|{stage}|{scope}|{s}'] = dict(n=len(gg), shown=int(len(sh)), wrong=int(sh.wrong.sum()),
                                                     coverage=float(gg.shown.mean()),
                                                     error=float(sh.wrong.mean()) if len(sh) else None)
    done.write_text(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'flags':
        flags()
    elif cmd == 'freeze':
        if (P / 'r11_freeze.json').exists():
            sys.exit('already frozen')
        fr = dict(policy_sha256=sha(__file__), questions_sha256=sha(QFILE),
                  guardtel_r_sha256=sha(HERE / 'guardtel_r.py'), harness_sha256=sha(HERE / 'harness.py'))
        (P / 'r11_freeze.json').write_text(json.dumps(fr, indent=1))
        print(json.dumps(fr, indent=1))
    elif cmd == 'grade':
        res = grade()
        for k, v in res.items():
            e = '-' if v['error'] is None else f"{100 * v['error']:.1f}"
            print(f"{k:80s} {100 * v['coverage']:5.1f} {e:>5} ({v['wrong']}/{v['shown']})")
    else:
        print(__doc__)
