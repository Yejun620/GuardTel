"""Checksum-verified, chunked eight-field full-archive reference preparation."""
from pathlib import Path
import json
from native_reference_contract import ROOT,digest


def prepare(plan,output):
    import pandas as pd
    output=Path(output)
    if output.exists():raise RuntimeError('Full reference output already exists.')
    provenance=json.loads((ROOT/'docs/datasets/nf_unsw_nb15_v2_manifest.json').read_text())
    candidates=list((ROOT/'data/raw').rglob('NF-UNSW-NB15-v2.csv'))
    if len(candidates)!=1:raise RuntimeError('One checksum-verified original NF-UNSW CSV is required.')
    raw=candidates[0]
    if digest(raw)!=provenance['csv_sha256']:raise RuntimeError('Full raw CSV checksum differs from recorded source.')
    temp=output.with_suffix('.csv.preparing')
    if temp.exists():raise RuntimeError('Incomplete full reference preparation exists; preserve it for diagnosis.')
    count=0
    for frame in pd.read_csv(raw,usecols=plan['columns'],chunksize=50000):
        frame=frame[plan['columns']].astype('int64')
        frame.to_csv(temp,index=False,mode='w' if count==0 else 'a',header=count==0)
        count+=len(frame)
    if count!=provenance['csv_rows']:raise RuntimeError('Full reference row count differs from dataset provenance.')
    temp.replace(output)
    meta=dict(rows=count,columns=plan['columns'],source_sha256=provenance['csv_sha256'],selected_sha256=digest(output),
              scope='Full NF-UNSW 8-field non-private reference, not exact paper dataset/schema.')
    output.with_suffix('.manifest.json').write_text(json.dumps(meta,indent=2)+'\n')
    return output
