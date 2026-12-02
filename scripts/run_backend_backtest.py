#!/usr/bin/env python3
"""Run one fresh backtest, or rebuild its report from saved outcomes only."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel.backtest import freeze, seal_predictions, score_once, render_report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,default=ROOT/'runs/backend_backtest_200_v1')
    p.add_argument('--queries',type=int,default=200)
    p.add_argument('--archive',type=Path)
    p.add_argument('--report-only',action='store_true',help='Read saved outcomes; no scoring or inference')
    args=p.parse_args()
    if args.report_only:
        print(render_report(args.out))
        return
    freeze(args.out,args.queries,args.archive)
    print('Protocol and queries frozen.',flush=True)
    seal_predictions(args.out)
    print('Predictions sealed. Starting the one offline scoring pass.',flush=True)
    result=score_once(args.out)
    print(json.dumps(result['policies'],indent=2))
    print('Report:',args.out/'report.html')


if __name__=='__main__':
    main()
