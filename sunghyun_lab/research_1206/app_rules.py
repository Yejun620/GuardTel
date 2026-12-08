"""Candidate app-shape row rules (Gate 2) and their break rates on real rows (3 datasets, aggregates only)
and on generated rows (UNSW-v2 pilot generators and ToN time generators)."""
import sys
import numpy as np, pandas as pd
sys.path.insert(0, '/home/claude/yejun620/guardtel/sunghyun_lab/research_1206')
from app_profile import load, COLS

FETCH = {110, 995, 143, 993, 80, 443, 8080}   # client downloads: server should send more
SEND = {25, 465, 587}                         # client uploads mail: client should send more

def rules(x):
    p, tcp, udp = x.L4_DST_PORT, x.PROTOCOL == 6, x.PROTOCOL == 17
    with np.errstate(divide='ignore', invalid='ignore'):
        bi = x.IN_BYTES / x.IN_PKTS
        bo = x.OUT_BYTES / x.OUT_PKTS
    small = lambda lim: ((x.IN_PKTS > 0) & (bi < lim)) | ((x.OUT_PKTS > 0) & (bo < lim))
    big = (x.IN_BYTES + x.OUT_BYTES) > 20000
    return {
        'A-HDR-TCP: TCP packet under 40 B (IP+TCP headers)': tcp & small(40),
        'A-HDR-UDP: UDP packet under 28 B (IP+UDP headers)': udp & small(28),
        'A-NTP: NTP packet outside 76-200 B (48 B payload + 28)': (p == 123) & udp & (
            ((x.IN_PKTS > 0) & ((bi < 76) | (bi > 200))) | ((x.OUT_PKTS > 0) & ((bo < 76) | (bo > 200)))),
        'A-FETCH: web/mail-read flow over 20 KB where client sent more': p.isin(FETCH) & tcp & big & (x.IN_BYTES > x.OUT_BYTES),
        'A-SEND: SMTP flow over 20 KB where server sent more': p.isin(SEND) & tcp & big & (x.OUT_BYTES > x.IN_BYTES),
        'A-DNS-PKT: DNS packet over 1,232 B': (p == 53) & ((bi > 1232) | (bo > 1232)),
    }

def scope(x):
    p = x.L4_DST_PORT
    return {'A-HDR-TCP': x.PROTOCOL == 6, 'A-HDR-UDP': x.PROTOCOL == 17, 'A-NTP': (p == 123) & (x.PROTOCOL == 17),
            'A-FETCH': p.isin(FETCH) & (x.PROTOCOL == 6) & ((x.IN_BYTES + x.OUT_BYTES) > 20000),
            'A-SEND': p.isin(SEND) & (x.PROTOCOL == 6) & ((x.IN_BYTES + x.OUT_BYTES) > 20000),
            'A-DNS-PKT': p == 53}

def rates(x):
    r, s = rules(x), scope(x)
    out = {}
    for k, v in r.items():
        key = k.split(':')[0]
        n = int(s[key].sum())
        out[key] = (int(v.sum()), n)
    return out

if __name__ == '__main__':
    res = {}
    for name in ['unsw_v2', 'unsw_v3', 'ton_v3']:
        df, lab = load(name)
        res[f'real {name}'] = rates(df)
        if lab is not None:
            res[f'real {name} benign'] = rates(df[lab == 0])
    import harness as H
    for g, (fam, main, extra) in H.available().items():
        if g.endswith(('_s43', '_s44')):
            continue
        res[f'gen {g}'] = rates(pd.concat(main)[COLS])
    for f in ['prvtel', 'prvtel_oh', 'copula', 'tvae', 'ctgan', 'indep', 'bootstrap']:
        res[f'gen ToN {f}_s42'] = rates(pd.read_csv(f'/home/claude/private/time/gen/{f}_s42.csv')[COLS])
    rows = []
    for src, d in res.items():
        rows.append({'source': src, **{k: (f'{100*v[0]/v[1]:.2f}% ({v[0]}/{v[1]})' if v[1] else '-') for k, v in d.items()}})
    t = pd.DataFrame(rows)
    t.to_csv('/home/claude/private/app/rule_rates.csv', index=False)
    pd.set_option('display.width', 300); pd.set_option('display.max_colwidth', 40)
    print(t.to_string(index=False))
