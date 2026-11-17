"""One unscored research construction on the preserved public ToN cohort.

No queries, prediction workers, oracle, parameter selection or target calibration.
Artifacts remain ignored/unapproved; a valid map is not DP certification.
"""
import argparse
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import resource
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import count_comparison as comparison

COHORT=ROOT/'runs/nf_ton_iot_v2_ingest_v1/validation'
OUT=ROOT/'runs/ton_count_artifacts_v1'
ATTEMPT=ROOT/'runs/ton_count_artifacts_v1.attempt.json'


def driver():
    spec=importlib.util.spec_from_file_location('count_construction_components',ROOT/'scripts/run_count_comparison_smoke.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def construct(out,cohort,backend,*,invented_test=False):
    """Dedicated construction path; never calls the invented runner or scorer."""
    module=driver();method=json.loads(module.PLAN.read_text());comparison.validate_plan(method)
    out=Path(out);cohort=Path(cohort)
    if out.exists():raise FileExistsError('Construction attempt already exists; no noise reroll')
    if not invented_test and cohort.resolve()!=COHORT.resolve():raise ValueError('Only the preserved ToN cohort is admitted')
    if not invented_test and out.resolve()!=OUT.resolve():raise ValueError('Use the one fixed real-construction output')
    if not invented_test and ATTEMPT.exists():raise FileExistsError('Permanent construction attempt is already spent')
    origin=json.loads((cohort/'completion.json').read_text())
    if (origin['status']!='source_validated_cohort_prepared_no_training_or_scoring'
            or origin['selected_rows']!=method['public_rows'] or origin['encoding']!='public_eight_field_floor_clip_invalid_zero_v1'):
        raise ValueError('Source-admission contract differs')
    sources={name:module.digest(ROOT/name) for name in module.SOURCES}
    sources['scripts/construct_ton_count_artifacts.py']=module.digest(Path(__file__))
    expected_encoder=module.digest(ROOT/'src/guardtel/count_privacy_contract.py')
    if expected_encoder!=origin['encoder_sha256']:raise ValueError('Fixed source encoder changed')
    prior=method['public_prior']
    for item in (prior['rule'],*prior['auxiliary'].values()):
        if module.digest(ROOT/item['path'])!=item['sha256']:raise ValueError('Public prior changed')
    environment=module.runtime_disk_inventory()
    environment['constructor_dependency_bytes']=sum(getattr(backend,'installed_dependency_bytes',{}).values())
    source_bytes=sum((ROOT/name).stat().st_size for name in sources)
    prior_bytes=sum((ROOT/item['path']).stat().st_size for item in (prior['rule'],*prior['auxiliary'].values()))
    retained_upper=source_bytes+prior_bytes+8*(comparison.STAR_CELLS+comparison.CELLS)+32768
    known_fixed=environment['executable_bytes']+environment['stdlib_disk_bytes']+environment['constructor_dependency_bytes']
    if retained_upper>method['retained_cap_bytes'] or retained_upper+known_fixed>method['known_staged_disk_cap_bytes']:
        raise ValueError('Fixed construction cost preflight fails before cohort access')
    if not invented_test:
        module.write(ATTEMPT,dict(status='construction_attempt_spent_before_cohort_access',
            output=str(out.relative_to(ROOT)),source_admission_sha256=module.digest(cohort/'completion.json'),source_hashes=sources))
        ATTEMPT.chmod(0o600)
    out.mkdir(parents=True);out.chmod(0o700)
    # Bind all parameters and private input identity BEFORE opening cohort rows.
    plan=dict(status='construction_only_no_queries_or_scoring',dataset='invented_test' if invented_test else 'NF-ToN-IoT-v2',
        source_admission_sha256=module.digest(cohort/'completion.json'),
        selected_encoded_sha256=origin['selected_encoded_sha256'],encoder_sha256=expected_encoder,
        method_plan_sha256=module.digest(module.PLAN),source_hashes=sources,
        measurements=method['measurements'],role_aliases=method['arms'],diagnostic_aliases=method['diagnostic'],
        composed_epsilon=6,public_rows=20000,public_prior=prior,
        retained_cap_bytes=method['retained_cap_bytes'],known_staged_disk_cap_bytes=method['known_staged_disk_cap_bytes'],
        binary_sha256=getattr(backend,'binary_sha256','invented_test_backend'),
        component_status='OpenDP contrib; internal public-benchmark research candidate, no protected release approval',
        generator_scope='Fixed full eight-field retention contract, not optimized COUNT-only generator or superiority claim',
        query_catalogue_opened=False,target_predictions_allowed=False,oracle_allowed=False,
        python_version=platform.python_version())
    module.write(out/'construction_plan.json',plan)
    (out/'construction_plan.json').chmod(0o600)
    if module.digest(cohort/'selected_encoded.csv')!=origin['selected_encoded_sha256']:
        raise ValueError('Cohort hash changed; preserve spent construction directory')
    started=time.perf_counter()
    with (cohort/'selected_encoded.csv').open(newline='') as stream:
        reader=csv.DictReader(stream)
        if reader.fieldnames!=list(comparison.FIELDS):raise ValueError('Cohort field order changed')
        rows=[{k:int(v) for k,v in row.items()} for row in reader]
    if len(rows)!=method['public_rows']:raise ValueError('Fixed cohort cardinality changed')
    star,summary=comparison.full_histograms(rows)
    ledger=comparison.MeasurementLedger(method['measurements'],6);measurements=[]
    for identifier in method['measurements']:
        spec=ledger.charge(identifier)
        module.write(out/('spent_'+identifier+'.json'),dict(identifier=identifier,epsilon=spec['epsilon'],
            cumulative=sum(ledger.spent.values()),stage='charged_before_invocation_no_refund'))
        tick=time.perf_counter()
        values=backend(star if spec['kind']=='star' else summary,spec)
        release=comparison.Release(spec['kind'],spec['epsilon'],20000,tuple(values))
        path=out/(identifier+'.bin');comparison.save_release(path,release)
        if comparison.load_release(path)!=release:raise ValueError('Constructed release reload mismatch')
        measurements.append(dict(identifier=identifier,kind=spec['kind'],epsilon=spec['epsilon'],
            sensitivity=spec['sensitivity'],scale=spec['scale'],coordinates=len(values),bytes=path.stat().st_size,
            sha256=module.digest(path),seconds=time.perf_counter()-tick))
    if module.digest(cohort/'selected_encoded.csv')!=origin['selected_encoded_sha256']:
        raise ValueError('Cohort changed during construction')
    for name,expected in sources.items():
        if module.digest(ROOT/name)!=expected:raise ValueError('Construction source changed')
    role_costs={}
    for role,ids in {**method['arms'],**method['diagnostic']}.items():
        payload=sum((out/(identifier+'.bin')).stat().st_size for identifier in ids)
        public_prior=prior_bytes if role=='learned_summary' else 0
        charged=payload+public_prior+source_bytes+32768
        role_costs[role]=dict(candidate_epsilon=sum(ids.values()),payload_bytes=payload,public_prior_bytes=public_prior,
            source_bytes=source_bytes,reserved_manifest_query_bytes=32768,conservative_retained_bytes=charged,
            known_staged_disk_bytes=charged+known_fixed,
            retained_cap_passed=charged<=method['retained_cap_bytes'],
            known_staged_disk_cap_passed=charged+known_fixed<=method['known_staged_disk_cap_bytes'])
        if not role_costs[role]['retained_cap_passed'] or not role_costs[role]['known_staged_disk_cap_passed']:
            raise ValueError('Actual role accounting failed; measurements remain spent')
    names=['construction_plan.json',*(m['identifier']+'.bin' for m in measurements),
           *('spent_'+m['identifier']+'.json' for m in measurements)]
    module.write(out/'artifact_seal.json',dict(files={name:module.digest(out/name) for name in names},
        source_hashes=sources,query_catalogue_opened=False,oracle_opened=False))
    result=dict(status='ToN_unscored_candidates_constructed_once_not_private_release_approved',
        dataset='invented_test' if invented_test else 'NF-ToN-IoT-v2',cohort_rows=20000,
        real_cohort_accessed=not invented_test,real_query_predictions=0,real_oracle_batches=0,
        target_calibration_performed=False,scientific_evaluation_frozen=False,noise_seed_supplied_or_retained=False,
        dp_implementation_certified=False,private_release_approved=False,composed_nominal_epsilon=6,
        measurements=measurements,role_costs=role_costs,source_hashes=sources,
        method_plan_sha256=module.digest(module.PLAN),binary_sha256=plan['binary_sha256'],
        cohort_identity_bound_privately=True,cohort_hash_or_ids_exported=False,
        elapsed_construction_seconds=time.perf_counter()-started,
        constructor_peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024),
        runtime_disk=environment,
        limits=['Internal unapproved candidates on a public benchmark, not a protected-data publication',
            'No catalogue, model inference on queries, error calculation, noise reroll or target tuning',
            'Full eight-field generator is not COUNT-specialized; no superiority claim',
            'Storage accounting reserves query/manifest space; actual evaluation bundles must be checked again',
            'Historical learned-prior training compute and full OS deployment closure remain unresolved'])
    module.write(out/'completion.json',result)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path,default=OUT)
    args=parser.parse_args();out=args.out.resolve()
    if not out.is_relative_to((ROOT/'runs').resolve()):raise ValueError('Real candidates must remain in ignored runs/')
    if out.exists():raise FileExistsError('Preserve prior construction; no fresh-noise retries')
    result=construct(out,COHORT,driver().OpenDPBackend())
    print(json.dumps({k:result[k] for k in ('status','cohort_rows','real_query_predictions','real_oracle_batches')},indent=2))
