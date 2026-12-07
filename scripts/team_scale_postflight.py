#!/usr/bin/env python3
"""Package completed native runs; CPU pools; calibration and development only.

Never opens reserved_final.json. Oracle evaluation occurs after all serving
decisions in a separate parent. Leaves reserved final entirely unscored.
"""
import contextlib
import hashlib
import json
from pathlib import Path
import shutil
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n');temporary.replace(path)


def item(path):return dict(path=str(path.relative_to(ROOT)),sha256=digest(path))


def package(run,out,contract,seed):
    summary=json.loads((run/'summary.json').read_text())
    progress=json.loads((run/'progress.json').read_text())
    if (summary['training_rows']!=contract['archive_rows'] or summary['epochs']!=contract['epochs']
        or summary['source_sha256']!=contract['archive_sha256'] or summary['seed']!=seed
        or progress['state']!='completed' or not all(summary['checks'].values())):
        raise ValueError('Native run does not meet the matched scale contract')
    cfg=json.loads((run/'resolved_config.json').read_text());dim=cfg['embedding_size']
    expected=json.loads((ROOT/f'configs/integration/team_resume_2026-11-21/native_scale100k_seed{seed}.json').read_text())
    for key in ('seed','transforms','model','training','generation','embedding_columns','embedding_size'):
        if cfg[key]!=expected[key]:raise ValueError('Resolved matched setting differs: '+key)
    names=['model.pth','model_init_params.pkl','preprocessors.pkl','resolved_config.json']
    names += [f'{kind}_dim{dim}_trees100_{suffix}' for kind in ('PORT','PROTOCOL')
              for suffix in ('ann.ann','idx_map.json')]
    out.mkdir(parents=True,exist_ok=True)
    for name in names:
        path=out/name
        if path.exists() and digest(path)!=digest(run/name):raise ValueError('Bundle changed')
        if not path.exists():shutil.copyfile(run/name,path)
    manifest=dict(artifact_version=f'team_native_100k_seed{seed}_v2',archive_sha256=contract['archive_sha256'],
        privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False,
        files={n:dict(sha256=digest(out/n),bytes=(out/n).stat().st_size) for n in names})
    write(out/'manifest.json',manifest)
    return digest(out/'manifest.json')


def audited(runtime,queries,describe=False):
    from scripts import check_team_integration as checks
    previous=checks.CHILD
    checks.CHILD=previous.replace('from app.team_hybrid import TeamHybrid',
                                 'from app.team_scale import ScaleService as TeamHybrid')
    checks.CHILD=checks.CHILD.replace(
        "'configs/evaluation/query_split_v1/final_queries.json')",
        "'configs/evaluation/query_split_v1/final_queries.json', 'configs/integration/team_scale_v2_2026-11-21/reserved_final.json')")
    if describe:checks.CHILD=checks.CHILD.replace('service.ask(q)','service.describe(q)')
    try:
        result=checks.serving(queries,runtime,True)
        if result['forbidden_attempts'] or result['offline_modules_imported']:
            raise AssertionError('Scale serving boundary failed')
        return result['results']
    finally:checks.CHILD=previous


def execute():
    config=ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json'
    contract=json.loads(config.read_text());out=ROOT/'runs/team_scale100k_2026-11-21'
    runtime=out/'serving_v2';runtime.mkdir(parents=True,exist_ok=True)
    bundles={}
    for seed in contract['training_seeds']:
        bundle=runtime/f'model_seed{seed}'
        bundles[seed]=package(out/f'native_seed{seed}',bundle,contract,seed)
    pool_path=runtime/'pools.npz'
    if not pool_path.exists():
        from app.native_bundle import NativeBundleGenerator
        from guardtel.query import COLUMNS
        with contextlib.redirect_stdout(sys.stderr):
            generator=NativeBundleGenerator(runtime/'model_seed42',bundles[42])
        blocks=[]
        for seed in contract['pool_seeds']:
            rows=generator.sample(seed,contract['per_pool_rows'])
            blocks.append(np.array([[r[c] for c in COLUMNS] for r in rows],dtype=np.int64))
        data=np.concatenate(blocks)
        if data.min()<0:raise ValueError('Generated data contains negative values')
        dtype=np.int32 if data.max()<=np.iinfo(np.int32).max else np.int64
        temporary=pool_path.with_suffix('.npz.tmp')
        with temporary.open('wb') as stream:
            np.savez(stream,**{c:data[:,i].astype(dtype) for i,c in enumerate(COLUMNS)})
        temporary.replace(pool_path)
    references={}
    for seed in (43,44):
        target=runtime/f'reference_seed{seed}.csv';source=out/f'native_seed{seed}/synthetic.csv'
        if target.exists() and digest(target)!=digest(source):raise ValueError('Reference changed')
        if not target.exists():shutil.copyfile(source,target)
        references[f'seed{seed}']=item(target)
    index=dict(contract=contract,pools=item(pool_path),references=references,
        summary=item(ROOT/'runs/team_followup_2026-11-21/summary_tail_100k.json'),
        threshold=None,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
    def suite(name):
        specification=contract['suites'][name];path=ROOT/specification['path']
        if digest(path)!=specification['sha256']:raise ValueError('Public scale suite changed')
        return json.loads(path.read_text())['queries']
    development,calibration=suite('development'),suite('calibration')
    write(runtime/'serving_index.json',index)
    calibration_signals=audited(runtime,calibration,describe=True)
    cutoff=float(np.quantile([r['g2_score'] for r in calibration_signals],.7,method='inverted_cdf'))
    index['threshold']=cutoff;write(runtime/'serving_index.json',index)
    rows=audited(runtime,development+calibration)
    # Offline only; every serving decision is fixed before reading the raw input.
    from guardtel.executor import ColumnarTable
    from scripts.check_team_integration import summarize
    path=ROOT/contract['archive_path']
    if digest(path)!=contract['archive_sha256']:raise ValueError('Scale archive changed')
    table=ColumnarTable.from_csv(path)
    labels={q['id']:dict(truth=table.execute(q,table.rows)['estimate']) for q in development+calibration}
    report=dict(scope='New scale development/calibration only; reserved final remains unscored',
        archive_rows=table.rows,threshold=cutoff,threshold_uses_oracle_labels=False,
        privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False,
        final_queries_executed=0,boundary_queries=len(rows),forbidden_attempts=[],
        source_contract_sha256=digest(config),serving_index_sha256=digest(runtime/'serving_index.json'),
        suites={})
    for name,subset in [('development',rows[:len(development)]),('calibration',rows[len(development):])]:
        report['suites'][name]=dict(overall=summarize(subset,labels,contract),strata={})
        for stratum in ('operator','general'):
            group=[r for r in subset if r['query']['stratum']==stratum]
            report['suites'][name]['strata'][stratum]=summarize(group,labels,contract)
    report['retained_runtime_bytes']=sum(p.stat().st_size for p in runtime.rglob('*') if p.is_file())
    write(out/'development_calibration_v2.json',report)
    write(out/'development_calibration_v2_predictions.json',rows)
    print(json.dumps(report,indent=2))


if __name__=='__main__':execute()
