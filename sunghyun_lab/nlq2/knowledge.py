"""Knowledge anchor: what GuardTel knows about networks WITHOUT any original data.

Three parts, all written from general networking knowledge and standards, never from our data:
  1. TIERS   how likely a service is to exist in an ordinary network (A almost always, B common, C special)
  2. RULES   protocol facts a real flow must (or usually does) follow; each rule is 'abstain' or 'warn'
  3. HINTS   optional facts an operator types in ("we run FTP", "we use jumbo frames"); off by default

GuardTel reads PrvTel output, checks it against these, and decides. No raw data, no Anchor table.
"""
import numpy as np

# ------------------------------------------------------------------ 1. tiers
TIER_PORTS = {
    'A': {53: 'DNS', 80: 'HTTP', 443: 'HTTPS', 123: 'NTP'},
    'B': {22: 'SSH', 25: 'SMTP', 143: 'IMAP', 993: 'IMAPS', 389: 'LDAP', 88: 'Kerberos', 445: 'SMB',
          3389: 'RDP', 161: 'SNMP', 514: 'Syslog', 137: 'NetBIOS', 138: 'NetBIOS', 139: 'NetBIOS',
          5353: 'mDNS', 1900: 'SSDP'},
    'C': {20: 'FTP', 21: 'FTP', 23: 'Telnet', 110: 'POP3', 3306: 'MySQL', 6881: 'BitTorrent',
          5190: 'AIM/ICQ', 5060: 'SIP', 111: 'SunRPC', 69: 'TFTP', 6667: 'IRC'},
}
TIER_CATEGORIES = {'Web': 'A', 'Email': 'A', 'Name & network infrastructure': 'A',
                   'Remote access & management': 'B'}
DEFAULT_HINTS = {'services_present': [], 'services_absent': [], 'jumbo_frames': False}


def port_tier(port, hints=DEFAULT_HINTS):
    if port in hints.get('services_present', []):
        return 'A'
    if port in hints.get('services_absent', []):
        return 'C'
    for t, ports in TIER_PORTS.items():
        if port in ports:
            return t
    return 'C'


def named_tier(ir, hints=DEFAULT_HINTS):
    """Highest tier among the services / categories a question names (A > B > C), or None."""
    tiers = []
    for x in ir['filters']:
        if x['op'] not in ('eq', 'in'):
            continue
        vals = x['value'] if x['op'] == 'in' else [x['value']]
        if x['field'] == 'L4_DST_PORT':
            tiers += [port_tier(v, hints) for v in vals]
        elif x['field'] == 'DST_CATEGORY':
            tiers += [TIER_CATEGORIES.get(v, 'C') for v in vals]
    return min(tiers) if tiers else None          # 'A' < 'B' < 'C'


# ------------------------------------------------------------------ 2. protocol rules (row level)
def rule_violations(rows, hints=DEFAULT_HINTS):
    """Boolean arrays, one per rule, over the given model rows."""
    mtu = 9000 if hints.get('jumbo_frames') else 1500
    pk = rows.TOTAL_PKTS.clip(lower=1)
    bpp = rows.TOTAL_BYTES / pk
    in_bpp = rows.IN_BYTES / rows.IN_PKTS.clip(lower=1)
    return {
        'R1_bytes_need_packets': (((rows.OUT_BYTES > 0) != (rows.OUT_PKTS > 0)) |
                                  ((rows.IN_BYTES > 0) != (rows.IN_PKTS > 0))).to_numpy(),
        'R2_min_20B_per_packet': ((rows.TOTAL_PKTS > 0) & (bpp < 20)).to_numpy(),
        'R3_max_mtu_per_packet': (bpp > mtu).to_numpy(),
        'R4_tcp_gets_reply': ((rows.PROTOCOL == 6) & (rows.OUT_PKTS == 0)).to_numpy(),
        'R5_dns_small': ((rows.L4_DST_PORT == 53) & (in_bpp > 1232)).to_numpy(),
        'R6_ntp_small': ((rows.L4_DST_PORT == 123) & (bpp > 100)).to_numpy(),
        'R7_port_protocol': (((rows.L4_DST_PORT.isin([22, 25, 143, 993, 445, 3389, 21])) & (rows.PROTOCOL == 17)) |
                             ((rows.L4_DST_PORT.isin([123, 161, 514, 5353, 1900])) & (rows.PROTOCOL == 6))).to_numpy(),
    }


RULE_MODE = {'R1_bytes_need_packets': 'abstain', 'R2_min_20B_per_packet': 'abstain',
             'R3_max_mtu_per_packet': 'abstain', 'R4_tcp_gets_reply': 'warn', 'R5_dns_small': 'abstain',
             'R6_ntp_small': 'abstain', 'R7_port_protocol': 'abstain', 'R8_udp_mostly_small': 'warn'}


def check(rows, hints=DEFAULT_HINTS):
    """Share of matching model rows breaking 'abstain' rules and 'warn' rules, plus R8 (a table-level rule)."""
    if len(rows) == 0:
        return {'hard': 0.0, 'warn': 0.0, 'broken': []}
    v = rule_violations(rows, hints)
    hard = np.zeros(len(rows), bool)
    warn = np.zeros(len(rows), bool)
    broken = []
    for name, arr in v.items():
        if arr.mean() > 0.05:
            broken.append(name)
        if RULE_MODE[name] == 'abstain':
            hard |= arr
        else:
            warn |= arr
    out = {'hard': float(hard.mean()), 'warn': float(warn.mean()), 'broken': broken}
    udp = rows[rows.PROTOCOL == 17]
    if len(udp) >= 20 and udp.TOTAL_BYTES.median() > 4096:      # R8: UDP flows are mostly small
        out['warn'] = max(out['warn'], 1.0)
        out['broken'].append('R8_udp_mostly_small')
    return out


# ------------------------------------------------------------------ automatic hints (no typing)
def model_vocabulary(artifact_dir):
    """① Ports the PrvTel model file lists (every port seen in training, source or destination). No counts."""
    import json
    from pathlib import Path
    m = json.loads((Path(artifact_dir) / 'PORT_dim10_trees100_idx_map.json').read_text())
    return {int(v) for v in m.values()}


def model_profile(model_rows, min_share=0.001):
    """② The model's own picture of the network: share of model rows per destination port.
    Trusted only for what the model produces in bulk; it cannot reveal its own blind spots."""
    share = model_rows.L4_DST_PORT.value_counts(normalize=True)
    return {int(p): float(s) for p, s in share.items() if s >= min_share}


# ③ Operator hints written ONLY from public UNSW-NB15 documentation (not from our data):
#    Bro/Zeek logs released for ssh, http and smtp; FTP- and HTTP-specific features (is_ftp_login,
#    ct_ftp_cmd, ct_flw_http_mthd); service field values http, ftp, ftp-data, ssh, dns, smtp.
HINTS_UNSW_DOCS = {'services_present': [80, 20, 21, 22, 25, 53], 'services_absent': [], 'jumbo_frames': False}
