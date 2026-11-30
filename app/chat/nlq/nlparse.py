# Ported unchanged (except the import line) from origin/sunghyun/dev 44872fa sunghyun_lab/nlq2/nlparse.py (Sunghyun).
"""English -> query IR, by rules only (pure Python, no libraries, no internet).

  from parser import parse
  parse("Top 5 services by traffic, not counting DNS")   # -> IR dict (see ir.py)

How it works, in order:
  1. normalize   lowercase, contractions, "non-x" -> "not x", numbers
  2. refuse      things the data does not have (time, IPs, hosts, apps, latency)
  3. slots       numbers with units (size / packets / duration), ports, services, categories,
                 protocols, "no reply" -- each found span is marked as used, with its negation
  4. shape       per / by / for each -> group; top N / which ... most -> ranking; A or B more -> compare
  5. measure     count / sum / mean / min / max / median / percentile / distinct / share, and on what
  6. leftovers   any meaningful word still unused -> NOT UNDERSTOOD (never guess)
"""
import re
import sys
from pathlib import Path

from .ir import f, not_understood, query, unsupported, whatif  # noqa: E402

# ------------------------------------------------------------------ vocabulary
PROTOCOLS = {'tcp': 6, 'udp': 17, 'icmp': 1}
SERVICES = {   # name -> destination port(s); longest names are matched first
    'http': [80], 'https': [443], 'dns': [53], 'ssh': [22], 'telnet': [23], 'rdp': [3389],
    'remote desktop': [3389], 'vnc': [5900], 'snmp': [161, 162], 'ntp': [123], 'dhcp': [67, 68],
    'smtp': [25], 'pop3': [110, 995], 'pop': [110, 995], 'imap': [143, 993], 'ftp': [20, 21],
    'tftp': [69], 'smb': [445], 'netbios': [137, 138, 139], 'nfs': [2049], 'mysql': [3306],
    'postgres': [5432], 'postgresql': [5432], 'mssql': [1433], 'sql server': [1433],
    'mongodb': [27017], 'redis': [6379], 'kerberos': [88], 'ldap': [389, 636],
    'radius': [1812, 1813], 'openvpn': [1194], 'wireguard': [51820], 'ipsec': [500, 4500],
    'sip': [5060, 5061], 'stun': [3478], 'bittorrent': [6881], 'torrent': [6881],
    'ssdp': [1900], 'mdns': [5353], 'memcached': [11211], 'syslog': [514], 'aim': [5190],
    'icq': [5190], 'irc': [6667], 'xmpp': [5222], 'sunrpc': [111], 'rpcbind': [111],
}
CATEGORIES = {
    'web': 'Web', 'email': 'Email', 'e-mail': 'Email', 'mail': 'Email', 'database': 'Database',
    'databases': 'Database', 'remote access': 'Remote access & management',
    'remote management': 'Remote access & management', 'file sharing': 'File transfer & sharing',
    'file transfer': 'File transfer & sharing', 'vpn': 'Directory, auth & VPN',
    'authentication': 'Directory, auth & VPN', 'voip': 'Real-time communication',
    'video call': 'Real-time communication', 'p2p': 'P2P, chat & discovery',
    'peer-to-peer': 'P2P, chat & discovery', 'infrastructure': 'Name & network infrastructure',
    'telemetry': 'Telemetry & logging', 'logging': 'Telemetry & logging',
}
BYTE_UNITS = {'b': 1, 'byte': 1, 'bytes': 1, 'kb': 1024, 'kib': 1024, 'kilobyte': 1024,
              'kilobytes': 1024, 'mb': 1024 ** 2, 'mib': 1024 ** 2, 'megabyte': 1024 ** 2,
              'megabytes': 1024 ** 2, 'gb': 1024 ** 3, 'gib': 1024 ** 3, 'gigabyte': 1024 ** 3,
              'gigabytes': 1024 ** 3}
TIME_UNITS = {'ms': 1, 'millisecond': 1, 'milliseconds': 1, 's': 1000, 'sec': 1000, 'secs': 1000,
              'second': 1000, 'seconds': 1000, 'min': 60000, 'mins': 60000, 'minute': 60000,
              'minutes': 60000, 'hour': 3600000, 'hours': 3600000}
GT = ('larger than', 'bigger than', 'greater than', 'more than', 'longer than', 'over', 'above',
      'exceeding', 'larger', 'bigger', 'longer')
