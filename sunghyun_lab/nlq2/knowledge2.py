"""Knowledge anchor v2: finer and more rules, still WITHOUT any original data.

Adds to knowledge.py (which stays unchanged):
  finer   R2b  minimum bytes per packet by protocol (TCP 40 = IP 20 + TCP 20, UDP 28 = IP 20 + UDP 8, ICMP 28)
          R4b  TCP with no reply in MOST flows of the asked scope -> abstain (R4 alone stays a warning)
  new     R9   protocol number unassigned by IANA (143-252) or reserved (253-255)    -> abstain
          R10  ICMP rows with a source port (ICMP has no ports)                       -> warn
          R11  TCP/UDP client source ports mostly below 1024 (clients use ephemeral)  -> warn
          R12  web / ftp-data mostly uploading (request bigger than reply)            -> warn
  answer stability (from the model's own rows only)
          C1   concentration: the top 1% of matching rows carry most of the summed column  -> warn
          C2   boundary sensitivity: moving a numeric threshold by +-10% changes the count a lot -> warn
          C3   share: the denominator (whole table) is also checked against the hard rules
Numbers marked TUNE are chosen once on dev questions, then frozen.
"""
import numpy as np

from knowledge import RULE_MODE, check as check_v1, rule_violations

MIN_BPP = {6: 40, 17: 28, 1: 28}
WEB_DOWNLOAD_PORTS = [80, 443, 8080, 20]
NUMERIC = ('IN_BYTES', 'OUT_BYTES', 'TOTAL_BYTES', 'IN_PKTS', 'OUT_PKTS', 'TOTAL_PKTS')
CATEGORICAL = ('L4_DST_PORT', 'L4_SRC_PORT', 'PROTOCOL', 'DST_CATEGORY', 'DST_SERVICE')


def hard_v2(rows):
    """Per-row hard violations: v1 hard rules + R2b + R9."""
    if len(rows) == 0:
        return np.zeros(0, bool)
    v = rule_violations(rows)
    hard = np.zeros(len(rows), bool)
    for name, arr in v.items():
        if RULE_MODE[name] == 'abstain':
            hard |= arr
    pk = rows.TOTAL_PKTS.clip(lower=1)
    bpp = rows.TOTAL_BYTES / pk
    need = rows.PROTOCOL.map(MIN_BPP).fillna(20)
    hard |= ((rows.TOTAL_PKTS > 0) & (bpp < need)).to_numpy()                       # R2b
    hard |= (rows.PROTOCOL >= 143).to_numpy()                                         # R9
    return hard


def scope_filters(ir):
    return [x for x in ir['filters'] if x['field'] in CATEGORICAL]


def concentration(rows, field):
    """C1: share of the column total carried by the top 1% of rows."""
    if field is None or len(rows) < 50:
        return 0.0
    x = np.sort(rows[field].to_numpy(dtype=float))[::-1]
    tot = x.sum()
    if tot <= 0:
        return 0.0
    k = max(1, int(np.ceil(0.01 * len(x))))
    return float(x[:k].sum() / tot)


def boundary(rows_scope, ir, mask_fn):
    """C2: largest relative change of the matching count when a numeric threshold moves by +-10%."""
    worst = 0.0
    base = int(mask_fn(rows_scope, ir['filters']).sum())
    for i, x in enumerate(ir['filters']):
        if x['field'] not in NUMERIC or x['op'] not in ('gt', 'ge', 'lt', 'le') or not x['value']:
            continue
        for fac in (0.9, 1.1):
            fs = [dict(y) for y in ir['filters']]
            fs[i]['value'] = x['value'] * fac
            n = int(mask_fn(rows_scope, fs).sum())
            worst = max(worst, abs(n - base) / max(base, 10))
    return worst


def measured_field(ir):
    m = ir['measure']
    if m['op'] in ('sum', 'mean'):
        return m['field']
    if m['op'] == 'share' and m.get('of') == 'bytes':
        return 'TOTAL_BYTES'
    return None


def check_v2(pooled, ir, mask_fn):
    """Everything GuardTel v2 measures about one question, from model rows only."""
    match = pooled[mask_fn(pooled, ir['filters'])]
    scope = pooled[mask_fn(pooled, scope_filters(ir))]
    v1 = check_v1(match)
    out = {'hard_v1': v1['hard'], 'warn_v1': v1['warn']}
    out['hard'] = float(hard_v2(match).mean()) if len(match) else 0.0
    # R4b on the scope (a 'no reply' question selects no-reply rows by design, so judge the scope instead)
    tcp = scope[scope.PROTOCOL == 6]
    out['tcp_noreply'] = float((tcp.OUT_PKTS == 0).mean()) if len(tcp) >= 20 else 0.0
    # R10
    icmp = match[match.PROTOCOL == 1]
    out['icmp_port'] = float((icmp.L4_SRC_PORT != 0).mean()) if len(icmp) >= 20 else 0.0
    # R11
    tu = scope[scope.PROTOCOL.isin([6, 17]) & ~scope.L4_DST_PORT.isin([53, 123])]
    out['low_src'] = float((tu.L4_SRC_PORT < 1024).mean()) if len(tu) >= 20 else 0.0
    # R12
    web = scope[scope.L4_DST_PORT.isin(WEB_DOWNLOAD_PORTS) & (scope.TOTAL_BYTES > 0)]
    out['upload'] = float((web.IN_BYTES > web.OUT_BYTES).mean()) if len(web) >= 20 else 0.0
    # C1, C2
    out['conc'] = concentration(match, measured_field(ir))
    out['boundary'] = boundary(scope, ir, mask_fn)
    # C3
    out['denominator_hard'] = float(hard_v2(pooled).mean()) if ir['measure']['op'] == 'share' else 0.0
    return out


DEFAULT_PARAMS = {   # TUNE on dev, then frozen
    'th_hard': 0.02,          # same as round 1 (frozen there)
    'tcp_noreply': 0.5,       # R4b
    'warn_share': 0.05,       # R10-R12 warn when more than this share of rows breaks them (as v1 warn rules)
    'low_src': 0.5,           # R11
    'upload': 0.7,            # R12
    'conc': 0.5,              # C1
    'boundary': 0.5,          # C2
}


def judge_v2(k, p):
    """('abstain' | 'warn' | 'ok', reasons) from the v2 measurements and parameters."""
    reasons = []
    if k['hard'] > p['th_hard']:
        reasons.append('hard rules (R1-R3, R2b, R5-R7, R9)')
    if k['tcp_noreply'] > p['tcp_noreply']:
        reasons.append('R4b most TCP flows get no reply')
    if k['denominator_hard'] > p['th_hard']:
        reasons.append('C3 share denominator breaks hard rules')
    if reasons:
        return 'abstain', reasons
    if k['warn_v1'] > p['warn_share']:
        reasons.append('R4/R8')
    if k['icmp_port'] > p['warn_share']:
        reasons.append('R10 ICMP with ports')
    if k['low_src'] > p['low_src']:
        reasons.append('R11 low client ports')
    if k['upload'] > p['upload']:
        reasons.append('R12 web mostly uploading')
    if k['conc'] > p['conc']:
        reasons.append('C1 a few rows carry the answer')
    if k['boundary'] > p['boundary']:
        reasons.append('C2 answer sits on a threshold edge')
    return ('warn' if reasons else 'ok'), reasons
