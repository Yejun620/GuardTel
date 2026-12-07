"""Score a parser on the parse test set.

  python sunghyun_lab/nlq2/score.py old dev        # the current studio/nlq.py, dev pile
  python sunghyun_lab/nlq2/score.py new dev        # the new parser (step 2), dev pile

Three outcomes per question:
  exact   - the parser produced the expected IR
  refused - the parser said "unsupported / not understood" (safe: no wrong answer shown)
  WRONG   - the parser produced a different IR, so a wrong answer would be shown (the dangerous one)
The test pile is graded once, at the end, with --pile test.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT), str(ROOT / 'src')]
from ir import f, normalize, query, read_as, validate, whatif  # noqa: E402

OLD_OP = {'eq': 'eq', 'in': 'in', 'gt': 'gt', 'lt': 'lt', 'ge': 'ge', 'le': 'le'}


def old_parser(text):
    """Adapter: what the current studio/nlq.py does, written as an IR. It never refuses."""
    from studio.nlq import parse
    p = parse(text)
    if p['intent'] == 'whatif':
        r = p['rules'][0]
        fs = []
        if r['protocol']:
            fs.append(f('PROTOCOL', 'eq', {'TCP': 6, 'UDP': 17, 'ICMP': 1}[r['protocol']]))
        if r['ports']:
            fs.append(f('L4_DST_PORT', 'in' if len(r['ports']) > 1 else 'eq',
                        r['ports'] if len(r['ports']) > 1 else r['ports'][0]))
        if r['category']:
            fs.append(f('DST_CATEGORY', 'eq', r['category']))
        return whatif(fs)
    q = p['query']
    agg = q['aggregate']
    fs = [f(x['column'], OLD_OP[x['operator']], x['value']) for x in q['predicates']]
    if agg['function'] == 'share':
        return query('share', filters=fs, of='flows')
    return query(agg['function'], agg['column'], fs)


def new_parser(text):
    from nlparse import parse
    return parse(text)


def main():
    which = sys.argv[1] if len(sys.argv) > 1 else 'old'
    pile = sys.argv[2] if len(sys.argv) > 2 else 'dev'
    tests = json.loads((HERE / 'parse_tests.json').read_text())[pile]
    graded = HERE / f'graded_{which}_test.json'
    if pile == 'test' and graded.exists():
        sys.exit(f'refusing: the test pile was already graded for parser={which} ({graded.name}). Graded once only.')
    parse = old_parser if which == 'old' else new_parser
    by = defaultdict(Counter)
    total = Counter()
    wrong = []
    for t in tests:
        exp = t['expect']
        got = parse(t['text'])
        if normalize(got) == normalize(exp):
            res = 'exact'
        elif got['kind'] in ('unsupported', 'not_understood'):
            res = 'refused'
        else:
            res = 'WRONG'
            wrong.append((t, got))
        by[t['type']][res] += 1
        total[res] += 1
    n = len(tests)
    print(f'parser={which}  pile={pile}  n={n}')
    print(f"{'type':12s}{'n':>4s}{'exact':>7s}{'refused':>9s}{'WRONG':>7s}")
    for typ in sorted(by):
        c = by[typ]
        print(f"{typ:12s}{sum(c.values()):4d}{c['exact']:7d}{c['refused']:9d}{c['WRONG']:7d}")
    print(f"{'ALL':12s}{n:4d}{total['exact']:7d}{total['refused']:9d}{total['WRONG']:7d}")
    print(f"exact {total['exact'] / n:.0%} · refused {total['refused'] / n:.0%} · WRONG {total['WRONG'] / n:.0%}")
    if pile == 'test':
        graded.write_text(json.dumps({'parser': which, 'n': n, 'total': dict(total),
                                      'by_type': {k: dict(v) for k, v in by.items()},
                                      'wrong': [t['id'] for t, _ in wrong]}, indent=1))
    if '--show' in sys.argv:
        print('\nWRONG ones:')
        for t, got in wrong:
            print(f"  {t['text']}\n     expected: {read_as(t['expect'])}\n     got     : {read_as(got)}")


if __name__ == '__main__':
    main()
