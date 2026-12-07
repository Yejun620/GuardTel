"""Retained-only child: seal native policies and TVAE estimates, no labels."""
import argparse
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]


def serve(cohort,variant):
    import scripts.paper_common as common
    from scripts.paper_followup_common import OUT,DEFS,SEEDS
    common.OUT=OUT/'cohorts'/cohort;common.DEFS=DEFS/'cohorts'/cohort;common.SEEDS=SEEDS
    from scripts.paper_common import read,write,sha,FLAGS
    from scripts.paper_serving_worker import run
    # run() installs a raw-data and label-read audit hook before computing anything.
    run()
    import numpy as np
    from app.paper_stats import Table
    protocol=read(common.DEFS/'protocol.json');queries=read(common.DEFS/'queries.json')
    retained=read(common.OUT/'stage7/completed.json')['retained_files']
    output={}
    for seed in SEEDS:
        path=common.OUT/f'tvae/seed{seed}/bank.npz'
        if sha(path)!=retained[str(path.relative_to(ROOT))]:raise ValueError('TVAE bank changed')
        values=np.load(path,allow_pickle=False)['values']
        if len(values)!=protocol['archive']['rows']:raise ValueError('Unmatched retained-row budget')
        table=Table(values,protocol['archive']['rows'])
        output[str(seed)]=[dict(id=q['id'],point=table.evaluate(q)[0]) for q in queries]
    path=common.OUT/'serving/tvae_predictions.json'
    write(path,dict(method=variant,predictions=output,raw_reads=0,label_reads=0,**FLAGS),exclusive=True)
    write(common.OUT/'serving/tvae_seal.json',dict(predictions_sha256=sha(path),
        protocol_sha256=sha(common.DEFS/'protocol.json'),queries_sha256=sha(common.DEFS/'queries.json'),
        retained_manifest_sha256=sha(common.OUT/'stage7/completed.json'),**FLAGS),exclusive=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--cohort',required=True);p.add_argument('--variant',required=True)
    args=p.parse_args();serve(args.cohort,args.variant)
