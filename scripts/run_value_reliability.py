"""Calibration-only feature selection followed by one sealed fresh-query check."""
import argparse
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel.calibration import metrics,index_inputs
from guardtel.calibration_workload import digest,write_new as _write_new
from guardtel.value_workload import DIRECTORY,load
from guardtel.value_fit import select_mode,fit_mode
from guardtel.value_protocol import thresholds_from_calibration,validate_payload,preserve_count_component
from guardtel.serving_artifacts import verify_bundle,UPSTREAM_COMMIT

OUT=ROOT/'runs/guardtel_calibration/value_reliability_v1'
ATTEMPT=OUT.with_suffix('.attempt.json')
PUBLIC=ROOT/'docs/results/value_reliability_v1'
REPORT=ROOT/'docs/VALUE_RELIABILITY_RESULTS.md'
REFERENCE=ROOT/'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'
BASE_RULE=ROOT/'configs/evaluation/reliability_unseen_v1/operating_rule.json'
SELECTION_FILES=('plan.json','baseline_rule.json','calibration_synthetic.json','calibration_worker.log',
                 'selection.json','selection_details.json','candidate.json')
DECISION_FILES=('selection_seal.json','fresh_synthetic.json','fresh_worker.log')
SOURCES=('docs/VALUE_RELIABILITY_PROTOCOL.md','scripts/build_value_workload.py',
         'scripts/collect_value_features.py','scripts/run_value_reliability.py',
         'src/guardtel/value_features.py','src/guardtel/value_score.py','src/guardtel/value_fit.py',
         'src/guardtel/value_workload.py','src/guardtel/value_protocol.py',
         'src/guardtel/reliability_score.py','src/guardtel/calibration.py','src/guardtel/calibration_workload.py',
         'src/guardtel/gate_features.py','src/guardtel/gating.py','src/guardtel/query_spec.py',
         'src/guardtel/saved_zero_consensus.py','src/guardtel/zero_support_gate.py',
         'src/guardtel/generator.py','src/guardtel/serving_artifacts.py','src/guardtel/offline_oracle.py',
         'configs/inference/team_model.json','docs/datasets/nf_unsw_nb15_v2_profile.json',
         'configs/evaluation/calibration_v1/calibration.json','configs/evaluation/calibration_v1/manifest.json',
         'configs/evaluation/reliability_unseen_v1/operating_rule.json')


def read(path):return json.loads(Path(path).read_text())
def write_new(path,value):
    _write_new(path,value);Path(path).chmod(0o600)


def require_unattempted():
    if any(p.exists() for p in (OUT,ATTEMPT,PUBLIC,REPORT)):
        raise FileExistsError('Preserve the one value-reliability research attempt')


def verify_bindings(plan):
    for name,sha in {**plan['source_hashes'],**plan['calibration_input_hashes']}.items():
        if digest(ROOT/name)!=sha:raise ValueError('Frozen value-study source/input drift: '+name)
    if digest(ROOT/'runs/serving/consensus_v1/manifest.json')!=plan['serving_manifest_sha256']:
        raise ValueError('Serving manifest drift')


def read_selection(out):
    seal=read(out/'selection_seal.json')
    if seal['fresh_features_collected'] is not False or set(seal['sha256'])!=set(SELECTION_FILES):
        raise ValueError('Complete calibration-only selection seal required')
    for name,sha in seal['sha256'].items():
        if digest(out/name)!=sha:raise ValueError('Candidate selection drift: '+name)
    candidate=read(out/'candidate.json');selection=read(out/'selection.json')
    if candidate['selected_mode']!=selection['selected_mode'] or candidate['model']['mode']!=selection['selected_mode']:
        raise ValueError('Frozen candidate differs from calibration selection')
    return candidate


def read_sealed(out,queries,study,baseline_rule,model,thresholds):
    candidate=read_selection(out)
    if candidate['model']!=model or candidate['thresholds']!=thresholds:raise ValueError('Wrong frozen candidate identity')
    seal=read(out/'decision_seal.json')
    if seal['fresh_raw_reference_opened'] is not False or set(seal['sha256'])!=set(DECISION_FILES):
        raise ValueError('Complete pre-fresh-truth decision seal required')
    for name,sha in seal['sha256'].items():
        if digest(out/name)!=sha:raise ValueError('Fresh decision drift: '+name)
    payload=read(out/'fresh_synthetic.json')
    return validate_payload(payload,queries,study,digest(DIRECTORY/'queries.json'),baseline_rule,model,thresholds)


