"""GuardTel witness engine: judge PrvTel answers WITHOUT the original data (Sunghyun, rounds 7-9).

One file, usable three ways:
  python -m app.witness_engine                      # interactive terminal demo (English questions)
  python -m app.witness_engine "how many dns flows"  # one question
  python -m app.witness_engine --report             # how the verdicts did in testing (aggregates only)

  from app.witness_engine import WitnessEngine      # inside the chat worker
  WitnessEngine().ask_chat(query)                   # chat query (app/chat/plan.py format)

What it reads (PrvTel OUTPUT only; no raw data, no truth, no Anchor/summary table):
  our 20k model    artifacts/witness_v1/old20k_batches.npz           10 batches x 4,000 rows
  100k seed 42     artifacts/serving/final_demo_v1/generated_pools.npz  first 4,000 rows of pools 0-9
  100k seed 43     artifacts/serving/final_demo_v1/seed43.csv          one 20,000-row draw, 5 x 4,000
  100k seed 44     artifacts/serving/final_demo_v1/seed44.csv          one 20,000-row draw, 5 x 4,000
Each model answers on 5 batches (20 batches per question); 5 more batches only feed "never generated".

How it decides (every threshold from network standards, the error definition, or the models' own output):
  Per model ("K8"): hide if its batches wobble (2 x std > allowed error), if a usual service (DNS, HTTP,
  HTTPS, NTP, and services the public UNSW-NB15 description lists) is never generated, if the asked rows
  break physics clearly more than the model's own average, if its UDP sizes are unrealistic and the
  question is about UDP sizes (rule U), or if a documented service is barely generated (rule F).
  Across models ("K9"): fewer than 3 defined estimates -> hide; any available estimate farther from
  their median than the allowed error -> hide; median 0 -> return 0; otherwise apply the own-check
  veto or report NOT CONFIRMED. Median 0 does not require four exact zeros and is not proof of truth.
Historical round9 (20k pilot, graded once): 280 questions generated; 255 enter the saved evaluation.
  165 research-shown values include 13 unconfirmed non-zero warnings: 16/165 serious errors (9.7%).
  Research-shown coverage is 165/255 (64.7%), or 165/280 (58.9%) including all generated questions.
  Chat withholds the 13 unconfirmed non-zero values. These are not newly graded chat/100k metrics.
The historical error limit is max(50% of the ESTIMATE, the aggregate floor), not the team's
truth-relative error definition. Decision-time tolerance also uses a model estimate, without truth.
Non-private research prototype: no privacy guarantee is claimed; not a reproduction of PrvTel paper numbers.
"""
import json
import hashlib
import math
import statistics
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT, ROOT / 'src'):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

ENGINE_ID = 'witness'
VERSION = 'witness-k9-v1'
PRESENTATION_VERSION = 'witness-integration-v1'
COLS = ['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
        'FLOW_DURATION_MILLISECONDS']
ROWS, ARCHIVE, NBATCH = 4000, 20000, 5   # answers are per 20,000 flows (the pilot's size), as tested
FLOOR = {'count': 10.0, 'sum_bytes': 49368.737, 'sum_pkts': 10.0, 'stat_bytes': 10.0, 'stat_pkts': 1.0,
         'share': 0.005}
SPREAD_MAX, Z, UDP_BIG_SHARE, BARELY = 0.5, 2.0, 0.25, 0.001

# ------------------------------------------------------------------ network knowledge (no data)
TIER_PORTS = {
    'A': {53, 80, 443, 123},
    'B': {22, 25, 143, 993, 389, 88, 445, 3389, 161, 514, 137, 138, 139, 5353, 1900},
}
TIER_CATEGORIES = {'Web': 'A', 'Email': 'A', 'Name & network infrastructure': 'A',
                   'Remote access & management': 'B'}