GE = ('at least', 'no less than', 'no fewer than', 'minimum of')
LT = ('smaller than', 'less than', 'fewer than', 'shorter than', 'under', 'below', 'smaller', 'shorter')
LE = ('at most', 'no more than', 'up to', 'maximum of')
NEG = ('not', 'except', 'excluding', 'other than', 'besides', 'apart from', 'without counting',
       'not counting')

# words that carry no meaning for the query once the slots are found
FILLER = set('''a an the of to in on for with and or is are was were be been being what whats how
many much do does did there that which who whom this these those it its by from at as than me us
our my we you i please show give tell list find get display report all any some total number count
counted counting flows flow connection connections session sessions network traffic data volume
bytes byte packets packet went go goes going gone sent send sending sends receive receives received
receiving use used uses using hit hits have has had see seen appear appears appeared overall
question can could would should will in percent percentage share fraction proportion portion
average mean typical median largest biggest smallest maximum minimum max min longest shortest
different distinct unique per each every grouped group break down breakdown top most least fewest
busiest more less ratio compared versus vs size big small long last lasts duration time port ports
service services protocol protocols category categories kind kinds type types destination source
dst src server servers client clients transfer transferred transfers value values amount amounts
so far whole entire altogether combined sum incoming outgoing inbound outbound reply replies
response responses one single way only just also both either other else across within involving
involve involved made make carried carry carrying carries lasted lasting happened happen occur
occurred occurs exist exists existed observed recorded captured logged seen over via through queries
query requests request have get got gets give gives showing went
'''.split())

_WORD = r"[a-z][a-z0-9\-']*"
COUNT_CUE = re.compile(r'\b(how many|number of|count of|count|total number of)\s+(?:\w+\s+){0,2}?'
                       r'(flows?|connections?|sessions?)\b')


def _num(s):
    return float(s.replace(',', ''))


def _int(v):
    return int(v) if float(v).is_integer() else v


# ------------------------------------------------------------------ the parser
class _Text:
    """The question with used spans blanked out, so later rules never reuse a word."""

    def __init__(self, s):
        self.s = s

    def take(self, m_or_span):
        a, b = m_or_span.span() if hasattr(m_or_span, 'span') else m_or_span
        self.s = self.s[:a] + ' ' + '#' * max(0, b - a - 2) + ' ' + self.s[b:] if b - a > 2 else self.s[:a] + ' ' * (b - a) + self.s[b:]

    def negated_before(self, start):
        before = self.s[max(0, start - 22):start]
        return bool(re.search(r'\b(not|except|excluding|other than|besides|apart from|not counting)\s+'
                              r'(?:(?:on|to|from|the|a|any|port|ports|flows?|traffic|using|use|used|with|over|via|that|are|is|were|counting|going)\s+)*$', before))


def normalize(text):
    t = ' ' + text.lower().strip() + ' '
    t = t.replace('’', "'")
    for a, b in (("n't", ' not'), ("what's", 'what is'), ("it's", 'it is'), ("there's", 'there is')):
        t = t.replace(a, b)
    t = re.sub(r'\bnon[- ]', 'not ', t)
    t = re.sub(r'(\d),(\d{3})', r'\1\2', t)                 # 1,000 -> 1000
    t = re.sub(r'(\d)(kb|mb|gb|kib|mib|gib|ms|b)\b', r'\1 \2', t)   # 10kb -> 10 kb
    t = re.sub(r'[?!;:"()]', ' ', t)
    t = re.sub(r',', ' , ', t)
    t = re.sub(r'(?<!\d)\.(?!\d)', ' ', t)                  # keep 1.5 and 10.0.0.5
    return re.sub(r'\s+', ' ', t)


