#!/usr/bin/env python3
"""Operational allocator override for a pinned native training job.

Changes allocator allowance only; preserves scientific config, RNG setup, batch,
epochs and model. Effective allowance is recorded separately in the run summary.
"""
import argparse
import json
from pathlib import Path
import runpy
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--allocator-mib',type=int,required=True)
    args=p.parse_args()
    if args.allocator_mib<256:raise ValueError('Allocator allowance too small')
    import torch
    original=torch.cuda.set_per_process_memory_fraction
    calls=[]
    def allowance(requested,device=None):
        total=torch.cuda.get_device_properties(device).total_memory
        fraction=args.allocator_mib*2**20/total
        if not 0<fraction<=1:raise ValueError('Invalid allocator allowance')
        calls.append(dict(requested_fraction=requested,effective_fraction=fraction))
        return original(fraction,device)
    torch.cuda.set_per_process_memory_fraction=allowance
    sys.path.insert(0,str(ROOT/'scripts'))
    sys.argv=[str(ROOT/'scripts/run_prvtel_native_reference.py'),'--engine',
        str(ROOT/'scripts/run_prvtel_pilot.py'),'--config',str(args.config),'--out',str(args.out)]
    try:
        runpy.run_path(str(ROOT/'scripts/run_prvtel_native_reference.py'),run_name='__main__')
    finally:
        torch.cuda.set_per_process_memory_fraction=original
    if len(calls)!=1:raise RuntimeError('Expected exactly one allocator configuration call')
    path=args.out/'summary.json';summary=json.loads(path.read_text())
    summary['runtime_resource_override']=dict(allocator_limit_mib=args.allocator_mib,
        group_budget_mib=5120,scientific_config_changed=False,allocator_calls=calls)
    temporary=path.with_suffix('.json.tmp');temporary.write_text(json.dumps(summary,indent=2)+'\n');temporary.replace(path)


if __name__=='__main__':main()
