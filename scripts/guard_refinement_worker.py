#!/usr/bin/env python3
"""Audited retained-only features and all preregistered refinement decisions."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/'src')]


def boundary():
    attempts = []
    forbidden = [ROOT/p for p in ('data','runs/oracle','docs/results','runs/team_final_2026-11-22',
                                  'runs/team_research_2026-11-26/fresh_final','runs/guard_refinement_2026-11-27/final')]
    def hook(event,args):
        if event=='import' and args[0] in ('guardtel.oracle','guardtel.offline'):
            attempts.append(args[0]);raise PermissionError('Offline imports denied')
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path = Path(os.fsdecode(args[0])).resolve()
            if (any(path==p or p in path.parents for p in forbidden) or
                    any(word in path.name.lower() for word in ('truth','graded','reserved_','new_final_','final_queries','analysis'))):
                attempts.append(str(path));raise PermissionError('Offline and reserved reads denied')
    sys.addaudithook(hook)
    for fn in (lambda:open(ROOT/'data/__probe__'),lambda:__import__('guardtel.oracle')):
        try:fn();raise AssertionError('Boundary inactive')
        except PermissionError:pass
    attempts.clear()
    return attempts


def load_synopses(specifications, contract):
    from app.grid_synopsis import GridSynopsis
    from app.adaptive_synopsis import AdaptiveSynopsis
    result = {}
    for name,spec in specifications.items():
        path = ROOT/spec['path']
        if hashlib.sha256((path/'metadata.json').read_bytes()).hexdigest()!=spec['metadata_sha256']:
            raise ValueError('Synopsis metadata changed')
        cls = AdaptiveSynopsis if spec['kind']=='boxes' else GridSynopsis
        result[name] = cls(path)
        if result[name].meta['archive_sha256']!=contract['archive_sha256']:
            raise ValueError('Archive mismatch')
    return result


def main():
    attempts = boundary()
    payload = json.load(sys.stdin)
    from app.team_scale import ScaleService
    from app.backend_api import checked_query
    from app.refined_guard import decisions
    service = ScaleService(ROOT/payload['runtime'])
    synopses = load_synopses(payload['synopses'],service.contract)
    parameters = {}
    if payload.get('parameters'):
        path = ROOT/payload['parameters']['path']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=payload['parameters']['sha256']:
            raise ValueError('Gate parameters changed')
        parameters = json.loads(path.read_text())['cutoffs'].get(payload['case'],{})
    result = []
    for query in payload['queries']:
        checked_query(query)
        h = service.ask(query)
        row = {k:h[k] for k in ('query','model_estimate','g2_score','g2_threshold','g2_decision')}
        row['legacy_hybrid_estimate'] = h['estimate']
        row['summaries'] = {name:{k:v[k] for k in ('estimate','interval','exact')}
                            for name,s in synopses.items() for v in (s.ask(query,service.contract),)}
        row['decisions'] = {name:decisions(row,s,service.contract,parameters.get(name,{}).get(query['aggregate']['function']))
                            for name,s in row['summaries'].items()}
        result.append(row)
    offline = [m for m in ('guardtel.oracle','guardtel.offline') if m in sys.modules]
    if attempts or offline:
        raise AssertionError('Serving boundary violation')
    print(json.dumps(dict(rows=result,forbidden_attempts=attempts,offline_modules_imported=offline),allow_nan=False))


if __name__=='__main__':
    main()
