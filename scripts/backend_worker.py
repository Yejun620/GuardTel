#!/usr/bin/env python3
"""JSON-lines backend entry point and audited CPU research worker.

Example: python -B scripts/backend_worker.py --mode summary --text 'count where PROTOCOL = 6'
Without --text, requests are JSON objects containing only text or query.
The --batch option is for development experiment orchestration.
"""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]


def install_boundary():
    attempts = []
    forbidden = [ROOT / p for p in ('data', 'runs/oracle', 'docs/results',
                                   'runs/team_final_2026-11-22',
                                   'runs/team_research_2026-11-26/fresh_final')]
    def hook(event, args):
        if event == 'import' and args[0] in ('guardtel.oracle', 'guardtel.offline'):
            attempts.append(args[0]); raise PermissionError('Offline imports denied')
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(args[0])).resolve()
            if (any(path == p or p in path.parents for p in forbidden) or
                    any(word in path.name.lower() for word in ('truth', 'graded', 'reserved_final', 'new_final_', 'final_queries'))):
                attempts.append(str(path)); raise PermissionError('Raw/truth/final/evaluator reads denied')
    sys.addaudithook(hook)
    for operation in (lambda: open(ROOT / 'data/__probe__'), lambda: __import__('guardtel.oracle')):
        try:
            operation()
            raise AssertionError('Serving boundary is inactive')
        except PermissionError:
            pass
    attempts.clear()
    return attempts


def batch(payload):
    from app.team_scale import ScaleService
    from app.grid_synopsis import GridSynopsis
    from app.backend_api import checked_query, response
    service = ScaleService(payload['runtime'])
    for q in payload['queries']:
        checked_query(q)
    if payload.get('describe'):
        return [service.describe(q) for q in payload['queries']]
    grid = GridSynopsis(payload['synopsis'])
    if grid.meta['archive_sha256'] != service.contract['archive_sha256']:
        raise ValueError('Archive mismatch')
    rows = []
    controls = {name: GridSynopsis(path) for name, path in payload.get('controls', {}).items()}
    if any(g.meta['archive_sha256'] != service.contract['archive_sha256'] for g in controls.values()):
        raise ValueError('Control archive mismatch')
    for query in payload['queries']:
        h, s = service.ask(query), grid.ask(query, service.contract)
        records = {mode: response(query, mode, payload['versions'], service.contract, h, s)
                   for mode in ('hybrid', 'summary', 'summary_then_g2')}
        rows.append(dict(hybrid=h, summary=s, api=records,
                         summary_controls={name: g.ask(query, service.contract) for name, g in controls.items()}))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--mode', choices=('hybrid', 'summary', 'summary_then_g2'), default='summary')
    parser.add_argument('--runtime', type=Path)
    parser.add_argument('--synopsis', type=Path)
    parser.add_argument('--text')
    parser.add_argument('--batch', action='store_true')
    args = parser.parse_args()
    attempts = install_boundary()
    if args.batch:
        result = batch(json.load(sys.stdin))
        if attempts:
            raise AssertionError('Unexpected forbidden read')
        print(json.dumps(dict(rows=result, forbidden_attempts=attempts,
                              offline_modules_imported=[m for m in ('guardtel.oracle', 'guardtel.offline') if m in sys.modules]), allow_nan=False))
        return
    from app.backend_api import UnifiedBackend
    from app.query_dsl import parse
    service = UnifiedBackend(args.mode, args.runtime, args.synopsis)
    def handle(request):
        try:
            if not isinstance(request, dict) or set(request) not in ({'text'}, {'query'}):
                raise ValueError('Provide exactly one text or query field')
            if 'text' in request:
                if not isinstance(request['text'], str) or len(request['text']) > 2000:
                    raise ValueError('Query text must contain at most 2000 characters')
                query = parse(request['text'])
            else:
                query = request['query']
                if not isinstance(query, dict):
                    raise ValueError('Query must be an object')
            record = service.ask(query)
            if attempts:
                raise PermissionError('Unexpected forbidden read')
            return dict(ok=True, record=record, scored=False)
        except (ValueError, KeyError, TypeError, PermissionError) as exc:
            return dict(ok=False, error=str(exc))
    if args.text is not None:
        print(json.dumps(handle(dict(text=args.text)), allow_nan=False))
    else:
        for line in sys.stdin:
            try:
                result = handle(json.loads(line))
            except ValueError as exc:
                result = dict(ok=False, error=str(exc))
            print(json.dumps(result, allow_nan=False), flush=True)


if __name__ == '__main__':
    main()
