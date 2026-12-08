"""Offline aggregate profiles of per-service flow shape in real NetFlow data (never read at serving time).
Services by destination port (+ protocol). Output: /home/claude/private/app/profile_<name>.csv (aggregates only)."""
import subprocess, sys
import numpy as np, pandas as pd

SERVICES = {  # port: (name, transport, group)
    25: ('smtp', 6, 'mail'), 465: ('smtps', 6, 'mail'), 587: ('submission', 6, 'mail'), 110: ('pop3', 6, 'mail'),
    995: ('pop3s', 6, 'mail'), 143: ('imap', 6, 'mail'), 993: ('imaps', 6, 'mail'),
    80: ('http', 6, 'web'), 443: ('https', 6, 'web'), 8080: ('http-alt', 6, 'web'),
    53: ('dns', 17, 'infra'), 123: ('ntp', 17, 'infra'), 67: ('dhcp', 17, 'infra'), 161: ('snmp', 17, 'infra'),
    22: ('ssh', 6, 'remote'), 23: ('telnet', 6, 'remote'), 3389: ('rdp', 6, 'remote'),
    21: ('ftp', 6, 'file'), 20: ('ftp-data', 6, 'file'), 445: ('smb', 6, 'file'), 139: ('netbios', 6, 'file'),
    1883: ('mqtt', 6, 'iot'), 6881: ('bittorrent', 6, 'p2p'),
    27015: ('steam/source', 17, 'game'), 3074: ('xbox', 17, 'game'), 25565: ('minecraft', 6, 'game'),
}
COLS = ['L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS']

def profile(df, label=None):
    rows = []
    for port, (name, tr, grp) in SERVICES.items():
        for lab in ([None] if label is None else ['benign', 'attack']):
            m = (df.L4_DST_PORT == port) & (df.PROTOCOL == tr)
            if lab is not None:
                m &= (label == 0) if lab == 'benign' else (label == 1)
            x = df[m]
            if len(x) < 30:
                rows.append(dict(service=name, port=port, group=grp, label=lab or 'all', n=int(len(x))))
                continue
            tb, tp = x.IN_BYTES + x.OUT_BYTES, x.IN_PKTS + x.OUT_PKTS
            with np.errstate(divide='ignore', invalid='ignore'):
                bpi = (x.IN_BYTES / x.IN_PKTS).replace(np.inf, np.nan)
                bpo = (x.OUT_BYTES / x.OUT_PKTS).replace(np.inf, np.nan)
            rows.append(dict(service=name, port=port, group=grp, label=lab or 'all', n=int(len(x)),
                             share=len(x) / len(df),
                             bytes_p50=tb.median(), bytes_p01=tb.quantile(.01), bytes_p99=tb.quantile(.99),
                             pkts_p50=tp.median(), pkts_p99=tp.quantile(.99),
                             in_bpp_p50=bpi.median(), out_bpp_p50=bpo.median(),
                             dur_s_p50=x.FLOW_DURATION_MILLISECONDS.median() / 1000,
                             dur_s_p99=x.FLOW_DURATION_MILLISECONDS.quantile(.99) / 1000,
                             noreply=(x.OUT_PKTS == 0).mean(),
                             server_bigger=(x.OUT_BYTES > x.IN_BYTES).mean(),
                             tiny_le3pkts=(tp <= 3).mean()))
    return pd.DataFrame(rows)

def load(name):
    if name == 'unsw_v2':
        return pd.read_csv('/mnt/user-data/uploads/f1840816-pilot_selected.csv', usecols=COLS), None
    if name == 'unsw_v3':
        d = pd.read_csv('/home/claude/private/v3raw/NF-UNSW-NB15-v3.csv', usecols=COLS + ['Label'])
        return d[COLS], d.Label
    if name == 'ton_v3':  # uniform 8% sample of the full file, streamed
        z = '/mnt/user-data/uploads/02934b58528a226b_NFV3DATA-A11964_A11964.zip'
        p = subprocess.Popen(['unzip', '-p', z, '02934b58528a226b_NFV3DATA-A11964_A11964/data/NF-ToN-IoT-v3.csv'],
                             stdout=subprocess.PIPE)
        parts = [c.sample(frac=0.08, random_state=i) for i, c in
                 enumerate(pd.read_csv(p.stdout, usecols=COLS + ['Label'], chunksize=2_000_000))]
        d = pd.concat(parts, ignore_index=True)
        return d[COLS], d.Label

if __name__ == '__main__':
    name = sys.argv[1]
    df, lab = load(name)
    out = profile(df, lab)
    out.insert(0, 'dataset', name)
    out.to_csv(f'/home/claude/private/app/profile_{name}.csv', index=False)
    print(name, len(df))
