#!/usr/bin/env python3
"""Isolated serving child: retained inputs only; no oracle or score access."""
import json
import os
from pathlib import Path
import sys


def main():
    req=json.load(sys.stdin)
    root,repo=Path(req['source']).resolve(),Path(req['repository']).resolve()
    sys.path[:0]=[str(root),str(root/'src')]
    forbidden=[]
    def boundary(event,args):
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if path.is_relative_to(repo) and not path.is_relative_to(root):
                forbidden.append(str(path))
                raise PermissionError('Serving cannot open the controller workspace or original archive')
            mode=args[1]
            if path.is_relative_to(root) and isinstance(mode,str) and any(c in mode for c in 'wa+'):
                forbidden.append(str(path))
                raise PermissionError('Serving snapshot is read-only')
    sys.addaudithook(boundary)
    # Probe the actual controller archive, then clear only this deliberate rejection.
    try:
        (repo/'data/processed/nf_unsw_nb15_v2/overnight_100k/selected.csv').open()
        raise AssertionError('Boundary did not reject original records')
    except PermissionError:
        forbidden.clear()
    from app.final_demo_service import install_boundary, verified_bundle
    attempts=install_boundary()
    verified_bundle(root/'artifacts/serving/final_demo_v1')
    from app.team_scale import ScaleService
    from app.backend_api import checked_query
    from app.grid_synopsis import GridSynopsis
    service=ScaleService(root/'artifacts/serving/final_demo_v1')
    fine=GridSynopsis(root/'artifacts/research/guard_refinement_v1/synopsis')
    if fine.meta['archive_sha256']!=service.contract['archive_sha256'] or fine.meta['archive_rows']!=service.contract['archive_rows']:
        raise ValueError('Fine summary and generator refer to different archives')
    rows=[]
    def record(decision,estimate,source,reason):
        return dict(status='ok',decision=decision,estimate=estimate,source=source,reason=reason)
    for q in req['queries']:
        checked_query(q)
        records={}
        try:
            h=service.ask(q)
            records['generator_alone']=record('ANSWER',h['model_estimate'],'generated_samples','Always return the retained-pool model estimate')
            records['hybrid']=record(h['decision'],h['estimate'],h['source'],h['reason'])
            d,e,s,reason=h['decision'],h['estimate'],h['source'],h['reason']
            if d=='ANSWER' and not h['signals']['support']:
                if h['summary_supported'] and h['summary_precise'] and h['summary_estimate'] is not None:
                    d,e,s='SUMMARY',h['summary_estimate'],'legacy_tail_summary'
                else:
                    d,e,s='ABSTAIN',None,None
                reason='Chat zero-support override: model accepted with zero generated matches'
            records['chat_hybrid']=record(d,e,s,reason)
        except Exception as exc:
            for p in ('generator_alone','hybrid','chat_hybrid'):
                records[p]=dict(status='runtime_failure',decision='UNAVAILABLE',estimate=None,source=None,reason=f'{type(exc).__name__}: {exc}')
        try:
            s=fine.ask(q,service.contract)
            records['fine_summary']=record(s['decision'],s['estimate'],s['source'],
                'Exact cell total' if s['exact'] else 'Certified interval point' if s['estimate'] is not None else 'Summary interval too wide')
        except Exception as exc:
            records['fine_summary']=dict(status='runtime_failure',decision='UNAVAILABLE',estimate=None,source=None,reason=f'{type(exc).__name__}: {exc}')
        rows.append(dict(query=q,records=records))
    offline=[m for m in sys.modules if m in ('guardtel.oracle','guardtel.offline','guardtel.offline_oracle')]
    print(json.dumps(dict(rows=rows,archive_sha256=service.contract['archive_sha256'],
        archive_rows=service.contract['archive_rows'],forbidden_attempts=forbidden+attempts,
        offline_modules_imported=offline,scored=False,privacy_guarantee_claimed=False),allow_nan=False))


if __name__=='__main__':
    main()
