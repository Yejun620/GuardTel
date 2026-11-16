"""Fresh-query comparison of simple and learned gates with fixed retained evidence."""
import argparse
import csv
import hashlib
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
from guardtel.simple_evidence import SEEDS, freeze as simple_freeze
from guardtel import tree_generator, retained_evidence

DIRECTORY = ROOT/'configs/evaluation/simple_evidence_v1'
OUT = ROOT/'runs/guardtel_calibration/simple_evidence_v1'
ATTEMPT = OUT.with_suffix('.attempt.json')
PUBLIC = ROOT/'docs/results/simple_evidence_v1'
REPORT = ROOT/'docs/SIMPLE_EVIDENCE_RESULTS.md'
ROLES = ('simple', 'learned')
ARTIFACT_NAMES = ('plan.json', 'tree_model.json', 'evidence.bin')
DECISION_NAMES = ('artifact_seal.json', 'learned_parameters.json', 'simple_predictions.json',
                  'learned_predictions.json', 'simple_worker.log', 'learned_worker.log')
CONTROL_NAMES = dict(frozen_guardtel='learned_guardtel', summary_veto='learned_summary_veto',
                     summary_fallback='learned_summary_fallback')


def read(path):
    return json.loads(Path(path).read_text())


def runtime():
    return dict(python=sys.version, executable=sys.executable, platform=platform.platform(), no_site=bool(sys.flags.no_site))


def copy_private(source, destination):
    raw = Path(source).read_bytes()
    with os.fdopen(os.open(destination, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600), 'wb') as stream:
        stream.write(raw)


def verify_inputs(study):
    if runtime() != study['runtime']:
        raise ValueError('Frozen standard-library runtime changed')
    for name, expected in study['frozen_inputs'].items():
        if digest(ROOT/name) != expected:
            raise ValueError('Frozen simple/evidence input drift: '+name)
    origin = ROOT/study['origin_model_seal']
    verify_seal(origin.parent,read(origin),('plan.json','tree_model.json','evidence.bin','parameters.json'),
                'synthetic_features_collected')


def validate_workload(study, queries):
    from guardtel.generator_challenge import workload
    from guardtel.query_spec import canonical
    old = []
    for name, expected in study['excluded_catalogues'].items():
        if digest(ROOT/name) != expected:
            raise ValueError('Public exclusion identity drift')
        old.extend(read(ROOT/name)['queries'])
    expected = [dict(q, id=q['id'].replace('challenge_', 'simple_evidence_', 1))
                for q in workload(old, seed=study['construction_seed'])]
    if queries != expected or len({canonical(q) for q in queries}) != 360:
        raise ValueError('Wrong reserved simple/evidence workload')


def protect(role, out, study):
    root = ROOT.resolve()
    out = Path(out).resolve()
    aux = {str((root/x['path']).resolve()) for x in study['auxiliary_outputs']}
    def guard(event, args):
        if event != 'open' or not args or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        path = Path(os.fsdecode(args[0])).resolve()
        outside_run = path.is_relative_to(root/'runs') and not path.is_relative_to(out)
        forbidden = (path.is_relative_to(root/'data') or path.is_relative_to(root/'research')
            or path.is_relative_to(root/'docs/results') or path.name.endswith('_truth.json')
            or path.is_relative_to(root/'configs/evaluation/query_split_v1')
            or path.name in ('pilot_selected.csv','pilot_raw.csv','reference_input.csv','training.parquet'))
        if outside_run and not (role == 'learned' and str(path) in aux):
            forbidden = True
        if role == 'simple' and path.is_relative_to(out) and path.name in (
                'learned_parameters.json','learned_predictions.json','learned_worker.log'):
            forbidden = True
        if role == 'learned' and path.is_relative_to(out) and path.name in ('simple_predictions.json','simple_worker.log'):
            forbidden = True
        if forbidden:
            raise PermissionError('Raw/oracle/old results or unnecessary learned input denied: '+str(path))
    sys.addaudithook(guard)


def learned_freeze(queries, features, auxiliary, values, parameters, evidence):
    from guardtel.generator_challenge import freeze
    original = freeze(queries,features,auxiliary,values,parameters['candidate'],parameters['baseline'],evidence)
    return dict(sets={new:original['sets'][old] for old,new in CONTROL_NAMES.items()},
        estimates={new:original['estimates'][old] for old,new in CONTROL_NAMES.items()},
        intervals=original['intervals'], offline_oracle_accessed=False)


