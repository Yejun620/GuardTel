"""Synthetic-only separate cutoff/test features; no raw or oracle access."""
import argparse
import csv
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'));sys.path.insert(0,str(ROOT/'scripts'))
from collect_value_features import protect


def collect(out,role):
    from guardtel.cutoff_workload import ROLES
    if role not in ROLES:raise ValueError('Separate cutoff or test role required')
    out=Path(out).resolve();destination=out/(role+'_synthetic.json')
    if destination.exists():raise FileExistsError('Preserve separate cutoff features before generation')
    bundle=ROOT/'runs/serving/consensus_v1';protect(ROOT,out,bundle)
    from guardtel.calibration_workload import digest,write_new
    from guardtel.cutoff_workload import load,DIRECTORY
    from guardtel.cutoff_policy import freeze
    from guardtel.mean_policy import risk
    from guardtel.generator import PrvTelGenerator
    from guardtel.serving_artifacts import verify_bundle
    from guardtel.gate_features import features_from_batches
    from guardtel.query_spec import FIELDS,validate_rows
    from guardtel.saved_zero_consensus import counts_from_rows
    from guardtel.value_features import collect_value_features
    plan=json.loads((out/'plan.json').read_text())
    for n,sha in plan['source_hashes'].items():
        if digest(ROOT/n)!=sha:raise ValueError('Separate cutoff source drift')
    seal=json.loads((out/('model_seal.json' if role=='cutoff_calibration' else 'cutoff_seal.json')).read_text())
    if role=='cutoff_test' and seal['test_features_collected'] is not False:raise ValueError('Cutoff must precede test')
    for n,sha in seal['sha256'].items():
        if digest(out/n)!=sha:raise ValueError('Frozen model/cutoff drift')
    study,old_rule,queries,_=load();qs=queries[role]
    verified=verify_bundle(bundle)
    if digest(bundle/'manifest.json')!=plan['serving_manifest_sha256']:raise ValueError('Wrong serving bundle')
    generator=PrvTelGenerator(bundle/'artifacts/model',device='cpu')
    batches=[generator.sample(seed,4096) for seed in study['inference_seeds'][role]]
    if any(len(b)!=4096 for b in batches):raise ValueError('Wrong primary sample budget')
    primary=features_from_batches(batches,qs,20000);rows_by_seed={}
    for source in verified['policy']['auxiliary_outputs']:
        p=bundle/'artifacts/auxiliary'/source['file']
        if digest(p)!=source['sha256']:raise ValueError('Saved synthetic drift')
        with p.open(newline='') as stream:
            reader=csv.DictReader(stream)
            if reader.fieldnames!=list(FIELDS):raise ValueError('Wrong synthetic schema')
            rows=[{k:int(v) for k,v in row.items()} for row in reader]
        if len(rows)!=20000:raise ValueError('Wrong auxiliary budget')
        validate_rows(rows);rows_by_seed[str(source['training_seed'])]=rows
    counts={seed:counts_from_rows(rows,qs) for seed,rows in rows_by_seed.items()}
    auxiliary=[dict(query_id=q['id'],support_by_training_seed={seed:d[q['id']] for seed,d in counts.items()}) for q in qs]
    values=collect_value_features(batches,qs,rows_by_seed,20000)
    scores={q['id']:risk(q,p,a,v,old_rule) for q,p,a,v in zip(qs,primary,auxiliary,values)}
    payload=dict(role=role,reference_rows=20000,inference_seeds=study['inference_seeds'][role],rows_per_seed=4096,
                 workload_sha256=digest(DIRECTORY/(role+'.json')),raw_truth_reads_denied=True,
                 features=primary,auxiliary=auxiliary,value_features=values,scores=scores)
    if role=='cutoff_test':
        params=json.loads((out/'parameters.json').read_text())
        payload['frozen']=freeze(qs,primary,auxiliary,values,old_rule,params['new_rule'])
    write_new(destination,payload);destination.chmod(0o600)
    print('Collected',role,'without raw/truth access.',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--out',type=Path,required=True)
    p.add_argument('--role',choices=('cutoff_calibration','cutoff_test'),required=True)
    args=p.parse_args();collect(args.out,args.role)
