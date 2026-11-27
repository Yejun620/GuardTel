"""One audited CPU serving subprocess; requests and query definitions via stdin."""
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]


def main():
    payload = json.load(sys.stdin)
    attempts = []
    forbidden = [ROOT/p for p in ('data', 'runs/oracle', 'docs/results', 'runs/team_final_2026-11-22',
                                   'configs/evaluation/query_split_v1/final_queries.json')]

    def hook(event, args):
        if event == 'import' and args[0] in ('guardtel.oracle', 'guardtel.offline'):
            attempts.append(args[0]); raise PermissionError('Offline module denied')
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(args[0])).resolve()
            if (any(path == f or f in path.parents for f in forbidden)
                    or any(v in path.name.lower() for v in ('truth', 'graded', 'new_final_', 'reserved_final'))):
                attempts.append(str(path)); raise PermissionError('Raw/truth/final/evaluator read denied')

    sys.addaudithook(hook)
    try:
        open(ROOT/'data/__probe__')
        raise AssertionError('Boundary missing')
    except PermissionError:
        pass
    attempts.clear()
    if payload['kind'] == 'grid':
        from app.grid_synopsis import GridSynopsis
        service = GridSynopsis(ROOT/payload['runtime'])
        rows = [service.ask(q, payload['contract']) for q in payload['queries']]
    else:
        from app.research_replay import ResearchReplay
        service = ResearchReplay(ROOT/payload['runtime'])
        fn = service.describe if payload.get('describe') else service.ask
        rows = [fn(q) for q in payload['queries']]
    offline = [m for m in ('guardtel.oracle', 'guardtel.offline') if m in sys.modules]
    if attempts or offline:
        raise AssertionError('Serving boundary violation')
    print(json.dumps(dict(rows=rows, forbidden_attempts=attempts, offline_modules_imported=offline), allow_nan=False))


if __name__ == '__main__':
    main()
