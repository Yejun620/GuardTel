"""Bind unchanged conditional numerical code to new, preregistered inputs."""
import argparse
import copy
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_ton_common import *


def prepare():
    p=read(DEFS/'protocol.json');verify(p['files']);verify(p['protected_files'])
    target=EVAL_DEFS/'protocol.json'
    if target.exists():
        q=read(target);verify(q['files']);verify(q['protected_files']);return
    template=read(ROOT/'configs/paper_conditional_2026-12-04/protocol.json')
    archive=copy.deepcopy(template['sources']['new100k'])
    archive['schema_path']='runs/paper_conditional_2026-12-04/summaries/new100k'
    banks={}
    for seed in SEEDS:
        banks[str(seed)]={family:read(OUT/f'jobs/ton_{family}_{seed}/completed.json')['result']['bank'] for family in ('native','tvae')}
        banks[str(seed)]['copula']=str((OUT/f'copula/seed{seed}.npz').relative_to(ROOT))
    ton=dict(archive=p['archive'],banks=banks,seeds=SEEDS,schema_source='ton100k',
             schema_path='runs/paper_conditional_2026-12-04/summaries/ton100k',
             scope='ToN generator validation on new preregistered public-literal predicate blocks; archive previously explored for synopsis-only queries')
    template.update(version='ton-model-conditional-v1',registered_utc=p['registered_utc'],sources=dict(new100k=archive,ton100k=ton),
                    queries_sha256=p['questions']['sha256'],query_seed=p['questions']['random_seed'],files=dict(p['files']),
                    protected_files=p['protected_files'],previously_missing_files=p['previously_missing_files'],
                    training_protocol_sha256=sha(DEFS/'protocol.json'),scope=p['interpretation'])
    write(EVAL_DEFS/'queries.json',read(DEFS/'queries.json'),exclusive=True)
    template['files'][str((EVAL_DEFS/'queries.json').relative_to(ROOT))]=sha(EVAL_DEFS/'queries.json')
    for source in template['sources'].values():
        for bank in source['banks'].values():
            for value in bank.values():template['files'][value]=sha(ROOT/value)
    write(target,template,exclusive=True)


def bind():
    import scripts.paper_conditional_common as common
    common.OUT=EVAL_OUT;common.DEFS=EVAL_DEFS
    import scripts.paper_conditional_run as runner
    import scripts.paper_conditional_serve as server
    runner.OUT=EVAL_OUT;runner.DEFS=EVAL_DEFS;runner.os=os
    server.OUT=EVAL_OUT;server.DEFS=EVAL_DEFS
    def child(stage):
        with (EVAL_OUT/(stage+'.log')).open('a') as log:
            subprocess.run([PYTHON,'-B',str(Path(__file__).resolve()),'--stage',stage],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)
    runner.child=child
    return runner,server


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--stage',choices=['features','decisions']);args=parser.parse_args()
    if args.stage:
        runner,server=bind();{'features':server.extract,'decisions':server.decide}[args.stage]()
    else:
        prepare();runner,server=bind();runner.run()


if __name__=='__main__':main()
