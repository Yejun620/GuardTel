"""OFFLINE aggregate: how often real rows and each generator's rows break each physical sub-rule.
  python sunghyun_lab/research_1206/rule_compliance.py
"""
import json
import sys
from pathlib import Path
import pandas as pd
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harness as H  # noqa: E402
W = H.W


def subrules(r):
    pk = r.TOTAL_PKTS.clip(lower=1)
    bpp = r.TOTAL_BYTES / pk
    in_bpp = r.IN_BYTES / r.IN_PKTS.clip(lower=1)
    tcp, udp = r.PROTOCOL == 6, r.PROTOCOL == 17
    return {
        'bytes_without_packets': ((r.OUT_BYTES > 0) != (r.OUT_PKTS > 0)) | ((r.IN_BYTES > 0) != (r.IN_PKTS > 0)),
        'under_20B_per_packet': (r.TOTAL_PKTS > 0) & (bpp < 20),
        'over_1500B_per_packet': bpp > 1500,
        'dns_over_1232B': (r.L4_DST_PORT == 53) & (in_bpp > 1232),
        'ntp_over_100B': (r.L4_DST_PORT == 123) & (bpp > 100),
        'tcp_service_on_udp': r.L4_DST_PORT.isin([22, 25, 143, 993, 445, 3389, 21]) & udp,
        'udp_service_on_tcp': r.L4_DST_PORT.isin([123, 161, 514, 5353, 1900]) & tcp,
        'tcp_no_reply': tcp & (r.OUT_PKTS == 0),
        'udp_flow_over_1500B': udp & (r.TOTAL_BYTES > 1500),
        'any_hard': pd.Series(W.hard_broken(r), index=r.index),
    }


def rates(df):
    s = subrules(df)
    den = {'dns_over_1232B': (df.L4_DST_PORT == 53).sum(), 'ntp_over_100B': (df.L4_DST_PORT == 123).sum(),
           'tcp_no_reply': (df.PROTOCOL == 6).sum(), 'udp_flow_over_1500B': (df.PROTOCOL == 17).sum()}
    return {k: {'all_rows': float(v.mean()), 'in_scope': (float(v.sum() / den[k]) if k in den and den[k] else None)}
            for k, v in s.items()}


def main():
    out = {'real_pilot': rates(H.pilot())}
    for name, (fam, main, extra) in H.available().items():
        df = W.add_derived(pd.concat(main, ignore_index=True))
        out[name] = rates(df)
    (H.PRIVATE / 'rule_compliance.json').write_text(json.dumps(out, indent=1))
    keys = list(out['real_pilot'])
    print(f"{'rule':24s}" + ''.join(f'{n[:11]:>12s}' for n in out))
    for k in keys:
        print(f'{k:24s}' + ''.join(f"{out[n][k]['all_rows']:12.4f}" for n in out))


if __name__ == '__main__':
    main()
