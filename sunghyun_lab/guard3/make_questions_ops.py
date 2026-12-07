"""DRAFT: operator-style question set chosen by Sunghyun (types the cheat sheet can check).

Types (Sunghyun's choice, 2026-11-17):
  F1 traffic per service      SUM(IN_BYTES)  WHERE dst port = service [+ protocol]
  F2 count per service/proto  COUNT          WHERE dst port = service / protocol / both
  F3 big or tiny flows        COUNT          WHERE IN_BYTES >= or < size edge [+ protocol or service]
  F6 average size per service MEAN(IN_BYTES) WHERE dst port = service [+ protocol]
Only sensible combinations (no ICMP with ports; each service with its usual protocol).
Output: questions_ops.json (not used for any evaluation until approved).
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = 20261118
# service name -> (port, usual protocol)
SERVICES = {
    'DNS': (53, 'UDP'), 'HTTP': (80, 'TCP'), 'HTTPS': (443, 'TCP'), 'SSH': (22, 'TCP'), 'SMTP': (25, 'TCP'),
    'FTP': (21, 'TCP'), 'SMB': (445, 'TCP'), 'RDP': (3389, 'TCP'), 'NTP': (123, 'UDP'), 'POP3': (110, 'TCP'),
    'IMAP': (143, 'TCP'), 'Telnet': (23, 'TCP'), 'MySQL': (3306, 'TCP'), 'SNMP': (161, 'UDP'),
    'NetBIOS': (139, 'TCP'), 'AIM': (5190, 'TCP'), 'BitTorrent': (6881, 'TCP'),
}
PROTO = {'TCP': 6, 'UDP': 17, 'ICMP': 1}
EDGES = [128, 1024, 8192, 65536]
SIZE_WORD = {128: '128 B', 1024: '1 KB', 8192: '8 KB', 65536: '64 KB'}
PER_TYPE = 45


def port(svc):
    return {'column': 'L4_DST_PORT', 'operator': 'eq', 'value': SERVICES[svc][0]}


def proto(name, op='eq'):
    return {'column': 'PROTOCOL', 'operator': op, 'value': PROTO[name]}


def f1(rng):
    s = rng.choice(list(SERVICES))
    if rng.random() < 0.5:
        return 'F1', f'How much incoming traffic (bytes) went to {s}?', 'sum', [port(s)]
    p = SERVICES[s][1]
    return 'F1', f'How much incoming traffic went to {s} over {p}?', 'sum', [proto(p), port(s)]


def f2(rng):
    r = rng.random()
    if r < 0.4:
        s = rng.choice(list(SERVICES))
        return 'F2', f'How many {s} flows?', 'count', [port(s)]
    if r < 0.6:
        p = rng.choice(['TCP', 'UDP', 'ICMP'])
        return 'F2', f'How many {p} flows?', 'count', [proto(p)]
    if r < 0.8:
        s = rng.choice(list(SERVICES))
        p = SERVICES[s][1]
        return 'F2', f'How many {p} flows to {s}?', 'count', [proto(p), port(s)]
    p = rng.choice(['TCP', 'UDP'])
    s = rng.choice([k for k, v in SERVICES.items() if v[1] == p])
    return 'F2', f'How many {p} flows that are NOT {s}?', 'count', [proto(p), {**port(s), 'operator': 'ne'}]


def f3(rng):
    e = rng.choice(EDGES)
    big = rng.random() < 0.5
    cond = {'column': 'IN_BYTES', 'operator': 'ge' if big else 'lt', 'value': e}
    word = f"{'at least' if big else 'smaller than'} {SIZE_WORD[e]}"
    r = rng.random()
    if r < 0.4:
        return 'F3', f'How many flows are {word}?', 'count', [cond]
    if r < 0.7:
        p = rng.choice(['TCP', 'UDP'])
        return 'F3', f'How many {p} flows are {word}?', 'count', [proto(p), cond]
    s = rng.choice(list(SERVICES))
    return 'F3', f'How many {s} flows are {word}?', 'count', [port(s), cond]


def f6(rng):
    s = rng.choice(list(SERVICES))
    if rng.random() < 0.6:
        return 'F6', f'What is the average size (incoming bytes) of {s} flows?', 'mean', [port(s)]
    p = SERVICES[s][1]
    return 'F6', f'What is the average size of {p} flows to {s}?', 'mean', [proto(p), port(s)]


def main():
    rng = random.Random(SEED)
    seen, out = set(), []
    for make in (f1, f2, f3, f6):
        made = tries = 0
        while made < PER_TYPE and tries < 2000:
            tries += 1
            typ, text, agg, preds = make(rng)
            q = {'aggregate': {'function': agg, 'column': None if agg == 'count' else 'IN_BYTES'}, 'predicates': preds}
            key = json.dumps(q, sort_keys=True)
            if key in seen:
                continue
            seen.add(key)
            made += 1
            out.append({'type': typ, 'text': text, **q})
    # split each type half/half into practice and test (stratified, seeded)
    by = {}
    for q in out:
        by.setdefault(q['type'], []).append(q)
    final = []
    for typ, qs in by.items():
        random.Random(SEED + 1).shuffle(qs)
        for i, q in enumerate(qs):
            q['pile'] = 'practice' if i < len(qs) // 2 else 'test'
            final.append(q)
    for i, q in enumerate(final):
        q['id'] = f'ops_{i:04d}'
        q['complexity'] = len(q['predicates'])
        q['template'] = q['type']
    (HERE / 'questions_ops.json').write_text(json.dumps({'seed': SEED, 'status': 'DRAFT - not approved',
                                                         'questions': final}, indent=1))
    return final


if __name__ == '__main__':
    qs = main()
    import collections
    print(len(qs), 'questions', dict(collections.Counter(q['type'] for q in qs)),
          dict(collections.Counter(q['pile'] for q in qs)))