UNSUPPORTED = [
    (r'\b\d{1,3}(?:\.\d{1,3}){3}\b', 'the data has no IP addresses'),
    (r'\b(ip|ips|ip address|ip addresses|subnet|subnets|mac address)\b', 'the data has no IP addresses'),
    (r'\b(host|hosts|device|devices|user|users|machine|machines|computer|computers|employee|employees)\b',
     'the data has no hosts or users'),
    (r'\b(last|past|previous|next)\s+(\d+\s+)?(second|seconds|minute|minutes|hour|hours|day|days|week|weeks|'
     r'month|months)\b', 'the data has no timestamps'),
    (r'\b(per|each|every|an|a)\s+(hour|day|minute|week|month)\b', 'the data has no timestamps'),
    (r'\b(yesterday|today|tonight|tomorrow|this morning|last night|recently|over time|trend|hourly|daily|weekly|'
     r'when)\b', 'the data has no timestamps'),
    (r'\b(january|february|march|april|may|june|july|august|september|october|november|december|'
     r'jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)\b(\s+\d{1,2})?', 'the data has no dates'),
    (r'\b(latency|jitter|rtt|round trip|packet loss|loss rate|delay|throughput|speed|bandwidth usage)\b',
     'the data has no latency or speed measurements'),
    (r'\b(youtube|netflix|facebook|instagram|tiktok|zoom|teams|slack|google|spotify|whatsapp|twitter|'
     r'amazon|steam|discord|chrome|firefox|application|applications|app|apps)\b',
     'the data has no application names, only port numbers'),
    (r'\b(country|countries|city|location|geo|asn)\b', 'the data has no locations'),
]


def _refusal(t):
    for pat, why in UNSUPPORTED:
        if re.search(pat, t):
            return why
    return None


def _cmp_op(word):
    w = word.strip()
    if w in GE:
        return 'ge'
    if w in LE:
        return 'le'
    if w in GT:
        return 'gt'
    return 'lt'


def _slots(T):
    """Find numeric conditions, ports, services, categories, protocols. Returns a list of slots:
    {'field', 'value', 'neg', 'pos'} for set-like fields, or ready filters for numeric ones."""
    s = T.s
    numeric, sets = [], []
    cmp_words = '|'.join(re.escape(w) for w in sorted(GT + GE + LT + LE, key=len, reverse=True))
    bu = '|'.join(sorted(BYTE_UNITS, key=len, reverse=True))
    tu = '|'.join(sorted(TIME_UNITS, key=len, reverse=True))

    # ranges: between A and B <unit>, from A <unit> to B <unit>
    for unit_re, kind in ((bu, 'bytes'), (tu, 'time'), (r'packets?', 'pkts')):
        pat = (rf'\b(?:between|from)\s+([\d.]+)\s*(?:({unit_re})\s+)?(?:and|to)\s+([\d.]+)\s*({unit_re})\b')
        for m in re.finditer(pat, T.s):
            u2 = m.group(4)
            u1 = m.group(2) or u2
            if kind == 'bytes':
                lo, hi, fld = _num(m.group(1)) * BYTE_UNITS[u1], _num(m.group(3)) * BYTE_UNITS[u2], 'TOTAL_BYTES'
            elif kind == 'time':
                lo, hi, fld = (_num(m.group(1)) * TIME_UNITS[u1], _num(m.group(3)) * TIME_UNITS[u2],
                               'FLOW_DURATION_MILLISECONDS')
            else:
                lo, hi, fld = _num(m.group(1)), _num(m.group(3)), 'TOTAL_PKTS'
            numeric.append(f(fld, 'between', [_int(lo), _int(hi)]))
            T.take(m)
    # comparisons: <cmp> N <unit>
    for unit_re, kind in ((bu, 'bytes'), (tu, 'time'), (r'packets?', 'pkts')):
        pat = rf'\b({cmp_words})\s+([\d.]+)\s*({unit_re})\b(?:\s+of\s+(?:traffic|data))?'
        for m in re.finditer(pat, T.s):
            op = _cmp_op(m.group(1))
            v = _num(m.group(2))
            if kind == 'bytes':
                numeric.append(f('TOTAL_BYTES', op, _int(v * BYTE_UNITS[m.group(3)])))
            elif kind == 'time':
                numeric.append(f('FLOW_DURATION_MILLISECONDS', op, _int(v * TIME_UNITS[m.group(3)])))
            else:
                numeric.append(f('TOTAL_PKTS', op, _int(v)))
            T.take(m)
    for m in re.finditer(r'\b(single[- ]packet|one[- ]packet|1[- ]packet)\b', T.s):
        numeric.append(f('TOTAL_PKTS', 'eq', 1))
        T.take(m)
    for m in re.finditer(r'\b(with\s+)?(no|without( a| any)?)\s+(reply|replies|response|responses|answer|answers)\b'
                         r'|\bunanswered\b|\bone[- ]way\b|\bnever answered\b', T.s):
        numeric.append(f('OUT_PKTS', 'eq', 0))
        T.take(m)

    # explicit ports: [source|destination] port(s) N[, N][ and/or N]
    for m in re.finditer(r'\b(source |src |destination |dst |from )?(source |src )?ports?\s+'
                         r'((?:\d{1,5}(?:\s*(?:,|and|or)\s*)?)+)', T.s):
        side = 'L4_SRC_PORT' if ((m.group(1) or '') + (m.group(2) or '')).strip() in (
            'source', 'src', 'from', 'from source', 'from src') else 'L4_DST_PORT'
        if side == 'L4_DST_PORT' and re.search(r'\bfrom\s*$', T.s[max(0, m.start() - 6):m.start()]):
            side = 'L4_SRC_PORT'
        nums = [int(x) for x in re.findall(r'\d{1,5}', m.group(3)) if int(x) <= 65535]
        if nums:
            sets.append({'field': side, 'value': nums, 'neg': T.negated_before(m.start()), 'pos': m.start()})
            T.take(m)

    # services (destination ports), longest first
    for name in sorted(SERVICES, key=len, reverse=True):
        for m in re.finditer(rf'\b{re.escape(name)}\b', T.s):
            sets.append({'field': 'L4_DST_PORT', 'value': list(SERVICES[name]), 'neg': T.negated_before(m.start()),
                         'pos': m.start(), 'service': name})
            T.take(m)
    for name in sorted(CATEGORIES, key=len, reverse=True):
        for m in re.finditer(rf'\b{re.escape(name)}\b', T.s):
            sets.append({'field': 'DST_CATEGORY', 'value': [CATEGORIES[name]], 'neg': T.negated_before(m.start()),
                         'pos': m.start()})
            T.take(m)
    for name, num in PROTOCOLS.items():
        for m in re.finditer(rf'\b{name}\b', T.s):
            sets.append({'field': 'PROTOCOL', 'value': [num], 'neg': T.negated_before(m.start()), 'pos': m.start()})
            T.take(m)
    return numeric, sets


