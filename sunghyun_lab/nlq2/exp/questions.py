"""Experiment question set: IRs from templates, tagged inside / outside the Anchor's reach.

  python sunghyun_lab/nlq2/exp/questions.py   -> exp/questions.json  (dev / test split)

Values come from fixed lists (protocols, listed services, categories, threshold grids), never from
looking at real answers. Duration questions are left out: the duration column itself is unreliable
(about 94% zeros, the rest stuck near 4,294,951 ms).
"""
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ir import f, query, validate  # noqa: E402

SEED = 20261127
PROTOS = [6, 17, 1]
SERVICES = {'dns': [53], 'http': [80], 'https': [443], 'ssh': [22], 'ftp': [20, 21], 'smtp': [25],
            'smb': [445], 'rdp': [3389], 'snmp': [161, 162], 'ntp': [123], 'telnet': [23],
            'imap': [143, 993], 'pop3': [110, 995], 'mysql': [3306], 'bittorrent': [6881], 'aim': [5190],
            'sunrpc': [111], 'netbios': [137, 138, 139], 'ldap': [389, 636], 'sip': [5060, 5061],
            'ssdp': [1900], 'mdns': [5353]}
CATS = ['Web', 'Email', 'Database', 'Remote access & management', 'File transfer & sharing',
        'Name & network infrastructure', 'P2P, chat & discovery', 'Directory, auth & VPN']
SIZE = [128, 1024, 8192, 65536, 1048576]
PKTS = [2, 4, 10, 32, 100]
INB = [128, 1024, 8192, 65536]
FAMILIES = {   # family -> inside the Anchor's reach?
    'count1': True, 'count2': True, 'inbytes_sum': True, 'inbytes_mean': True, 'inbytes_size': True,
    'size': False, 'packets': False, 'reply': False, 'bytes_sum': False, 'pkts_sum': False,
    'stat': False, 'share': False, 'top': False, 'ratio': False,
}


def svc_filter(name):
    ports = SERVICES[name]
    return f('L4_DST_PORT', 'eq' if len(ports) == 1 else 'in', ports[0] if len(ports) == 1 else ports)


def scope(r):
    """One base condition: a protocol, a service or a category."""
    k = r.choice(['proto', 'svc', 'svc', 'cat'])
    if k == 'proto':
        return [f('PROTOCOL', 'eq', r.choice(PROTOS))]
    if k == 'svc':
        return [svc_filter(r.choice(list(SERVICES)))]
    return [f('DST_CATEGORY', 'eq', r.choice(CATS))]


def cmp(r):
    return r.choice(['gt', 'lt'])


def make(family, r):
    if family == 'count1':
        return query(filters=scope(r))
    if family == 'count2':
        return query(filters=[f('PROTOCOL', 'eq', r.choice([6, 17])), svc_filter(r.choice(list(SERVICES)))])
    if family == 'inbytes_sum':
        return query('sum', 'IN_BYTES', scope(r))
    if family == 'inbytes_mean':
        return query('mean', 'IN_BYTES', scope(r))
    if family == 'inbytes_size':
        return query(filters=scope(r) + [f('IN_BYTES', r.choice(['ge', 'lt']), r.choice(INB))])
    if family == 'size':
        return query(filters=scope(r) + [f('TOTAL_BYTES', cmp(r), r.choice(SIZE))])
    if family == 'packets':
        return query(filters=scope(r) + [f('TOTAL_PKTS', cmp(r), r.choice(PKTS))])
    if family == 'reply':
        return query(filters=scope(r) + [f('OUT_PKTS', 'eq', 0)])
    if family == 'bytes_sum':
        return query('sum', 'TOTAL_BYTES', scope(r))
    if family == 'pkts_sum':
        return query('sum', 'TOTAL_PKTS', scope(r))
    if family == 'stat':
        op = r.choice(['max', 'median', 'percentile'])
        return query(op, r.choice(['TOTAL_BYTES', 'TOTAL_PKTS']), scope(r), p=90 if op == 'percentile' else None)
    if family == 'share':
        return query('share', filters=scope(r), of=r.choice(['flows', 'bytes']))
    if family == 'top':
        g = r.choice(['DST_SERVICE', 'L4_DST_PORT', 'PROTOCOL', 'DST_CATEGORY'])
        k = 1 if g == 'PROTOCOL' else r.choice([1, 3, 5])
        meas = r.choice([('count', None), ('sum', 'TOTAL_BYTES')])
        fs = [] if g == 'PROTOCOL' or r.random() < 0.6 else [f('PROTOCOL', 'eq', r.choice([6, 17]))]
        return query(meas[0], meas[1], fs, group_by=g, order='desc', limit=k)
    if family == 'ratio':
        if r.random() < 0.5:
            a, b = r.sample(PROTOS, 2)
            return query(filters=[f('PROTOCOL', 'in', [a, b])], group_by='PROTOCOL', shape='ratio')
        a, b = r.sample(['dns', 'http', 'ssh', 'ftp', 'smtp', 'aim', 'bittorrent', 'https', 'ntp', 'sunrpc'], 2)
        return query(filters=[f('L4_DST_PORT', 'in', [SERVICES[a][0], SERVICES[b][0]])], group_by='L4_DST_PORT',
                     shape='ratio')
    raise ValueError(family)


def main(per_family=40):
    r = random.Random(SEED)
    seen, items = set(), []
    for fam in FAMILIES:
        tries = 0
        n = 0
        while n < per_family and tries < 2000:
            tries += 1
            ir = make(fam, r)
            key = json.dumps(ir, sort_keys=True)
            if key in seen:
                continue
            assert not validate(ir), (fam, validate(ir))
            seen.add(key)
            items.append({'family': fam, 'in_anchor': FAMILIES[fam], 'ir': ir})
            n += 1
    r.shuffle(items)
    for i, it in enumerate(items):
        it['id'] = f'q{i:04d}'
        it['pile'] = 'dev' if i % 2 == 0 else 'test'
    out = HERE / 'questions.json'
    out.write_text(json.dumps(items, indent=1))
    dev = sum(1 for x in items if x['pile'] == 'dev')
    print(f'{len(items)} questions ({dev} dev, {len(items) - dev} test) -> {out}')
    by = {}
    for x in items:
        by[x['family']] = by.get(x['family'], 0) + 1
    print(by)


if __name__ == '__main__':
    main()
