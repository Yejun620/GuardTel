"""One-shot nonprivate generator and retained-evidence development comparison."""
import argparse
import csv
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from guardtel.calibration_workload import digest
from guardtel.record_transfer import require_absent, write_private_new as write, seal_files, verify_seal
from guardtel.generator_challenge import SEEDS, ARMS, freeze, metrics
from guardtel import retained_evidence, tree_generator

DIRECTORY = ROOT/'configs/evaluation/generator_challenge_v1'
OUT = ROOT/'runs/guardtel_calibration/generator_challenge_v1'
ATTEMPT = OUT.with_suffix('.attempt.json')
PUBLIC = ROOT/'docs/results/generator_challenge_v1'
REPORT = ROOT/'docs/GENERATOR_CHALLENGE_RESULTS.md'
GENERATORS = ('prvtel', 'chow_liu')
MODEL_NAMES = ('plan.json', 'tree_model.json', 'evidence.bin', 'parameters.json')
DECISION_NAMES = ('model_seal.json', 'prvtel_synthetic.json', 'chow_liu_synthetic.json',
                  'prvtel_worker.log', 'chow_liu_worker.log')


def read(path):
    return json.loads(Path(path).read_text())


def runtime():
    return dict(python=sys.version, executable=sys.executable, platform=platform.platform(),
        distributions={d.metadata['Name']:d.version for d in metadata.distributions() if d.metadata['Name']})


def verify_inputs(study):
    for name, expected in study['frozen_inputs'].items():
        if digest(ROOT/name) != expected:
            raise ValueError('Generator-challenge frozen input drift: '+name)
    if runtime() != study['runtime']:
        raise ValueError('Frozen inference runtime changed')


def validate_workload(study, queries):
    from guardtel.generator_challenge import workload
    from guardtel.query_spec import canonical
    previous = []
    for name, expected in study['excluded_catalogues'].items():
        if digest(ROOT/name) != expected:
            raise ValueError('Prior public catalogue changed')
        previous.extend(read(ROOT/name)['queries'])
    if (queries != workload(previous) or len({canonical(q) for q in queries}) != 360
            or {canonical(q) for q in queries} & {canonical(q) for q in previous}):
        raise ValueError('Challenge workload is not the reserved public construction')


def tree_bytes(root):
    return sum(p.stat().st_size for p in Path(root).rglob('*') if p.is_file() and not p.is_symlink())


def worker(generator, out):
    out = Path(out).resolve()
    if out != OUT.resolve():
        raise ValueError('Worker must use the frozen global attempt directory')
    destination = out/(generator+'_synthetic.json')
    require_absent((destination, out/'completed.json'))
    bundle = ROOT/'runs/serving/consensus_v1'
    sys.path.insert(0, str(ROOT/'scripts'))
    from collect_value_features import protect
    protect(ROOT, out, bundle)
    from guardtel.gate_features import features_from_batches
    from guardtel.value_features import collect_value_features
    from guardtel.saved_zero_consensus import counts_from_rows
    from guardtel.query_spec import FIELDS, validate_rows
    from guardtel.serving_artifacts import verify_bundle
    plan = read(out/'plan.json')
    study = read(DIRECTORY/'study.json')
    if digest(DIRECTORY/'study.json') != plan['study_sha256']:
        raise ValueError('Worker study drift')
    if runtime() != study['runtime']:
        raise ValueError('Worker runtime drift')
    for name, expected in plan['worker_hashes'].items():
        if digest(ROOT/name) != expected:
            raise ValueError('Worker code/workload drift: '+name)
    verify_seal(out, read(out/'model_seal.json'), MODEL_NAMES, 'synthetic_features_collected')
    queries = read(DIRECTORY/'queries.json')['queries']
    params = read(out/'parameters.json')
    started = time.perf_counter()
    verified = verify_bundle(bundle)
    if generator == 'prvtel':
        from guardtel.generator import PrvTelGenerator
        model = PrvTelGenerator(bundle/'artifacts/model', device='cpu')
        batches = [model.sample(seed, study['rows_per_seed']) for seed in SEEDS]
    elif generator == 'chow_liu':
        model = read(out/'tree_model.json')
        batches = [tree_generator.sample(model, seed, study['rows_per_seed']) for seed in SEEDS]
    else:
        raise ValueError('Unknown generator')
    sample_seconds = time.perf_counter()-started
    primary = features_from_batches(batches, queries, study['reference_rows'])
    rows_by_seed = {}
    for source in verified['policy']['auxiliary_outputs']:
        path = bundle/'artifacts/auxiliary'/source['file']
        if digest(path) != source['sha256']:
            raise ValueError('Auxiliary output drift')
        with path.open(newline='') as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != list(FIELDS):
                raise ValueError('Auxiliary schema drift')
            rows = [{k:int(v) for k,v in row.items()} for row in reader]
        validate_rows(rows)
        if len(rows) != study['reference_rows']:
            raise ValueError('Auxiliary row budget drift')
        rows_by_seed[str(source['training_seed'])] = rows
    support = {seed:counts_from_rows(rows,queries) for seed,rows in rows_by_seed.items()}
    auxiliary = [dict(query_id=q['id'], support_by_training_seed={s:c[q['id']] for s,c in support.items()}) for q in queries]
    values = collect_value_features(batches, queries, rows_by_seed, study['reference_rows'])
    evidence = retained_evidence.load(out/'evidence.bin')
    decisions = freeze(queries, primary, auxiliary, values, params['candidate'], params['baseline'], evidence)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_bytes = int(peak if sys.platform == 'darwin' else peak*1024)
    payload = dict(generator=generator, workload_sha256=digest(DIRECTORY/'queries.json'),
        inference_seeds=list(SEEDS), rows_per_seed=study['rows_per_seed'], reference_rows=study['reference_rows'],
        raw_oracle_reads_denied=True, primary_backend='fresh_verified_vae' if generator=='prvtel' else 'fresh_tree_ancestral',
        auxiliary_backend='fixed_saved_prvtel_seed43_44', features=primary, auxiliary=auxiliary,
        value_features=values, decisions=decisions, sample_and_load_seconds=sample_seconds,
        all_policy_batch_seconds=time.perf_counter()-started, process_peak_rss_bytes=peak_bytes)
    write(destination, payload)
    print('Frozen all', generator, 'decisions without raw/oracle access.', flush=True)