DOC_PORTS = [20, 21, 80, 25, 22, 53]          # public UNSW-NB15 description: http, ftp, ssh, smtp, dns
DOC_CATEGORIES = ['File transfer & sharing', 'Web', 'Email', 'Remote access & management',
                  'Name & network infrastructure']
SIZE_FIELDS = ('IN_BYTES', 'OUT_BYTES', 'TOTAL_BYTES', 'IN_PKTS', 'OUT_PKTS', 'TOTAL_PKTS')
SCOPE_FIELDS = ('L4_DST_PORT', 'PROTOCOL', 'DST_CATEGORY')
NAMED_FIELDS = ('L4_DST_PORT', 'L4_SRC_PORT', 'PROTOCOL', 'DST_CATEGORY')
CMP = {'eq': np.equal, 'ne': np.not_equal, 'gt': np.greater, 'ge': np.greater_equal,
       'lt': np.less, 'le': np.less_equal}

# Historical aggregates only; these must never be used to change an online verdict.
# Original graded_round9.json and the frozen decision functions remain unchanged.
HISTORICAL_EVALUATION = {
    'source_commit': 'c011dcb', 'round': 9, 'archive_rows': 20000,
    'questions_generated': 280, 'questions_evaluated': 255,
    'research_shown_including_unconfirmed': 165, 'research_serious_errors': 16,
    'research_shown_risk': 16 / 165,
    'research_shown_coverage_evaluated': 165 / 255,
    'research_shown_coverage_generated': 165 / 280,
    'zero_group': 152, 'zero_group_serious_errors': 8,
    'unconfirmed_group': 13, 'unconfirmed_serious_errors': 8,
    'chat_mapping': 'zero -> ANSWER; non-zero unconfirmed -> ABSTAIN',
    'error_limit': 'max(0.5 * abs(estimate), aggregate floor)',
    'new_chat_or_100k_evaluation': False,
}
EVIDENCE = {
    'zero': {'n': 152, 'serious_errors': 8, 'seriously_wrong': 8 / 152},
    'not_confirmed': {'n': 13, 'serious_errors': 8, 'seriously_wrong': 8 / 13},
    'disagree': {'n': 78, 'seriously_wrong': 0.74},
    'few_models': {'n': 7, 'seriously_wrong': 1.0},
    'own_checks': {'n': 5, 'seriously_wrong': 0.2},
    'shown': {'n': 165, 'serious_errors': 16, 'share_answered': 165 / 255,
              'seriously_wrong': 16 / 165, 'includes_unconfirmed': True},
    'one_model_alone': {'seriously_wrong': [0.30, 0.34]},
}
REASON_TEXT = {
    'few_models': ('Fewer than 3 model estimates are available.', '계산 가능한 모델 추정값이 3개보다 적어요.'),
    'disagree': ('The models disagree by more than the allowed error.', '모델끼리 허용 오차보다 크게 엇갈려요.'),
    'own_checks': ('The models agree, but 2 or more fail their own checks.', '모델끼리 일치하지만 2개 이상이 자체 검사에서 걸렸어요.'),
    'zero': ('The available estimates are within tolerance and their median is 0; the original value is not verified.',
             '계산 가능한 추정값들이 허용 범위 안에 있고 중앙값이 0이에요. 원본의 0을 확인한 것은 아니에요.'),
    'not_confirmed': ('The models agree on this number, but agreement alone cannot confirm it.',
                      '모델끼리 이 숫자에 일치하지만, 일치만으로는 맞다고 확인할 수 없어요.'),
}


