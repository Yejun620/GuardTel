"""Collect fresh synthetic-only MEAN features after the corrected policy freeze."""
import argparse
import csv
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from collect_value_features import protect


def collect(out):
    out=Path(out).resolve()
    if (out/'synthetic.json').exists():raise FileExistsError('Preserve fresh MEAN feature attempt')
    bundle=ROOT/'runs/serving/consensus_v1';protect(ROOT,out,bundle)
    from guardtel.calibration_workload import digest,write_new
    from guardtel.mean_workload import load,DIRECTORY
    from guardtel.mean_policy import freeze
    from guardtel.generator import PrvTelGenerator
    from guardtel.serving_artifacts import verify_bundle
    from guardtel.gate_features import features_from_batches
    from guardtel.query_spec import FIELDS,validate_rows
    from guardtel.saved_zero_consensus import counts_from_rows
    from guardtel.value_features import collect_value_features
    plan=json.loads((out/'plan.json').read_text())
    for name,sha in plan['source_hashes'].items():
        if digest(ROOT/name)!=sha:raise ValueError('MEAN redesign source drift')
    seal=json.loads((out/'selection_seal.json').read_text())
    if seal['fresh_features_collected'] is not False:raise ValueError('Candidate must precede fresh inference')
    for name,sha in seal['sha256'].items():
        if digest(out/name)!=sha:raise ValueError('MEAN candidate freeze drift')
    parameters=json.loads((out/'parameters.json').read_text());baseline=json.loads((out/'baseline_rule.json').read_text())
    study,queries,_=load();verified=verify_bundle(bundle)
    if digest(bundle/'manifest.json')!=plan['serving_manifest_sha256']:raise ValueError('Wrong serving bundle')
    generator=PrvTelGenerator(bundle/'artifacts/model',device='cpu')
    batches=[generator.sample(seed,4096) for seed in study['inference_seeds']]
    if any(len(b)!=4096 for b in batches):raise ValueError('Wrong MEAN sample budget')
    features=features_from_batches(batches,queries,20000);rows_by_seed={}
    for source in verified['policy']['auxiliary_outputs']:
        path=bundle/'artifacts/auxiliary'/source['file']
        if digest(path)!=source['sha256']:raise ValueError('Wrong saved synthetic output')
        with path.open(newline='') as stream:
            reader=csv.DictReader(stream)
            if reader.fieldnames!=list(FIELDS):raise ValueError('Wrong synthetic schema')
            rows=[{k:int(v) for k,v in row.items()} for row in reader]
        if len(rows)!=20000:raise ValueError('Wrong auxiliary sample budget')
        validate_rows(rows);rows_by_seed[str(source['training_seed'])]=rows
    counts={seed:counts_from_rows(rows,queries) for seed,rows in rows_by_seed.items()}
    auxiliary=[dict(query_id=q['id'],support_by_training_seed={seed:values[q['id']] for seed,values in counts.items()}) for q in queries]
    values=collect_value_features(batches,queries,rows_by_seed,20000)
    frozen=freeze(queries,features,auxiliary,values,parameters['candidate'],parameters['coverage_control'],baseline)
    write_new(out/'synthetic.json',dict(role=study['role'],reference_rows=20000,inference_seeds=study['inference_seeds'],
              rows_per_seed=4096,workload_sha256=digest(DIRECTORY/'queries.json'),feature_read_guard=True,
              features=features,auxiliary=auxiliary,value_features=values,frozen=frozen))
    (out/'synthetic.json').chmod(0o600)
    print('Fresh MEAN features and all decisions sealed without raw/truth access.',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    collect(p.parse_args().out)
