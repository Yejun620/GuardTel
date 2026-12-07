"""Chat query model: validation, tiers, DSL text, captions (KO/EN) and nlq2/LLM conversion.

A chat query is a plain dict:
  {"function": "count|sum|mean|min|max|median|share|distinct",
   "column": None | COLUMN,                       # None for count/share
   "predicates": [{"column": C, "op": OP, "value": int} | {"column": C, "op": "in|not_in|between", "values": [int, ...]}],
   "group_by": None | GROUP, "limit": None | int, "order": "desc" | "asc" | None}

Tiers:
  verified  -> COUNT or SUM(IN_BYTES), base columns, simple comparisons, <= 3 predicates (GuardTel decides)
  raw       -> computable on generated tables but outside the validated family (shown as ABSTAIN, raw value hidden)
  rejected  -> the data cannot answer it
"""
import json

BASE = ('L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
        'FLOW_DURATION_MILLISECONDS')
DERIVED = ('TOTAL_BYTES', 'TOTAL_PKTS')
COLUMNS = BASE + DERIVED
GROUPS = ('PROTOCOL', 'L4_DST_PORT', 'L4_SRC_PORT', 'DST_CATEGORY', 'SRC_CATEGORY')
FUNCTIONS = ('count', 'sum', 'mean', 'min', 'max', 'median', 'share', 'distinct')
SIMPLE_OPS = ('eq', 'ne', 'lt', 'le', 'gt', 'ge')
LIST_OPS = ('in', 'not_in', 'between')
MAX_VERIFIED_PREDICATES = 3
MAX_VALUE = 2 ** 63 - 1

PROTO_NAME = {6: 'TCP', 17: 'UDP', 1: 'ICMP'}
SYMBOL = {'eq': '=', 'ne': '!=', 'lt': '<', 'le': '<=', 'gt': '>', 'ge': '>='}
PRETTY = {'eq': '=', 'ne': '≠', 'lt': '<', 'le': '≤', 'gt': '>', 'ge': '≥'}

try:  # service names for ports come from Sunghyun's studio/ports.py
    from studio.ports import SERVICE_BY_PORT, CATEGORY_BY_PORT
except Exception:  # pragma: no cover - keeps the module importable in isolation
    SERVICE_BY_PORT, CATEGORY_BY_PORT = {}, {}


class PlanError(ValueError):
    pass


# ---------------------------------------------------------------- validation and tiers
def normalize(q):
    """Return a clean copy of a chat query or raise PlanError."""
    if not isinstance(q, dict):
        raise PlanError('query must be an object')
    fn = str(q.get('function') or 'count').lower()
    if fn not in FUNCTIONS:
        raise PlanError(f'unsupported function {fn}')
    col = q.get('column') or None
    if fn in ('count', 'share'):
        col = None
    elif col not in COLUMNS:
        raise PlanError(f'{fn} needs a numeric column')
    preds = []
    for p in q.get('predicates') or []:
        c, op = p.get('column'), str(p.get('op') or p.get('operator') or '').lower()
        if c not in COLUMNS:
            raise PlanError(f'unknown column {c}')
        if op in SIMPLE_OPS:
            v = p.get('value')
            if isinstance(v, float) and v.is_integer():
                v = int(v)
            if type(v) is not int or not 0 <= v <= MAX_VALUE:
                raise PlanError('condition values must be non-negative integers')
            preds.append({'column': c, 'op': op, 'value': v})
        elif op in LIST_OPS:
            vals = p.get('values')
            if vals is None and isinstance(p.get('value'), list):
                vals = p['value']
            vals = [int(v) for v in (vals or []) if isinstance(v, (int, float)) and float(v).is_integer()]
            if not vals or any(not 0 <= v <= MAX_VALUE for v in vals) or (op == 'between' and len(vals) != 2):
                raise PlanError('list conditions need integer values')
            if op == 'between':
                vals = sorted(vals)
            preds.append({'column': c, 'op': op, 'values': vals})
        else:
            raise PlanError(f'unsupported operator {op}')
    group = q.get('group_by') or None
    if group is not None and group not in GROUPS:
        raise PlanError(f'cannot group by {group}')
    limit = q.get('limit') or None
    if limit is not None:
        limit = max(1, min(int(limit), 20))
    order = q.get('order') or None
    if order not in (None, 'desc', 'asc'):
        order = None
    if group and limit is None:
        limit = 10
    return {'function': fn, 'column': col, 'predicates': preds, 'group_by': group, 'limit': limit,
            'order': order or ('desc' if group else None)}