# ------------------------------------------------------------------ tables
def verify_retained_inputs(root):
    """Validate only the four pinned generated-output assets, before reading them."""
    root = Path(root).resolve()
    manifest = json.loads((root / 'artifacts/witness_v1/retained_manifest.json').read_text())
    required = {'artifacts/witness_v1/old20k_batches.npz',
                'artifacts/serving/final_demo_v1/generated_pools.npz',
                'artifacts/serving/final_demo_v1/seed43.csv',
                'artifacts/serving/final_demo_v1/seed44.csv'}
    if manifest.get('version') != 1 or set(manifest.get('files', {})) != required:
        raise ValueError('Incomplete witness retained-input manifest')
    for name, item in manifest['files'].items():
        path = root / name
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError('Unsafe witness retained-input path')
        if hashlib.sha256(path.read_bytes()).hexdigest() != item['sha256']:
            raise ValueError('Witness retained input changed: ' + name)
    return hashlib.sha256((root / 'artifacts/witness_v1/retained_manifest.json').read_bytes()).hexdigest()


def add_derived(df):
    from studio.ports import category_of
    df = df.copy()
    df['TOTAL_BYTES'] = df['IN_BYTES'] + df['OUT_BYTES']
    df['TOTAL_PKTS'] = df['IN_PKTS'] + df['OUT_PKTS']
    uniq = pd.unique(df['L4_DST_PORT'])
    df['DST_CATEGORY'] = df['L4_DST_PORT'].map({p: category_of(p) for p in uniq})
    return df


def mask(df, filters):
    m = np.ones(len(df), dtype=bool)
    for x in filters:
        col, op, v = df[x['field']], x['op'], x['value']
        if op == 'in':
            m &= col.isin(list(v)).to_numpy()
        elif op == 'not_in':
            m &= ~col.isin(list(v)).to_numpy()
        elif op == 'between':
            a = col.to_numpy()
            m &= (a >= v[0]) & (a <= v[1])
        else:
            m &= CMP[op](col.to_numpy(), v)
    return m


def measure(sub, full, meas, scale):
    op, fld = meas['op'], meas.get('field')
    if op == 'count':
        return len(sub) * scale
    if op == 'sum':
        return float(sub[fld].sum()) * scale
    if op == 'share':
        if meas.get('of') == 'bytes':
            tot = float(full['TOTAL_BYTES'].sum())
            return float(sub['TOTAL_BYTES'].sum()) / tot if tot else None
        return len(sub) / len(full) if len(full) else None
    if op == 'distinct':
        return float(sub[fld].nunique())
    if len(sub) == 0:
        return None
    a = sub[fld].to_numpy(dtype=float)
    return {'mean': a.mean, 'min': a.min, 'max': a.max, 'median': lambda: float(np.median(a)),
            'percentile': lambda: float(np.percentile(a, meas['p']))}[op]()


def tolerance(value, ir):
    m = ir['measure']
    op, fld = m['op'], m.get('field') or ''
    if op == 'count':
        key = 'count'
    elif op == 'share':
        key = 'share'
    elif op == 'sum':
        key = 'sum_pkts' if 'PKTS' in fld else 'sum_bytes'
    else:
        key = 'stat_pkts' if 'PKTS' in fld else 'stat_bytes'
    return max(0.5 * abs(value), FLOOR[key])


# ------------------------------------------------------------------ physics rules (row level)
def hard_broken(rows):
    """Rows that break a physical rule: bytes without packets (or the reverse), under 20 B or over 1,500 B
    per packet, oversized DNS (> 1,232 B per packet) or NTP (> 100 B), a port on the wrong protocol."""
    pk = rows.TOTAL_PKTS.clip(lower=1)
    bpp = rows.TOTAL_BYTES / pk
    in_bpp = rows.IN_BYTES / rows.IN_PKTS.clip(lower=1)
    bad = (((rows.OUT_BYTES > 0) != (rows.OUT_PKTS > 0)) | ((rows.IN_BYTES > 0) != (rows.IN_PKTS > 0)))
    bad |= (rows.TOTAL_PKTS > 0) & (bpp < 20)
    bad |= bpp > 1500
    bad |= (rows.L4_DST_PORT == 53) & (in_bpp > 1232)
    bad |= (rows.L4_DST_PORT == 123) & (bpp > 100)
    bad |= (rows.L4_DST_PORT.isin([22, 25, 143, 993, 445, 3389, 21]) & (rows.PROTOCOL == 17)) | \
           (rows.L4_DST_PORT.isin([123, 161, 514, 5353, 1900]) & (rows.PROTOCOL == 6))
    return bad.to_numpy()