def evaluate(queries,payload,truth):
    primary=payload['features'];frozen=payload['frozen']
    def score(ids):return metrics(queries,primary,truth,ids,20000)
    fixed={name:score(ids) for name,ids in frozen['fixed_sets'].items()}
    matched={name:score(ids) for name,ids in frozen['matched']['answer_sets'].items()}
    for m in matched.values():
        if any(m['strata'][fn]['answered']!=quota for fn,quota in frozen['matched']['quotas'].items()):
            raise ValueError('Fresh comparison coverage or aggregate composition differs')
    base,candidate=matched['baseline'],matched['candidate']
    native={fn:(candidate['mae_by_aggregate'][fn]<=base['mae_by_aggregate'][fn]
                if candidate['mae_by_aggregate'][fn] is not None and base['mae_by_aggregate'][fn] is not None else None)
            for fn in ('sum','mean')}
    better=candidate['serious_answered']<base['serious_answered']
    f,t=index_inputs(queries,primary,truth)
    def partition(ids):
        groups={}
        for i in ids:
            bad=not t[i]['truth_defined'] or abs(f[i]['estimate']-t[i]['truth'])/max(abs(t[i]['truth']),1)>.5
            key='undefined_truth' if not t[i]['truth_defined'] else 'primary_zero' if f[i]['support_total']==0 else 'positive_support'
            row=groups.setdefault(key,dict(answered=0,serious=0));row['answered']+=1;row['serious']+=int(bad)
        return groups
    return dict(fixed_operating_points=fixed,matched_coverage=dict(metrics=matched,
                quotas=frozen['matched']['quotas'],boundary_ties=frozen['matched']['ties']),
                primary_matched_serious_improved=better,matched_sum_mean_mae_not_worse=native,
                conditional_resource_gate_passed=better and all(v is not False for v in native.values()),
                matched_failure_partitions={name:partition(ids) for name,ids in frozen['matched']['answer_sets'].items()})


