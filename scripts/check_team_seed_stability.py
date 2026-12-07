#!/usr/bin/env python3
"""CPU replay for all deployed training seeds at 20k and, once ready, 100k.

Same draw budget, reference rule, calibration rule and fixed hybrid. No best-seed
selection, policy retuning or reserved-final evaluation. Uses CPU inference only.
"""
import argparse
import contextlib
import copy
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import sys
import time

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'src'))
from scripts.team_scale_postflight import audited, digest, item, write

OUT=ROOT/'runs/team_seed_stability_2026-11-21'


def bundle(run,target,contract,seed):
    summary=json.loads((run/'summary.json').read_text())
    cfg=json.loads((run/'resolved_config.json').read_text())
    expected=json.loads((ROOT/f'configs/integration/team_resume_2026-11-21/native_scale100k_seed{seed}.json').read_text())
    if (summary['source_sha256']!=contract['archive_sha256'] or summary['training_rows']!=contract['archive_rows']
        or summary['seed']!=seed or summary['epochs']!=200 or not all(summary['checks'].values())
        or json.loads((run/'progress.json').read_text())['state']!='completed'):
        raise ValueError('Unmatched or incomplete native run')
    for key in ('seed','transforms','model','training','generation','embedding_columns','embedding_size'):
        if cfg[key]!=expected[key]:raise ValueError('Native settings differ: '+key)
    dim=cfg['embedding_size']
    names=['model.pth','model_init_params.pkl','preprocessors.pkl','resolved_config.json']
    names += [f'{kind}_dim{dim}_trees100_{suffix}' for kind in ('PORT','PROTOCOL')
              for suffix in ('ann.ann','idx_map.json')]
    target.mkdir(parents=True,exist_ok=True)
    for name in names:
        path=target/name
        if path.exists() and digest(path)!=digest(run/name):raise ValueError('Model bundle changed')
        if not path.exists():shutil.copyfile(run/name,path)
    write(target/'manifest.json',dict(artifact_version=f'team_native_N{contract["archive_rows"]}_seed{seed}',
        archive_sha256=contract['archive_sha256'],privacy_guarantee_claimed=False,
        paper_numerical_reproduction_claimed=False,
        files={name:dict(sha256=digest(target/name),bytes=(target/name).stat().st_size) for name in names}))
    return digest(target/'manifest.json')


def pools(target,model,model_sha,contract,reuse=None):
    if reuse is not None:return reuse
    path=target/'pools.npz';metadata=target/'pool_provenance.json'
    expected=dict(model_manifest_sha256=model_sha,seeds=contract['pool_seeds'],rows=contract['per_pool_rows'])
    if path.exists():
        recorded=json.loads(metadata.read_text())
        if any(recorded[k]!=v for k,v in expected.items()) or recorded['sha256']!=digest(path):
            raise ValueError('Pool cache provenance changed')
        return path
    from app.native_bundle import NativeBundleGenerator
    from guardtel.query import COLUMNS
    with contextlib.redirect_stdout(sys.stderr):generator=NativeBundleGenerator(model,model_sha)
    blocks=[]
    for seed in contract['pool_seeds']:
        rows=generator.sample(seed,contract['per_pool_rows'])
        blocks.append(np.array([[r[c] for c in COLUMNS] for r in rows],dtype=np.int64))
    data=np.concatenate(blocks)
    if data.min()<0:raise ValueError('Negative generated data')
    dtype=np.int32 if data.max()<=np.iinfo(np.int32).max else np.int64
    temporary=path.with_suffix('.npz.tmp')
    with temporary.open('wb') as stream:np.savez(stream,**{c:data[:,i].astype(dtype) for i,c in enumerate(COLUMNS)})
    temporary.replace(path);write(metadata,{**expected,'sha256':digest(path)})
    return path


