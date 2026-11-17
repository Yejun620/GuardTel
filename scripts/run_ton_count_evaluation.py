"""One frozen COUNT evaluation of existing ToN artifacts; never constructs noise."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel import count_comparison as c
from guardtel import ton_count_evaluation as evaluation
from guardtel.query_spec import answer,validate_rows

DIRECTORY=ROOT/'configs/evaluation/ton_count_evaluation_v1'
COHORT=ROOT/'runs/nf_ton_iot_v2_ingest_v1/validation'
CANDIDATES=ROOT/'runs/ton_count_artifacts_v1'
OUT=ROOT/'runs/ton_count_evaluation_v1'
ATTEMPT=ROOT/'runs/ton_count_evaluation_v1.attempt.json'


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path,value):
    with Path(path).open('x') as stream:json.dump(value,stream,indent=2,allow_nan=False);stream.write('\n')
    Path(path).chmod(0o600)


def runtime():
    return dict(python=sys.version,executable_sha256=digest(Path(sys.executable).resolve()),no_site=bool(sys.flags.no_site))


def component_sources():
    previous=json.loads((ROOT/'docs/studies/18_ton_count_candidates/results/construction.json').read_text())['source_hashes']
    names=(*previous,'src/guardtel/ton_count_evaluation.py','src/guardtel/ton_count_eval_worker.py',
           'scripts/run_ton_count_evaluation.py','scripts/freeze_ton_count_evaluation.py')
    return {name:digest(ROOT/name) for name in names}


def verify_construction():
    if not (ROOT/'runs/ton_count_artifacts_v1.attempt.json').exists():raise ValueError('Construction marker missing')
    public=ROOT/'docs/studies/18_ton_count_candidates/results/construction.json'
    if digest(CANDIDATES/'completion.json')!=digest(public):raise ValueError('Construction receipt drift')
    seal=json.loads((CANDIDATES/'artifact_seal.json').read_text())
    for name,expected in seal['files'].items():
        if digest(CANDIDATES/name)!=expected:raise ValueError('Preserved construction input/artifact drift')
    for name,expected in seal['source_hashes'].items():
        if digest(ROOT/name)!=expected:raise ValueError('Construction code drift')
    private=json.loads((CANDIDATES/'construction_plan.json').read_text())
    if digest(COHORT/'completion.json')!=private['source_admission_sha256']:raise ValueError('Source-admission binding changed')
    origin=json.loads((COHORT/'completion.json').read_text())
    if origin['selected_encoded_sha256']!=private['selected_encoded_sha256']:raise ValueError('Declared cohort identity drift')
    return private,json.loads(public.read_text())


def verify_freeze():
    frozen=json.loads((DIRECTORY/'freeze.json').read_text())
    for name,expected in frozen['files'].items():
        if digest(ROOT/name)!=expected:raise ValueError('Frozen file drift: '+name)
    for name,expected in frozen['source_hashes'].items():
        if digest(ROOT/name)!=expected:raise ValueError('Frozen source drift: '+name)
    study=json.loads((DIRECTORY/'study.json').read_text())
    if study['scope']!='frozen_public_benchmark_ton_COUNT_v1' or study['real_reference_access_after_seal_only'] is not True:
        raise ValueError('Wrong scientific execution contract')
    if runtime()!=study['runtime']:raise ValueError('Frozen standard-library runtime changed')
    old=[]
    for name,expected in study['excluded_catalogues'].items():
        if digest(ROOT/name)!=expected:raise ValueError('Exclusion definition drift')
        old.extend(json.loads((ROOT/name).read_text())['queries'])
    records=json.loads((DIRECTORY/'queries.json').read_text())['records'];evaluation.validate_workload(records,old)
    method=json.loads((ROOT/study['method_plan_path']).read_text());c.validate_plan(method)
    if digest(ROOT/study['method_plan_path'])!=study['method_plan_sha256']:raise ValueError('Method plan binding differs')
    if digest(CANDIDATES/'completion.json')!=study['candidate_construction_receipt_sha256']:raise ValueError('Frozen construction receipt differs')
    verify_construction()
    for name,identity in study['measurements'].items():
        if digest(CANDIDATES/(name+'.bin'))!=identity['sha256']:raise ValueError('Frozen measurement changed')
    return frozen,study,records,method


def prepare(out,study,records,method,sources,candidates=CANDIDATES):
    """Copy only retained/public inputs; never reference rows or oracle values."""
    out=Path(out);out.mkdir(parents=True,exist_ok=False);out.chmod(0o700)
    write(out/'study.json',study);write(out/'queries.json',dict(records=records))
    costs={};bundles={};source_bytes=sum((ROOT/p).stat().st_size for p in sources)
    role_map={**method['arms'],**method['diagnostic'],'summary_full_adaptive':{'summary_full':2}}
    fixed_disk=sum(study['runtime_disk'][k] for k in ('executable_bytes','stdlib_disk_bytes','constructor_dependency_bytes'))
    for role in evaluation.ROLES:
        bundle=out/role;bundle.mkdir();bundle.chmod(0o700)
        write(bundle/'method.json',method);write(bundle/'queries.json',dict(records=records))
        aliases=role_map[role]
        for identifier in aliases:
            name='generator.bin' if method['measurements'][identifier]['kind']=='star' else 'summary.bin'
            source=Path(candidates)/(identifier+'.bin')
            if digest(source)!=study['measurements'][identifier]['sha256']:raise ValueError('Measurement binding mismatch')
            shutil.copyfile(source,bundle/name);(bundle/name).chmod(0o600)
        if role=='learned_summary':
            prior=method['public_prior']
            for item,name in [(prior['rule'],'public_rule.json'),*((item,'public_aux_'+seed+'.csv') for seed,item in prior['auxiliary'].items())]:
                if digest(ROOT/item['path'])!=item['sha256']:raise ValueError('Fixed public prior drift')
                shutil.copyfile(ROOT/item['path'],bundle/name);(bundle/name).chmod(0o600)
        artifacts={p.name:digest(p) for p in bundle.iterdir() if p.is_file()}
        write(bundle/'manifest.json',dict(scope=study['scope'],role=role,artifacts=artifacts,source_hashes=sources))
        payload_bytes=sum(p.stat().st_size for p in bundle.iterdir() if p.is_file())
        retained=payload_bytes+source_bytes;staged=retained+fixed_disk
        passed=retained<=method['retained_cap_bytes'] and staged<=method['known_staged_disk_cap_bytes']
        if not passed:raise ValueError('Frozen common disk/storage budget exceeded before inference')
        costs[role]=dict(retained_file_bytes=retained,bundle_bytes=payload_bytes,conservative_source_bytes=source_bytes,
            known_staged_disk_bytes=staged,cap_bytes=method['retained_cap_bytes'],known_staged_cap_bytes=method['known_staged_disk_cap_bytes'],
            candidate_epsilon=sum(aliases.values()),caps_passed=passed,
            public_prior_bytes=sum((bundle/name).stat().st_size for name in artifacts if name.startswith('public_')),
            historical_public_prior_training_compute='unknown' if role=='learned_summary' else 'not_required')
        bundles[role]=bundle
    write(out/'costs_before_inference.json',costs)
    return bundles,costs


def run_workers(out,bundles,parallelism):
    def launch(item):
        role,bundle=item
        print('Collecting frozen retained-only predictions: '+role,flush=True)
        with (Path(out)/(role+'_worker.log')).open('x') as stream:
            result=subprocess.run([sys.executable,'-B','-S',str(ROOT/'src/guardtel/ton_count_eval_worker.py'),
                '--bundle',str(bundle.resolve())],cwd=out,stdout=stream,stderr=subprocess.STDOUT,timeout=300)
        if result.returncode:raise RuntimeError('Worker failed: '+role+'; preserve the single attempt')
        return role,json.loads((bundle/'predictions.json').read_text())
    with ThreadPoolExecutor(max_workers=parallelism) as executor:
        return dict(executor.map(launch,bundles.items()))


def validate_workers(out,bundles,records,method,payloads,sources):
    for role,bundle in bundles.items():
        summary=c.load_release(bundle/'summary.bin') if role!='generator_only' else None
        model=c.load_release(bundle/'generator.bin') if role in ('generator_only','simple_summary','learned_summary') else None
        rule=json.loads((bundle/'public_rule.json').read_text()) if role=='learned_summary' else None
        payload=payloads[role]
        if payload['artifact_hashes']!=json.loads((bundle/'manifest.json').read_text())['artifacts']:
            raise ValueError('Worker input provenance differs')
        if payload['source_hashes']!=sources:raise ValueError('Worker source provenance differs')
        evaluation.validate_payload(payload,role,records,method,model=model,summary=summary,rule=rule)
        if payload['peak_rss_bytes']>method['worker_peak_rss_cap_bytes']:raise ValueError('RSS budget failed')
    if payloads['simple_summary']['batch_sha256']!=payloads['learned_summary']['batch_sha256']:
        raise ValueError('Hybrid paired sample hashes differ')
    for roles in (('simple_summary','learned_summary','summary_hybrid_adaptive'),('summary_only','summary_full_adaptive')):
        if len({payloads[r]['artifact_hashes']['summary.bin'] for r in roles})!=1:raise ValueError('Summary identity mismatch')
    adaptive={d['query_id']:d['accepted'] for d in payloads['summary_hybrid_adaptive']['decisions']}
    if any(d['accepted'] and not adaptive[d['query_id']] for role in ('simple_summary','learned_summary') for d in payloads[role]['decisions']):
        raise ValueError('Adaptive containment invariant failed')
    names=['study.json','queries.json','costs_before_inference.json','private_binding.json']
    for bundle in bundles.values():names.extend(str(p.relative_to(out)) for p in bundle.iterdir() if p.is_file())
    for name,expected in sources.items():
        if digest(ROOT/name)!=expected:raise ValueError('Frozen source changed during inference')
    write(Path(out)/'decision_seal.json',dict(stage='all_six_methods_sealed_before_reference',oracle_opened=False,
        roles=list(evaluation.ROLES),files={name:digest(Path(out)/name) for name in sorted(names)},source_hashes=sources))


def verify_decisions(out):
    seal=json.loads((Path(out)/'decision_seal.json').read_text())
    if seal['stage']!='all_six_methods_sealed_before_reference' or seal['oracle_opened'] is not False:
        raise ValueError('Missing pre-reference decision boundary')
    if seal['roles']!=list(evaluation.ROLES) or any(role+'/predictions.json' not in seal['files'] for role in evaluation.ROLES):
        raise ValueError('All six methods must exist before reference access')
    for name,expected in seal['files'].items():
        if digest(Path(out)/name)!=expected:raise ValueError('Decision/input seal changed')
    for name,expected in seal['source_hashes'].items():
        if digest(ROOT/name)!=expected:raise ValueError('Source changed after decisions')


def oracle_once(out,loader):
    out=Path(out)
    if (out/'oracle_started.json').exists():raise FileExistsError('Reference attempt already spent')
    verify_decisions(out)
    write(out/'oracle_started.json',dict(status='reference_attempt_spent_before_raw_access',decision_seal_sha256=digest(out/'decision_seal.json')))
    labels=loader()
    ids={r['query']['id'] for r in json.loads((out/'queries.json').read_text())['records']}
    if set(labels)!=ids or any(type(v) is not int or not 0<=v<=20000 for v in labels.values()):
        raise ValueError('Reference batch incomplete/invalid; attempt remains spent')
    write(out/'reference_labels.json',labels)
    return labels


def reference_loader(out,records):
    """First reference-record access; invoked only inside oracle_once."""
    if not (Path(out)/'oracle_started.json').exists():raise PermissionError('Reference marker required')
    binding=json.loads((Path(out)/'private_binding.json').read_text());path=COHORT/'selected_encoded.csv'
    if digest(path)!=binding['selected_encoded_sha256']:raise ValueError('Reference cohort hash mismatch')
    with path.open(newline='') as stream:
        reader=csv.DictReader(stream)
        if reader.fieldnames!=list(c.FIELDS):raise ValueError('Reference column order differs')
        rows=[{k:int(v) for k,v in r.items()} for r in reader]
    if len(rows)!=20000:raise ValueError('Fixed reference N differs')
    validate_rows(rows)
    labels={r['query']['id']:answer(rows,r['query'],20000)['estimate'] for r in records}
    if digest(path)!=binding['selected_encoded_sha256']:raise ValueError('Reference changed during oracle')
    return labels


def execute(frozen_commit):
    if OUT.exists() or ATTEMPT.exists():raise FileExistsError('Permanent evaluation attempt already exists; no restart/rerun')
    head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    if head!=frozen_commit or len(frozen_commit)!=40:raise ValueError('Use the exact committed scientific freeze')
    frozen,study,records,method=verify_freeze()
    for name in (*frozen['files'],*frozen['source_hashes']):
        committed=subprocess.check_output(['git','show',frozen_commit+':'+name],cwd=ROOT)
        if committed!=(ROOT/name).read_bytes():raise ValueError('Freeze/source differs from its Git commit')
    private,construction=verify_construction()
    write(ATTEMPT,dict(status='evaluation_attempt_spent_before_predictions',frozen_git_commit=frozen_commit,
        freeze_sha256=digest(DIRECTORY/'freeze.json')))
    started=time.perf_counter()
    try:
        bundles,costs=prepare(OUT,study,records,method,frozen['source_hashes'])
        write(OUT/'private_binding.json',dict(selected_encoded_sha256=private['selected_encoded_sha256'],
            source_admission_sha256=private['source_admission_sha256'],frozen_git_commit=frozen_commit,
            freeze_sha256=digest(DIRECTORY/'freeze.json')))
        payloads=run_workers(OUT,bundles,study['parallel_workers'])
        validate_workers(OUT,bundles,records,method,payloads,frozen['source_hashes'])
        verify_decisions(OUT)
        print('All six decision payloads sealed; opening reference labels once.',flush=True)
        labels=oracle_once(OUT,lambda:reference_loader(OUT,records))
        result=evaluation.metrics(records,payloads,labels,costs)
        report=dict(scope='one_shot_frozen_public_benchmark_ToN_COUNT_evaluation',frozen_git_commit=frozen_commit,
            freeze_sha256=digest(DIRECTORY/'freeze.json'),query_count=len(records),cohort_rows=20000,
            real_oracle_batches=1,measurements_reconstructed=False,target_calibration_performed=False,
            all_methods_sealed_before_reference=True,method_sources=frozen['source_hashes'],
            nominal_artifact_channel_epsilon=6,dp_implementation_certified=False,complete_publication_private=False,
            metrics=result,criteria=evaluation.assess(result),
            worker_resources={r:{k:p[k] for k in ('worker_seconds','peak_rss_bytes')} for r,p in payloads.items()},
            elapsed_evaluation_seconds=time.perf_counter()-started,
            limits=study['interpretation_limits'])
        write(OUT/'completion.json',report)
        write(OUT/'completion_seal.json',dict(files={name:digest(OUT/name) for name in
            ('completion.json','reference_labels.json','decision_seal.json','oracle_started.json')},frozen_git_commit=frozen_commit))
        return report
    except Exception as error:
        if OUT.exists() and not (OUT/'failure.json').exists():write(OUT/'failure.json',dict(status='single_attempt_failed_preserve_all_outputs',error_type=type(error).__name__))
        raise


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--frozen-commit',required=True)
    args=parser.parse_args();result=execute(args.frozen_commit)
    print(json.dumps(dict(status='completed_once_closed',query_count=result['query_count'],oracle_batches=1),indent=2))