def _merge(sets):
    """Same field, not negated -> one 'in' (A or B). Negated -> 'ne' / 'not_in'."""
    out = []
    for neg in (False, True):
        by = {}
        for x in sets:
            if x['neg'] == neg:
                by.setdefault(x['field'], []).extend(x['value'])
        for fld, vals in by.items():
            vals = sorted(set(vals))
            if neg:
                out.append(f(fld, 'ne', vals[0]) if len(vals) == 1 else f(fld, 'not_in', vals))
            else:
                out.append(f(fld, 'eq', vals[0]) if len(vals) == 1 else f(fld, 'in', vals))
    return out


GROUP_NOUN = [  # phrase -> group field; longest first
    ('destination ports', 'L4_DST_PORT'), ('destination port', 'L4_DST_PORT'), ('source ports', 'L4_SRC_PORT'),
    ('source port', 'L4_SRC_PORT'), ('ports', 'L4_DST_PORT'), ('port', 'L4_DST_PORT'),
    ('services', 'DST_SERVICE'), ('service', 'DST_SERVICE'), ('protocols', 'PROTOCOL'), ('protocol', 'PROTOCOL'),
    ('categories', 'DST_CATEGORY'), ('category', 'DST_CATEGORY'),
]
_GN = '|'.join(re.escape(p) for p, _ in GROUP_NOUN)
_GMAP = dict(GROUP_NOUN)


def _measure_field(s):
    """What quantity the words point at (for sum/mean/min/max/median/percentile)."""
    if re.search(r'\b(incoming|inbound|in)\s+(bytes|traffic|data|volume)\b|\b(incoming|inbound)\b', s) \
            and not re.search(r'\bpackets?\b', s):
        return 'IN_BYTES'
    if re.search(r'\b(outgoing|outbound|reply|response)\s+(bytes|traffic|data|volume)\b|\b(outgoing|outbound)\b', s) \
            and not re.search(r'\bpackets?\b', s):
        return 'OUT_BYTES'
    if re.search(r'\bpackets?\b', s):
        if re.search(r'\b(incoming|inbound)\b', s):
            return 'IN_PKTS'
        if re.search(r'\b(outgoing|outbound)\b', s):
            return 'OUT_PKTS'
        return 'TOTAL_PKTS'
    if re.search(r'\b(duration|durations|long|longest|shortest|last|lasts|time)\b', s):
        return 'FLOW_DURATION_MILLISECONDS'
    if re.search(r'\b(bytes?|traffic|data|volume|size|sizes|big|biggest|largest|smallest|large|small)\b', s):
        return 'TOTAL_BYTES'
    return None


