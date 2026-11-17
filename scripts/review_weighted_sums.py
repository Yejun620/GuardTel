"""Pinned weighted-integer API smoke on a fixed invented archive; no data option."""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel import weighted_sum_review as review

CONFIG=ROOT/'configs/evaluation/weighted_sum_review_v1'
OUT=ROOT/'runs/weighted_sum_review_v1'
ATTEMPT=ROOT/'runs/weighted_sum_review_v1.attempt.json'
SOURCES=('scripts/review_weighted_sums.py','tests/test_weighted_sum_review.py',*(f'src/guardtel/{p}.py' for p in ('__init__','weighted_sum_review','count_privacy_contract','retained_evidence','query_spec')))


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path,value):
    with Path(path).open('x') as stream:json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')


def freeze():
    names=['configs/evaluation/weighted_sum_review_v1/plan.json','docs/studies/24_weighted_sum_review/data/source_binding.json',
           'docs/studies/24_weighted_sum_review/PROTOCOL.md','docs/studies/15_count_mechanism_review/results/opendp_public_smoke.json',
           'docs/studies/23_point_comparison/results/summary.json']
    write(CONFIG/'freeze.json',dict(stage='before_weighted_API_invocations',files={p:digest(ROOT/p) for p in names},sources={p:digest(ROOT/p) for p in SOURCES}))


def run(commit):
    if OUT.exists() or ATTEMPT.exists():raise FileExistsError('Review attempt spent; no rerun')
    if len(commit)!=40 or subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()!=commit:raise ValueError('Exact review-source commit required')
    freeze_name=str((CONFIG/'freeze.json').relative_to(ROOT))
    if (CONFIG/'freeze.json').read_bytes()!=subprocess.check_output(['git','show',commit+':'+freeze_name],cwd=ROOT):raise ValueError('Freeze-map drift')
    frozen=json.loads((CONFIG/'freeze.json').read_text())
    if frozen['stage']!='before_weighted_API_invocations':raise ValueError('Wrong review stage')
    for p,h in {**frozen['files'],**frozen['sources']}.items():
        if digest(ROOT/p)!=h or (ROOT/p).read_bytes()!=subprocess.check_output(['git','show',commit+':'+p],cwd=ROOT):raise ValueError('Review source/config drift')
    plan=json.loads((CONFIG/'plan.json').read_text());specs=review.specifications(plan)
    if json.loads((ROOT/plan['practical_value_prerequisite']).read_text())['criteria']['primary_full_practical_value_passed'] is not True:raise ValueError('Practical-value prerequisite failed')
    if importlib.metadata.version('opendp')!='0.16.0':raise ValueError('Pinned OpenDP required')
    dependencies={name:importlib.metadata.version(name) for name in ('opendp','Deprecated','wrapt')}
    if dependencies!={'opendp':'0.16.0','Deprecated':'3.0.1','wrapt':'2.5.2'}:raise ValueError('Review dependency versions differ')
    import opendp.prelude as dp
    import opendp._lib as lib
    previous=json.loads((ROOT/plan['previous_binary_receipt']).read_text());binary=Path(lib.lib._name)
    if digest(binary)!=previous['binary_sha256']:raise ValueError('Binary differs from the reviewed pin')
    dp.enable_features('contrib')
    write(ATTEMPT,dict(stage='spent_before_invented_weighted_API_calls',source_commit=commit,binary_sha256=digest(binary)))
    OUT.mkdir();started=time.perf_counter();write(OUT/'review_plan.json',dict(plan=plan,specifications=specs,source_commit=commit,source_hashes=frozen['sources'],binary_sha256=digest(binary)))
    vectors=review.invented_input();checks=[]
    try:
        for spec in specs:
            epsilon=float(review.Fraction(spec['epsilon']));mechanism=dp.m.make_geometric(dp.vector_domain(dp.atom_domain(T='i64'),size=4352),dp.l1_distance(T='i64'),scale=float(spec['scale']),bounds=None)
            mapped=mechanism.map(spec['sensitivity'])
            if mapped>epsilon or not mechanism.check(spec['sensitivity'],epsilon):raise ValueError('Library map exceeds allocation')
            source=vectors[('counts','byte_sums','duration_sums').index(spec['component'])]
            write(OUT/('spent_'+spec['id']+'.json'),dict(status='invocation_spent_before_call',specification=spec))
            noisy=mechanism(list(source))
            if len(noisy)!=4352 or any(type(x) is not int or not -2**63<=x<2**63 for x in noisy):raise ValueError('Full signed-i64 output required')
            checks.append(dict(**spec,library_map=mapped,library_check=True,output_coordinates=len(noisy),signed_i64_output=True,
                output_sha256=hashlib.sha256(json.dumps(noisy,separators=(',',':')).encode()).hexdigest()))
        installed={d.metadata['Name']:sum(d.locate_file(p).stat().st_size for p in (d.files or ()) if d.locate_file(p).is_file()) for d in importlib.metadata.distributions() if d.metadata['Name'].lower() in ('opendp','deprecated','wrapt')}
        result=dict(status='weighted_integer_API_checks_complete_private_release_not_approved',source_commit=commit,
            opendp_version='0.16.0',binary_sha256=digest(binary),checks=checks,API_invocations=len(checks),
            real_records_accessed=False,query_utility_scores_computed=False,noise_seed_supplied=False,private_release_approved=False,
            fully_vetted_component=False,required_features=['contrib'],idealized_numerics_enabled=False,
            installed_constructor_dependency_bytes=installed,elapsed_seconds=time.perf_counter()-started,
            dependency_versions=dependencies,python=sys.version,platform=platform.system(),architecture=platform.machine(),
            source_hashes=frozen['sources'],source_binding_sha256=digest(ROOT/plan['source_binding']),
            limits=['API maps/types are checks, not an independent DP proof or entropy audit',
                    'Correct grouped record sensitivity remains a caller obligation outside the noise API',
                    'Pinned source/binary identity is not reproducible-build attestation',
                    'Contrib vetting, timing/cache/host threat model and complete dependency/OS closure remain open',
                    'No real construction, private release or geometric-implementation utility evaluation occurred'])
        write(OUT/'completion.json',result);write(OUT/'completion_seal.json',dict(files={p:digest(OUT/p) for p in ('review_plan.json','completion.json')}))
        print(json.dumps(dict(status=result['status'],API_invocations=len(checks),all_library_checks_passed=True,private_release_approved=False),indent=2));return result
    except Exception as error:
        write(OUT/'failure.json',dict(status='failed_preserve_review_attempt',error_type=type(error).__name__));raise


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('freeze','run'),required=True);p.add_argument('--frozen-commit');args=p.parse_args()
    if args.phase=='freeze':freeze()
    elif not args.frozen_commit:p.error('run requires --frozen-commit')
    else:run(args.frozen_commit)