def tier(q):
    """('verified' | 'raw', reason code) for a normalized query."""
    if q['group_by']:
        return 'raw', 'top' if q['limit'] else 'group'
    if q['function'] not in ('count', 'sum'):
        return 'raw', q['function']
    if q['function'] == 'sum' and q['column'] != 'IN_BYTES':
        return 'raw', 'sum_column'
    preds = q['predicates']
    if any(p['op'] in LIST_OPS for p in preds):
        return 'raw', 'list_op'
    if any(p['column'] not in BASE for p in preds):
        return 'raw', 'derived'
    if len(preds) > MAX_VERIFIED_PREDICATES:
        return 'raw', 'too_many'
    if len({p['column'] for p in preds}) != len(preds):
        return 'raw', 'repeated_column'
    return 'verified', None


def to_backend(q):
    """Backend QuerySpec for a verified query."""
    return {'id': 'chat', 'aggregate': {'function': q['function'], 'column': q['column']},
            'predicates': [{'column': p['column'], 'operator': p['op'], 'value': p['value']} for p in q['predicates']]}


def from_backend(spec):
    agg = spec['aggregate']
    return normalize({'function': agg['function'], 'column': agg.get('column'),
                      'predicates': [{'column': p['column'], 'op': p['operator'], 'value': p['value']}
                                     for p in spec.get('predicates', [])]})


def key(q):
    return json.dumps(q, sort_keys=True, separators=(',', ':'))


# ---------------------------------------------------------------- DSL text
def dsl(q):
    head = q['function'] if q['column'] is None else f"{q['function']} {q['column']}"
    conds = []
    for p in q['predicates']:
        if p['op'] in SYMBOL:
            conds.append(f"{p['column']} {SYMBOL[p['op']]} {p['value']}")
        elif p['op'] == 'between':
            conds.append(f"{p['column']} between {p['values'][0]} and {p['values'][1]}")
        else:
            conds.append(f"{p['column']} {p['op'].replace('_', ' ')} ({', '.join(map(str, p['values']))})")
    text = head + (' where ' + ' and '.join(conds) if conds else '')
    if q['group_by']:
        text += f" group by {q['group_by']}"
    if q['limit']:
        text += f" top {q['limit']}"
    return text


# ---------------------------------------------------------------- human labels (KO / EN)
COL = {
    'L4_SRC_PORT': ('출발지 포트', 'source port'), 'L4_DST_PORT': ('목적지 포트', 'destination port'),
    'PROTOCOL': ('프로토콜', 'protocol'), 'IN_BYTES': ('들어온 바이트', 'incoming bytes'),
    'OUT_BYTES': ('나간 바이트', 'outgoing bytes'), 'IN_PKTS': ('들어온 패킷', 'incoming packets'),
    'OUT_PKTS': ('나간 패킷', 'outgoing packets'), 'FLOW_DURATION_MILLISECONDS': ('지속 시간', 'duration'),
    'TOTAL_BYTES': ('총 바이트', 'total bytes'), 'TOTAL_PKTS': ('총 패킷', 'total packets'),
    'DST_CATEGORY': ('목적지 서비스 종류', 'destination category'), 'SRC_CATEGORY': ('출발지 서비스 종류', 'source category'),
}
OP_KO = {'eq': '', 'ne': ' 제외', 'lt': ' 미만', 'le': ' 이하', 'gt': ' 초과', 'ge': ' 이상'}
BYTE_COLS = ('IN_BYTES', 'OUT_BYTES', 'TOTAL_BYTES')


def human_bytes(v):
    for unit_name, size in (('GB', 1024 ** 3), ('MB', 1024 ** 2), ('KB', 1024)):
        if v >= size and v % size == 0:
            return f"{v // size:,}{unit_name}"
    return f"{v:,}B"


