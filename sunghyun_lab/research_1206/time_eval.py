"""RQ3 time study on the ToN-IoT-v3 time pilot (OFFLINE; truth and per-question results stay private).

  python time_eval.py questions   # write + freeze the time questions (reads no data) -> questions_time.json
  python time_eval.py grade       # truth on the pilot, answers from every generator, GuardTel-T, graded ONCE

Archive: 40,000 ToN-IoT-v3 flows (time_prep.py). Every generator emits 40,000 rows, so the scale is 1.
Number answers use 5 batches of 8,000 rows (x5) for the batch-stability card, as in RQ1-RQ2.

Question families
  day_count       flows on day D
  day_attack      flows of attack A on day D            (many true zeros)
  day_service     flows to destination port P on day D
  window_count    flows on day D between hours h1 and h2
  day_share       attack share (non-benign) on day D
  when_day        "when did A / port P traffic happen?" -> peak day + smallest set of days holding 80%
  when_hour       the same over (day, hour) slots -> a date-and-hour range hint
  unusual_day     "what was unusual on day D?" -> attacks whose share on D is >= 3x their overall share and >= 2%

GuardTel-T policy (fixed before grading; no development round, so no tuning)
  per model (K8): R-STAB 2 x batch std > allowed error; T-RANGE the asked day/window has no generated rows;
                  R-ROWS+T-SPLIT broken asked rows (physics or duration > 125 s) above the model's own rate
                  (2 sigma) or over 50%, with at least 3 broken rows. Any card hides that model's estimate.
  witnesses (K9): fewer than 3 estimates -> hide; any estimate outside max(0.5|median|, floor) -> hide;
                  median 0 -> answer 0; otherwise show the median (unconfirmed).
  when_*: a model needs >= 10 matching rows; witnesses must agree on the peak and on the hint set (T-PEAK).
  unusual_day: a model needs >= 50 rows on D; show attacks named by a majority of >= 3 valid witnesses.
Refrozen once before any truth was computed, to add PrvTel-T one-hot (prvtel_oh) and its mixed set.
Grading: numbers by the team contract (|e-y| > max(0.5|y|, floor), floors count 10, share 0.005);
  hints serious when they hold < 50% of the true mass; unusual sets serious when F1 < 0.5.
"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PRIV = Path('/home/claude/private/time')
QFILE = HERE / 'questions_time.json'
DAYS = list(range(7))
ATTACKS = ['backdoor', 'ddos', 'dos', 'injection', 'mitm', 'password', 'ransomware', 'scanning', 'xss']
PORTS = {'http': 80, 'https': 443, 'dns': 53, 'ftp': 21, 'ssh': 22, 'smb': 445, 'mqtt': 1883, 'http-alt': 8080}
FLOOR = {'count': 10, 'share': 0.005}
FAMS = ['prvtel', 'prvtel_oh', 'copula', 'tvae', 'ctgan', 'indep', 'bootstrap']
SEEDS = (42, 43, 44)
MIXED = ['prvtel_s42', 'copula_s42', 'tvae_s42', 'ctgan_s42']
MIXED_OH = ['prvtel_oh_s42', 'copula_s42', 'tvae_s42', 'ctgan_s42']
NB = 5


def questions():
    rng = np.random.default_rng(20261207)
    qs = []
    add = lambda **q: qs.append(dict(id=f'T{len(qs):03d}', **q))
    for d in DAYS:
        add(family='day_count', kind='count', day=d)
    for d in DAYS:
        for a in ATTACKS:
            add(family='day_attack', kind='count', day=d, attack=a)
    for d in DAYS:
        for s, p in PORTS.items():
            add(family='day_service', kind='count', day=d, port=p, service=s)
    for _ in range(30):
        d, h = int(rng.integers(0, 7)), int(rng.integers(0, 21))
        add(family='window_count', kind='count', day=d, hours=[h, h + int(rng.integers(1, 5))])
    for d in DAYS:
        add(family='day_share', kind='share', day=d)
    for unit in ('day', 'hour'):
        for a in ATTACKS:
            add(family=f'when_{unit}', kind='when', unit=unit, attack=a)
        for s, p in PORTS.items():
            add(family=f'when_{unit}', kind='when', unit=unit, port=p, service=s)
    for d in DAYS:
        add(family='unusual_day', kind='unusual', day=d)
    return qs


# ---------- answering on one table ----------
def broken(x):
    with np.errstate(divide='ignore', invalid='ignore'):
        bi, bo = x.IN_BYTES / x.IN_PKTS, x.OUT_BYTES / x.OUT_PKTS
    b = ((x.IN_BYTES > 0) & (x.IN_PKTS == 0)) | ((x.OUT_BYTES > 0) & (x.OUT_PKTS == 0))
    b |= ((x.IN_PKTS > 0) & (x.IN_BYTES == 0)) | ((x.OUT_PKTS > 0) & (x.OUT_BYTES == 0))
    b |= ((x.IN_PKTS > 0) & (bi < 20)) | ((x.OUT_PKTS > 0) & (bo < 20))
    b |= ((x.IN_PKTS > 0) & (bi > 1500)) | ((x.OUT_PKTS > 0) & (bo > 1500))
    b |= x.FLOW_DURATION_MILLISECONDS > 125000
    return b.to_numpy()


def mask(x, q, with_target=True):
    m = np.ones(len(x), bool)
    if q.get('day') is not None:
        m &= (x.DAY == q['day']).to_numpy()
    if q.get('hours'):
        m &= ((x.HOUR >= q['hours'][0]) & (x.HOUR < q['hours'][1])).to_numpy()
    if with_target and q.get('attack'):
        m &= (x.ATTACK == q['attack']).to_numpy()
    if with_target and q.get('port') is not None:
        m &= (x.L4_DST_PORT == q['port']).to_numpy()
    return m


def number(x, q, scale):
    if q['kind'] == 'count':
        return mask(x, q).sum() * scale
    day = mask(x, q, with_target=False)
    return None if day.sum() == 0 else float((x.ATTACK[day] != 'benign').mean())


def hint(x, q):
    m = (x.ATTACK == q['attack']).to_numpy() if q.get('attack') else (x.L4_DST_PORT == q['port']).to_numpy()
    if m.sum() == 0:
        return None
    key = x.DAY[m] if q['unit'] == 'day' else x.DAY[m] * 24 + x.HOUR[m]
    vc = key.value_counts(normalize=True)
    out, acc = [], 0.0
    for k, s in vc.items():
        out.append(int(k))
        acc += s
        if acc >= 0.8 - 1e-12:
            break
    return dict(peak=int(vc.index[0]), set=sorted(out), n=int(m.sum()), dist={int(k): float(v) for k, v in vc.items()})


def unusual(x, q):
    day = (x.DAY == q['day']).to_numpy()
    if day.sum() == 0:
        return None
    allsh = x.ATTACK.value_counts(normalize=True)
    dsh = x.ATTACK[day].value_counts(normalize=True)
    return dict(set=sorted(a for a in ATTACKS if dsh.get(a, 0) >= 0.02 and dsh.get(a, 0) >= 3 * allsh.get(a, 0)),
                n=int(day.sum()))


def tol(v, kind):
    return max(0.5 * abs(v), FLOOR[kind])


def model_answer(x, q):
    """Estimate plus the model's own checks (K8)."""
    if q['kind'] in ('count', 'share'):
        n = len(x) // NB
        bat = [number(x.iloc[i * n:(i + 1) * n], q, len(x) / n) for i in range(NB)]
        full = number(x, q, 1.0)
        cards = []
        if q.get('day') is not None and mask(x, q, with_target=False).sum() == 0:
            cards.append('T-RANGE')
        if full is None or any(b is None for b in bat):
            return dict(est=full, cards=cards + ['UNDEFINED'])
        if 2 * np.std(bat) > tol(full, q['kind']):
            cards.append('R-STAB')
        rows = mask(x, q) if q['kind'] == 'count' else mask(x, q, with_target=False)
        br, k = broken(x), rows.sum()
        if k:
            p0, nb = br.mean(), br[rows].sum()
            if nb >= 3 and (nb / k > p0 + 2 * np.sqrt(max(p0 * (1 - p0), 1e-12) / k) or nb / k > 0.5):
                cards.append('R-ROWS')
        return dict(est=float(full), cards=cards)
    if q['kind'] == 'when':
        h = hint(x, q)
        return dict(est=h, cards=[] if h and h['n'] >= 10 else ['T-SUPPORT'])
    u = unusual(x, q)
    return dict(est=u, cards=[] if u and u['n'] >= 50 else ['T-RANGE'])


