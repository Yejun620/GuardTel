import argparse,json,os,sys
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path[:0]=[str(root),str(root/'src')]
def audit(event,args):
    if event=='import' and args[0] in ('guardtel.oracle','guardtel.offline'):raise PermissionError('Offline imports denied')
    if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
        path=Path(os.fsdecode(args[0])).resolve()
        if (root/'data') in path.parents or any(w in path.name.lower() for w in ('truth','graded','reserved_','final_queries')):raise PermissionError('Offline reads denied')
sys.addaudithook(audit)
from app.refinement_service import RefinementService
from app.query_dsl import parse
p=argparse.ArgumentParser();p.add_argument('--self-check',action='store_true');p.add_argument('--text');args=p.parse_args()
service=RefinementService(root)
if args.self_check:
    cases=json.loads((root/'public_replay.json').read_text())
    for case in cases:assert service.ask(case['query'])['estimate']==case['expected_estimate']
    print(json.dumps(dict(passed=True,public_cases=len(cases))));sys.exit(0)
def handle(value):
    try:
        if not isinstance(value,dict) or set(value) not in ({'text'},{'query'}):raise ValueError('Provide one text or query field')
        if 'text' in value:
            if not isinstance(value['text'],str) or len(value['text'])>2000:raise ValueError('Invalid query text')
            query=parse(value['text'])
        else:query=value['query']
        if not isinstance(query,dict):raise ValueError('Query must be an object')
        return dict(ok=True,record=service.ask(query),scored=False)
    except (ValueError,KeyError,TypeError) as error:return dict(ok=False,error=str(error))
if args.text is not None:print(json.dumps(handle(dict(text=args.text)),allow_nan=False))
else:
    for line in sys.stdin:
        try:result=handle(json.loads(line))
        except ValueError as error:result=dict(ok=False,error=str(error))
        print(json.dumps(result,allow_nan=False),flush=True)
