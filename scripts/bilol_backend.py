#!/usr/bin/env python3
"""Opt-in Bilol integration, audited JSON-lines API; policy chosen at startup.

Example: python -B scripts/bilol_backend.py --policy bilol_fine --text 'count where PROTOCOL = 6'
Requests contain exactly {"text": "..."} or {"query": {...}}. No scoring occurs.
The --batch switch is an internal exploratory comparison interface.
"""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]


def boundary():
    from scripts.guard_auto_boundary import generation_boundary
    attempts = generation_boundary()
    # Deliberate probes also exercise the newer evaluation-name exclusions.
    for name in ('data/__probe__', 'runs/__probe__/labels.json',
                 'runs/guard_refinement_2026-11-27/final/__probe__'):
        try:
            (ROOT/name).read_bytes()
            raise AssertionError('Serving boundary inactive')
        except PermissionError:
            pass
    attempts.clear()
    return attempts


def handle(service, request, attempts):
    from app.query_dsl import parse
    try:
        if not isinstance(request, dict) or set(request) not in ({'text'}, {'query'}):
            raise ValueError('Provide exactly one text or query field')
        if 'text' in request:
            text = request['text']
            if not isinstance(text, str) or len(text) > 2000:
                raise ValueError('Query text must contain at most 2000 characters')
            query = parse(text)
        else:
            query = request['query']
            if not isinstance(query, dict):
                raise ValueError('Query must be an object')
        result = service.ask(query)
        if attempts:
            raise PermissionError('Unexpected forbidden read')
        return dict(ok=True, record=result, scored=False)
    except (ValueError, TypeError, KeyError, PermissionError) as error:
        return dict(ok=False, error=str(error))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--policy', required=True,
                        choices=('legacy','fine','bilol_variance','bilol_consensus','bilol_coarse','bilol_fine'))
    parser.add_argument('--runtime', type=Path)
    parser.add_argument('--bundle', type=Path, default=ROOT/'artifacts/integration/bilol_v1')
    parser.add_argument('--text')
    parser.add_argument('--batch', action='store_true')
    args = parser.parse_args()
    attempts = boundary()
    from app.bilol_backend import BilolBackend
    service = BilolBackend(args.policy, args.runtime, args.bundle)
    if args.batch:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict) or set(payload) != {'queries'}:
            raise ValueError('Internal batch accepts queries only')
        rows = []
        for query in payload['queries']:
            records = service.compare(query)
            first = next(iter(records.values()))
            rows.append(dict(query=first['query'], evidence=first['evidence'],
                             records={name: {key: record[key] for key in
                                      ('decision','estimate','source','reason','uncertainty')}
                                      for name, record in records.items()}))
        offline = [m for m in ('guardtel.oracle','guardtel.offline') if m in sys.modules]
        if attempts or offline:
            raise AssertionError('Serving boundary violation')
        print(json.dumps(dict(rows=rows, versions=service.versions,
                              forbidden_attempts=attempts, offline_modules_imported=offline,
                              scored=False), allow_nan=False))
        return
    if args.text is not None:
        print(json.dumps(handle(service, dict(text=args.text), attempts), allow_nan=False))
        return
    for line in sys.stdin:
        try:
            result = handle(service, json.loads(line), attempts)
        except ValueError as error:
            result = dict(ok=False, error=str(error))
        print(json.dumps(result, allow_nan=False), flush=True)


if __name__ == '__main__':
    main()