def validate_payload(payload, generator, queries, study, params, evidence):
    if (payload['generator'] != generator or payload['raw_oracle_reads_denied'] is not True
            or payload['workload_sha256'] != digest(DIRECTORY/'queries.json')
            or payload['inference_seeds'] != list(SEEDS)
            or payload['rows_per_seed'] != study['rows_per_seed']
            or payload['reference_rows'] != study['reference_rows']
            or payload['primary_backend'] != ('fresh_verified_vae' if generator=='prvtel' else 'fresh_tree_ancestral')
            or payload['auxiliary_backend'] != 'fixed_saved_prvtel_seed43_44'
            or any(f['replicates'] != len(SEEDS) or f['sample_rows'] != len(SEEDS)*study['rows_per_seed']
                   for f in payload['features'])):
        raise ValueError('Wrong challenge feature scope')
    expected = freeze(queries, payload['features'], payload['auxiliary'], payload['value_features'],
                      params['candidate'], params['baseline'], evidence)
    if expected != payload['decisions']:
        raise ValueError('Challenge decisions changed')


def storage(study):
    bundle = ROOT/'runs/serving/consensus_v1'
    model = dict(prvtel=tree_bytes(bundle/'artifacts/model'), chow_liu=(OUT/'tree_model.json').stat().st_size)
    auxiliary = tree_bytes(bundle/'artifacts/auxiliary')
    parameters = (OUT/'parameters.json').stat().st_size
    evidence = (OUT/'evidence.bin').stat().st_size
    # Conservative, explicit shared source payload, not a claim of minimal code size.
    code = sum((ROOT/n).stat().st_size for n in study['serving_source_files'])
    result = {}
    for generator in GENERATORS:
        result[generator] = {}
        for arm in ARMS:
            uses_model = arm != 'summary_only'
            uses_gate = arm in ('frozen_guardtel', 'summary_veto', 'summary_fallback')
            uses_evidence = arm in ('summary_only', 'summary_veto', 'summary_fallback')
            parts = dict(model_bytes=model[generator] if uses_model else 0,
                gate_auxiliary_bytes=auxiliary if uses_gate else 0,
                gate_parameters_bytes=parameters if uses_gate else 0,
                evidence_bytes=evidence if uses_evidence else 0, conservative_common_source_bytes=code)
            total = sum(parts.values())
            result[generator][arm] = dict(components=parts, retained_bytes=total,
                cap_bytes=study['total_cap_bytes'], eligible=total<=study['total_cap_bytes'])
    return result