def worker(role, out):
    out = Path(out).resolve()
    if out != OUT.resolve():
        raise ValueError('Use the frozen global output directory')
    require_absent((out/(role+'_predictions.json'), out/'completed.json'))
    study = read(DIRECTORY/'study.json')
    protect(role,out,study)
    plan = read(out/'plan.json')
    if runtime() != study['runtime'] or digest(DIRECTORY/'study.json') != plan['study_sha256']:
        raise ValueError('Worker runtime/study drift')
    for name, expected in study['worker_hashes'][role].items():
        if digest(ROOT/name) != expected:
            raise ValueError('Worker source/workload drift')
    verify_seal(out, read(out/'artifact_seal.json'), ARTIFACT_NAMES, 'features_collected')
    from guardtel.gate_features import features_from_batches
    started = time.perf_counter()
    queries = read(DIRECTORY/'queries.json')['queries']
    model, evidence = read(out/'tree_model.json'), retained_evidence.load(out/'evidence.bin')
    batches = [tree_generator.sample(model,seed,study['rows_per_seed']) for seed in SEEDS]
    hashes = [hashlib.sha256(json.dumps(b,sort_keys=True,separators=(',',':')).encode()).hexdigest() for b in batches]
    features = features_from_batches(batches,queries,study['reference_rows'])
    primary_seconds = time.perf_counter()-started
    extra = {}
    if role == 'simple':
        decisions = simple_freeze(queries,features,evidence)
        if any(name in sys.modules for name in ('guardtel.mean_policy','guardtel.reliability_score','guardtel.value_score')):
            raise ValueError('Simple pipeline unexpectedly imported learned policy modules')
    else:
        from guardtel.query_spec import FIELDS, validate_rows
        from guardtel.saved_zero_consensus import counts_from_rows
        from guardtel.value_features import collect_value_features
        if digest(out/'learned_parameters.json') != study['artifacts']['learned_parameters.json']['sha256']:
            raise ValueError('Learned parameters changed')
        parameters = read(out/'learned_parameters.json')
        saved = {}
        for source in study['auxiliary_outputs']:
            path = ROOT/source['path']
            if digest(path) != source['sha256']:
                raise ValueError('Fixed auxiliary identity changed')
            with path.open(newline='') as stream:
                reader = csv.DictReader(stream)
                if reader.fieldnames != list(FIELDS):
                    raise ValueError('Auxiliary schema changed')
                rows = [{k:int(v) for k,v in row.items()} for row in reader]
            validate_rows(rows)
            if len(rows) != study['reference_rows']:
                raise ValueError('Auxiliary row budget changed')
            saved[str(source['training_seed'])] = rows
        counts = {seed:counts_from_rows(rows,queries) for seed,rows in saved.items()}
        auxiliary = [dict(query_id=q['id'],support_by_training_seed={s:c[q['id']] for s,c in counts.items()}) for q in queries]
        values = collect_value_features(batches,queries,saved,study['reference_rows'])
        decisions = learned_freeze(queries,features,auxiliary,values,parameters,evidence)
        extra = dict(auxiliary=auxiliary,value_features=values)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    write(out/(role+'_predictions.json'),dict(role=role,features=features,decisions=decisions,
        batch_sha256=hashes, inference_seeds=list(SEEDS),rows_per_seed=study['rows_per_seed'],
        reference_rows=study['reference_rows'],workload_sha256=digest(DIRECTORY/'queries.json'),
        raw_oracle_reads_denied=True, learned_inputs_used=role=='learned',
        resource=dict(primary_seconds=primary_seconds,all_policy_batch_seconds=time.perf_counter()-started,
                      process_peak_rss_bytes=int(peak if sys.platform=='darwin' else peak*1024)),**extra))
    print('Frozen',role,'decisions; no raw/oracle access.',flush=True)


def validate_payload(role, payload, queries, study, evidence, parameters=None):
    fields={'role','features','decisions','batch_sha256','inference_seeds','rows_per_seed',
            'reference_rows','workload_sha256','raw_oracle_reads_denied','learned_inputs_used','resource'}
    if role=='learned':fields|={'auxiliary','value_features'}
    if (set(payload)!=fields or payload['role'] != role or payload['raw_oracle_reads_denied'] is not True
            or payload['learned_inputs_used'] != (role=='learned')
            or payload['inference_seeds'] != list(SEEDS)
            or payload['rows_per_seed'] != study['rows_per_seed']
            or payload['reference_rows'] != study['reference_rows']
            or payload['workload_sha256'] != digest(DIRECTORY/'queries.json')
            or len(payload['batch_sha256']) != len(SEEDS)
            or any(not isinstance(h,str) or len(h)!=64 or any(c not in '0123456789abcdef' for c in h) for h in payload['batch_sha256'])
            or any(f['replicates']!=len(SEEDS) or f['sample_rows']!=len(SEEDS)*study['rows_per_seed'] for f in payload['features'])):
        raise ValueError('Wrong simple/evidence feature scope')
    if role == 'simple':
        if 'auxiliary' in payload or 'value_features' in payload:
            raise ValueError('Simple worker must not consume learned inputs')
        expected = simple_freeze(queries,payload['features'],evidence)
    else:
        expected = learned_freeze(queries,payload['features'],payload['auxiliary'],payload['value_features'],parameters,evidence)
    if payload['decisions'] != expected:
        raise ValueError('Policy decisions changed')


