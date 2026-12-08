"""Round 11: a fresh, frozen question set for testing GuardTel v2 and PrvTel siblings (no data read).

All 14 round-1..7 families + the 7 round-9 shapes, 30 each, seed 20261208. Same value lists as round 10 (services
and thresholds); questions already used in rounds 1-10 are skipped.
  python sunghyun_lab/research_1206/make_round11.py     # refuses to overwrite once frozen
"""
import hashlib
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXP = HERE.parents[0] / 'nlq2' / 'exp'
sys.path[:0] = [str(EXP), str(EXP.parent)]
import questions as Q  # noqa: E402
import round9  # noqa: E402
from ir import validate  # noqa: E402

SEED10 = 20261208
PER = 30
QFILE = HERE / 'questions_round11.json'
SERVICES_V10 = {'telnet': [23], 'tftp': [69], 'kerberos': [88], 'bgp': [179], 'ldap': [389], 'ldaps': [636],
                'netbios-ssn': [139], 'mqtt': [1883], 'mysql': [3306], 'sip': [5060], 'postgres': [5432],
                'vnc': [5900], 'redis': [6379], 'irc': [6667], 'http-8081': [8081], 'mongodb': [27017],
                'db-any': [1433, 3306, 5432], 'remote-any': [22, 23, 3389, 5900]}
NEW_SIZE, NEW_PKTS, NEW_INB = [200, 900, 2500, 20000, 200000], [3, 8, 30, 100], [200, 900, 2500, 20000]


def main():
    if QFILE.exists():
        sys.exit(f'refusing: {QFILE.name} already exists (frozen).')
    import round6
    import round7
    seen = round7.used_before()
    seen |= {json.dumps(q['ir'], sort_keys=True) for q in json.loads((HERE / 'questions_round10.json').read_text())}
    for f in ('questions_round7.json', 'questions_round9.json'):
        seen |= {json.dumps(q['ir'], sort_keys=True) for q in json.loads((EXP / f).read_text())}
    old = {**Q.SERVICES, **round6.NEW_SERVICES, **round7.SERVICES_V7}
    Q.SERVICES = {**old, **{k: v for k, v in SERVICES_V10.items() if k not in old}}
    Q.SIZE = sorted(set(Q.SIZE + round6.WIDER['SIZE'] + round7.WIDER_V7['SIZE'] + NEW_SIZE))
    Q.PKTS = sorted(set(Q.PKTS + round6.WIDER['PKTS'] + round7.WIDER_V7['PKTS'] + NEW_PKTS))
    Q.INB = sorted(set(Q.INB + round6.WIDER['INB'] + round7.WIDER_V7['INB'] + NEW_INB))
    svc, size, pkts = dict(Q.SERVICES), Q.SIZE, Q.PKTS
    r = random.Random(SEED10)
    items = []
    makers = [(fam, (lambda fam=fam: Q.make(fam, r))) for fam in Q.FAMILIES] + \
             [(sh, (lambda sh=sh: round9.make(sh, r, svc, size, pkts))) for sh in round9.SHAPES]
    for fam, mk in makers:
        n = tries = 0
        while n < PER and tries < 20000:
            tries += 1
            ir = mk()
            if ir.get('shape') != 'number':
                continue
            key = json.dumps(ir, sort_keys=True)
            if key in seen:
                continue
            assert not validate(ir), validate(ir)
            seen.add(key)
            items.append({'id': f'y{len(items):04d}', 'family': fam, 'ir': ir})
            n += 1
    QFILE.write_text(json.dumps(items, indent=1))
    print(len(items), 'questions frozen ->', QFILE.name, 'sha256',
          hashlib.sha256(QFILE.read_bytes()).hexdigest())


if __name__ == '__main__':
    main()
