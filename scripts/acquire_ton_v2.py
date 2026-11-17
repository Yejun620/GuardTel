"""Acquire/validate the fixed public ToN V2 source in ignored storage; no models."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import ton_v2_ingest as ingest

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase',choices=('download','validate'),required=True)
    parser.add_argument('--run-dir',type=Path,default=ROOT/'runs/nf_ton_iot_v2_ingest_v1')
    args=parser.parse_args()
    run=args.run_dir.resolve()
    if not run.is_relative_to((ROOT/'runs').resolve()):
        raise ValueError('Real source artifacts must remain under ignored runs/')
    checked=subprocess.run(['git','check-ignore','--quiet',str(run/'source.zip')],cwd=ROOT)
    if checked.returncode:
        raise ValueError('Ingest destination must be Git ignored')
    contract=ingest.source_contract()
    if args.phase=='download':
        result=ingest.download(run,contract,progress=lambda message:print(message,flush=True))
        print(json.dumps({k:result[k] for k in ('dataset','archive_bytes','signed_url_retained')},indent=2))
    else:
        result=ingest.validate(run,contract,progress=lambda message:print(message,flush=True))
        print(json.dumps({k:result[k] for k in ('status','source_rows','selected_rows','model_training','query_scoring')},indent=2))