def broken_share(rows):
    return float(hard_broken(rows).mean()) if len(rows) else 0.0


def port_tier(port):
    if port in DOC_PORTS:                       # public-doc hint: listed services count as usual
        return 'A'
    for t, ports in TIER_PORTS.items():
        if port in ports:
            return t
    return 'C'


def named(ir, fields):
    out = []
    for x in ir['filters']:
        if x['op'] in ('eq', 'in') and x['field'] in fields:
            out += [(x['field'], v) for v in (x['value'] if x['op'] == 'in' else [x['value']])]
    return out


def named_tier(ir):
    tiers = [port_tier(v) if c == 'L4_DST_PORT' else TIER_CATEGORIES.get(v, 'C')
             for c, v in named(ir, ('L4_DST_PORT', 'DST_CATEGORY'))]
    return min(tiers) if tiers else None


def clearly_more(rate, p0, n):
    return n > 0 and rate > p0 + Z * math.sqrt(max(p0 * (1 - p0), 1e-6) / n)


# ------------------------------------------------------------------ one PrvTel model
class Model:
    def __init__(self, name, label, main, extra):
        self.name, self.label = name, label
        self.main = [add_derived(b) for b in main]
        self.pooled = pd.concat(self.main, ignore_index=True)
        pool = pd.concat(self.main + [add_derived(b) for b in extra], ignore_index=True)
        self.vocab = {c: set(pool[c].unique().tolist()) for c in NAMED_FIELDS}
        share = pool.L4_DST_PORT.value_counts(normalize=True)
        self.profile = {int(p): float(s) for p, s in share.items() if s >= 0.001}
        tcp = self.pooled[self.pooled.PROTOCOL == 6]
        udp = self.pooled[self.pooled.PROTOCOL == 17]
        self.p0_hard = broken_share(self.pooled)
        self.p0_noreply = float((tcp.OUT_PKTS == 0).mean()) if len(tcp) else 0.0
        self.udp_big = float((udp.TOTAL_BYTES > 1500).mean()) if len(udp) else 0.0
        self.udp_unreal = bool(len(udp) >= 50 and self.udp_big > UDP_BIG_SHARE)
        self.port_share = self.pooled.L4_DST_PORT.value_counts(normalize=True).to_dict()
        self.cat_share = self.pooled.DST_CATEGORY.value_counts(normalize=True).to_dict()

    def status(self):
        tcp = self.pooled[self.pooled.PROTOCOL == 6]
        return {'broken_rows': self.p0_hard, 'udp_share': float((self.pooled.PROTOCOL == 17).mean()),
                'udp_over_1500B': self.udp_big, 'tcp_no_reply': float((tcp.OUT_PKTS == 0).mean()) if len(tcp) else 0.0,
                'dns_share': float(self.port_share.get(53, 0.0)), 'http_share': float(self.port_share.get(80, 0.0))}

    def ask(self, ir):
        """This model's answer, its batch values and its own check (K8)."""
        per = [measure(b[mask(b, ir['filters'])], b, ir['measure'], ARCHIVE / len(b)) for b in self.main]
        d = [v for v in per if v is not None]
        est = statistics.fmean(d) if d else None
        spread = None
        if d:
            sd = statistics.stdev(d) if len(d) > 1 else 0.0
            spread = sd / tolerance(est, ir)
        m = mask(self.pooled, ir['filters'])
        rows = self.pooled[m]
        names = named(ir, NAMED_FIELDS)
        unseen = any(v not in self.vocab[c] for c, v in names)
        verdict, why = self._check(ir, est, spread, m, rows, unseen)
        return {'model': self.name, 'label': self.label, 'per_batch': per, 'estimate': est, 'spread': spread,
                'matching_rows': int(m.sum()), 'own_check': verdict, 'own_reason': why}

    def _check(self, ir, est, spread, m, rows, unseen):
        if est is None:
            return 'abstain', 'no answer'
        if spread is None or spread > SPREAD_MAX:
            return 'abstain', 'its batches disagree'
        tier = named_tier(ir)
        ports = [v for _, v in named(ir, ('L4_DST_PORT',))]
        if unseen and tier == 'A':
            return 'abstain', 'a usual service it never generates'
        n = int(m.sum())
        hard = broken_share(rows)
        if n and (hard > 0.5 or clearly_more(hard, self.p0_hard, n)):
            return 'abstain', 'asked rows more broken than its average'
        scope = self.pooled[mask(self.pooled, [x for x in ir['filters'] if x['field'] in SCOPE_FIELDS])]
        meas = ir['measure']
        about_size = any(x['field'] in SIZE_FIELDS for x in ir['filters']) or \
            (meas.get('field') or '') in SIZE_FIELDS or (meas['op'] == 'share' and meas.get('of') == 'bytes')
        udp_scope = float((scope.PROTOCOL == 17).mean()) if len(scope) else 0.0
        if self.udp_unreal and about_size and udp_scope > 0.5:
            return 'abstain', 'its UDP sizes are unrealistic (rule U)'
        for x in ir['filters']:
            if x['op'] not in ('eq', 'in'):
                continue
            vals = x['value'] if x['op'] == 'in' else [x['value']]
            if x['field'] == 'L4_DST_PORT':
                doc = [v for v in vals if v in DOC_PORTS]
                if doc and sum(self.port_share.get(v, 0.0) for v in doc) < BARELY:
                    return 'abstain', 'a documented service it barely generates (rule F)'
            if x['field'] == 'DST_CATEGORY':
                doc = [v for v in vals if v in DOC_CATEGORIES]
                if doc and sum(self.cat_share.get(v, 0.0) for v in doc) < BARELY:
                    return 'abstain', 'a documented category it barely generates (rule F)'
        if n == 0:
            return 'zero', 'it never made such flows'
        reasons = []
        tcp = scope[scope.PROTOCOL == 6]
        noreply = float((tcp.OUT_PKTS == 0).mean()) if len(tcp) else 0.0
        if len(tcp) and clearly_more(noreply, self.p0_noreply, len(tcp)):
            reasons.append('TCP without reply')
        udp = rows[rows.PROTOCOL == 17]
        if len(udp) >= 20 and udp.TOTAL_BYTES.median() > 4096:
            reasons.append('UDP mostly big')
        if unseen and tier == 'B':
            reasons.append('common service never generated')
        if tier == 'A' and ports and not unseen and sum(self.profile.get(p, 0.0) for p in ports) < 0.001:
            reasons.append('usual service barely generated')
        return ('warn' if reasons else 'answer'), '; '.join(reasons)


