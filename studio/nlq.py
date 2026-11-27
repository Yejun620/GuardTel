"""#1 Ask in English: a small rule-based parser (no LLM, no API key, works offline).

parse(text) -> {'intent': 'query'|'whatif', 'query' or 'rules', 'understood': [...],
               'ignored': [...]}
It always reports what it understood, so the user can see and correct the reading.
"""
import re

from . import ports as P

SYM = {'gt': '>', 'lt': '<', 'ge': '>=', 'le': '<='}
PROTOCOLS = {'tcp': 6, 'udp': 17, 'icmp': 1}
UNITS = {'b': 1, 'byte': 1, 'bytes': 1, 'kb': 1024, 'kib': 1024, 'mb': 1024 ** 2, 'mib': 1024 ** 2,
         'gb': 1024 ** 3, 'gib': 1024 ** 3}
TIME_UNITS = {'ms': 1, 'millisecond': 1, 'milliseconds': 1, 's': 1000, 'sec': 1000, 'second': 1000,
              'seconds': 1000, 'min': 60000, 'minute': 60000, 'minutes': 60000}
SERVICE_ALIASES = {
    'http': [80], 'https': [443], 'web': None, 'dns': [53], 'ssh': [22], 'telnet': [23], 'rdp': [3389],
    'remote desktop': [3389], 'vnc': [5900], 'snmp': [161, 162], 'ntp': [123], 'dhcp': [67, 68],
    'smtp': [25], 'pop3': [110, 995], 'imap': [143, 993], 'ftp': [20, 21], 'tftp': [69], 'smb': [445],
    'netbios': [137, 138, 139], 'nfs': [2049], 'mysql': [3306], 'postgres': [5432], 'postgresql': [5432],
    'mssql': [1433], 'sql server': [1433], 'mongodb': [27017], 'redis': [6379], 'kerberos': [88],
    'ldap': [389, 636], 'radius': [1812, 1813], 'openvpn': [1194], 'wireguard': [51820], 'ipsec': [500, 4500],
    'sip': [5060, 5061], 'stun': [3478], 'bittorrent': [6881], 'torrent': [6881], 'ssdp': [1900],
    'mdns': [5353], 'memcached': [11211], 'syslog': [514], 'netflow': [2055], 'ipfix': [4739],
}
CATEGORY_ALIASES = {
    'web': P.WEB, 'email': P.MAIL, 'mail': P.MAIL, 'database': P.DB, 'databases': P.DB,
    'remote access': P.REMOTE, 'remote management': P.REMOTE, 'file sharing': P.FILE,
    'file transfer': P.FILE, 'vpn': P.AUTH_VPN, 'authentication': P.AUTH_VPN, 'voip': P.REALTIME,
    'video call': P.REALTIME, 'p2p': P.P2P_LEGACY, 'peer-to-peer': P.P2P_LEGACY,
    'telemetry': P.TELEMETRY, 'logging': P.TELEMETRY, 'infrastructure': P.INFRA,
}
STOP = set('''a an the of to in on for with and or is are was were be what how many much do does did
show me give tell please flows flow traffic connections connection there that which who when total
number count all our my we have has had it its by from at as than more less over under above below
between per network history past last any been were bytes byte packets packet would if this these
those average mean overall share percentage percent fraction'''.split())


def _num(text):
    return float(text.replace(',', ''))