def parse(text):
    t = normalize(text)
    why = _refusal(t)
    if why:
        return unsupported(why)
    T = _Text(t)

    # ---- firewall what-if
    if re.search(r'\b(block|blocks|blocked|blocking|deny|denies|denied|denying|firewall|close|closing|drop)\b', t) and \
            re.search(r'\b(what if|what happens|what would|simulate|suppose|if we|if the|imagine|preview)\b', t):
        numeric, sets = _slots(T)
        block = _merge([dict(x, neg=False) for x in sets]) + numeric
        if not block:
            return not_understood('nothing recognised to block')
        T.s = re.sub(r'\b(what|if|happens|happen|would|simulate|simulating|suppose|imagine|preview|we|the|block|'
                     r'blocks|blocked|blocking|deny|denies|denied|denying|firewall|close|closing|drop|and|or|,|'
                     r'all|traffic|flows?)\b', ' ', T.s)
        left = [w for w in re.findall(_WORD, T.s) if w not in FILLER]
        if left:
            return not_understood('did not understand: ' + ', '.join(left))
        return whatif(block)

    numeric, sets = _slots(T)
    filters = _merge(sets) + numeric
    s = T.s     # what is left after the slots

    # ---- shape: ratio, compare, ranking, grouping
    group_by, shape, order, limit = None, None, None, None
    proto_or_svc = [x for x in sets if not x['neg']]

    m_ratio = re.search(r'\bratio\b', s)
    m_more = re.search(r'\b(more|less|fewer|bigger|larger)\b', s)
    same_field = {}
    for x in proto_or_svc:
        same_field.setdefault(x['field'], []).append(x)
    pair = next((v for v in same_field.values() if len(v) >= 2), None)

    if m_ratio and pair:
        fld = pair[0]['field']
        group_by = 'DST_SERVICE' if fld == 'L4_DST_PORT' else fld
        shape = 'ratio'
        T.take(m_ratio)
    elif pair and re.search(r'\bcompare|comparison|versus|vs\b', s):
        fld = pair[0]['field']
        group_by, shape = ('DST_SERVICE' if fld == 'L4_DST_PORT' else fld), 'table'
        T.take(re.search(r'\bcompare|comparison|versus|vs\b', T.s))
    elif pair and m_more and re.search(r'\bor\b', t):
        fld = pair[0]['field']
        group_by = 'DST_SERVICE' if fld == 'L4_DST_PORT' else fld
        shape, order, limit = 'top', ('asc' if m_more.group(1) in ('less', 'fewer') else 'desc'), 1
        T.take(m_more)
    else:
        # top N <noun> / N busiest <noun> / which <noun> ... most|least
        m_top = re.search(rf'\b(?:top|first|biggest|largest)\s+(\d+)\s+(?:(?!source|destination|src|dst)\w+\s+)?({_GN})\b', T.s) or \
            re.search(rf'\b(?:top)\s+({_GN})\b', T.s) or \
            re.search(rf'\b(\d+)\s+(?:busiest|biggest|largest|most used|most active|top|heaviest)\s+({_GN})\b', T.s)
        m_which = re.search(rf'\b(?:which|what)\s+({_GN})\b', T.s)
        m_sup = re.search(rf'\b(busiest|most used|most active|most common|least used|least active|least common|'
                          rf'rarest)\s+({_GN})\b', T.s)
        if m_top:
            g = m_top.groups()
            if len(g) == 2:
                limit, noun = int(g[0]), g[1]
            else:
                limit, noun = 10, g[0]
            group_by, shape, order = _GMAP[noun], 'top', 'desc'
            T.take(m_top)
        elif m_sup and not m_which:
            group_by, shape, limit = _GMAP[m_sup.group(2)], 'top', 1
            order = 'asc' if m_sup.group(1).startswith('least') or m_sup.group(1) == 'rarest' else 'desc'
            T.take(m_sup)
        elif m_which and re.search(r'\b(most|least|fewest|highest|lowest|busiest|largest|biggest|smallest|'
                                    r'longest|shortest|more|less|popular|common|rarest)\b', T.s):
            group_by, shape, limit = _GMAP[m_which.group(1)], 'top', 1
            order = 'asc' if re.search(r'\b(least|fewest|lowest|smallest|shortest|less|rarest)\b', T.s) else 'desc'
            T.take(m_which)
            T.s = re.sub(r'\b(popular|common)\b', ' ', T.s)
        else:
            m_grp = re.search(rf'\b(?:per|by|for each|for every|each|every|grouped by|broken down by|'
                              rf'split by)\s+(?:the\s+)?({_GN})\b', T.s)
            if m_grp:
                group_by, shape = _GMAP[m_grp.group(1)], 'table'
                T.take(m_grp)
    s = T.s

    # ---- measure
    op, fld, p, of = 'count', None, None, None
    m_pct = re.search(r'\b(\d{1,2})(?:st|nd|rd|th)?\s+percentile\b', s)
    if re.search(r'\b(share|percent|percentage|fraction|proportion|portion|how much of)\b', s) and shape is None:
        op = 'share'
        of = 'bytes' if re.search(r'\b(traffic|bytes?|data|volume)\b', s) else 'flows'
    elif re.search(r'\b(different|distinct|unique)\b', s):
        op = 'distinct'
        m_d = re.search(rf'\b(?:different|distinct|unique)\s+({_GN})\b', s)
        if not m_d:
            return not_understood('distinct of what?')
        fld = _GMAP[m_d.group(1)]
        T.take(m_d)
    elif m_pct:
        op, p = 'percentile', int(m_pct.group(1))
        fld = _measure_field(s.replace(m_pct.group(0), ' ')) or 'TOTAL_BYTES'
        T.take(m_pct)
    elif re.search(r'\bmedian\b', s):
        op, fld = 'median', _measure_field(s) or 'TOTAL_BYTES'
    elif re.search(r'\b(average|mean|typical|on average|avg)\b', s):
        op, fld = 'mean', _measure_field(s) or 'TOTAL_BYTES'
    elif shape is None and re.search(r'\b(largest|biggest|maximum|max|longest|highest)\b', s):
        op, fld = 'max', _measure_field(s) or 'TOTAL_BYTES'
    elif shape is None and re.search(r'\b(smallest|minimum|min|shortest|lowest)\b', s):
        op, fld = 'min', _measure_field(s) or 'TOTAL_BYTES'
    elif re.search(r'\b(how much|how many bytes|how many packets|total bytes|total packets|sum of|amount of|'
                   r'volume|bandwidth)\b', s) or \
            re.search(r'\b(traffic|bytes|data|packets)\b', s) and not COUNT_CUE.search(s):
        if shape in ('top', 'table', 'ratio') and re.search(r'\b(by|in)\s+(number of\s+)?(flows?|connections?)\b', s):
            op = 'count'
        else:
            op, fld = 'sum', _measure_field(s) or 'TOTAL_BYTES'
    if shape in ('top',) and op == 'count' and re.search(r'\b(longest|shortest)\b', s):
        op, fld = 'mean', 'FLOW_DURATION_MILLISECONDS'

    # ---- leftovers: anything meaningful still unused means we did not understand
    s = T.s
    s = re.sub(r'\b\d+(\.\d+)?\b', lambda m: m.group(0) if not re.search(r'\d', m.group(0)) else ' ', s)
    neg_ok = set(re.findall(r'\b(?:not|except|excluding|besides|other|apart|counting)\b', s)) \
        if any(x['neg'] for x in sets) else set()
    left = [w for w in re.findall(_WORD, s) if w not in FILLER and w not in neg_ok]
    if left:
        return not_understood('did not understand: ' + ', '.join(left))
    has_cue = bool(filters) or group_by or op != 'count' or re.search(
        r'\b(how many|number of|count|flows?|connections?|sessions?|total)\b', t)
    if not has_cue:
        return not_understood('not a measurable question')
    if shape is None:
        shape = 'number'
    return query(op, fld, filters, group_by=group_by, shape=shape, order=order, limit=limit, p=p, of=of)


if __name__ == '__main__':
    from ir import read_as
    for line in sys.argv[1:] or [input('> ')]:
        print(read_as(parse(line)))
