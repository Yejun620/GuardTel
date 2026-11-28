#!/usr/bin/env python3
"""Feature extraction only; retained pools/synopsis, no labels or raw reads."""
import json
import os
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]


def main():
    from scripts.guard_refinement_worker import boundary
    attempts=boundary()
    def extra(event,args):
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if any(v in path.name.lower() for v in ('labels','targets','report')):
                attempts.append(str(path));raise PermissionError('Evaluation inputs denied')
    sys.addaudithook(extra)
    payload=json.load(sys.stdin)
    from app.team_scale import ScaleService
    from app.grid_synopsis import GridSynopsis
    from app.backend_api import checked_query
    service=ScaleService(ROOT/payload['runtime']);synopsis=GridSynopsis(ROOT/payload['synopsis'])
    if synopsis.meta['archive_sha256']!=service.contract['archive_sha256']:raise ValueError('Archive mismatch')
    rows=[]
    for q in payload['queries']:
        checked_query(q);h=service.ask(q);s=synopsis.ask(q,service.contract)
        row={k:h[k] for k in ('query','model_estimate','g2_score','g2_threshold','g2_decision','signals')}
        row['legacy_hybrid_estimate']=h['estimate'];row['summary']={k:s[k] for k in ('estimate','interval','exact')};rows.append(row)
    offline=[m for m in ('guardtel.oracle','guardtel.offline') if m in sys.modules]
    if attempts or offline:raise AssertionError('Serving boundary violation')
    print(json.dumps(dict(rows=rows,forbidden_attempts=attempts,offline_modules_imported=offline),allow_nan=False))


if __name__=='__main__':main()