def worker(role):
    with tempfile.TemporaryDirectory(prefix='guardtel-value-worker-') as scratch,(OUT/(('calibration' if role=='calibration' else 'fresh')+'_worker.log')).open('x') as log:
        env=dict(os.environ);env.pop('PYTHONPATH',None);env.pop('PYTHONHOME',None)
        env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',MPLCONFIGDIR=str(Path(scratch)/'mpl'))
        subprocess.run([sys.executable,'-B',str(ROOT/'scripts/collect_value_features.py'),'--out',str(OUT),'--role',role],
                       cwd=scratch,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
    (OUT/(('calibration' if role=='calibration' else 'fresh')+'_worker.log')).chmod(0o600)


def render(s):
    base=s['matched_coverage']['metrics']['baseline'];c=s['matched_coverage']['metrics']['candidate']
    def pct(x):return 'undefined' if x is None else f'{100*x:.1f}%'
    lines=['# Value-aware reliability: fresh development results','',
           '**Research cycle on new query identities. No completed final was accessed for scoring or retuning.**','',
           f"Calibration-only grouped selection chose **{s['selection']['selected_mode']}**. Its fitted model, scaling and per-query thresholds were sealed before new test features were collected. All test scores/answer sets were then sealed before raw reference access. No point estimate changed.",'',
           '## Primary: equal coverage and aggregate composition','',
           '| Rule/ranking | Answers /180 | Serious | Error rate | Within tolerance |',
           '| --- | ---: | ---: | ---: | ---: |']
    for name,m in s['matched_coverage']['metrics'].items():
        lines.append(f"| {name} | {m['answered']}/180 | {m['serious_answered']} | {pct(m['serious_error_rate'])} | {m['answered']-m['serious_answered']} |")
    lines+=['',f"Fewer matched serious errors: **{s['primary_matched_serious_improved']}**. Resource-follow-up gate passed: **{s['conditional_resource_gate_passed']}**. The latter additionally requires no worse matched SUM/MEAN MAE whenever both native values are defined.",'',
            'The baseline is the original frozen reliability rule at its actual per-query answer set. Candidate rankings take exactly those per-aggregate quotas using scores only; canonical public definitions break ties. This is a batch diagnostic, separate from the fixed-threshold operating point.','',
            '| Aggregate | Answers each | Baseline serious | Candidate serious | Baseline MAE | Candidate MAE |',
            '| --- | ---: | ---: | ---: | ---: | ---: |']
    for fn in ('count','sum','mean'):
        lines.append(f"| {fn} | {base['strata'][fn]['answered']} | {base['strata'][fn]['serious']} | {c['strata'][fn]['serious']} | {base['mae_by_aggregate'][fn]} | {c['mae_by_aggregate'][fn]} |")
    lines+=['','Native units are flows, bytes and milliseconds; they are not pooled. MAEs use different answered subsets even at matched counts. Serious error remains absolute error/max(abs(truth),1)>0.5, with answered undefined truth counted as serious.','',
            '## Separately frozen per-query operating points','',
            '| Rule | Answers /180 | Coverage | Serious | Rate | Within tolerance |',
            '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name,m in s['fixed_operating_points'].items():
        lines.append(f"| {name} | {m['answered']}/180 | {pct(m['coverage'])} | {m['serious_answered']} | {pct(m['serious_error_rate'])} | {m['answered']-m['serious_answered']} |")
    lines+=['','SUM/MEAN thresholds were fixed at50% requested calibration coverage per aggregate, including cutoff ties. COUNT retains the original baseline component and threshold exactly; fixed and matched COUNT answer sets are checked for equality before fresh truth access. Fresh coverage need not match the baseline. Undefined estimates always abstain and remain in coverage denominators.','',
            '## Calibration-only choice','',
            '| Feature mode | Out-of-fold answers /180 | Serious | Rate | Selected |',
            '| --- | ---: | ---: | ---: | --- |']
    for mode,m in s['selection']['oof_metrics_by_mode'].items():
        lines.append(f"| {mode} | {m['answered']}/180 | {m['serious_answered']} | {pct(m['serious_error_rate'])} | {mode==s['selection']['selected_mode']} |")
    lines+=['','Five folds group all queries sharing a predicate-field family. Scaling/fitting exclude the held-out fold. All three fixed variants use the same quotas from the original baseline calibration operating point. Minimum out-of-fold serious count selects the mode; ties use disagreement, concentration, combined. These are adaptive calibration selection scores, not independent test results.','',
            '## Feature definitions and scope','',
            'The old ten features remain. Numerical disagreement adds the log1p estimate range across primary and saved outputs, maximum primary-to-auxiliary log1p gap and auxiliary undefined fraction. Concentration adds log1p effective contributor count, maximum contribution share and a missing-total indicator. For SUM/MEAN, effective contributors=(sum values)^2/sum squared values; all-zero/empty totals are explicitly missing. These are descriptive synthetic statistics, not an iid effective sample size. COUNT extras are zero, so no new COUNT-specific information is introduced.','',
            'The final COUNT component and threshold are copied exactly from the baseline, with zero padding for the added dimensions, so COUNT scores and decisions are unchanged. The out-of-fold COUNT fits are a constant-across-modes calibration control and do not determine which added group wins. Calibration primary features and auxiliary support match their original sealed files exactly. Calibration extraction uses the original sampling seeds. Fresh features use five new fixed seeds, each4096 rows, from one nonprivate seed42 checkpoint; seed43/44 remain full saved20k synthetic outputs. New features never read raw support, truth or error.','',
            'The180 reserved questions exclude all644 prior canonical identities and balance60 per aggregate and arity1/2/3. They use previously inspected field families and the same20k records used to train the model. This is neither an unseen-family/independent-record test nor a new final. Correlated queries, adaptive feature ideas and one retained model do not establish significance, calibrated probabilities, broad transfer or privacy. Shared omissions remain possible.','',
            '## Seals, stopping and reproduction','',
            f"Source freeze: `{s['source_revision']}`. Candidate selection seal SHA256: `{s['selection_seal_sha256']}`. Fresh pre-label decision seal SHA256: `{s['decision_seal_sha256']}`.",'',
            'The plan binds source, reserved queries, baseline rule, trusted model/bundle, old calibration identities, intended raw reference and runtime. A raw/truth/final-denying worker extracts calibration features; the offline fitter uses only calibration labels. A selection seal precedes fresh inference, and a decision seal precedes new truth. Private files remain ignored and0600. Prior results, final, both API bundles/defaults and submission stay unchanged.','',
            'Executed once after the freeze:','',
            '```bash','/tmp/guardtel-calibration-runtime/bin/python -B scripts/run_value_reliability.py','```','',
            'Existing attempt/completion outputs now reject repetition. Do not retune after this result. Conditional resource work follows only the prespecified gate, with no new accuracy scoring or default promotion. Read [summary.json](results/value_reliability_v1/summary.json) for all comparisons, native errors, failure partitions, cutoff ties, optimizer diagnostics and fitted parameters. [Protocol](VALUE_RELIABILITY_PROTOCOL.md).','']
    return '\n'.join(lines)


def run():
    require_unattempted()
    if subprocess.check_output(['git','status','--porcelain'],cwd=ROOT).strip():raise ValueError('Commit the complete research freeze before execution')
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    if subprocess.check_output(['git','-C',str(ROOT/'external/PrvTel'),'rev-parse','HEAD'],text=True).strip()!=UPSTREAM_COMMIT:
        raise ValueError('Wrong pinned generator source')
    study,queries,manifest=load(enforce_exclusions=True)
    baseline=read(BASE_RULE);bundle=ROOT/'runs/serving/consensus_v1';verified=verify_bundle(bundle)
    old_primary=ROOT/'runs/guardtel_calibration/fresh_v1/calibration_features.json'
    old_aux=ROOT/'runs/guardtel_calibration/saved_zero_consensus_v1/auxiliary_features.json'
    oracle=ROOT/'runs/guardtel_calibration/oracle_v1';oracle_manifest=read(oracle/'manifest.json')
    if (oracle_manifest['reference_sha256']!=study['reference_sha256'] or oracle_manifest['final_queries_evaluated']
            or oracle_manifest['reference_rows']!=20000 or oracle_manifest['privacy_guarantee_claimed']
            or oracle_manifest['workload_manifest_sha256']!=digest(ROOT/'configs/evaluation/calibration_v1/manifest.json')):
        raise ValueError('Wrong existing calibration oracle identity')
    if read(ROOT/'docs/datasets/nf_unsw_nb15_v2_profile.json')['selected_sha256']!=study['reference_sha256']:
        raise ValueError('Wrong intended reference identity')
    sources=(*SOURCES,*(str((DIRECTORY/name).relative_to(ROOT)) for name in ('manifest.json','study.json','queries.json')))
    plan=dict(scope='value_reliability_fresh_development_only',source_revision=revision,
              source_hashes={name:digest(ROOT/name) for name in sources},
              calibration_input_hashes={str(p.relative_to(ROOT)):digest(p) for p in (old_primary,old_aux,oracle/'manifest.json')},
              expected_calibration_truth_sha256=oracle_manifest['sha256']['calibration'],
              serving_manifest_sha256=digest(bundle/'manifest.json'),serving_artifact_version=verified['manifest']['artifact_version'],
              intended_reference_sha256=study['reference_sha256'],reserved_query_sha256=digest(DIRECTORY/'queries.json'),
              final_queries_evaluated=False,runtime=dict(python=sys.version,platform=platform.platform(),
                    packages={name:metadata.version(name) for name in ('torch','numpy','pandas')}))
    write_new(ATTEMPT,dict(status='started_do_not_repeat',source_revision=revision));OUT.mkdir(mode=0o700)
    write_new(OUT/'plan.json',plan);write_new(OUT/'baseline_rule.json',baseline)
    print('Collecting calibration-only value features; no fresh test or truth access.',flush=True)
    worker('calibration');cal=read(OUT/'calibration_synthetic.json')
    cal_path=ROOT/'configs/evaluation/calibration_v1/calibration.json';cal_queries=read(cal_path)['queries']
    validate_payload(cal,cal_queries,study,digest(cal_path),baseline)
    if cal['features']!=read(old_primary)['features'] or cal['auxiliary']!=read(old_aux)['features']:
        raise ValueError('Original primary features or saved support do not match exactly')
    if digest(oracle/'calibration_truth.json')!=plan['expected_calibration_truth_sha256']:raise ValueError('Calibration truth identity drift')
    truth=read(oracle/'calibration_truth.json')
    if (truth['role']!='calibration' or truth['workload_sha256']!=digest(cal_path)
            or truth['reference_rows']!=20000 or truth['reference_sha256']!=study['reference_sha256']):
        raise ValueError('Calibration-only checksum-matched labels required')
    print('Original calibration feature parity passed. Selecting three fixed modes by grouped folds.',flush=True)
    selection,details=select_mode(cal_queries,cal['features'],cal['auxiliary'],cal['value_features'],truth['labels'],study,baseline,role='calibration')
    model,diagnostics=fit_mode(cal_queries,cal['features'],cal['auxiliary'],cal['value_features'],truth['labels'],study,mode=selection['selected_mode'],role='calibration')
    thresholds=thresholds_from_calibration(cal_queries,cal['features'],cal['auxiliary'],cal['value_features'],model,.5)
    model,thresholds=preserve_count_component(model,thresholds,baseline)
    diagnostics['count']['final_component']='Unchanged baseline component and threshold; refit above is diagnostic only'
    write_new(OUT/'selection.json',selection);write_new(OUT/'selection_details.json',details)
    write_new(OUT/'candidate.json',dict(selected_mode=selection['selected_mode'],model=model,thresholds=thresholds,fit_diagnostics=diagnostics))
    verify_bindings(plan)
    write_new(OUT/'selection_seal.json',dict(fresh_features_collected=False,sha256={name:digest(OUT/name) for name in SELECTION_FILES}))
    read_selection(OUT)
    print('Candidate frozen:',selection['selected_mode'],'Collecting fresh development features without labels.',flush=True)
    worker('fresh_development')
    payload=read(OUT/'fresh_synthetic.json');validate_payload(payload,queries,study,digest(DIRECTORY/'queries.json'),baseline,model,thresholds)
    write_new(OUT/'decision_seal.json',dict(fresh_raw_reference_opened=False,sha256={name:digest(OUT/name) for name in DECISION_FILES}))
    payload=read_sealed(OUT,queries,study,baseline,model,thresholds);verify_bindings(plan)
    from guardtel.offline_oracle import read_reference,labels
    rows,identity=read_reference(REFERENCE)
    if len(rows)!=20000 or identity!=study['reference_sha256']:raise ValueError('Wrong fresh oracle reference')
    fresh_truth=labels(rows,queries)
    write_new(OUT/'fresh_truth.json',dict(role='fresh_development',reference_sha256=identity,reference_rows=20000,
              workload_sha256=digest(DIRECTORY/'queries.json'),labels=fresh_truth))
    summary=dict(evaluate(queries,payload,fresh_truth),selection=selection,candidate=read(OUT/'candidate.json'),
                 source_revision=revision,source_hashes=plan['source_hashes'],runtime=plan['runtime'],
                 primary_calibration_parity_verified=True,selection_seal_sha256=digest(OUT/'selection_seal.json'),
                 decision_seal_sha256=digest(OUT/'decision_seal.json'),reserved_queries_sha256=digest(DIRECTORY/'queries.json'),
                 final_queries_evaluated=False,threshold_refitting_on_fresh_data=False,point_estimates_changed=False,
                 api_promoted=False,privacy_guarantee_claimed=False)
    write_new(OUT/'comparison.json',summary);verify_bindings(plan)
    read_sealed(OUT,queries,study,baseline,model,thresholds)
    write_new(OUT/'completed.json',dict(status='completed_development_do_not_repeat',comparison_sha256=digest(OUT/'comparison.json'),final_queries_evaluated=False))
    write_new(OUT/'seal.json',dict(sha256={p.name:digest(p) for p in OUT.iterdir() if p.is_file()}))
    for p in OUT.iterdir():p.chmod(0o600)
    PUBLIC.mkdir()
    with REPORT.open('x') as stream:stream.write(render(summary))
    _write_new(PUBLIC/'summary.json',dict(summary,run_seal_sha256=digest(OUT/'seal.json'),outputs={str(REPORT.relative_to(ROOT)):digest(REPORT)}))
    print('Completed fresh query check once. Conditional resource gate:',summary['conditional_resource_gate_passed'],flush=True)


if __name__=='__main__':
    argparse.ArgumentParser(description=__doc__).parse_args();run()
