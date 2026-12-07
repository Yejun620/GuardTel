#!/usr/bin/env python3
"""Guarded public-query comparison of five matched categorical repair arms."""
import json
from pathlib import Path
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))
from scripts.team_scale_postflight import audited,digest,item,write
from scripts.check_team_integration import summarize
from scripts.build_team_category_banks import VARIANTS


def main():
    out=ROOT/'runs/team_category_head_2026-11-21';contract=json.loads((ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json').read_text())
    suites={}
    for name in ('development','calibration'):
        spec=contract['suites'][name];path=ROOT/spec['path']
        if digest(path)!=spec['sha256']:raise ValueError('Public suite changed')
        suites[name]=json.loads(path.read_text())['queries']
    queries=suites['development']+suites['calibration'];all_predictions={};thresholds={}
    for variant in VARIANTS:
        all_predictions[variant]={};thresholds[variant]={}
        for seed in (42,43,44):
            target=out/variant/f'seed{seed}'
            index=dict(contract=contract,pools=item(target/'pools.npz'),
                references={f'seed{s}':item(out/variant/f'seed{s}/reference.csv') for s in (42,43,44) if s!=seed},
                summary=item(ROOT/'runs/team_followup_2026-11-21/summary_tail_100k.json'),threshold=None,
                privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
            write(target/'serving_index.json',index);cal=audited(target,suites['calibration'],True)
            cutoff=float(np.quantile([r['g2_score'] for r in cal],.7,method='inverted_cdf'))
            index['threshold']=cutoff;thresholds[variant][seed]=cutoff;write(target/'serving_index.json',index)
            all_predictions[variant][seed]=audited(target,queries)
    # Offline parent only; predictions for every arm are fixed first.
    from guardtel.executor import ColumnarTable
    raw_path=ROOT/contract['archive_path']
    if digest(raw_path)!=contract['archive_sha256']:raise ValueError('Archive changed')
    raw=ColumnarTable.from_csv(raw_path);labels={q['id']:dict(truth=raw.execute(q,raw.rows)['estimate']) for q in queries}
    total_bytes=float(raw.arrays['IN_BYTES'].sum());reports={}
    for variant,seeds in all_predictions.items():
        reports[variant]={}
        for seed,rows in seeds.items():
            report=dict(seed=seed,threshold=thresholds[variant][seed],threshold_uses_labels=False,suites={},
                final_queries_executed=0,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
            for name,subset in [('development',rows[:144]),('calibration',rows[144:])]:
                error={f:[] for f in ('count','sum')}
                for row in subset:
                    f=row['query']['aggregate']['function'];denom=raw.rows if f=='count' else total_bytes
                    error[f].append(abs(row['model_estimate']-labels[row['query']['id']]['truth'])/denom)
                report['suites'][name]=dict(overall=summarize(subset,labels,contract),normalized_model_error={f:float(np.mean(v)) for f,v in error.items()})
            write(out/variant/f'seed{seed}/evaluation.json',report);write(out/variant/f'seed{seed}/predictions.json',rows);reports[variant][seed]=report
    write(out/'comparison.json',dict(scope='Matched categorical repair development/calibration only',arms=reports,
        reference_sampler_changed=True,matched_native_control_included=True,automatically_promoted=False,
        final_queries_executed=0,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False))


if __name__=='__main__':main()
