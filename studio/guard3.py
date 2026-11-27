"""GuardTel-3 serving side: summary table ("cheat sheet"), warning signs and the 3-way decision.

Serving-only: reads the retained summary table (a JSON of noisy box totals) and generated batches.
It never reads raw flows or truth files. Rules: sunghyun_lab/guard3/RULES.md.
"""
import json
import math
import statistics
from pathlib import Path

from . import ports as P
from .engine import describe, evaluate

PROTO_GROUP = {6: 'TCP', 17: 'UDP', 1: 'ICMP'}
PROTO_GROUPS = ['TCP', 'UDP', 'ICMP', 'OTHER']
EDGES = [128, 1024, 8192, 65536]                  # IN_BYTES bucket edges
LAST_CLIP = 262_144                               # clip for the last bucket's byte sum (Revision 2)
FLOOR = {'count': 10.0, 'sum': 49368.737, 'mean': 10.0}
import random as _random
_RNG = _random.Random(0)
FIT_AGGS = {('count', None), ('sum', 'IN_BYTES'), ('mean', 'IN_BYTES')}


def proto_group(p):
    return PROTO_GROUP.get(int(p), 'OTHER')


def byte_bucket(b):
    for i, e in enumerate(EDGES):
        if b < e:
            return i
    return len(EDGES)


def bucket_clip(i):
    return EDGES[i] if i < len(EDGES) else LAST_CLIP


def tolerance(estimate, function):
    return max(0.5 * abs(estimate or 0.0), FLOOR[function])


# --------------------------------------------------------------------------- predicates on boxes
def _box_test(pred):
    """Return a function box -> bool if this condition is expressible on boxes, else None."""
    col, op, v = pred['column'], pred['operator'], pred['value']
    if col == 'PROTOCOL':
        if op in ('eq', 'ne') and int(v) in PROTO_GROUP:
            g = PROTO_GROUP[int(v)]
            return (lambda b: b[0] == g) if op == 'eq' else (lambda b: b[0] != g)
        return None
    if col == 'DST_CATEGORY' and op in ('eq', 'ne'):
        # Demo extension (not used by the graded workload): a category = its listed services + ranges.
        cs = {c for c in P.CLASS_LABELS if P.category_of(int(P.class_to_port(c, _RNG))) == v}
        return (lambda b: b[1] in cs) if op == 'eq' else (lambda b: b[1] not in cs)
    if col == 'L4_DST_PORT':
        if op in ('eq', 'ne') and P.port_class(v).isdigit():          # listed service only
            c = P.port_class(v)
            return (lambda b: b[1] == c) if op == 'eq' else (lambda b: b[1] != c)
        if op in ('in', 'not_in') and all(P.port_class(x).isdigit() for x in v):
            cs = {P.port_class(x) for x in v}
            return (lambda b: b[1] in cs) if op == 'in' else (lambda b: b[1] not in cs)
        return None
    if col == 'IN_BYTES':
        edge = {'lt': v, 'ge': v, 'le': v + 1, 'gt': v + 1}.get(op)
        if edge in EDGES:
            k = EDGES.index(edge) + 1                                   # buckets below the edge
            return (lambda b: b[2] < k) if op in ('lt', 'le') else (lambda b: b[2] >= k)
        return None
    return None


def fits(query):
    agg = query['aggregate']
    if (agg['function'], agg.get('column')) not in FIT_AGGS:
        return False
    return all(_box_test(p) is not None for p in query.get('predicates', []))


def relax(query):
    """Closest question the summary can answer: keep only conditions that fit."""
    agg = query['aggregate']
    if (agg['function'], agg.get('column')) not in FIT_AGGS:
        agg = {'function': 'count', 'column': None}
    keep = [p for p in query.get('predicates', []) if _box_test(p) is not None]
    return {'aggregate': dict(agg), 'predicates': keep}


class Summary:
    """The retained cheat sheet: noisy (count, sum IN_BYTES) per box."""

    def __init__(self, path):
        data = json.loads(Path(path).read_text())
        self.meta = data['meta']
        self.cells = {tuple(k.split('|')[:2]) + (int(k.split('|')[2]),): tuple(v)
                      for k, v in data['cells'].items()}

    def answer(self, query, with_noise=False):
        """Sum the (unclamped) noisy boxes; clamp only the final answer (Revision 2)."""
        tests = [_box_test(p) for p in query.get('predicates', [])]
        if any(t is None for t in tests):
            return (None, None) if with_noise else None
        n = s = var_n = var_s = 0.0
        ec, es = self.meta['epsilon_count'], self.meta['epsilon_sum']
        for box, (c, b) in self.cells.items():
            if all(t(box) for t in tests):
                n += c
                s += b
                var_n += 2 * (1 / ec) ** 2
                var_s += 2 * (bucket_clip(box[2]) / es) ** 2
        f = query['aggregate']['function']
        if f == 'count':
            out, sd = max(0.0, n), math.sqrt(var_n)
        elif f == 'sum':
            out, sd = max(0.0, s), math.sqrt(var_s)
        else:
            out = max(0.0, s) / n if n >= 1 else None
            sd = (math.sqrt(var_s) / n) if n >= 1 else None
        return (out, sd) if with_noise else out


