"""Verify preserved local cohort bindings and export only public source facts."""
import argparse
import csv
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import ton_v2_ingest as ingest
from guardtel.query_spec import validate_rows


def report(run):
    run=Path(run);folder=run/'validation'
    result=json.loads((folder/'completion.json').read_text())
    plan=json.loads((run/'private_plan.json').read_text())
    if (ingest.sha256(run/'source.zip')!=result['archive_sha256']
            or ingest.sha256(ingest.CONTRACT_PATH)!=result['source_contract_sha256']
            or ingest.sha256(ROOT/'src/guardtel/ton_v2_ingest.py')!=result['validator_sha256']
            or ingest.sha256(ROOT/'src/guardtel/count_privacy_contract.py')!=result['encoder_sha256']):
        raise ValueError('Preserved input/source identities do not match completion')
    for name,key in (('selected_raw.csv','selected_raw_sha256'),('selected_encoded.csv','selected_encoded_sha256'),
                     ('selected_source_positions.json','selected_positions_sha256')):
        if ingest.sha256(folder/name)!=result[key]:
            raise ValueError('Preserved cohort file hash mismatch')
    positions=json.loads((folder/'selected_source_positions.json').read_text())['positions']
    if positions!=ingest.selection_positions(result['source_rows'],result['selected_rows'],plan['selection_seed']):
        raise ValueError('Cohort positions differ from the declared private plan')
    with (folder/'selected_raw.csv').open(newline='') as stream:
        reader=csv.DictReader(stream)
        if reader.fieldnames!=list(ingest.FIELDS):raise ValueError('Raw cohort schema mismatch')
        raw=list(reader)
    with (folder/'selected_encoded.csv').open(newline='') as stream:
        reader=csv.DictReader(stream)
        if reader.fieldnames!=list(ingest.FIELDS):raise ValueError('Encoded cohort schema mismatch')
        encoded=[{k:int(v) for k,v in row.items()} for row in reader]
    validate_rows(encoded)
    if (len(raw)!=len(encoded) or len(encoded)!=result['selected_rows']
            or any(tuple(e[k] for k in ingest.FIELDS)!=ingest.encode_record(r) for r,e in zip(raw,encoded))):
        raise ValueError('Cohort cardinality or fixed recordwise mapping differs')
    public=ingest.public_completion(result)
    public.update(encoded_cohort_schema_validated=True,cohort_mapping_and_position_binding_verified=True)
    profile=json.loads((folder/'numeric_profile.json').read_text())
    public['fixed_encoding_changes_source_values']=bool(profile['rows_changed_by_fixed_encoding'])
    return public


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-dir',type=Path,default=ROOT/'runs/nf_ton_iot_v2_ingest_v1')
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    if args.out.exists():raise FileExistsError('Preserve the prior public receipt')
    result=report(args.run_dir)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    ingest.save_new(args.out,result)
    print('Source and cohort bindings verified; only allowlisted public provenance exported.')
