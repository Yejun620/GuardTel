"""Look at GuardTel-3's questions and cheat sheet in a readable way (no raw data, no answers).

  python sunghyun_lab/guard3/show.py questions            # v1 questions, first 20
  python sunghyun_lab/guard3/show.py questions v2 test 50 # v2, test pile only, 50 rows
  python sunghyun_lab/guard3/show.py sheet                # cheat sheet overview + biggest boxes
  python sunghyun_lab/guard3/show.py sheet dns            # boxes for a service name or port number
"""
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[1] / 'src')]
from studio import ports as P  # noqa: E402
from studio.engine import describe  # noqa: E402
from studio.guard3 import EDGES, fits  # noqa: E402
from studio.nlq import SERVICE_ALIASES  # noqa: E402

SIZE = ['<128 B', '128 B–1 KB', '1–8 KB', '8–64 KB', '≥64 KB']


def questions(version='v1', pile=None, n=20):
    path = HERE / ('questions.json' if version == 'v1' else 'questions_v2.json')
    qs = json.loads(path.read_text())['questions']
    if pile:
        qs = [q for q in qs if q['pile'] == pile]
    piles = collections.Counter(q['pile'] for q in qs)
    aggs = collections.Counter(q['aggregate']['function'] for q in qs)
    print(f'{path.name}: {len(qs)} questions  piles {dict(piles)}  aggregates {dict(aggs)}')
    print(f"cheat sheet can answer {sum(fits(q) for q in qs)} of them exactly\n")
    print(f"{'id':12s} {'pile':9s} {'fits':5s} question")
    for q in qs[:int(n)]:
        print(f"{q['id']:12s} {q['pile']:9s} {'yes' if fits(q) else '-':5s} {describe(q)}")
    if len(qs) > int(n):
        print(f'... {len(qs) - int(n)} more (add a bigger number to see more)')


def sheet(filter_=None):
    data = json.loads((HERE / 'artifacts/summary_table.json').read_text())
    meta, cells = data['meta'], data['cells']
    print(f"Cheat sheet: {meta['boxes']} boxes, privacy budget ε = {meta['epsilon_total']} "
          f"(count {meta['epsilon_count']} + bytes {meta['epsilon_sum']}), built from {meta['archive_rows']:,} flows")
    print('Box = protocol | destination service | incoming-byte size.  Values include random noise (±~2 flows).\n')
    rows = []
    for k, (n, b) in cells.items():
        proto, cls, bucket = k.split('|')
        port = int(P.class_to_port(cls, __import__('random').Random(0)))
        name = P.service_of(port) if cls.isdigit() else f'range {cls}'
        rows.append((proto, cls, name, int(bucket), n, b))
    if filter_:
        f = filter_.lower()
        ports = SERVICE_ALIASES.get(f) or ([int(f)] if f.isdigit() else [])
        classes = {P.port_class(p) for p in ports}
        rows = [r for r in rows if r[1] in classes or f in r[2].lower()]
        if not rows:
            print('No boxes match. Try a port number (53) or a service (dns, ssh, smtp).')
            return
        print(f'Boxes for "{filter_}":')
    else:
        rows = sorted(rows, key=lambda r: -r[4])[:25]
        print('25 biggest boxes:')
    print(f"{'protocol':8s} {'service':26s} {'size':12s} {'flows':>10s} {'bytes':>14s}")
    for proto, cls, name, bk, n, b in rows:
        print(f'{proto:8s} {name[:26]:26s} {SIZE[bk]:12s} {n:10,.1f} {b:14,.0f}')
    if filter_:
        tot = sum(r[4] for r in rows)
        print(f"{'':8s} {'TOTAL':26s} {'':12s} {tot:10,.1f}")


if __name__ == '__main__':
    args = sys.argv[1:] or ['sheet']
    if args[0] == 'questions':
        questions(*(args[1:] or []))
    else:
        sheet(args[1] if len(args) > 1 else None)
