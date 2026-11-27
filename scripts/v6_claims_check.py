"""V6: every number used in slides/report must match its source file (plan §5.6).

docs/reports/claims.json = {"claims": [{"id", "text", "file", "path", "value", "tol"}]}
`path` is a dotted key path, or a list of keys when a key itself contains a dot (integers index lists). Exit 1 on any mismatch,
missing file or missing key. Standard library only.
Usage: python3 scripts/v6_claims_check.py [--claims docs/reports/claims.json]
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]


def lookup(doc, path):
    node = doc
    for part in (path if isinstance(path, list) else path.split('.')):
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--claims', default=str(ROOT / 'docs/reports/claims.json'))
    ap.add_argument('--id-prefix', help='Validate one explicitly named presentation scope; default checks all historical and current claims')
    args = ap.parse_args()
    claims = json.loads(Path(args.claims).read_text())['claims']
    if args.id_prefix is not None:
        claims = [claim for claim in claims if claim['id'].startswith(args.id_prefix)]
        if not claims:
            print(json.dumps({'claims': 0, 'failures': [{'problem': 'No claims match the requested prefix'}], 'passed': False}))
            sys.exit(1)
    cache, failures = {}, []
    for c in claims:
        try:
            if c['file'] not in cache:
                cache[c['file']] = json.loads((ROOT / c['file']).read_text())
            actual = lookup(cache[c['file']], c['path'])
        except (OSError, KeyError, IndexError, ValueError) as exc:
            failures.append({'id': c['id'], 'problem': f'{type(exc).__name__}: {exc}'})
            continue
        expected, tol = c['value'], c.get('tol', 0)
        ok = (abs(actual - expected) <= tol) if isinstance(expected, (int, float)) and not isinstance(expected, bool) \
            and isinstance(actual, (int, float)) else actual == expected
        if not ok:
            failures.append({'id': c['id'], 'expected': expected, 'actual': actual, 'tol': tol})
    print(json.dumps({'claims': len(claims), 'failures': failures, 'passed': not failures}, indent=1, ensure_ascii=False))
    sys.exit(0 if not failures else 1)


if __name__ == '__main__':
    main()