# ------------------------------------------------------------------ the four witnesses
def _pool_batches(path, first, count):
    with np.load(path, allow_pickle=False) as z:
        n = len(z['PROTOCOL']) // 20
        return [pd.DataFrame({c: z[c][i * n: i * n + ROWS].astype('int64') for c in COLS})
                for i in range(first, first + count)]


def _csv_batches(path):
    df = pd.read_csv(path)[COLS]
    return [df.iloc[i * ROWS:(i + 1) * ROWS].reset_index(drop=True) for i in range(NBATCH)]


def _old_batches(path, seeds):
    with np.load(path, allow_pickle=False) as z:
        return [pd.DataFrame({c: z[f'b{s}_{c}'].astype('int64') for c in COLS}) for s in seeds]


class WitnessEngine:
    def __init__(self, root=ROOT):
        root = Path(root)
        self.inputs_sha256 = verify_retained_inputs(root)
        serving = root / 'artifacts/serving/final_demo_v1'
        old = root / 'artifacts/witness_v1/old20k_batches.npz'
        c43, c44 = _csv_batches(serving / 'seed43.csv'), _csv_batches(serving / 'seed44.csv')
        self.models = [
            Model('old20k', 'our 20k model', _old_batches(old, range(101, 106)), _old_batches(old, range(201, 206))),
            Model('y42', '100k seed 42', _pool_batches(serving / 'generated_pools.npz', 0, 5),
                  _pool_batches(serving / 'generated_pools.npz', 5, 5)),
            Model('y43', '100k seed 43', c43, c43),
            Model('y44', '100k seed 44', c44, c44),
        ]

    def status(self):
        return {'engine': ENGINE_ID, 'version': VERSION, 'models': {m.name: m.status() for m in self.models},
                'batches_per_question': NBATCH * len(self.models), 'rows_per_batch': ROWS, 'answers_per': ARCHIVE,
                'presentation_version': PRESENTATION_VERSION, 'retained_manifest_sha256': self.inputs_sha256,
                'privacy_guarantee_claimed': False, 'paper_reproduction_claimed': False}

    def ask(self, ir):
        """ir: nlq2 query IR with shape 'number'. Returns the verdict with per-model evidence."""
        if ir.get('kind') != 'query' or ir.get('shape') != 'number':
            return {'engine': ENGINE_ID, 'verdict': 'unsupported', 'value': None, 'reason': 'single_number_only'}
        per = [m.ask(ir) for m in self.models]
        ests = [p['estimate'] for p in per if p['estimate'] is not None]
        out = {'engine': ENGINE_ID, 'version': VERSION, 'models': per, 'answers_per_flows': ARCHIVE}
        if len(ests) < 3:
            return dict(out, verdict='hidden', value=None, reason='few_models', median=None, tolerance=None)
        med = statistics.median(ests)
        tol = tolerance(med, ir)
        out.update(median=med, tolerance=tol)
        if any(abs(e - med) > tol for e in ests):
            return dict(out, verdict='hidden', value=None, reason='disagree')
        # Preserve frozen K9 semantics: median-zero, even with only three defined estimates.
        # This branch precedes the own-check veto. It is not a four-exact-zero guarantee.
        if med == 0:
            return dict(out, verdict='zero', value=0.0, reason='zero')
        if sum(1 for p in per if p['estimate'] is not None and p['own_check'] == 'abstain') >= 2:
            return dict(out, verdict='hidden', value=None, reason='own_checks')
        return dict(out, verdict='not_confirmed', value=med, reason='not_confirmed')

    def ask_chat(self, q):
        """q: a normalized chat query (app/chat/plan.py). Adds the chat's decision name."""
        res = self.ask(chat_to_ir(q))
        res['decision'] = {'zero': 'ANSWER', 'not_confirmed': 'ABSTAIN', 'hidden': 'ABSTAIN',
                           'unsupported': 'ABSTAIN'}[res['verdict']]
        res['evidence_in_testing'] = EVIDENCE.get(res['reason'])
        res['historical_evaluation'] = dict(HISTORICAL_EVALUATION)
        res['presentation_version'] = PRESENTATION_VERSION
        return res