def evaluate(scale):
    from guardtel.contract import load_contract
    from scripts.check_team_integration import summarize
    contract=copy.deepcopy(json.loads((ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json').read_text()))
    if scale=='20k':
        archive=load_contract(require_frozen=True)['archive']
        contract.update(archive_rows=archive['rows'],archive_path=archive['path'],archive_sha256=archive['sha256'])
        run_base=ROOT/'runs/nf_unsw_nb15_v2/native_reference_queue_2026-10-31'
        run_paths={s:run_base/f'native_nonprivate_seed{s}' for s in (42,43,44)}
    else:
        run_base=ROOT/'runs/team_scale100k_2026-11-21'
        run_paths={s:run_base/f'native_seed{s}' for s in (42,43,44)}
    directory=OUT/scale;directory.mkdir(parents=True,exist_ok=True)
    bundles={s:directory/'models'/f'seed{s}' for s in run_paths}
    model_shas={s:bundle(run_paths[s],bundles[s],contract,s) for s in run_paths}
    suites={}
    for name in ('development','calibration'):
        spec=contract['suites'][name];path=ROOT/spec['path']
        if digest(path)!=spec['sha256']:raise ValueError('Public suite changed')
        suites[name]=json.loads(path.read_text())['queries']
    queries=suites['development']+suites['calibration'];reports={}
    # Public development truths are computed only in this offline parent.
    from guardtel.executor import ColumnarTable
    archive=ROOT/contract['archive_path']
    if digest(archive)!=contract['archive_sha256']:raise ValueError('Archive checksum mismatch')
    table=ColumnarTable.from_csv(archive)
    labels={q['id']:dict(truth=table.execute(q,table.rows)['estimate']) for q in queries}
    for primary in (42,43,44):
        target=directory/f'seed{primary}';target.mkdir(exist_ok=True)
        reuse=None
        if primary==42:
            if scale=='20k':
                known=ROOT/'runs/artifacts/native_nonprivate_seed42_v1/model.pth'
                if digest(known)!=digest(bundles[42]/'model.pth'):raise ValueError('Frozen 20k model differs')
                reuse=ROOT/'runs/team_integration_2026-11-21/pools.npz'
            else:reuse=ROOT/'runs/team_scale100k_2026-11-21/serving_v2/pools.npz'
        pool=pools(target,bundles[primary],model_shas[primary],contract,reuse)
        references={}
        for seed in (42,43,44):
            if seed==primary:continue
            source=run_paths[seed]/'synthetic.csv';path=target/f'reference_seed{seed}.csv'
            if path.exists() and digest(path)!=digest(source):raise ValueError('Reference changed')
            if not path.exists():shutil.copyfile(source,path)
            references[f'seed{seed}']=item(path)
        index=dict(contract=contract,pools=item(pool),references=references,
            summary=item(ROOT/f'runs/team_followup_2026-11-21/summary_tail_{scale}.json'),threshold=None,
            privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
        write(target/'serving_index.json',index)
        calibration=audited(target,suites['calibration'],True)
        index['threshold']=float(np.quantile([r['g2_score'] for r in calibration],.7,method='inverted_cdf'))
        write(target/'serving_index.json',index)
        predictions=audited(target,queries)
        report=dict(primary_seed=primary,archive_rows=contract['archive_rows'],threshold=index['threshold'],
            threshold_uses_oracle_labels=False,boundary_queries=len(predictions),forbidden_attempts=[],
            final_queries_executed=0,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False,suites={})
        for name,subset in [('development',predictions[:144]),('calibration',predictions[144:])]:
            report['suites'][name]=dict(overall=summarize(subset,labels,contract),strata={})
            for stratum in ('operator','general'):
                group=[r for r in subset if r['query']['stratum']==stratum]
                report['suites'][name]['strata'][stratum]=summarize(group,labels,contract)
        write(target/'development_calibration.json',report);write(target/'predictions.json',predictions)
        reports[str(primary)]=report
        write(OUT/'state.json',dict(state='running',scale=scale,completed_primary_seed=primary))
    aggregate={}
    for name in ('development','calibration'):
        aggregate[name]={}
        for policy in ('answer_all','g2','summary_only','hybrid'):
            metrics=[r['suites'][name]['overall'][policy] for r in reports.values()]
            aggregate[name][policy]={key:dict(mean=float(np.mean([m[key] for m in metrics])),
                seed_sample_sd=float(np.std([m[key] for m in metrics],ddof=1)),
                minimum=min(m[key] for m in metrics),maximum=max(m[key] for m in metrics))
                for key in ('answered','serious_errors','coverage','serious_rate_among_answers')}
    result=dict(scope='Three deployed training seeds; development/calibration only; no best-seed selection',
        scale=scale,seeds=reports,aggregate=aggregate,final_queries_executed=0,
        privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
    write(directory/'comparison.json',result)
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--watch-100k',action='store_true');args=p.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'worker.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    source_manifest=json.loads((ROOT/'runs/team_scale100k_2026-11-21/execution_manifest.json').read_text())
    pins={**source_manifest['files'],'scripts/check_team_seed_stability.py':digest(Path(__file__))}
    def verify():
        for path,expected in pins.items():
            if digest(ROOT/path)!=expected:raise ValueError('Stability input changed: '+path)
    write(OUT/'execution_inputs.json',dict(files=pins,final_scoring_enabled=False))
    try:
        verify();small=evaluate('20k')
        write(OUT/'state.json',dict(state='20k_completed',scale='20k'))
        if args.watch_100k:
            deadline=time.monotonic()+48*3600
            while True:
                verify();queue=json.loads((ROOT/'runs/team_scale100k_2026-11-21/queue_state.json').read_text())
                if queue['state']=='completed':break
                if queue['state']=='failed':raise RuntimeError('GPU queue failed: '+str(queue.get('error')))
                if time.monotonic()>deadline:raise TimeoutError('100k queue did not complete within 48h')
                write(OUT/'state.json',dict(state='waiting_100k',gpu_queue_state=queue['state'],current_gpu_job=queue.get('current_job')))
                time.sleep(30)
            large=evaluate('100k')
            write(OUT/'scale_comparison.json',dict(small=small['aggregate'],large=large['aggregate'],
                scope='Matched three-seed development comparison; nested data; no final claims',
                final_queries_executed=0,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False))
        write(OUT/'state.json',dict(state='completed',final_queries_executed=0))
    except BaseException as error:
        write(OUT/'state.json',dict(state='failed',error=f'{type(error).__name__}: {error}'));raise


if __name__=='__main__':main()
