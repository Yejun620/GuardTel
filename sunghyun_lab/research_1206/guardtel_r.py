"""GuardTel-R: the witness rules as independent "rule cards", applicable to ANY generator's output tables.

Every rule is recorded separately per (model, question) as a flag, so policies are pure functions of
flags and can be compared without re-reading tables. Reads generated tables only; never truth.

Rule cards (id: trigger -> action; source of every number)
  R-STAB   batch instability: 2 x std over batches > allowed error            -> hide   [error definition]
  R-SVC0   a usual service (tier A / documented) never generated                 -> hide   [public port lists]
  R-ROWS   asked rows break physics more than the model's own rate (2-sigma)
           or over 50%; optional minimum broken-row count                      -> hide   [physics, model output]
  R-UDP    model's UDP flows unrealistic (>25% over 1,500 B), size question, scope mostly UDP -> hide [MTU]
  R-F      documented service/category under 0.1% of generated rows           -> hide   [dataset description]
  R-TCP    no-reply TCP clearly above the model's own rate                       -> warn   [TCP handshake]
  R-UDPB   median UDP flow over 4 KB in the asked rows                           -> warn   [traffic practice]
  R-SVCB   a common (tier B) service never generated                             -> warn   [port lists]
  R-BARE   a usual service barely generated (< 0.1%)                             -> warn   [port lists]
Across witnesses (K9): <3 estimates -> hide; spread beyond tolerance -> hide; median 0 -> 0;
2+ own-check hides -> hide; else not confirmed.
"""
import math
import statistics

import pandas as pd

import harness as H

W = H.W


class FlagModel(W.Model):
    def flags(self, ir):
        per = [W.measure(b[W.mask(b, ir['filters'])], b, ir['measure'], W.ARCHIVE / len(b)) for b in self.main]
        d = [v for v in per if v is not None]
        est = statistics.fmean(d) if d else None
        spread = None
        if d:
            sd = statistics.stdev(d) if len(d) > 1 else 0.0
            spread = sd / W.tolerance(est, ir)
        m = W.mask(self.pooled, ir['filters'])
        rows = self.pooled[m]
        n = int(m.sum())
        names = W.named(ir, W.NAMED_FIELDS)
        unseen = any(v not in self.vocab[c] for c, v in names)
        tier = W.named_tier(ir)
        ports = [v for _, v in W.named(ir, ('L4_DST_PORT',))]
        broken = W.hard_broken(rows) if n else []
        bn = int(sum(broken)) if n else 0
        hard = bn / n if n else 0.0
        scope = self.pooled[W.mask(self.pooled, [x for x in ir['filters'] if x['field'] in W.SCOPE_FIELDS])]
        meas = ir['measure']
        about_size = any(x['field'] in W.SIZE_FIELDS for x in ir['filters']) or \
            (meas.get('field') or '') in W.SIZE_FIELDS or (meas['op'] == 'share' and meas.get('of') == 'bytes')
        udp_scope = float((scope.PROTOCOL == 17).mean()) if len(scope) else 0.0
        f_rule = False
        for x in ir['filters']:
            if x['op'] not in ('eq', 'in'):
                continue
            vals = x['value'] if x['op'] == 'in' else [x['value']]
            if x['field'] == 'L4_DST_PORT':
                doc = [v for v in vals if v in W.DOC_PORTS]
                f_rule |= bool(doc and sum(self.port_share.get(v, 0.0) for v in doc) < W.BARELY)
            if x['field'] == 'DST_CATEGORY':
                doc = [v for v in vals if v in W.DOC_CATEGORIES]
                f_rule |= bool(doc and sum(self.cat_share.get(v, 0.0) for v in doc) < W.BARELY)
        tcp = scope[scope.PROTOCOL == 6]
        noreply = float((tcp.OUT_PKTS == 0).mean()) if len(tcp) else 0.0
        udp = rows[rows.PROTOCOL == 17]
        return {
            'estimate': est, 'spread': spread, 'n': n,
            'R-STAB': spread is None or spread > W.SPREAD_MAX,
            'R-SVC0': bool(unseen and tier == 'A'),
            'rows_broken': bn, 'rows_rel': bool(n and (hard > 0.5 or W.clearly_more(hard, self.p0_hard, n))),
            'R-UDP': bool(self.udp_unreal and about_size and udp_scope > 0.5),
            'R-F': f_rule,
            'R-TCP': bool(len(tcp) and W.clearly_more(noreply, self.p0_noreply, len(tcp))),
            'R-UDPB': bool(len(udp) >= 20 and udp.TOTAL_BYTES.median() > 4096),
            'R-SVCB': bool(unseen and tier == 'B'),
            'R-BARE': bool(tier == 'A' and ports and not unseen and sum(self.profile.get(p, 0.0) for p in ports) < 0.001),
        }


BASE = {'min_broken': 1, 'warn_as_hide': False, 'veto_before_zero': False, 'zero_needs_no_svc0': False,
        'rules_off': ()}


def k8(fl, cfg=BASE):
    """Single-model decision from flags. Same order as the frozen engine when cfg == BASE."""
    off = set(cfg['rules_off'])
    if fl['estimate'] is None:
        return 'abstain', 'no answer'
    if 'R-STAB' not in off and fl['R-STAB']:
        return 'abstain', 'R-STAB'
    if 'R-SVC0' not in off and fl['R-SVC0']:
        return 'abstain', 'R-SVC0'
    if 'R-ROWS' not in off and fl['rows_rel'] and fl['rows_broken'] >= cfg['min_broken']:
        return 'abstain', 'R-ROWS'
    if 'R-UDP' not in off and fl['R-UDP']:
        return 'abstain', 'R-UDP'
    if 'R-F' not in off and fl['R-F']:
        return 'abstain', 'R-F'
    if fl['n'] == 0:
        return 'zero', 'none generated'
    warns = [r for r in ('R-TCP', 'R-UDPB', 'R-SVCB', 'R-BARE') if r not in off and fl[r]]
    if warns:
        return ('abstain' if cfg['warn_as_hide'] else 'warn'), warns[0]
    return 'answer', ''


def k9(fls, ir, cfg=BASE):
    """Witness decision over per-model flags. Returns (verdict, reason, value)."""
    dec = [k8(f, cfg) for f in fls]
    ests = [f['estimate'] for f in fls if f['estimate'] is not None]
    if len(ests) < 3:
        return 'hidden', 'few_models', None
    med = statistics.median(ests)
    tol = W.tolerance(med, ir)
    if any(abs(e - med) > tol for e in ests):
        return 'hidden', 'disagree', med
    vetoes = sum(1 for f, (v, _) in zip(fls, dec) if f['estimate'] is not None and v == 'abstain')
    if cfg['veto_before_zero'] and vetoes >= 2:
        return 'hidden', 'own_checks', med
    if med == 0:
        if cfg['zero_needs_no_svc0'] and any(f['R-SVC0'] or f['R-F'] for f in fls):
            return 'hidden', 'zero_but_usual_service_missing', med
        return 'zero', 'zero', 0.0
    if vetoes >= 2:
        return 'hidden', 'own_checks', med
    return 'not_confirmed', 'not_confirmed', med