def chat_to_ir(q):
    """Chat query {function, column, predicates[{column, op, value|values}], group_by, limit, order} -> IR."""
    fn = q['function']
    filters = []
    for p in q.get('predicates') or []:
        v = p.get('values') if p['op'] in ('in', 'not_in', 'between') else p.get('value')
        filters.append({'field': p['column'], 'op': p['op'], 'value': list(v) if isinstance(v, (list, tuple)) else v})
    meas = {'op': fn, 'field': q.get('column'), 'p': None, 'of': 'flows' if fn == 'share' else None}
    shape = 'number' if not q.get('group_by') else ('top' if q.get('limit') else 'table')
    return {'kind': 'query', 'measure': meas, 'filters': filters, 'group_by': q.get('group_by'), 'shape': shape,
            'order': q.get('order'), 'limit': q.get('limit'), 'reason': None, 'block': None}


# ------------------------------------------------------------------ terminal demo
def _num(v):
    if v is None:
        return '-'
    return f'{v:.3f}' if isinstance(v, float) and 0 < abs(v) < 1 else f'{v:,.0f}'


def show(res, text=None):
    if text:
        print(f'\nQ: {text}')
    if res['verdict'] == 'unsupported':
        print('  This engine answers single-number questions only.')
        return
    print(f'  (answers per {ARCHIVE:,} flows, the scale the rules were tested at)')
    print(f"  {'model':16s}" + ''.join(f'  batch{i + 1:<3d}' for i in range(NBATCH)) + '   average   own check')
    for p in res['models']:
        own = {'abstain': 'hide: ', 'zero': '0: ', 'warn': 'warn: ', 'answer': 'ok'}[p['own_check']] + p['own_reason']
        print(f"  {p['label']:16s}" + ''.join(f'  {_num(v):>8s}' for v in p['per_batch']) +
              f"   {_num(p['estimate']):>8s}   {own[:44]}")
    if res.get('median') is not None:
        print(f"  middle value {_num(res['median'])}, allowed error ±{_num(res['tolerance'])}")
    ev = EVIDENCE[res['reason']]
    head = {'zero': 'ANSWER 0', 'not_confirmed': f"NOT CONFIRMED (about {_num(res['value'])})", 'hidden': 'NO ANSWER'}
    print(f"  GuardTel: {head[res['verdict']]}. {REASON_TEXT[res['reason']][0]}")
    print(f"  In testing, {ev['n']} answers like this: {ev['seriously_wrong']:.0%} were seriously wrong.")


