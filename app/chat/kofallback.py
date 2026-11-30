"""Small Korean rule parser used only when Gemini is unavailable. Handles simple COUNT/SUM questions.

Returns ('query', chat query) | ('unsupported', reason) | None (not understood).
"""
import re

from app.chat.nlq.nlparse import SERVICES
from app.chat.plan import PlanError, normalize

UNSUPPORTED = [
    (r'어제|오늘|내일|그저께|시간대|날짜|몇\s*시|요일|이번\s*주|지난\s*주|최근', 'time'),
    (r'\bip\b|아이피|ip\s*주소', 'ip'),
    (r'호스트|도메인|사이트|url', 'host'),
    (r'공격|악성|침입|라벨|레이블|위협', 'label'),
]
UNITS = {'kb': 1024, '킬로바이트': 1024, 'mb': 1024 ** 2, '메가바이트': 1024 ** 2, 'gb': 1024 ** 3, '기가바이트': 1024 ** 3,
         'b': 1, '바이트': 1}
CMP = {'이상': 'ge', '초과': 'gt', '넘는': 'gt', '넘은': 'gt', '넘게': 'gt', '보다 큰': 'gt', '보다 많은': 'gt',
       '미만': 'lt', '이하': 'le', '보다 작은': 'lt', '보다 적은': 'lt', '안 되는': 'lt'}
CMP_RE = '|'.join(sorted(map(re.escape, CMP), key=len, reverse=True))
PROTO = {'tcp': 6, 'udp': 17, 'icmp': 1}


def parse(text):
    t = text.lower()
    for pat, reason in UNSUPPORTED:
        if re.search(pat, t):
            return 'unsupported', reason
    preds, used = [], set()

    def add(col, op, value):
        if col in used:
            return
        used.add(col)
        preds.append({'column': col, 'op': op, 'value': value})

    for name, num in PROTO.items():
        if re.search(rf'(?<![a-z]){name}(?![a-z])', t):
            add('PROTOCOL', 'eq', num)
            break
    m = re.search(r'(출발지|소스|source|src)?\s*(?:포트\s*(\d{1,5})|(\d{1,5})\s*번?\s*포트)', t)
    if m:
        port = int(m.group(2) or m.group(3))
        if port <= 65535:
            add('L4_SRC_PORT' if m.group(1) else 'L4_DST_PORT', 'eq', port)
    if 'L4_DST_PORT' not in used:
        for name in sorted(SERVICES, key=len, reverse=True):
            if re.search(rf'(?<![a-z]){re.escape(name)}(?![a-z])', t) and len(SERVICES[name]) == 1:
                add('L4_DST_PORT', 'eq', SERVICES[name][0])
                break
    m = re.search(rf'(\d+(?:\.\d+)?)\s*(킬로바이트|메가바이트|기가바이트|바이트|kb|mb|gb|b)\s*(?:를|을|이|가)?\s*({CMP_RE})', t)
    if m:
        add('IN_BYTES', CMP[m.group(3)], int(float(m.group(1)) * UNITS[m.group(2)]))
    m = re.search(rf'패킷(?:이|을|가)?\s*(\d+)\s*개?\s*({CMP_RE})', t) or re.search(rf'(\d+)\s*개\s*({CMP_RE})\s*(?:의\s*)?패킷', t)
    if m:
        add('IN_PKTS', CMP[m.group(2)], int(m.group(1)))
    if re.search(r'응답\s*(?:이\s*)?없|무응답|답(?:장)?\s*없', t):
        add('OUT_PKTS', 'eq', 0)
    fn, col = None, None
    if re.search(r'바이트\s*(?:의\s*)?(?:합|총)|총\s*바이트|트래픽\s*(?:의\s*)?(?:양|총량|합)|데이터\s*양|용량', t):
        fn, col = 'sum', 'IN_BYTES'
    elif re.search(r'평균', t):
        fn, col = 'mean', 'FLOW_DURATION_MILLISECONDS' if re.search(r'지속|시간|duration', t) else 'IN_BYTES'
    elif re.search(r'몇|개수|얼마나\s*많|수는|수가|건수|몇\s*건', t):
        fn = 'count'
    if fn is None:
        if not preds:
            return None
        fn = 'count'
    try:
        return 'query', normalize({'function': fn, 'column': col, 'predicates': preds})
    except PlanError:
        return None
