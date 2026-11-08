"""GuardTel terminal interface.

    python -m app.cli ask "count where PROTOCOL = 17 and L4_DST_PORT = 53"
    python -m app.cli demo            # the predeclared demo queries
    python -m app.cli log [-n 10]     # recent decisions
Run with .conda-inference/bin/python from the repository root.
"""
import argparse
import json
from pathlib import Path

from .decision_log import DecisionLog
from .query_dsl import QueryError, render

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / 'app/demo_queries.json'


def show(record, title=None):
    badge = '✅ ANSWER ' if record['decision'] == 'ANSWER' else '⛔ ABSTAIN'
    est = record['estimate']
    print(('\n## ' + title) if title else '')
    print(f"query    : {render(record['query'])}")
    print(f"decision : {badge}  ({record['reason']})")
    if record['decision'] == 'ANSWER':
        print(f"answer   : {est:,.1f}" if est is not None else 'answer   : undefined')
    else:
        print(f"estimate : {est:,.1f}  (withheld)" if est is not None else 'estimate : undefined')
    s = record['signals']
    fmt = lambda x: 'inf' if x is None else f'{x:.3g}'  # noqa: E731
    print(f"signals  : support≈{s['support']:.1f}  variation={fmt(s['s_var'])}  "
          f"seed disagreement={fmt(s['d_seed'])}  all disagreement={fmt(s['d_all'])}  oov={int(s['oov'])}")
    print(f"score    : {fmt(record['score'])} vs threshold {record['threshold']:.3f}   ({record['latency_ms']} ms)")


def main():
    ap = argparse.ArgumentParser(prog='python -m app.cli')
    sub = ap.add_subparsers(dest='cmd', required=True)
    a = sub.add_parser('ask'); a.add_argument('query'); a.add_argument('--no-log', action='store_true')
    a.add_argument('--json', action='store_true')
    d = sub.add_parser('demo'); d.add_argument('--no-log', action='store_true')
    lg = sub.add_parser('log'); lg.add_argument('-n', type=int, default=10)
    args = ap.parse_args()
    if args.cmd == 'log':
        for r in DecisionLog().tail(args.n):
            print(r['ts'], r['decision'], render(r['query']))
        return
    from .service import default_service
    service = default_service('cli')
    if args.cmd == 'ask':
        try:
            record = service.ask(args.query, log=not args.no_log)
        except QueryError as exc:
            raise SystemExit(f'Query error: {exc}')
        print(json.dumps(record, indent=1)) if args.json else show(record)
    else:
        for item in json.loads(DEMO.read_text())['queries']:
            show(service.ask(item['query'], log=not args.no_log), f"{item['key']} — {item['title']}")


if __name__ == '__main__':
    main()
