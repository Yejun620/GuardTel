"""Retained-only CPU replay. No raw records, weights or network required."""
import argparse, json, sys
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path[:0]=[str(root),str(root/'src')]
from app.grid_synopsis import GridSynopsis
from app.query_dsl import parse
service=GridSynopsis(root/'retained')
contract=json.loads((root/'contract.json').read_text())
parser=argparse.ArgumentParser()
parser.add_argument('--query',default='count where L4_SRC_PORT = 80 and OUT_PKTS >= 8')
parser.add_argument('--self-check',action='store_true')
args=parser.parse_args()
if args.self_check:
    cases=json.loads((root/'public_replay.json').read_text())
    for case in cases:
        row=service.ask(case['query'],contract)
        assert row['estimate']==case['estimate'] and row['interval']==case['interval']
    print(json.dumps(dict(passed=True,public_cases=len(cases),raw_archive_present=(root/'data').exists())))
else:
    print(json.dumps(service.ask(parse(args.query),contract),indent=2))