def report():
    print('Historical witness round9: 280 generated questions; 255 enter the saved evaluation; 20,000-flow pilot.')
    print(f"  one model alone: {EVIDENCE['one_model_alone']['seriously_wrong'][0]:.0%}-"
          f"{EVIDENCE['one_model_alone']['seriously_wrong'][1]:.0%} seriously wrong")
    s = EVIDENCE['shown']
    print(f"  research shown: 165/255 ({s['share_answered']:.1%}), including 13 unconfirmed non-zero warnings")
    print(f"  research serious errors: 16/165 ({s['seriously_wrong']:.1%}); shown/all generated = 165/280 (58.9%)")
    print('  chat mapping withholds unconfirmed non-zero values; it is not the research shown=165 policy.')
    print('  historical zero group: 8/152 (5.3%) serious errors; zero is not proof of original absence.')
    print('  error limit: max(50% of estimate, floor). Different from the team truth-relative contract.')
    print('  no new chat or 100,000-flow accuracy evaluation; no final inference rerun.')
    for k in ('zero', 'not_confirmed', 'disagree', 'few_models', 'own_checks'):
        print(f"    {REASON_TEXT[k][0]:62s} {EVIDENCE[k]['n']:4d}   {EVIDENCE[k]['seriously_wrong']:.0%} seriously wrong")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if '--report' in argv:
        report()
        return
    from app.chat.nlq import parse
    print('loading four PrvTel models (output only, no raw data) ...')
    eng = WitnessEngine()
    print('ready: 4 models x 5 batches x 4,000 rows per question. Ask in English (empty line or q to quit).')
    args = [a for a in argv if not a.startswith('--')]
    questions = [' '.join(args)] if args else None
    while True:
        if questions is not None:
            if not questions:
                break
            t = questions.pop()
        else:
            try:
                t = input('\n> ').strip()
            except EOFError:
                break
            if not t or t.lower() in ('q', 'quit', 'exit'):
                break
        ir = parse(t)
        if ir.get('kind') != 'query':
            print(f"\nQ: {t}\n  GuardTel: {ir.get('kind', '').replace('_', ' ')}: {ir.get('reason') or ''}")
            continue
        show(eng.ask(ir), t)


if __name__ == '__main__':
    main()