def storage(study):
    roles = {'simple':study['simple_source_files'], 'learned':study['learned_source_files']}
    code = {r:sum((ROOT/n).stat().st_size for n in names) for r,names in roles.items()}
    sizes = {n:(OUT/n).stat().st_size for n in ('tree_model.json','evidence.bin','learned_parameters.json')}
    arms = ('answer_all','simple_variance','simple_summary_veto','simple_summary_fallback','summary_only',
            'learned_guardtel','learned_summary_veto','learned_summary_fallback')
    result = {}
    for arm in arms:
        learned = arm.startswith('learned_')
        parts = dict(model_bytes=0 if arm=='summary_only' else sizes['tree_model.json'],
            evidence_bytes=sizes['evidence.bin'] if 'summary' in arm else 0,
            learned_parameters_bytes=sizes['learned_parameters.json'] if learned else 0,
            auxiliary_bytes=sum((ROOT/x['path']).stat().st_size for x in study['auxiliary_outputs']) if learned else 0,
            source_bytes=code['learned' if learned else 'simple'])
        total = sum(parts.values())
        result[arm] = dict(components=parts,retained_bytes=total,cap_bytes=study['total_cap_bytes'],eligible=total<=study['total_cap_bytes'])
    return result


def render(summary):
    lines = ['# Simple versus learned gate with retained evidence: results','',
        'Fresh query development on one fixed tree and exact summary; no refitting or rebuilding.','',
        '| Fixed policy | Answers /360 | Serious | Within tolerance | Error rate | Retained bytes |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name,m in summary['metrics'].items():
        rate='undefined' if m['serious_error_rate'] is None else f"{100*m['serious_error_rate']:.2f}%"
        lines.append(f"| {name} | {m['answered']} | {m['serious_answered']} | {m['within_tolerance']} | {rate} | {summary['storage'][name]['retained_bytes']:,} |")
    lines += ['','## Native errors on each answered set','',
        '| Policy | COUNT MAE (flows) | SUM MAE (bytes) | MEAN MAE (ms) |',
        '| --- | ---: | ---: | ---: |']
    for name,m in summary['metrics'].items():
        values=['undefined' if m['mae_by_aggregate'][fn] is None else f"{m['mae_by_aggregate'][fn]:,.2f}" for fn in ('count','sum','mean')]
        lines.append('| '+' | '.join((name,*values))+' |')
    lines += ['','## Scope and costs','',
        'All1,904 previous canonical definitions are excluded. The public mix again has aligned, '
        'partial and unsupported slices, with powers-of-two numeric thresholds favoring the tree bins. '
        'The archive and families were previously inspected. This is fresh-query development, not '
        'an independent-data final, arbitrary workload generalization, statistical significance or privacy guarantee.','',
        'Primary comparison: simple_summary_fallback versus learned_summary_fallback. Both use identical '
        'fresh samples verified by five batch hashes and exact primary-feature equality. Fixed thresholds, '
        'tree, evidence and learned parameters are unchanged. The5% answered-error target is descriptive, '
        'not a future risk bound. Serious error remains more than50% stabilized relative error or answered '
        'undefined truth. Within tolerance is not exact correctness. All policies/slices and native errors are reported.','',
        'The simple process runs with site packages disabled and is forbidden from opening learned '
        'parameters or auxiliary tables. The learned process additionally reads the fixed PrvTel seed43/44 '
        'outputs. Per-arm byte accounting uses explicit source-file inventories and artifact bytes, unlike '
        'the prior conservative all-source charge; do not interpret cross-study byte differences as model compression. '
        'All policies share a48MiB ceiling. The simple process reports five arms; the learned control reuses '
        'the prior six-arm freezer internally and reports three. One process per role provides local batch time/peak-RSS observations, '
        'not a repeated latency benchmark. Historical training/calibration costs remain sunk and unavailable, not zero.','',
        'The exact nonprivate summary is valid only for its original archive. Neither API nor any previous '
        'final is changed. The completed attempt is closed to repetition or retuning.','',
        f"Source freeze: `{summary['source_revision']}`.",'',
        '[Protocol](SIMPLE_EVIDENCE_PROTOCOL.md) · [Aggregate evidence](results/simple_evidence_v1/summary.json)','']
    return '\n'.join(lines)


def run():
    require_absent((OUT,ATTEMPT,PUBLIC,REPORT))
    if subprocess.check_output(['git','status','--porcelain'],cwd=ROOT).strip():
        raise ValueError('Commit the new simple/evidence freeze before execution')
    study=read(DIRECTORY/'study.json')
    verify_inputs(study)
    queries=read(DIRECTORY/'queries.json')['queries']
    validate_workload(study,queries)
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    write(ATTEMPT,dict(status='started_do_not_repeat',source_revision=revision))
    OUT.mkdir(mode=0o700)
    write(OUT/'plan.json',dict(source_revision=revision,study_sha256=digest(DIRECTORY/'study.json'),frozen_inputs=study['frozen_inputs']))
    for name,source in study['artifacts'].items():
        copy_private(ROOT/source['path'],OUT/name)
        if digest(OUT/name)!=source['sha256']:
            raise ValueError('Retained artifact drift')
    write(OUT/'artifact_seal.json',seal_files(OUT,ARTIFACT_NAMES,'features_collected'))
    evidence=retained_evidence.load(OUT/'evidence.bin')
    parameters=read(OUT/'learned_parameters.json')
    payloads={}
    for role in ROLES:
        print('Collecting fresh tree samples and',role,'decisions without oracle access.',flush=True)
        with tempfile.TemporaryDirectory(prefix='guardtel-simple-evidence-') as scratch:
            env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1')
            env.pop('PYTHONPATH',None);env.pop('PYTHONHOME',None)
            with os.fdopen(os.open(OUT/(role+'_worker.log'),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'w') as log:
                subprocess.run([sys.executable,'-B','-S',str(Path(__file__).resolve()),'--worker',role,'--out',str(OUT)],
                    cwd=scratch,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=study['worker_timeout_seconds'])
        payloads[role]=read(OUT/(role+'_predictions.json'))
        validate_payload(role,payloads[role],queries,study,evidence,parameters)
        verify_inputs(study)
    if (payloads['simple']['features']!=payloads['learned']['features']
            or payloads['simple']['batch_sha256']!=payloads['learned']['batch_sha256']):
        raise ValueError('Policies did not receive identical primary samples/features')
    write(OUT/'decision_seal.json',seal_files(OUT,DECISION_NAMES,'reference_opened'))
    verify_seal(OUT,read(OUT/'decision_seal.json'),DECISION_NAMES,'reference_opened')
    verify_seal(OUT,read(OUT/'artifact_seal.json'),ARTIFACT_NAMES,'features_collected')
    if digest(DIRECTORY/'study.json')!=read(OUT/'plan.json')['study_sha256']:
        raise ValueError('Study changed before reference access')
    from guardtel.offline_oracle import read_reference, labels
    from guardtel.generator_challenge import metrics
    print('All policies sealed; opening original archive for one fresh oracle batch.',flush=True)
    rows,identity=read_reference(ROOT/'data/processed/nf_unsw_nb15_v2/pilot_selected.csv')
    if identity!=study['reference_sha256'] or len(rows)!=study['reference_rows']:
        raise ValueError('Wrong reference archive')
    truth=labels(rows,queries)
    write(OUT/'simple_evidence_truth.json',dict(reference_sha256=identity,labels=truth))
    decisions=dict(sets={},estimates={})
    for payload in payloads.values():
        decisions['sets'].update(payload['decisions']['sets'])
        decisions['estimates'].update(payload['decisions']['estimates'])
    summary=dict(scope=study['scope'],source_revision=revision,metrics=metrics(queries,decisions,truth),storage=storage(study),
        resources={role:p['resource'] for role,p in payloads.items()},identical_samples_and_primary_features=True,
        artifact_identity={name:source['sha256'] for name,source in study['artifacts'].items()},runtime=study['runtime'],
        historical_calibration=study['historical_calibration'],new_fitting=False,new_evidence_construction=False,
        query_oracle_batches=1,decision_seal_sha256=digest(OUT/'decision_seal.json'),
        final_queries_evaluated=False,api_promoted=False,privacy_guarantee_claimed=False)
    verify_inputs(study)
    verify_seal(OUT,read(OUT/'decision_seal.json'),DECISION_NAMES,'reference_opened')
    write(OUT/'comparison.json',summary)
    write(OUT/'completed.json',dict(status='completed_development_do_not_repeat'))
    write(OUT/'seal.json',seal_files(OUT,tuple(sorted(p.name for p in OUT.iterdir() if p.is_file())),'further_execution_allowed'))
    PUBLIC.mkdir(parents=True)
    with REPORT.open('x') as stream:stream.write(render(summary))
    with (PUBLIC/'summary.json').open('x') as stream:
        json.dump(dict(summary,run_seal_sha256=digest(OUT/'seal.json'),report_sha256=digest(REPORT)),stream,indent=2,allow_nan=False)
        stream.write('\n')
    print('Simple/evidence comparison completed once; no earlier evaluation changed.',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',choices=ROLES)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    if args.worker:
        if args.out is None:parser.error('Worker output required')
        worker(args.worker,args.out)
    else:run()