def value_label(col, v, lang):
    if col == 'PROTOCOL':
        return PROTO_NAME.get(v, str(v))
    if col in ('L4_DST_PORT', 'L4_SRC_PORT'):
        svc = SERVICE_BY_PORT.get(v)
        return f"{v}({svc})" if (svc and lang == 'ko') else (f"{v} ({svc})" if svc else str(v))
    if col in BYTE_COLS:
        return human_bytes(v)
    if col == 'FLOW_DURATION_MILLISECONDS':
        return f"{v:,}ms"
    return f"{v:,}"


def pred_label(p, lang):
    col = p['column']
    name = COL[col][0 if lang == 'ko' else 1]
    if p['op'] in LIST_OPS:
        vals = [value_label(col, v, lang) for v in p['values']]
        if p['op'] == 'between':
            return f"{name} {vals[0]}~{vals[1]}" if lang == 'ko' else f"{name} {vals[0]}–{vals[1]}"
        joined = ', '.join(vals[:6]) + ('…' if len(vals) > 6 else '')
        if lang == 'ko':
            return f"{name} {joined}" + (' 제외' if p['op'] == 'not_in' else ' 중 하나')
        return f"{name} {'not ' if p['op'] == 'not_in' else ''}in {joined}"
    if col == 'OUT_PKTS' and p['op'] == 'eq' and p['value'] == 0:
        return '응답 없음' if lang == 'ko' else 'no reply'
    v = value_label(col, p['value'], lang)
    if col == 'PROTOCOL' and p['op'] == 'eq':
        return v
    if col == 'PROTOCOL' and p['op'] == 'ne':
        return f"{v} 제외" if lang == 'ko' else f"not {v}"
    if lang == 'ko':
        return f"{name} {v}{OP_KO[p['op']]}"
    return f"{name} {PRETTY[p['op']]} {v}"


def measure_label(q, lang):
    fn, col = q['function'], q['column']
    name = COL[col][0 if lang == 'ko' else 1] if col else ''
    ko = {'count': '흐름 수', 'share': '전체 흐름 중 비율', 'sum': f'{name} 합계', 'mean': f'평균 {name}',
          'median': f'{name} 중앙값', 'min': f'최소 {name}', 'max': f'최대 {name}', 'distinct': f'{name} 고유값 개수'}
    en = {'count': 'flows', 'share': 'share of all flows', 'sum': f'total {name}', 'mean': f'mean {name}',
          'median': f'median {name}', 'min': f'minimum {name}', 'max': f'maximum {name}', 'distinct': f'distinct {name} values'}
    text = (ko if lang == 'ko' else en)[fn]
    if q['group_by']:
        g = COL[q['group_by']][0 if lang == 'ko' else 1]
        text = (f"{g}별 {text}" + (f" · 상위 {q['limit']}개" if q['limit'] else '')) if lang == 'ko' else \
               (f"{text} by {g}" + (f" · top {q['limit']}" if q['limit'] else ''))
    return text


def conditions_label(q, lang):
    return ' · '.join(pred_label(p, lang) for p in q['predicates'])


def caption(q, lang, source):
    """e.g. 'TCP · 목적지 포트 22(SSH) · 흐름 수 · 요약 추정'"""
    src = {'model': ('모델 추정', 'model estimate'), 'summary': ('요약 추정', 'summary estimate'),
           'raw': ('모델 원시 추정', 'raw model estimate'), 'raw_table': ('생성 표본에서 계산', 'computed on generated tables')}[source]
    parts = [conditions_label(q, lang) or ('전체 흐름' if lang == 'ko' else 'all flows'), measure_label(q, lang),
             src[0 if lang == 'ko' else 1]]
    return ' · '.join(parts)


def subject(q, lang):
    """Rule-based noun phrase for the answer sentence when the LLM gave none."""
    cond = conditions_label(q, lang)
    if lang == 'ko':
        base = f"{cond} 흐름" if cond else '전체 흐름'
        if q['function'] == 'count':
            return base
        return f"{base}의 {measure_label(q, lang)}"
    base = f"flows with {cond.replace(' · ', ', ')}" if cond else 'all flows'
    if q['function'] == 'count':
        return base
    return f"{measure_label(q, lang)} of {base}"


