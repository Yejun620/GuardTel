"""Guarded calibration/new-development synthetic value features; no oracle imports."""
import argparse
import csv
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))


def protect(root,out,bundle):
    root,out,bundle=[Path(p).resolve() for p in (root,out,bundle)]
    def guard(event,args):
        if event=='open' and args and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            private=path.is_relative_to(root/'runs') and not (path.is_relative_to(out) or path.is_relative_to(bundle))
            if (private or path.name.endswith('_truth.json') or path.is_relative_to(root/'data')
                    or path.is_relative_to(root/'research') or path.is_relative_to(root/'docs/results')
                    or path.is_relative_to(root/'configs/evaluation/query_split_v1')
                    or path.name in ('pilot_selected.csv','pilot_raw.csv','reference_input.csv','training.parquet')):
                raise PermissionError('Raw/oracle/old/final values denied in value-feature process: '+str(path))
    sys.addaudithook(guard)


def collect(out,role):
    out=Path(out).resolve();destination=out/('calibration_synthetic.json' if role=='calibration' else 'fresh_synthetic.json')
    if role not in ('calibration','fresh_development'):raise ValueError('Development roles only')
    if destination.exists():raise FileExistsError('Preserve collected value features before inference')
    bundle=ROOT/'runs/serving/consensus_v1';protect(ROOT,out,bundle)
    from guardtel.calibration_workload import digest,write_new
    from guardtel.value_workload import load,DIRECTORY
    from guardtel.value_features import collect_value_features
    from guardtel.value_protocol import freeze_decisions
    from guardtel.serving_artifacts import verify_bundle
    from guardtel.generator import PrvTelGenerator
    from guardtel.gate_features import features_from_batches
    from guardtel.query_spec import FIELDS,validate_rows
    from guardtel.saved_zero_consensus import counts_from_rows
    plan=json.loads((out/'plan.json').read_text())
    for name,sha in plan['source_hashes'].items():
        if digest(ROOT/name)!=sha:raise ValueError('Value-study frozen source drift: '+name)
    study,fresh_queries,_=load();verified=verify_bundle(bundle)
    if digest(bundle/'manifest.json')!=plan['serving_manifest_sha256']:raise ValueError('Wrong frozen serving identity')
    if role=='calibration':
        path=ROOT/'configs/evaluation/calibration_v1/calibration.json';queries=json.loads(path.read_text())['queries']
        seeds=[104729,130363,155921,181081,206369]
    else:
        candidate=json.loads((out/'candidate.json').read_text())
        seal=json.loads((out/'selection_seal.json').read_text())
        if seal['fresh_features_collected'] is not False:raise ValueError('Candidate must be frozen before fresh features')
        for name,sha in seal['sha256'].items():
            if digest(out/name)!=sha:raise ValueError('Candidate selection drift: '+name)
        path=DIRECTORY/'queries.json';queries=fresh_queries;seeds=study['inference_seeds']
    generator=PrvTelGenerator(bundle/'artifacts/model',device='cpu')
    batches=[generator.sample(seed,4096) for seed in seeds]
    if any(len(batch)!=4096 for batch in batches):raise ValueError('Wrong primary value-study row budget')
    primary=features_from_batches(batches,queries,20000)
    rows_by_seed={}
    for source in verified['policy']['auxiliary_outputs']:
        file=bundle/'artifacts/auxiliary'/source['file']
        if digest(file)!=source['sha256']:raise ValueError('Saved synthetic output drift')
        with file.open(newline='') as stream:
            reader=csv.DictReader(stream)
            if reader.fieldnames!=list(FIELDS):raise ValueError('Wrong saved synthetic schema')
            rows=[{key:int(value) for key,value in row.items()} for row in reader]
        if len(rows)!=20000:raise ValueError('Wrong saved synthetic budget')
        validate_rows(rows);rows_by_seed[str(source['training_seed'])]=rows
    support={seed:counts_from_rows(rows,queries) for seed,rows in rows_by_seed.items()}
    auxiliary=[dict(query_id=q['id'],support_by_training_seed={seed:counts[q['id']] for seed,counts in support.items()}) for q in queries]
    values=collect_value_features(batches,queries,rows_by_seed,20000)
    payload=dict(role=role,reference_rows=20000,inference_seeds=seeds,rows_per_seed=4096,
                 workload_sha256=digest(path),model_artifact_version=generator.artifact_version,
                 fresh_primary_inference=True,auxiliary_backend='saved_synthetic_outputs',raw_truth_reads_denied=True,
                 features=primary,auxiliary=auxiliary,value_features=values)
    if role=='fresh_development':
        baseline=json.loads((out/'baseline_rule.json').read_text())
        payload['frozen']=freeze_decisions(queries,primary,auxiliary,values,baseline,candidate['model'],candidate['thresholds'])
    write_new(destination,payload)
    destination.chmod(0o600)
    print('Collected',role,'synthetic-only value features without truth access.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--role',choices=('calibration','fresh_development'),required=True)
    args=parser.parse_args();collect(args.out,args.role)
