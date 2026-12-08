"""Rule-card table (OFFLINE aggregates): for each card, independent of the others:
fires (model x question pairs), precision = share of fired answers that were seriously wrong,
unique = fires where no other hide card fired, and the same on the memorizing bootstrap (false alarms)."""
import json, pickle, sys
from collections import defaultdict
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harness as H  # noqa: E402
F = pickle.load(open(H.PRIVATE / 'flags_dev.pkl', 'rb'))
T = json.loads((H.PRIVATE / 'truth.json').read_text())
qs = F['questions']; keys = [q['set'] + ':' + q['id'] for q in qs]
CARDS = ['R-STAB', 'R-SVC0', 'R-ROWS', 'R-UDP', 'R-F', 'R-TCP', 'R-UDPB', 'R-SVCB', 'R-BARE']
def fired(fl, c):
    if c == 'R-ROWS':
        return fl['rows_rel'] and fl['rows_broken'] >= 3
    return bool(fl[c])
out = {}
for scope in ('generators', 'bootstrap'):
    acc = {c: defaultdict(int) for c in CARDS}
    for n, g in F['gens'].items():
        if (g['family'] == 'bootstrap') != (scope == 'bootstrap'):
            continue
        for i, fl in enumerate(g['flags']):
            if fl['estimate'] is None:
                continue
            s = H.serious_contract(fl['estimate'], T[keys[i]], qs[i]['ir'])
            on = [c for c in CARDS if fired(fl, c)]
            for c in on:
                a = acc[c]; a['fires'] += 1; a['wrong'] += s or 0
                if len(on) == 1:
                    a['unique'] += 1; a['unique_wrong'] += s or 0
            base = acc.setdefault('_all', defaultdict(int)) if False else None
    out[scope] = {c: dict(v) | {'precision': (v['wrong'] / v['fires'] if v['fires'] else None),
                               'unique_precision': (v['unique_wrong'] / v['unique'] if v['unique'] else None)}
                  for c, v in acc.items()}
# base rate: share of all answered (model x question) pairs that are serious, non-bootstrap
tot = wr = 0
for n, g in F['gens'].items():
    if g['family'] == 'bootstrap':
        continue
    for i, fl in enumerate(g['flags']):
        if fl['estimate'] is None:
            continue
        tot += 1; wr += H.serious_contract(fl['estimate'], T[keys[i]], qs[i]['ir']) or 0
out['base_rate'] = wr / tot
(H.PRIVATE / 'rulecards.json').write_text(json.dumps(out, indent=1))
print('base serious rate of answered pairs:', round(out['base_rate'], 3))
for c in CARDS:
    g, b = out['generators'][c], out['bootstrap'][c]
    pr = lambda x: '  -  ' if x is None else f'{x:5.1%}'
    print(f"{c:7s} fires {g.get('fires',0):5d} prec {pr(g['precision'])} unique {g.get('unique',0):4d} uprec {pr(g['unique_precision'])}"
          f" | bootstrap fires {b.get('fires',0):4d} wrong {pr(b['precision'])}")
