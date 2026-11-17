"""Freeze/verify a design only. There is no real-data run or scoring phase."""
import argparse
import hashlib
import json
from pathlib import Path
import secrets
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from guardtel import ton_sum_mean_design as design
from guardtel.query_spec import canonical

CONFIG = ROOT/'configs/evaluation/ton_sum_mean_v1'
PRIVATE = ROOT/'runs/ton_sum_mean_v1_design'
PRIOR = ROOT/'runs/nf_ton_iot_v2_ingest_v1/validation'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value, private=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if private:
        path.parent.chmod(0o700)
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, allow_nan=False)
        stream.write('\n')
    if private:
        path.chmod(0o600)


def collect_exclusions():
    files = {}
    queries = []
    for path in sorted((ROOT/'configs').rglob('*.json')):
        if path.is_relative_to(CONFIG):
            continue
        found = list(design.query_objects(json.loads(path.read_text())))
        if found:
            files[str(path.relative_to(ROOT))] = dict(sha256=digest(path), query_objects=len(found))
            queries.extend(found)
    if (len(files), len(queries), len({canonical(q) for q in queries}), len({design.predicate_key(q) for q in queries})) != (17, 3106, 2467, 2031):
        raise ValueError('Review changed prior-query inventory before preparation')
    return files, queries


def prepare():
    if (CONFIG/'freeze.json').exists() or PRIVATE.exists():
        raise FileExistsError('Preserve the frozen design and reserved source positions')
    plan = json.loads((CONFIG/'plan.json').read_text())
    files, old = collect_exclusions()
    records = design.public_workload(old)
    old_positions = json.loads((PRIOR/'selected_source_positions.json').read_text())
    prior_completion = json.loads((PRIOR/'completion.json').read_text())
    if (prior_completion['source_uuid'] != plan['source_uuid'] or prior_completion['source_rows'] != 16940496
            or prior_completion['selected_rows'] != 20000
            or prior_completion['archive_sha256'] != '69dd3b8bd59e23f0718dfc69b2757cb6ca08fe2c4c1d4fd126b8bbd204bbbad2'
            or prior_completion['data_sha256'] != '7751fb955ca50a2c113ec455eddd39ca23fcfa99eb1ab488c4526c43c2a20081'):
        raise ValueError('Pinned previously admitted source required')
    if old_positions['indexing'] != 'zero_based_data_records_excluding_header' or len(old_positions['positions']) != 20000:
        raise ValueError('Preserved prior cohort metadata required')
    if digest(PRIOR/'selected_source_positions.json') != prior_completion['selected_positions_sha256']:
        raise ValueError('Prior selection binding drift')
    positions = design.reserve_positions(old_positions['positions'])
    binding = dict(scope='reserved_positions_only_no_new_source_record_access',
                   source_uuid=plan['source_uuid'], archive_sha256=prior_completion['archive_sha256'],
                   data_member=prior_completion['data_member'], data_sha256=prior_completion['data_sha256'],
                   prior_positions_sha256=digest(PRIOR/'selected_source_positions.json'),
                   indexing=old_positions['indexing'], positions=positions)
    write(PRIVATE/'selection_binding.json', binding, True)
    salt = secrets.token_hex(32)  # Integrity-commitment salt, never a noise seed.
    write(PRIVATE/'commitment_salt.json', dict(salt=salt, purpose='private_selection_commitment_not_mechanism_seed'), True)
    commitment = hashlib.sha256(bytes.fromhex(salt)+(PRIVATE/'selection_binding.json').read_bytes()).hexdigest()
    write(CONFIG/'queries.json', dict(queries=records))
    write(CONFIG/'exclusions.json', dict(files=files, query_objects=3106, canonical_definitions=2467,
                                       predicate_patterns=2031, exclude_predicates_across_aggregates=True))
    write(CONFIG/'cohort_recipe.json', dict(source_uuid=plan['source_uuid'], source_rows=16940496, selected_rows=20000,
        rule='Lowest 20000 zero-based logical source positions absent from the fixed study16 selected-position list, in source order',
        original_cohort_overlap=0, values_inspected_for_selection=False, selected_records_materialized=False,
        prior_whole_source_numeric_admission_already_performed=True, independent_network_or_time_claim=False,
        private_binding_commitment=commitment, private_commitment_method='SHA256(private 32-byte salt || exact binding bytes); integrity anchor, not a DP guarantee'))
    write(CONFIG/'preparation.json', dict(status='design_frozen_execution_not_implemented_or_admitted',
        reserved_rows=20000, reserved_predicate_patterns=180, queries=360, targets=2,
        query_scores_computed=0, query_predictions_computed=0, actual_mechanism_invocations=0,
        new_source_records_parsed=0, private_release_approved=False, real_execution_admitted=False))
    old_sources=json.loads((ROOT/'configs/evaluation/integer_utility_v1/freeze.json').read_text())['sources']
    sources=[*old_sources,'src/guardtel/ton_sum_mean_design.py','scripts/freeze_ton_sum_mean.py','tests/test_ton_sum_mean_design.py']
    names=[str((CONFIG/p).relative_to(ROOT)) for p in ('plan.json','queries.json','exclusions.json','cohort_recipe.json','preparation.json')]
    names += ['docs/studies/28_ton_sum_mean_design/PROTOCOL.md', 'docs/studies/27_deployment_accounting/data/deployment_contract.json']
    write(CONFIG/'freeze.json', dict(stage='prospective_design_freeze_not_execution_admission',
        files={p:digest(ROOT/p) for p in names}, sources={p:digest(ROOT/p) for p in sources},
        prior_catalogues={p:v['sha256'] for p,v in files.items()}, private_binding_commitment=commitment,
        actual_mechanism_invocations=0, real_execution_admitted=False))
    print('Reserved 20000 source-row-disjoint positions and froze 360 queries. No records parsed, measurements, predictions or scoring.')