def unit(q, lang):
    fn, col = q['function'], q['column']
    if fn == 'count':
        return '흐름' if lang == 'ko' else 'flows'
    if fn == 'share':
        return ''
    if fn == 'distinct':
        return '개' if lang == 'ko' else 'values'
    if col in BYTE_COLS:
        return '바이트' if lang == 'ko' else 'bytes'
    if col == 'FLOW_DURATION_MILLISECONDS':
        return 'ms'
    if col in ('IN_PKTS', 'OUT_PKTS', 'TOTAL_PKTS'):
        return '패킷' if lang == 'ko' else 'packets'
    return ''


RAW_REASON = {
    'top': ('상위 N개', 'top N'), 'group': ('그룹별 집계', 'group-by'), 'mean': ('평균', 'mean'),
    'median': ('중앙값', 'median'), 'min': ('최솟값', 'minimum'), 'max': ('최댓값', 'maximum'),
    'share': ('비율', 'share'), 'distinct': ('고유값 개수', 'distinct count'),
    'sum_column': ('IN_BYTES 외 열의 합계', 'sum of a column other than IN_BYTES'),
    'list_op': ('여러 값 묶음(IN)', 'multi-value (IN)'), 'derived': ('파생 열 조건', 'derived-column condition'),
    'too_many': ('조건 4개 이상', 'four or more conditions'), 'repeated_column': ('같은 열 중복 조건', 'repeated column'),
}


# ---------------------------------------------------------------- conversions
def from_nlq(ir):
    """nlq2 IR -> chat query (raises PlanError when it cannot be expressed)."""
    m = ir['measure']
    fn = m['op']
    if fn == 'percentile':
        raise PlanError('percentiles are not supported')
    col = m.get('field')
    if col in ('DST_SERVICE', 'SRC_SERVICE', 'DST_CATEGORY', 'SRC_CATEGORY'):
        raise PlanError('cannot aggregate a label column')
    preds = []
    for f in ir.get('filters', []):
        field, op, v = f['field'], f['op'], f['value']
        if field in ('DST_SERVICE', 'SRC_SERVICE', 'DST_CATEGORY', 'SRC_CATEGORY'):
            port_col = 'L4_DST_PORT' if field.startswith('DST') else 'L4_SRC_PORT'
            names = v if isinstance(v, list) else [v]
            if field.endswith('CATEGORY'):
                ports = sorted(p for p, c in CATEGORY_BY_PORT.items() if c in names)
            else:
                ports = sorted(p for p, s in SERVICE_BY_PORT.items() if s in names)
            if not ports:
                raise PlanError(f'unknown {field} {v}')
            neg = op in ('ne', 'not_in')
            if len(ports) == 1:
                preds.append({'column': port_col, 'op': 'ne' if neg else 'eq', 'value': ports[0]})
            else:
                preds.append({'column': port_col, 'op': 'not_in' if neg else 'in', 'values': ports})
        elif op in ('in', 'not_in', 'between'):
            preds.append({'column': field, 'op': op, 'values': list(v)})
        else:
            preds.append({'column': field, 'op': op, 'value': v})
    group = ir.get('group_by')
    if group in ('DST_SERVICE',):
        group = 'L4_DST_PORT'
    elif group in ('SRC_SERVICE',):
        group = 'L4_SRC_PORT'
    return normalize({'function': fn, 'column': col, 'predicates': preds, 'group_by': group,
                      'limit': ir.get('limit'), 'order': ir.get('order')})


def from_llm(item):
    """One Gemini query object -> chat query. Empty strings / zeros mean 'none'."""
    preds = []
    for p in item.get('predicates') or []:
        op = (p.get('op') or '').lower()
        d = {'column': p.get('column'), 'op': op}
        if op in LIST_OPS:
            d['values'] = p.get('values') or []
        else:
            d['value'] = p.get('value')
        preds.append(d)
    return normalize({'function': item.get('function') or 'count', 'column': item.get('column') or None,
                      'predicates': preds, 'group_by': item.get('group_by') or None,
                      'limit': item.get('limit') or None, 'order': item.get('order') or None})
