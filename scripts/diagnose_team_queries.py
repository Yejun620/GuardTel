#!/usr/bin/env python3
"""Offline paired error breakdown on public development/calibration queries."""
from collections import defaultdict
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))
from scripts.team_scale_postflight import digest,write
from guardtel.executor import ColumnarTable
from guardtel.metrics import serious


def main():
    contract=json.loads((ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json').read_text())
    allowed={}
    for name in ('development','calibration'):
        spec=contract['suites'][name];path=ROOT/spec['path']
        if digest(path)!=spec['sha256']:raise ValueError('Public suite changed')
        allowed.update({q['id']:q for q in json.loads(path.read_text())['queries']})
    reports={}
    for scale,path,sha in [('20k','data/processed/nf_unsw_nb15_v2/pilot_selected.csv','f88246d65cc48dbb704a37c7aacebcb7a73c06e0bc5209b4aad875d6ec067d30'),
                           ('100k',contract['archive_path'],contract['archive_sha256'])]:
        if digest(ROOT/path)!=sha:raise ValueError('Archive changed')
        table=ColumnarTable.from_csv(ROOT/path)
        truth={qid:table.execute(q,table.rows) for qid,q in allowed.items()}
        reports[scale]={}
        for seed in (42,43,44):
            source=ROOT/f'runs/team_seed_stability_2026-11-21/{scale}/seed{seed}/predictions.json'
            rows=json.loads(source.read_text());buckets=defaultdict(lambda:dict(queries=0,answered=0,serious=0,model_serious=0,zero_miss=0))
            detail=[]
            for row in rows:
                q=row['query']
                if q['id'] not in allowed or q['partition'] not in ('development','calibration'):raise ValueError('Reserved query refused')
                t=truth[q['id']];support=t['synthetic_support'];answer=row['estimate']
                bad=bool(serious(answer,t['estimate'],q,contract)) if answer is not None else False
                model_bad=bool(serious(row['model_estimate'],t['estimate'],q,contract))
                strata=[q['partition'],q['stratum'],q['aggregate']['function'],
                    'support_zero' if support==0 else 'support_1_9' if support<10 else 'support_10_99' if support<100 else 'support_100plus',
                    'summary_supported' if row['summary_supported'] else 'summary_unsupported',
                    'columns:'+','.join(sorted(p['column'] for p in q['predicates']))]
                for name in strata:
                    key=q['partition']+'/'+name;b=buckets[key];b['queries']+=1;b['answered']+=answer is not None
                    b['serious']+=bad;b['model_serious']+=model_bad;b['zero_miss']+=model_bad and row['model_estimate']==0
                if bad:detail.append(dict(query=q,truth=t['estimate'],true_support=support,**{k:row[k] for k in
                    ('estimate','decision','model_estimate','summary_estimate','summary_sd','summary_supported','g2_score','g2_threshold','signals')}))
            reports[scale][str(seed)]=dict(breakdown=dict(buckets),offline_serious_errors=detail)
    result=dict(scope='Public development/calibration error diagnosis only',results=reports,final_queries_executed=0,
        privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
    write(ROOT/'runs/team_cpu_diagnostics_2026-11-21/offline_truth_query_breakdown.json',result)
    print('Completed all-six-model public query breakdown; no final evaluation.')


if __name__=='__main__':main()
