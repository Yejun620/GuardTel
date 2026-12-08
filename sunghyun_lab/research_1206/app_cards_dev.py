"""Question-level precision of candidate app-shape cards on DEVELOPMENT rounds (6, 7, 9; truth allowed there).
A card fires when the asked rows break the app rule more than the model's own rate (2 sigma) or over 50%,
with at least 3 broken rows (same form as R-ROWS). Reports fires, precision, fires no v2 card made, bootstrap fires."""
import json, pickle, sys
from collections import defaultdict
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harness as H  # noqa: E402
import guardtel_r as R  # noqa: E402
W = R.W
F = pickle.load(open(H.PRIVATE / 'flags_dev.pkl', 'rb'))
T = json.loads((H.PRIVATE / 'truth.json').read_text())
qs = F['questions']; keys = [q['set'] + ':' + q['id'] for q in qs]
GEN = H.available()
V2 = ['R-STAB', 'R-SVC0', 'R-ROWS', 'R-UDP', 'R-F', 'R-TCP', 'R-UDPB']

def app_rules(x):
    p, tcp, udp = x.L4_DST_PORT, x.PROTOCOL == 6, x.PROTOCOL == 17
    with np.errstate(divide='ignore', invalid='ignore'):
        bi, bo = x.IN_BYTES / x.IN_PKTS, x.OUT_BYTES / x.OUT_PKTS
    big = (x.IN_BYTES + x.OUT_BYTES) > 20000
    r = {'A-HDR-UDP': (udp & (((x.IN_PKTS > 0) & (bi < 28)) | ((x.OUT_PKTS > 0) & (bo < 28)))).to_numpy(),
         'A-SEND': (p.isin([25, 465, 587]) & tcp & big & (x.OUT_BYTES > x.IN_BYTES)).to_numpy(),
         'A-FETCH': (p.isin([110, 995, 143, 993, 80, 443, 8080]) & tcp & big & (x.IN_BYTES > x.OUT_BYTES)).to_numpy()}
    r['A-APP (HDR-UDP or SEND)'] = r['A-HDR-UDP'] | r['A-SEND']
    return r

def v2_fired(fl):
    return [c for c in V2 if (fl['rows_rel'] and fl['rows_broken'] >= 3 if c == 'R-ROWS' else bool(fl[c]))]

acc = defaultdict(lambda: defaultdict(int))
base = [0, 0]
for name, g in F['gens'].items():
    fam, main, extra = GEN[name]
    pooled = W.add_derived(__import__('pandas').concat(main, ignore_index=True))
    rules = app_rules(pooled)
    scope = 'bootstrap' if g['family'] == 'bootstrap' else 'generators'
    for i, fl in enumerate(g['flags']):
        if fl['estimate'] is None:
            continue
        s = H.serious_contract(fl['estimate'], T[keys[i]], qs[i]['ir']) or 0
        if scope == 'generators':
            base[0] += 1; base[1] += s
        m = W.mask(pooled, qs[i]['ir']['filters']); n = int(m.sum())
        if not n:
            continue
        old = v2_fired(fl)
        for c, b in rules.items():
            nb = int(b[m].sum()); p0 = float(b.mean())
            if nb >= 3 and (nb / n > 0.5 or W.clearly_more(nb / n, p0, n)):
                a = acc[(scope, c)]; a['fires'] += 1; a['wrong'] += s
                if not old:
                    a['new'] += 1; a['new_wrong'] += s
print(f'base serious rate (learned generators, answered pairs): {base[1]/base[0]:.1%}')
out = {}
for (scope, c), a in sorted(acc.items()):
    pr = a['wrong'] / a['fires'] if a['fires'] else None
    npr = a['new_wrong'] / a['new'] if a['new'] else None
    out[f'{scope}|{c}'] = dict(a) | {'precision': pr, 'new_precision': npr}
    print(f"{scope:10s} {c:26s} fires {a['fires']:5d} precision {pr if pr is None else f'{pr:.1%}'}  "
          f"not hidden by v2 {a['new']:4d} (wrong {npr if npr is None else f'{npr:.1%}'})")
(H.PRIVATE / 'app' / 'app_cards_dev.json').write_text(json.dumps(out, indent=1))
