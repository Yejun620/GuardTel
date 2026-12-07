#!/usr/bin/env python3
"""Offline synopsis construction and cost-only selection within fixed budgets."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/'src')]


def cost(directory, target):
    files = sorted([Path(directory)/'cells.npz',Path(directory)/'metadata.json'])
    target.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for i,path in enumerate(files):
            entry = zipfile.ZipInfo(f'{i:02d}/{path.name}',date_time=(1980,1,1,0,0,0))
            archive.writestr(entry,path.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    return dict(raw_bytes=sum(p.stat().st_size for p in files),common_deflate6_bytes=target.stat().st_size)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    design = json.loads((args.out/'design.json').read_text())
    contract = design['contract']
    source = ROOT/contract['archive_path']
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    if digest!=contract['archive_sha256']:
        raise ValueError('Archive changed')
    import pandas as pd
    from scripts.build_adaptive_synopsis import build_boxes,build_augmented_grids
    frame = pd.read_csv(source)
    candidates = dict(boxes=build_boxes(frame,args.out/'assets/boxes',digest),
                      augmented=build_augmented_grids(frame,args.out/'assets/augmented',digest))
    result,ledger = {},{}
    for kind,paths in candidates.items():
        ledger[kind] = []
        for path in paths:
            measured = cost(path,args.out/'costs'/(kind+'_'+path.name+'.zip'))
            meta = json.loads((path/'metadata.json').read_text())
            entry = dict(path=str(path.relative_to(ROOT)),kind='boxes' if kind=='boxes' else 'grid',
                         cells=meta['observed_cells'],cost=measured,
                         metadata_sha256=hashlib.sha256((path/'metadata.json').read_bytes()).hexdigest())
            ledger[kind].append(entry)
        for level,budget in design['budgets'].items():
            feasible = [v for v in ledger[kind] if v['cost']['common_deflate6_bytes']<=budget]
            if not feasible:
                raise ValueError('No cost-feasible synopsis')
            # Construction-only choice, without any query execution or labels.
            chosen = max(feasible,key=lambda v:(v['cells'],-v['cost']['common_deflate6_bytes'],v['path']))
            result[('adaptive_' if kind=='boxes' else 'augmented_')+level] = chosen
    for level in ('medium','fine'):
        path = ROOT/f'runs/team_research_2026-11-26/grids/{level}'
        result['public_'+level] = dict(path=str(path.relative_to(ROOT)),kind='grid',
            cost=cost(path,args.out/'costs'/('public_'+level+'.zip')),
            metadata_sha256=hashlib.sha256((path/'metadata.json').read_bytes()).hexdigest())
    (args.out/'synopses.json').write_text(json.dumps(dict(synopses=result,construction_ledger=ledger,
        choice_uses_query_labels=False,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False),indent=2)+'\n')
    print(json.dumps({k:v['cost'] for k,v in result.items()}))


if __name__=='__main__':main()
