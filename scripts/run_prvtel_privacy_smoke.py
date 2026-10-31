"""Detached internal public-schema PrivBayes -> native PrvTel VAE smoke orchestration."""
from __future__ import annotations
import argparse
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
SESSION = 'cse310-prvtel-privacy-smoke'
sys.dont_write_bytecode = True
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key] = '1'


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def event(text):
    print(f'[{datetime.now(ZoneInfo("Asia/Seoul")):%Y-%m-%d %H:%M:%S}] [{SESSION}] {text}',flush=True)


def json_write(path,data):
    path=Path(path); temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(data,indent=2)+'\n');temporary.replace(path)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    output=args.out.resolve()
    if output.exists() or not output.is_relative_to((ROOT/'runs').resolve()):
        raise RuntimeError('Use a new output directory inside local runs/.')
    audit=json.loads((ROOT/'docs/privacy_audit_2026-10-30.json').read_text())
    schema_path=ROOT/'configs/nf_unsw_nb15_v2/public_schema_privbayes_smoke_v1.json'
    schema=json.loads(schema_path.read_text())
    if not audit['experiment_gate']['allow_internal_variant']:
        raise RuntimeError('Privacy review did not permit the internal variant.')
    for path,expected in audit['experiment_gate']['frozen_files'].items():
        if digest(ROOT/path)!=expected: raise RuntimeError('Reviewed file changed: '+path)
    output.mkdir(parents=True,exist_ok=False)
    status=dict(state='running',stage='privacy_audit',privacy_guarantee_claimed=False)
    def state(stage,**extra):
        status.update(stage=stage,updated_at=datetime.now(ZoneInfo('Asia/Seoul')).isoformat(),**extra)
        json_write(output/'status.json',status)
    state('privacy_audit')
    event('privacy audit done; native path not approved for a DP claim; using explicit public-schema variant')
    import numpy as np
    import pandas as pd
    from threadpoolctl import threadpool_limits
    try:
        state('private_preprocessing');event('private preprocessing start')
        source=ROOT/'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'
        all_rows=pd.read_csv(source)
        raw=all_rows.sample(n=schema['rows'],random_state=42).sort_index()
        private=output/'private';private.mkdir()
        raw.to_csv(private/'reference.csv',index=False)
        json_write(private/'input_manifest.json',dict(source=str(source),source_sha256=digest(source),
                    selection='fixed seed42 uniform positions from the existing fixed-size 20k table',
                    row_indices=list(map(int,raw.index)),rows=len(raw),scope='private offline provenance; not a release'))
        prep=output/'preprocess';prep.mkdir()
        from public_schema_privbayes import run_variant,MECHANISM
        from prvtel_privbayes_runtime import load_runtime
        with threadpool_limits(limits=1):
            sanitized,ledger=run_variant(raw.reset_index(drop=True),schema,prep,load_runtime)
        if len(sanitized)!=schema['rows'] or not np.isfinite(sanitized.to_numpy(dtype=float)).all():
            raise RuntimeError('Preprocessing output failed shape/finite checks.')
        json_write(prep/'manifest.json',dict(status='completed',mechanism=MECHANISM,
                   synthetic_sha256=digest(prep/'synthetic.csv'),schema_sha256=digest(schema_path),
                   rows=len(sanitized),privacy_guarantee_claimed=False,privacy_ledger=ledger))
        event('private preprocessing done')
        config=json.loads((ROOT/'configs/nf_unsw_nb15_v2/pilot_nonprivate.json').read_text())
        config.update(name='public_schema_privbayes_native_vae_smoke',privacy='audited_postprocessing',
                      input=str((prep/'synthetic.csv').relative_to(ROOT)),
                      privacy_manifest=str((prep/'manifest.json').relative_to(ROOT)),seed=42,
                      scope='Internal privacy variant; analytical budget conditional; not unchanged PrvTel reproduction.')
        config['training'].update(epochs=2,gpu_memory_gib=1.0)
        config['generation'].update(rows=schema['rows'])
        json_write(output/'training_config.json',config)
        state('waiting_for_gpu')
        while True:
            gpu=subprocess.check_output(['nvidia-smi','--id=0','--query-gpu=memory.free','--format=csv,noheader,nounits'],text=True,timeout=10)
            if int(gpu.strip())>=2048: break
            event('GPU memory low; waiting 1 min');time.sleep(15)
        state('training');event('training start')
        training=output/'vae_seed42_e2'
        stop=output/'gpu-monitor-stop'
        monitor=subprocess.Popen(['/usr/bin/python3',str(ROOT/'scripts/monitor_prvtel_gpu.py'),
                                  '--out',str(training),'--stop',str(stop)])
        env=dict(os.environ,PYTHONHASHSEED='42',PYTHONUNBUFFERED='1',
                 GUARDTEL_TMUX_SESSION=SESSION,CUDA_VISIBLE_DEVICES='0')
        try:
            subprocess.run([sys.executable,'-B',str(ROOT/'scripts/run_prvtel_pilot.py'),
                            '--config',str(output/'training_config.json'),'--out',str(training)],
                           cwd=ROOT,env=env,check=True)
        finally:
            stop.touch();monitor.wait(timeout=20)
        event('training done')
        state('artifact_check');event('artifact check start')
        summary=json.loads((training/'summary.json').read_text())
        if summary['blocked_raw_access_attempts'] or not all(summary['checks'].values()):
            raise RuntimeError('Model boundary/checkpoint/generation validation failed.')
        generated=pd.read_csv(training/'synthetic.csv')
        # Raw comparisons are performed only here, outside the training process.
        diagnostic=[]
        masks={'tcp':lambda d:d.PROTOCOL.eq(6),'udp':lambda d:d.PROTOCOL.eq(17),
               'udp_destination_53':lambda d:d.PROTOCOL.eq(17)&d.L4_DST_PORT.eq(53),
               'udp_in_bytes_under_1024':lambda d:d.PROTOCOL.eq(17)&d.IN_BYTES.lt(1024)}
        for stage,data in [('privbayes',sanitized),('vae',generated)]:
            for name,predicate in masks.items():
                truth=int(predicate(raw).sum());estimate=float(predicate(data).sum())*len(raw)/len(data)
                diagnostic.append(dict(stage=stage,query=name,true=truth,estimate=estimate,
                         absolute_error=abs(estimate-truth),relative_error=abs(estimate-truth)/truth if truth else None))
            truth=float(raw.IN_BYTES.sum());estimate=float(data.IN_BYTES.sum())*len(raw)/len(data)
            diagnostic.append(dict(stage=stage,query='sum_in_bytes',true=truth,estimate=estimate,
                     absolute_error=abs(estimate-truth),relative_error=abs(estimate-truth)/truth if truth else None))
        json_write(private/'offline_query_diagnostics.json',diagnostic)
        # A minimal retained-artifact candidate, excluding raw data and oracle metrics.
        bundle=output/'retained_candidate';bundle.mkdir()
        names=['model.pth','model_init_params.pkl','preprocessors.pkl','word2vec.wv','port2vec_nn.pkl',
               'PORT_dim10_trees100_ann.ann','PORT_dim10_trees100_idx_map.json',
               'PROTOCOL_dim10_trees100_ann.ann','PROTOCOL_dim10_trees100_idx_map.json']
        for name in names: shutil.copyfile(training/name,bundle/name)
        json_write(bundle/'public_schema.json',schema)
        json_write(bundle/'manifest.json',dict(privacy_guarantee_claimed=False,mechanism=MECHANISM,
                   analytical_epsilon=ledger['epsilon_total'],implementation_independently_certified=False,
                   files={p.name:dict(bytes=p.stat().st_size,sha256=digest(p)) for p in bundle.iterdir() if p.is_file()},
                   scope='Internal retained-artifact candidate; no publication or certified private release.'))
        report=dict(state='completed',native_privacy_audit_passed=False,internal_variant_pipeline_passed=True,
                    privacy_guarantee_claimed=False,analytical_epsilon=ledger['epsilon_total'],
                    rows=schema['rows'],epochs=2,model_checks=summary['checks'],
                    blocked_raw_access_attempts=summary['blocked_raw_access_attempts'],
                    gpu_allocated_peak_mib=summary['gpu_peak_allocated_mib'],
                    model_elapsed_seconds=summary['elapsed_seconds'],
                    retained_candidate_bytes=sum(p.stat().st_size for p in bundle.iterdir() if p.is_file()),
                    offline_metrics='private/offline_query_diagnostics.json; not a DP release',
                    final_queries_evaluated=False,
                    limitation='Two-epoch plumbing validation only; full DP claim and model utility remain unvalidated.')
        json_write(output/'summary.json',report)
        event('artifact check done');state('completed',state='completed');event('run completed')
    except BaseException as error:
        state('failed',state='failed',error=f'{type(error).__name__}: {error}')
        event(f'run FAILED: {type(error).__name__}: {error}')
        raise


if __name__=='__main__':
    main()
