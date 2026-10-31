"""Delegate to pinned native PrvTel modules through the existing GPU engine.

NF-UNSW eight-field reference adaptation, not a claim of exact paper numbers.
For DP jobs, gradient training is ordinary postprocessing of reviewed input.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import pickle
import sys
from native_reference_contract import ROOT,native_input,digest
sys.dont_write_bytecode=True


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--engine',type=Path,required=True)
    p.add_argument('--config',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--validate-only',action='store_true')
    args=p.parse_args();cfg=json.loads(args.config.read_text());mode=cfg['reference_mode']
    if args.out.exists():raise RuntimeError('Output exists; never overwrite a completed or failed run.')
    engine=args.engine.resolve()
    if engine!=ROOT/'scripts/run_prvtel_pilot.py' or digest(engine)!=cfg['engine_sha256']:
        raise RuntimeError('Unexpected reference engine.')
    raw_attempts=[];gate=None
    if mode=='native_dp_reference':
        gate=ROOT/cfg['native_input_manifest'];source,review=native_input(gate,cfg['native_input_contract'])
        from privacy_boundary import install_boundary
        raw_attempts=install_boundary(gate,args.out)
    elif mode=='nonprivate_reference':
        source=ROOT/cfg['input']
        if digest(source)!=cfg['input_sha256']:raise RuntimeError('Non-private reference input changed.')
    else:raise ValueError('Unsupported reference mode.')
    if args.validate_only:
        print(json.dumps(dict(input_path=str(source),mode=mode,engine_sha256=cfg['engine_sha256'],training_started=False)))
        return
    # Ordinary VAE training is intentionally not DP-SGD. Any privacy inheritance
    # comes only from the verified input contract, never from changing this flag.
    delegated={k:v for k,v in cfg.items() if k not in ('reference_mode','engine_sha256','native_input_manifest','native_input_contract','input_sha256','ablation')}
    delegated.update(privacy='none',input=str(source.relative_to(ROOT)))
    temporary=args.config.with_name(args.config.stem+'.engine.json')
    with temporary.open('x') as f:f.write(json.dumps(delegated,indent=2)+'\n')
    spec=importlib.util.spec_from_file_location('_prvtel_reference_engine',engine)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    ablation=None
    if cfg.get('ablation'):
        from native_correlation_ablation import apply
        ablation=apply(cfg['ablation']['native_loss_sha256'])
    sys.argv=[str(engine),'--config',str(temporary),'--out',str(args.out)]
    try:module.main()
    except BaseException as error:
        if module.RunProgress.active is not None:module.RunProgress.active.fail(error)
        raise
    summary_path=args.out/'summary.json';summary=json.loads(summary_path.read_text())
    summary.update(reference_mode=mode,privacy='none' if gate is None else 'reviewed_native_input_postprocessing',
                   privacy_guarantee_claimed=False,native_input_manifest_sha256=digest(gate) if gate else None,
                   blocked_raw_access_attempts=raw_attempts,
                   gradient_dp_sgd_enabled=False,correlation_ablation=ablation,
                   diagnostics_reference='native sanitized input only' if gate else 'raw reference input',
                   scope='Native PrvTel model/loss reference on NF-UNSW 8-field adaptation; not exact paper-data/number reproduction. DP jobs depend on an explicit prepared-input contract; not independently certified.')
    tmp=summary_path.with_suffix('.json.tmp');tmp.write_text(json.dumps(summary,indent=2)+'\n');tmp.replace(summary_path)
    if gate:
        path=args.out/'preprocessors.pkl'
        with path.open('rb') as f:meta=pickle.load(f)
        meta['privacy']='reviewed_native_input_postprocessing'
        with path.open('wb') as f:pickle.dump(meta,f)

if __name__=='__main__':main()
