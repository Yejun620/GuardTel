"""Fresh synthetic features and fixed decisions with offline/final reads denied."""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))


def protect(root, out, bundle):
    root,out,bundle=[Path(p).resolve() for p in (root,out,bundle)]
    def guard(event,args):
        if event=='open' and args and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            private_run=path.is_relative_to(root/'runs') and not (path.is_relative_to(out) or path.is_relative_to(bundle))
            if (path.name.endswith('_truth.json') or private_run
                    or path.is_relative_to(root/'data') or path.is_relative_to(root/'research')
                    or path.is_relative_to(root/'docs/results')
                    or path.is_relative_to(root/'configs/evaluation/query_split_v1')
                    or path.name in ('pilot_selected.csv','pilot_raw.csv','reference_input.csv','training.parquet')):
                raise PermissionError('Offline/old/final data forbidden in new-development worker: '+str(path))
    sys.addaudithook(guard)


def collect(out):
    out=Path(out).resolve();bundle=ROOT/'runs/serving/consensus_v1'
    if (out/'synthetic.json').exists():raise FileExistsError('Preserve collected synthetic decisions before sampling')
    protect(ROOT,out,bundle)
    from guardtel.calibration_workload import digest,write_new
    from guardtel.unseen_workload import load,DIRECTORY
    from guardtel.unseen_protocol import freeze_decisions
    from guardtel.gate_features import features_from_batches
    from guardtel.generator import PrvTelGenerator
    from guardtel.saved_zero_consensus import collect_saved_support
    from guardtel.serving_artifacts import verify_bundle
    plan=json.loads((out/'plan.json').read_text())
    for name,sha in plan['source_hashes'].items():
        if digest(ROOT/name)!=sha:raise ValueError('New-development source drift: '+name)
    study,rule,queries,_=load()
    verified=verify_bundle(bundle)
    if digest(bundle/'manifest.json')!=plan['serving_manifest_sha256'] or verified['manifest']['artifact_version']!=plan['serving_artifact_version']:
        raise ValueError('Wrong frozen serving artifact')
    generator=PrvTelGenerator(bundle/'artifacts/model',device='cpu')
    batches=[generator.sample(seed,study['rows_per_seed']) for seed in study['inference_seeds']]
    if any(len(batch)!=study['rows_per_seed'] for batch in batches):raise ValueError('Wrong generated row count')
    features=features_from_batches(batches,queries,study['reference_rows'])
    config=json.loads((bundle/'configs/evaluation/saved_zero_consensus_v1.json').read_text())
    auxiliary=collect_saved_support(bundle/'artifacts/auxiliary',queries,config)
    frozen=freeze_decisions(queries,features,auxiliary,rule)
    write_new(out/'synthetic.json',dict(role='unseen_development',reference_rows=study['reference_rows'],
              inference_seeds=study['inference_seeds'],rows_per_seed=study['rows_per_seed'],
              workload_sha256=digest(DIRECTORY/'queries.json'),model_artifact_version=generator.artifact_version,
              fresh_primary_inference=True,auxiliary_backend='saved_synthetic_outputs',raw_truth_reads_denied=True,
              features=features,auxiliary=auxiliary,frozen=frozen))
    print('Collected fresh synthetic features and frozen decisions; no truth access.',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    collect(p.parse_args().out)
