"""Official ToN fidelity and offline error attribution; no new answer selection."""
import argparse
from collections import Counter
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import FLAGS,read,write,sha,verify,now
OUT=ROOT/'runs/paper_submission_2026-12-05'
DEFS=ROOT/'configs/paper_submission_2026-12-05'


def official():
    import numpy as np
    import pandas as pd
    from scripts.paper_baselines import source
    from scripts.paper_followup_analysis import fidelity
    p=read(ROOT/'configs/paper_ton_models_2026-12-04/conditional_recovered_v1/protocol.json')
    spec=p['sources']['ton100k'];raw=source({'archive':spec['archive']})
    inputs={str(Path(__file__).resolve().relative_to(ROOT)):sha(Path(__file__)),spec['archive']['path']:spec['archive']['sha256']}
    for bank in spec['banks'].values():
        for name in bank.values():inputs[name]=sha(ROOT/name)
    registration=DEFS/'official_ton_fidelity.json'
    if not registration.exists():write(registration,dict(scope='Fixed whole-table official PrvTel statistic functions on the eight-field ToN adaptation; offline post-hoc fidelity, not a new held-out query test',
        files=inputs,registered_utc=now(),**FLAGS),exclusive=True)
    verify(read(registration)['files']);results=[]
    for seed,bank in spec['banks'].items():
        for family,name in bank.items():
            write(OUT/'official_progress.json',dict(seed=seed,family=family,utc=now()))
            values=np.load(ROOT/name,allow_pickle=False)['values']
            results.append(fidelity(values,raw,family,int(seed)))
    write(OUT/'official_ton_fidelity.json',dict(status='completed',results=results,
        caveats=['Eight selected fields, no DP stage and no full-paper numerical reproduction.',
                 'Upstream flattened pair frequency is not joint-bin frequency.',
                 'Unsafe upstream automatic histogram allocations remain unavailable, not silently changed.'],utc=now(),**FLAGS),exclusive=True)


def attribution():
    root=ROOT/'runs/paper_calibration_expand_2026-12-05'
    output={}
    for cohort in ('new100k','ton100k'):
        rows=read(root/f'evaluation/{cohort}_graded.json')['rows']
        selected=[r for r in rows if r['study']=='cohorts' and r['split']=='evaluation' and r['method']=='grid_then_calibrated' and not r['certified'] and r['point'] is not None]
        output[cohort]=dict(additional_answers=len(selected),unsafe=sum(r['unsafe'] for r in selected),
            invalid_empty_numbers=sum(not r['reference_defined'] for r in selected),
            numerical_serious_errors=sum(r['numeric_serious'] for r in selected),
            families=dict(Counter(r['family'] for r in selected)),
            unsafe_families=dict(Counter(r['family'] for r in selected if r['unsafe'])),
            unique_questions=len({r['id'] for r in selected}),context_blocks=len({r['group'] for r in selected}))
    write(OUT/'error_attribution.json',dict(scope='Descriptive attribution of sealed calibration-size outputs; no new inference, thresholds or causal claim',
         cohorts=output,utc=now(),**FLAGS),exclusive=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--official',action='store_true');args=parser.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    official() if args.official else attribution()
