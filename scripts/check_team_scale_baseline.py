#!/usr/bin/env python3
"""Matched 20k baseline on the new scale development/calibration queries only."""
import copy
import json
from pathlib import Path
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))
from scripts.team_scale_postflight import audited, digest, item, write


def main():
    from guardtel.contract import load_contract
    frozen=load_contract(require_frozen=True)
    path=ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json'
    contract=copy.deepcopy(json.loads(path.read_text()))
    contract.update(archive_rows=frozen['archive']['rows'],archive_sha256=frozen['archive']['sha256'],
                    archive_path=frozen['archive']['path'])
    out=ROOT/'runs/team_followup_2026-11-21/serving_20k_v2';out.mkdir(parents=True,exist_ok=True)
    reference_manifest=json.loads((ROOT/'examples/development_evaluation/manifest.json').read_text())
    references={}
    for name in ('native_nonprivate_seed43','native_nonprivate_seed44'):
        reference=next(r for r in reference_manifest['runs'] if r['id']==name)
        references[name]=dict(path='examples/development_evaluation/'+reference['file'],sha256=reference['sha256'])
    index=dict(contract=contract,pools=item(ROOT/'runs/team_integration_2026-11-21/pools.npz'),
        references=references,summary=item(ROOT/'runs/team_followup_2026-11-21/summary_tail_20k.json'),threshold=None,
        privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
    write(out/'serving_index.json',index)
    suites={}
    for name in ('development','calibration'):
        specification=contract['suites'][name];source=ROOT/specification['path']
        if digest(source)!=specification['sha256']:raise ValueError('New public suite changed')
        suites[name]=json.loads(source.read_text())['queries']
    cal=audited(out,suites['calibration'],True)
    index['threshold']=float(np.quantile([r['g2_score'] for r in cal],.7,method='inverted_cdf'))
    write(out/'serving_index.json',index)
    queries=suites['development']+suites['calibration'];rows=audited(out,queries)
    from guardtel.oracle import truths
    from scripts.check_team_integration import summarize
    labels=truths(queries,frozen)
    report=dict(scope='Matched 20k development baseline for future 100k comparison; no reserved-final evaluation',
        archive_rows=20000,threshold=index['threshold'],threshold_uses_oracle_labels=False,
        privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False,final_queries_executed=0,
        boundary_queries=len(rows),forbidden_attempts=[],contract_sha256=digest(path),
        serving_index_sha256=digest(out/'serving_index.json'),suites={})
    for name,subset in [('development',rows[:144]),('calibration',rows[144:])]:
        report['suites'][name]=dict(overall=summarize(subset,labels,contract),strata={})
        for stratum in ('operator','general'):
            group=[r for r in subset if r['query']['stratum']==stratum]
            report['suites'][name]['strata'][stratum]=summarize(group,labels,contract)
    write(out.parent/'scale20k_development_baseline.json',report)
    write(out.parent/'scale20k_development_predictions.json',rows)
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