def witness(answers, q):
    ok = [a['est'] for a in answers if not a['cards']]
    if len(ok) < 3:
        return None
    if q['kind'] in ('count', 'share'):
        med = float(np.median(ok))
        if any(abs(e - med) > tol(med, q['kind']) for e in ok):
            return None
        return 0.0 if med == 0 else med
    if q['kind'] == 'when':
        if len({e['peak'] for e in ok}) > 1 or len({tuple(e['set']) for e in ok}) > 1:
            return None
        return dict(peak=ok[0]['peak'], set=ok[0]['set'])
    votes = pd.Series([a for e in ok for a in e['set']]).value_counts()
    return dict(set=sorted(a for a, v in votes.items() if v * 2 > len(ok)))


# ---------- grading ----------
def serious(e, y, q):
    if q['kind'] in ('count', 'share'):
        if y is None:
            return True
        return abs(e - y) > tol(y, q['kind'])
    if y is None:
        return True
    if q['kind'] == 'when':
        held = sum(y['dist'].get(k, 0.0) for k in e['set'])
        return held < 0.5
    t, p = set(y['set']), set(e['set'])
    if not t and not p:
        return False
    f1 = 2 * len(t & p) / (len(t) + len(p))
    return f1 < 0.5


def grade():
    done = PRIV / 'time_graded.json'
    if done.exists():
        sys.exit('round already graded; refusing a second run')
    frozen = json.loads((PRIV / 'time_freeze.json').read_text())
    assert hashlib.sha256(QFILE.read_bytes()).hexdigest() == frozen['questions_sha256']
    assert hashlib.sha256(Path(__file__).read_bytes()).hexdigest() == frozen['policy_sha256'], 'policy changed'
    qs = json.loads(QFILE.read_text())
    real = pd.read_csv(PRIV / 'ton_pilot.csv')
    truth = {}
    for q in qs:
        if q['kind'] in ('count', 'share'):
            truth[q['id']] = number(real, q, 1.0)
        elif q['kind'] == 'when':
            truth[q['id']] = hint(real, q)
        else:
            truth[q['id']] = unusual(real, q)
    (PRIV / 'time_truth.json').write_text(json.dumps(truth))
    models = {f'{f}_s{s}': pd.read_csv(PRIV / 'gen' / f'{f}_s{s}.csv') for f in FAMS for s in SEEDS}
    ans = {m: {q['id']: model_answer(x, q) for q in qs} for m, x in models.items()}
    sets = {f: [f'{f}_s{s}' for s in SEEDS] for f in FAMS}
    sets['mixed_4'] = MIXED
    sets['mixed_4_oh'] = MIXED_OH
    rows = []
    for q in qs:
        y = truth[q['id']]
        nz = q['kind'] in ('count', 'share') and y not in (None, 0, 0.0)
        for m in models:
            a = ans[m][q['id']]
            for stage, shown in (('alone', a['est'] is not None), ('rules', a['est'] is not None and not a['cards'])):
                rows.append(dict(q=q['id'], family=q['family'], kind=q['kind'], nz=nz, set=m.rsplit('_', 1)[0],
                                 model=m, stage=stage, shown=shown,
                                 wrong=bool(shown and serious(a['est'], y, q)), cards='|'.join(a['cards'])))
        for sname, ms in sets.items():
            w = witness([ans[m][q['id']] for m in ms], q)
            rows.append(dict(q=q['id'], family=q['family'], kind=q['kind'], nz=nz, set=sname, model=sname,
                             stage='witness', shown=w is not None,
                             wrong=bool(w is not None and serious(w, y, q)), cards=''))
    df = pd.DataFrame(rows)
    df.to_csv(PRIV / 'time_rows.csv', index=False)
    out = {}
    for (kind, st, s), g in df.groupby([df.kind.where(df.kind.isin(['when', 'unusual']), 'number'), 'stage', 'set']):
        for scope, gg in (('all', g), ('nonzero', g[g.nz])):
            if kind != 'number' and scope == 'nonzero':
                continue
            sh = gg[gg.shown]
            out[f'{kind}|{scope}|{st}|{s}'] = dict(n=len(gg), coverage=gg.shown.mean(), shown=int(len(sh)),
                                                   wrong=int(sh.wrong.sum()),
                                                   error=float(sh.wrong.mean()) if len(sh) else None)
    done.write_text(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'questions':
        if (PRIV / 'time_freeze.json').exists():
            sys.exit('already frozen')
        qs = questions()
        QFILE.write_text(json.dumps(qs, indent=0))
        fr = dict(questions_sha256=hashlib.sha256(QFILE.read_bytes()).hexdigest(),
                  policy_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), n=len(qs),
                  families=pd.Series([q['family'] for q in qs]).value_counts().to_dict())
        PRIV.mkdir(parents=True, exist_ok=True)
        (PRIV / 'time_freeze.json').write_text(json.dumps(fr, indent=1))
        print(json.dumps(fr, indent=1))
    elif cmd == 'grade':
        print(json.dumps(grade(), indent=1))
    else:
        print(__doc__)