def parse(text):
    t = ' ' + text.lower().strip().rstrip('?.!') + ' '
    used, understood, preds = [], [], []

    def take(span):
        used.append(span)

    # ---- intent: firewall what-if ------------------------------------------
    whatif = bool(re.search(r'\b(block|blocked|blocking|firewall|deny|close)\b', t))

    # ---- direction words --------------------------------------------------------
    side = 'dst'
    if re.search(r'\b(source|src|from) port\b', t):
        side = 'src'
    col_port = 'L4_SRC_PORT' if side == 'src' else 'L4_DST_PORT'

    # ---- explicit ports ----------------------------------------------------------
    ports = []
    for m in re.finditer(r'\bports?\s+((?:\d{1,5}(?:\s*(?:,|and|or)\s*)?)+)', t):
        nums = [int(x) for x in re.findall(r'\d{1,5}', m.group(1)) if int(x) <= 65535]
        ports += nums
        take(m.group(0))

    # ---- services and categories -------------------------------------------------
    category = None
    for name in sorted(SERVICE_ALIASES, key=len, reverse=True):
        if re.search(rf'\b{re.escape(name)}\b', t):
            if SERVICE_ALIASES[name] is None:      # 'web' is a category
                continue
            ports += SERVICE_ALIASES[name]
            take(name)
            t = re.sub(rf'\b{re.escape(name)}\b', ' ', t)
    for name in sorted(CATEGORY_ALIASES, key=len, reverse=True):
        if re.search(rf'\b{re.escape(name)}\b', t):
            category = CATEGORY_ALIASES[name]
            take(name)
            break
    ports = sorted(set(ports))

    # ---- protocol ------------------------------------------------------------------
    protocol = None
    for name, num in PROTOCOLS.items():
        if re.search(rf'\b{name}\b', t):
            protocol = name.upper()
            take(name)
            break

    # ---- aggregate -----------------------------------------------------------------
    agg = {'function': 'count', 'column': None}
    if re.search(r'\b(share|percentage|percent|fraction|what portion)\b', t):
        agg = {'function': 'share', 'column': None}
        understood.append('Answer: share of all flows')
    elif re.search(r'\b(average|mean|typical)\b.*\b(duration|long|length)\b|\bhow long\b', t):
        agg = {'function': 'mean', 'column': 'FLOW_DURATION_MILLISECONDS'}
        understood.append('Answer: average flow duration (ms)')
    elif re.search(r'\b(average|mean|typical)\b.*\b(size|bytes?)\b', t):
        agg = {'function': 'mean', 'column': 'TOTAL_BYTES'}
        understood.append('Answer: average bytes per flow (both directions)')
    elif re.search(r'\b(how much|volume|total bytes|how many bytes|bandwidth|data)\b', t):
        col = 'IN_BYTES' if re.search(r'\b(incoming|inbound|request|sent by client|in bytes)\b', t) else \
              'OUT_BYTES' if re.search(r'\b(outgoing|outbound|reply|response|out bytes)\b', t) else 'TOTAL_BYTES'
        agg = {'function': 'sum', 'column': col}
        understood.append(f'Answer: total {col}')
    else:
        understood.append('Answer: number of flows')

    # ---- size, packets, replies, duration ------------------------------------------
    unit_re = '|'.join(sorted(UNITS, key=len, reverse=True))
    for m in re.finditer(rf'\b(larger|bigger|more|greater|over|above|at least|smaller|less|fewer|under|below|at most)'
                         rf'(?: than)?\s+([\d.,]+)\s*({unit_re})\b', t):
        op = 'ge' if m.group(1) == 'at least' else 'le' if m.group(1) == 'at most' else \
             'gt' if m.group(1) in ('larger', 'bigger', 'more', 'greater', 'over', 'above') else 'lt'
        value = _num(m.group(2)) * UNITS[m.group(3)]
        preds.append({'column': 'TOTAL_BYTES', 'operator': op, 'value': value})
        take(m.group(0))
        understood.append(f'Size: total bytes {SYM[op]} {value:,.0f}')
    for m in re.finditer(r'\b(more|over|above|fewer|less|under|below)(?: than)?\s+(\d+)\s+packets?\b', t):
        op = 'gt' if m.group(1) in ('more', 'over', 'above') else 'lt'
        preds.append({'column': 'TOTAL_PKTS', 'operator': op, 'value': int(m.group(2))})
        take(m.group(0))
        understood.append(f'Packets: total packets {SYM[op]} {m.group(2)}')
    if re.search(r'\b(single[- ]packet|one packet|1 packet)\b', t):
        preds.append({'column': 'TOTAL_PKTS', 'operator': 'eq', 'value': 1})
        understood.append('Packets: exactly one packet')
    if re.search(r'\b(no reply|no response|unanswered|without (a )?(reply|response)|one[- ]way)\b', t):
        preds.append({'column': 'OUT_PKTS', 'operator': 'eq', 'value': 0})
        understood.append('No reply: OUT_PKTS = 0')
    tu = '|'.join(sorted(TIME_UNITS, key=len, reverse=True))
    for m in re.finditer(rf'\b(longer|more|over|shorter|less|under)(?: than)?\s+([\d.,]+)\s*({tu})\b', t):
        op = 'gt' if m.group(1) in ('longer', 'more', 'over') else 'lt'
        value = _num(m.group(2)) * TIME_UNITS[m.group(3)]
        preds.append({'column': 'FLOW_DURATION_MILLISECONDS', 'operator': op, 'value': value})
        take(m.group(0))
        understood.append(f'Duration {SYM[op]} {value:,.0f} ms')

    # ---- assemble --------------------------------------------------------------------
    if whatif:
        rule = {'ports': ports, 'category': category, 'side': 'any' if side == 'dst' and
                not re.search(r'\b(destination|dst|to port)\b', t) else side, 'protocol': protocol}
        if not ports and not category and not protocol:
            understood.append('Block rule: nothing recognised to block')
        else:
            understood.append('Firewall what-if: ' + ', '.join(
                [f'ports {ports}'] * bool(ports) + [f'category {category}'] * bool(category) +
                [protocol] * bool(protocol)))
        understood = [u for u in understood if not u.startswith('Answer:')]
        result = {'intent': 'whatif', 'rules': [rule]}
    else:
        if ports:
            preds.insert(0, {'column': col_port, 'operator': 'in' if len(ports) > 1 else 'eq',
                             'value': ports if len(ports) > 1 else ports[0]})
            understood.insert(0, f"{'Source' if side == 'src' else 'Destination'} port: " +
                              ', '.join(f'{p} ({P.service_of(p)})' for p in ports))
        if category:
            preds.insert(0, {'column': f"{'SRC' if side == 'src' else 'DST'}_CATEGORY", 'operator': 'eq',
                             'value': category})
            understood.insert(0, f'Service category: {category}')
        if protocol:
            preds.insert(0, {'column': 'PROTOCOL', 'operator': 'eq', 'value': PROTOCOLS[protocol.lower()]})
            understood.insert(0, f'Protocol: {protocol}')
        result = {'intent': 'query', 'query': {'aggregate': agg, 'predicates': preds}}

    leftover = t
    for span in used:
        leftover = leftover.replace(span, ' ')
    words = re.findall(r"[a-z][a-z\-']+", leftover)
    known_words = {'larger', 'bigger', 'greater', 'smaller', 'fewer', 'longer', 'shorter', 'single',
                   'reply', 'response', 'unanswered', 'without', 'block', 'blocked', 'blocking', 'firewall',
                   'deny', 'close', 'destination', 'source', 'port', 'ports', 'size', 'duration', 'long',
                   'length', 'typical', 'incoming', 'outgoing', 'inbound', 'outbound', 'volume', 'data',
                   'bandwidth', 'one-way', 'way', 'one', 'no', 'least', 'most', 'affected', 'hit', 'happen',
                   'impact', 'lose', 'stop', 'single-packet', 'went', 'go', 'goes', 'did', 'would', 'if', 'service', 'services'} | STOP
    result['ignored'] = sorted({w for w in words if w not in known_words})
    result['understood'] = understood
    return result


EXAMPLES = [
    'How many DNS flows were there?',
    'How much traffic went to SSH?',
    'What share of flows are UDP with no reply?',
    'How many TCP flows larger than 1 MB?',
    'Average size of database flows',
    'What if we block SMB and RDP?',
    'What if we block port 23?',
    'How many single-packet flows to port 445?',
]