# --------------------------------------------------------------------------- warning signs
def signals(studio, summary, query, seeds=(101, 102, 103, 104, 105), rows=4000):
    """Everything the decision may see. No raw data, no truth."""
    f = query['aggregate']['function']
    per = []
    for s in seeds:
        df = studio.batch(s, rows)
        est, n = evaluate(df, query, studio.archive_rows)
        per.append((est, n))
    defined = [e for e, _ in per if e is not None]
    est = statistics.fmean(defined) if defined else None
    std = statistics.stdev(defined) if len(defined) > 1 else None
    rows_avg = sum(n for _, n in per) / len(per)
    spread = (std or 0.0) / tolerance(est, f) if est is not None else math.inf

    fit = fits(query)
    summ, summ_sd = summary.answer(query, with_noise=True) if fit else (None, None)
    rq = relax(query)
    r_model = [evaluate(studio.batch(s, rows), rq, studio.archive_rows)[0] for s in seeds]
    r_model = [x for x in r_model if x is not None]
    r_model = statistics.fmean(r_model) if r_model else None
    r_summ, r_sd = summary.answer(rq, with_noise=True)
    rf = rq['aggregate']['function']
    if not rq['predicates'] or r_model is None or r_summ is None:
        gap = 0.0                                    # no local evidence (Revision 2)
    else:                                            # gap in units of tolerance, ignoring summary noise
        gap = abs(r_model - r_summ) / max(tolerance(r_summ, rf), 2.0 * (r_sd or 0.0))
    return {'function': f, 'estimate': est, 'std': std, 'rows': rows_avg, 'spread': spread,
            'conditions': len(query.get('predicates', [])), 'undefined': est is None,
            'fits': fit, 'summary_answer': summ, 'summary_sd': summ_sd, 'relaxed': rq, 'relaxed_model': r_model,
            'relaxed_summary': r_summ, 'anchor_gap': gap}


def risk(sig, lam):
    a = sig['anchor_gap']
    a = 10.0 if math.isinf(a) else a
    return sig['spread'] + lam * a


def direct_disagreement(sig, function=None):
    """R1: the exact question fits the cheat sheet and the model is off by more than both the
    serious-error tolerance and twice the cheat sheet's noise SD (rules: Version 2)."""
    if not sig.get('fits') or sig.get('summary_answer') is None or sig.get('estimate') is None:
        return False
    f = function or sig.get('function', 'count')
    gap = abs(sig['estimate'] - sig['summary_answer'])
    return gap > tolerance(sig['summary_answer'], f) and gap > 2.0 * (sig.get('summary_sd') or 0.0)


def decide(sig, params):
    """params = {'lambda': λ, 'threshold': t}. Returns decision, shown answer and reason."""
    def summary_or_abstain(why):
        if sig['fits'] and sig['summary_answer'] is not None:
            return {'decision': 'SUMMARY', 'answer': sig['summary_answer'],
                    'reason': why + ' The noise-protected summary covers this question, so its answer is shown.'}
        hint = describe(sig['relaxed']) if sig['relaxed']['predicates'] else None
        return {'decision': 'ABSTAIN', 'answer': None, 'suggestion': hint,
                'reason': why + ' The summary cannot answer this exact question.'}

    if sig['undefined']:
        return summary_or_abstain('The model cannot compute this (no matching rows for an average).')
    if params.get('direct_check') and direct_disagreement(sig):
        return {'decision': 'SUMMARY', 'answer': sig['summary_answer'], 'score': None, 'rule': 'R1',
                'reason': (f"The model says {sig['estimate']:,.0f} but the cheat sheet says "
                           f"{sig['summary_answer']:,.0f}, a gap far bigger than the cheat sheet's noise "
                           f"(±{sig['summary_sd'] or 0:,.0f}). The model likely has a blind spot here.")}
    r = risk(sig, params['lambda'])
    if r <= params['threshold']:
        return {'decision': 'ANSWER', 'answer': sig['estimate'], 'score': r,
                'reason': f"The fake tables agree with each other (risk {r:.2f})."}
    why = (f"The model looks biased in this region (summary gap {sig['anchor_gap']:.2f})."
           if params['lambda'] * min(sig['anchor_gap'], 10) > sig['spread'] else
           f"Batches disagree (spread {sig['spread']:.2f}).")
    out = summary_or_abstain(why)
    out['score'] = r
    return out
