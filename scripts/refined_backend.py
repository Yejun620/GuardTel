#!/usr/bin/env python3
"""Audited JSON-lines entry point for the selected refinement export."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle',type=Path,default=ROOT/'artifacts/research/guard_refinement_v1')
    parser.add_argument('--text')
    args=parser.parse_args()
    from scripts.guard_refinement_worker import boundary
    attempts=boundary()
    from app.refinement_service import RefinementService
    from app.query_dsl import parse
    service=RefinementService(args.bundle)
    def handle(payload):
        try:
            if not isinstance(payload,dict) or set(payload) not in ({'text'},{'query'}):
                raise ValueError('Provide exactly one text or query field')
            if 'text' in payload:
                if not isinstance(payload['text'],str) or len(payload['text'])>2000:
                    raise ValueError('Query text must contain at most 2000 characters')
                q=parse(payload['text'])
            else:q=payload['query']
            if not isinstance(q,dict):raise ValueError('Query must be an object')
            result=service.ask(q)
            if attempts:raise PermissionError('Unexpected forbidden read')
            return dict(ok=True,record=result,scored=False)
        except (ValueError,TypeError,KeyError,PermissionError) as error:
            return dict(ok=False,error=str(error))
    if args.text is not None:
        print(json.dumps(handle(dict(text=args.text)),allow_nan=False));return
    for line in sys.stdin:
        try:result=handle(json.loads(line))
        except ValueError as error:result=dict(ok=False,error=str(error))
        print(json.dumps(result,allow_nan=False),flush=True)


if __name__=='__main__':main()
