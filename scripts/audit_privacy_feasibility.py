"""Evaluate fixed PUBLIC noise scenarios; never reads a dataset or releases noise."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel.privacy_feasibility import analyze

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,default=ROOT/'configs/evaluation/private_transfer_feasibility_v1/plan.json')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    result=analyze(json.loads(args.plan.read_text()))
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open('x') as stream:
        json.dump(result,stream,indent=2,allow_nan=False);stream.write('\n')
    print('Completed public analytical scenarios only; no data, fitting, noise release or scoring.')