def render(summary):
    lines = ['# Generator replacement and retained evidence: results', '',
        'A fixed nonprivate development comparison. All decisions were sealed before the new query oracle.', '',
        '| Generator | Fixed policy | Answers /360 | Serious errors | Within tolerance | Retained bytes |',
        '| --- | --- | ---: | ---: | ---: | ---: |']
    for generator in GENERATORS:
        for arm, m in summary['generators'][generator]['metrics'].items():
            size = summary['storage'][generator][arm]['retained_bytes']
            lines.append(f"| {generator} | {arm} | {m['answered']} | {m['serious_answered']} | {m['within_tolerance']} | {size:,} |")
    lines += ['', '## Native errors on each answered set', '',
        '| Generator | Policy | COUNT MAE (flows) | SUM MAE (bytes) | MEAN MAE (ms) |',
        '| --- | --- | ---: | ---: | ---: |']
    for generator in GENERATORS:
        for arm, m in summary['generators'][generator]['metrics'].items():
            values = ['undefined' if m['mae_by_aggregate'][fn] is None else f"{m['mae_by_aggregate'][fn]:,.2f}" for fn in ('count','sum','mean')]
            lines.append('| '+ ' | '.join((generator,arm,*values))+' |')
    lines += ['', '## Zero versus nonzero reference answers', '',
        '| Generator | Policy | Zero: answered / serious | Nonzero: answered / serious | Undefined: answered / serious |',
        '| --- | --- | ---: | ---: | ---: |']
    for generator in GENERATORS:
        for arm, m in summary['generators'][generator]['metrics'].items():
            values = [f"{m['strata'].get(k,{}).get('answered',0)} / {m['strata'].get(k,{}).get('serious',0)}" for k in ('truth_zero','truth_nonzero','truth_undefined')]
            lines.append('| '+ ' | '.join((generator,arm,*values))+' |')
    lines += ['', '## Interpretation boundaries', '',
        'The alternative is an adapted classical Chow–Liu tree with declared public coarsening, not a '
        'new PrvTel paper or a claim to represent the best available generator. GuardTel weights/cutoffs '
        'were previously calibrated for PrvTel and remain unchanged; this tests frozen transfer, not '
        'a separately optimized gate for the tree. Both use the same saved PrvTel auxiliary outputs, '
        'charged to each gate arm. The simple variance baseline needs no auxiliary outputs.', '',
        'The exact nonprivate summary retains counts, byte sums, duration sums and maximum duration '
        'over public protocol/destination-port cells. Its standalone arm is mandatory. Aligned, partial '
        'and unsupported predicate slices were declared before values; report all slices and native '
        'aggregate errors, not only the easiest cases. Exact summary answers are not new synthetic estimates.', '',
        'All methods share the original 20k training/archive reference, with new query definitions. '
        'This is fresh-query development, not independent-record or unseen-dataset generalization, '
        'new final, significance claim, calibrated risk bound or certified DP. Exact summaries and '
        'historical oracle-calibrated parameters are nonprivate retained state.', '',
        'Costs include model, auxiliary tables, parameters, summary and conservative common source payload '
        'under one48MiB ceiling. Equal ceilings do not mean equal artifact sizes or individually optimized '
        'models. The shared runtime is recorded separately. Worker timings measure all-policy batches '
        'with fresh generation, not per-policy HTTP latency. Historical VAE/auxiliary training costs are '
        'not recovered or treated as zero; new tree fit and summary-build times are recorded separately.', '',
        f"Source freeze: `{summary['source_revision']}`. All scientific attempts stay closed after completion.", '',
        '[Protocol](GENERATOR_CHALLENGE_PROTOCOL.md) · [Aggregate results](results/generator_challenge_v1/summary.json)', '']
    return '\n'.join(lines)


