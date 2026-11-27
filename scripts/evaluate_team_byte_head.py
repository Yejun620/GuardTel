#!/usr/bin/env python3
"""CPU fixed-sample byte-head ablations and guarded public-query evaluation.

Reuses native generated contexts and all non-byte fields. Recalibrates the same
G2 score rule on public calibration scores, never on oracle labels. No finals.
"""
import copy
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import torch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))
from app.context_byte_correction import ContextByteCorrection
from scripts.team_scale_postflight import audited,digest,item,write
from scripts.check_team_integration import summarize


def npz(path,arrays):
    path.parent.mkdir(parents=True,exist_ok=True);temporary=path.with_suffix('.npz.tmp')
    maximum=max(int(a.max()) for a in arrays.values());dtype=np.int32 if maximum<=np.iinfo(np.int32).max else np.int64
    with temporary.open('wb') as stream:np.savez(stream,**{c:a.astype(dtype) for c,a in arrays.items()})
    temporary.replace(path)


def main():
    out=ROOT/'runs/team_byte_head_2026-11-21';contract=json.loads((ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json').read_text())
    suites={}
    for name in ('development','calibration'):
        spec=contract['suites'][name];path=ROOT/spec['path']
        if digest(path)!=spec['sha256']:raise ValueError('Public suite changed')
        suites[name]=json.loads(path.read_text())['queries']
    queries=suites['development']+suites['calibration'];all_reports={}
    for arm in ('context','unconditional'):
        references={};pools={};summaries={}
        for seed in (42,43,44):
            head=out/f'seed{seed}';bundle=ROOT/f'runs/team_seed_stability_2026-11-21/100k/models/seed{seed}'
            corrector=ContextByteCorrection(head,bundle,arm)
            target=out/arm/f'seed{seed}';target.mkdir(parents=True,exist_ok=True)
            source_index=json.loads((ROOT/f'runs/team_seed_stability_2026-11-21/100k/seed{seed}/serving_index.json').read_text())
            source_pool=ROOT/source_index['pools']['path']
            if digest(source_pool)!=source_index['pools']['sha256']:raise ValueError('Native draw bank changed')
            with np.load(source_pool) as source:arrays={c:source[c].copy() for c in source.files}
            changes=[];pool_rows=contract['per_pool_rows']
            for i,draw_seed in enumerate(contract['pool_seeds']):
                sl=slice(i*pool_rows,(i+1)*pool_rows);block={c:a[sl] for c,a in arrays.items()}
                corrected,description=corrector.apply(block,draw_seed)
                arrays['IN_BYTES'][sl]=corrected;changes.append(description)
            pool=target/'pools.npz';npz(pool,arrays);pools[seed]=pool
            source_reference=ROOT/f'runs/team_scale100k_2026-11-21/native_seed{seed}/synthetic.csv'
            frame=pd.read_csv(source_reference);values={c:frame[c].to_numpy() for c in frame.columns}
            corrected,ref_description=corrector.apply(values,2000+seed);frame['IN_BYTES']=corrected
            reference=target/'reference.csv';frame.to_csv(reference,index=False);references[seed]=reference
            write(target/'correction_provenance.json',dict(native_pool_sha256=digest(source_pool),
                head_manifest_sha256=digest(head/'manifest.json'),arm=arm,pool_changes=changes,
                reference_change=ref_description,only_IN_BYTES_replaced=True,final_queries_executed=0,
                privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False))
        arm_reports={};predictions={}
        for seed in (42,43,44):
            target=out/arm/f'seed{seed}';index=dict(contract=contract,pools=item(pools[seed]),
                references={f'seed{s}':item(path) for s,path in references.items() if s!=seed},
                summary=item(ROOT/'runs/team_followup_2026-11-21/summary_tail_100k.json'),threshold=None,
                privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
            write(target/'serving_index.json',index)
            cal=audited(target,suites['calibration'],True)
            index['threshold']=float(np.quantile([r['g2_score'] for r in cal],.7,method='inverted_cdf'))
            write(target/'serving_index.json',index)
            predictions[seed]=audited(target,queries)
            arm_reports[seed]=dict(seed=seed,threshold=index['threshold'],threshold_uses_query_labels=False,suites={},
                final_queries_executed=0,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
        # Every candidate serving decision is complete before this offline grading phase.
        from guardtel.executor import ColumnarTable
        from guardtel.metrics import serious
        source=ROOT/contract['archive_path']
        if digest(source)!=contract['archive_sha256']:raise ValueError('Archive changed')
        raw=ColumnarTable.from_csv(source);labels={q['id']:dict(truth=raw.execute(q,raw.rows)['estimate']) for q in queries}
        total_bytes=float(raw.arrays['IN_BYTES'].sum())
        for seed,rows in predictions.items():
            for name,subset in [('development',rows[:144]),('calibration',rows[144:])]:
                normalized={function:[] for function in ('count','sum')}
                for row in subset:
                    function=row['query']['aggregate']['function'];denominator=raw.rows if function=='count' else total_bytes
                    normalized[function].append(abs(row['model_estimate']-labels[row['query']['id']]['truth'])/denominator)
                arm_reports[seed]['suites'][name]=dict(overall=summarize(subset,labels,contract),
                    normalized_model_error={k:float(np.mean(v)) for k,v in normalized.items()})
            write(out/arm/f'seed{seed}/evaluation.json',arm_reports[seed]);write(out/arm/f'seed{seed}/predictions.json',rows)
        all_reports[arm]=arm_reports
    report=dict(scope='New 100k byte-only head ablation, same retained contexts; public development/calibration only',
        arms=all_reports,no_best_seed_selection=True,automatically_promoted=False,final_queries_executed=0,
        privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
    write(out/'comparison.json',report);print(json.dumps(report,indent=2))


if __name__=='__main__':main()