def verify(commit=None):
    freeze=json.loads((CONFIG/'freeze.json').read_text())
    if commit is not None:
        if len(commit)!=40 or any(c not in '0123456789abcdef' for c in commit):
            raise ValueError('Full design commit required')
        name=str((CONFIG/'freeze.json').relative_to(ROOT))
        if subprocess.check_output(['git','show',commit+':'+name],cwd=ROOT)!=(CONFIG/'freeze.json').read_bytes():
            raise ValueError('Freeze map differs from committed design')
    if freeze['stage']!='prospective_design_freeze_not_execution_admission' or freeze['real_execution_admitted'] is not False:
        raise ValueError('Design-only freeze required')
    for section in ('files','sources','prior_catalogues'):
        for name, sha in freeze[section].items():
            if digest(ROOT/name)!=sha:
                raise ValueError('Frozen byte drift: '+name)
    salt=json.loads((PRIVATE/'commitment_salt.json').read_text())['salt']
    if hashlib.sha256(bytes.fromhex(salt)+(PRIVATE/'selection_binding.json').read_bytes()).hexdigest()!=freeze['private_binding_commitment']:
        raise ValueError('Reserved private selection drift')
    prior=json.loads((PRIOR/'selected_source_positions.json').read_text())['positions']
    binding=json.loads((PRIVATE/'selection_binding.json').read_text())
    if digest(PRIOR/'selected_source_positions.json')!=binding['prior_positions_sha256']:
        raise ValueError('Original excluded selection drift')
    if binding['positions']!=design.reserve_positions(prior):
        raise ValueError('Selection rule mismatch')
    old=[]
    for name in freeze['prior_catalogues']:
        old.extend(design.query_objects(json.loads((ROOT/name).read_text())))
    if json.loads((CONFIG/'queries.json').read_text())['queries']!=design.public_workload(old):
        raise ValueError('Workload regeneration mismatch')
    print('Design, public queries and private selection commitment verified. Execution remains unavailable.')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase',choices=('prepare','verify'),required=True)
    parser.add_argument('--frozen-commit',help='Optional full design commit to bind verify to committed freeze-map bytes')
    args=parser.parse_args()
    if args.phase=='prepare':
        if args.frozen_commit:
            parser.error('A future design commit cannot be supplied to preparation')
        prepare()
    else:
        verify(args.frozen_commit)