def run():
    require_absent((OUT, ATTEMPT, PUBLIC, REPORT))
    if subprocess.check_output(['git','status','--porcelain'],cwd=ROOT).strip():
        raise ValueError('Commit the challenge freeze before execution')
    study = read(DIRECTORY/'study.json')
    verify_inputs(study)
    queries = read(DIRECTORY/'queries.json')['queries']
    validate_workload(study, queries)
    params = read(DIRECTORY/'parameters.json')
    revision = subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    write(ATTEMPT,dict(status='started_do_not_repeat',source_revision=revision))
    OUT.mkdir(mode=0o700)
    plan = dict(source_revision=revision, study_sha256=digest(DIRECTORY/'study.json'),
        frozen_inputs=study['frozen_inputs'], worker_hashes=study['worker_hashes'], runtime=study['runtime'])
    write(OUT/'plan.json',plan)
    write(OUT/'parameters.json',params)
    from guardtel.offline_oracle import read_reference, labels
    # Ingestion may read archive records to fit retained state; no query labels yet.
    rows, identity = read_reference(ROOT/'data/processed/nf_unsw_nb15_v2/pilot_selected.csv')
    if identity != study['reference_sha256'] or len(rows) != study['reference_rows']:
        raise ValueError('Wrong common training archive')
    started = time.perf_counter()
    model = tree_generator.fit(rows)
    write(OUT/'tree_model.json',model)
    fit_seconds = time.perf_counter()-started
    started = time.perf_counter()
    evidence = retained_evidence.build(rows)
    retained_evidence.save(evidence,OUT/'evidence.bin')
    evidence_seconds = time.perf_counter()-started
    write(OUT/'model_seal.json',seal_files(OUT,MODEL_NAMES,'synthetic_features_collected'))
    payloads = {}
    for generator in GENERATORS:
        print('Collecting',generator,'fresh features and fixed decisions; no oracle labels.',flush=True)
        with tempfile.TemporaryDirectory(prefix='guardtel-challenge-worker-') as scratch:
            env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1', MPLCONFIGDIR=str(Path(scratch)/'mpl'))
            env.pop('PYTHONPATH',None)
            env.pop('PYTHONHOME',None)
            log_path = OUT/(generator+'_worker.log')
            with os.fdopen(os.open(log_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as log:
                subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'--worker',generator,'--out',str(OUT)],
                    cwd=scratch,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=study['worker_timeout_seconds'])
            log_path.chmod(0o600)
        payloads[generator] = read(OUT/(generator+'_synthetic.json'))
        validate_payload(payloads[generator],generator,queries,study,params,evidence)
        verify_inputs(study)
    write(OUT/'decision_seal.json',seal_files(OUT,DECISION_NAMES,'query_oracle_accessed'))
    verify_seal(OUT,read(OUT/'decision_seal.json'),DECISION_NAMES,'query_oracle_accessed')
    verify_seal(OUT,read(OUT/'model_seal.json'),MODEL_NAMES,'synthetic_features_collected')
    if digest(DIRECTORY/'study.json') != plan['study_sha256']:
        raise ValueError('Study drift')
    print('All generator decisions sealed; computing one new oracle batch.',flush=True)
    truth = labels(rows,queries)
    write(OUT/'challenge_truth.json',dict(reference_sha256=identity,labels=truth))
    points = {g:dict(metrics=metrics(queries,p['decisions'],truth),
        resource={k:p[k] for k in ('sample_and_load_seconds','all_policy_batch_seconds','process_peak_rss_bytes')}) for g,p in payloads.items()}
    summary = dict(scope=study['scope'],source_revision=revision, generators=points, storage=storage(study),
        new_tree_fit_seconds=fit_seconds,evidence_build_seconds=evidence_seconds,
        shared_runtime_prefix_bytes=tree_bytes(Path(sys.executable).parent.parent),
        historical_calibration=study['historical_calibration'], query_oracle_batches=1,
        fixed_candidate_cutoff=params['candidate']['cutoff'], runtime=study['runtime'],
        model_seal_sha256=digest(OUT/'model_seal.json'),decision_seal_sha256=digest(OUT/'decision_seal.json'),
        final_queries_evaluated=False,api_promoted=False,privacy_guarantee_claimed=False)
    verify_inputs(study)
    verify_seal(OUT,read(OUT/'decision_seal.json'),DECISION_NAMES,'query_oracle_accessed')
    write(OUT/'comparison.json',summary)
    write(OUT/'completed.json',dict(status='completed_development_do_not_repeat'))
    write(OUT/'seal.json',seal_files(OUT,tuple(sorted(p.name for p in OUT.iterdir() if p.is_file())),'further_execution_allowed'))
    PUBLIC.mkdir(parents=True)
    with REPORT.open('x') as stream:
        stream.write(render(summary))
    with (PUBLIC/'summary.json').open('x') as stream:
        json.dump(dict(summary,run_seal_sha256=digest(OUT/'seal.json'),report_sha256=digest(REPORT)),stream,indent=2,allow_nan=False)
        stream.write('\n')
    print('Generator/evidence comparison completed once; preserve all results.',flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',choices=GENERATORS)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    if args.worker:
        if args.out is None:
            parser.error('Worker output required')
        worker(args.worker,args.out)
    else:
        run()
