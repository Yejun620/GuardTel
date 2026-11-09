"""One defined-answer MEAN calibration repair and fresh-query development check."""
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
from guardtel.calibration_workload import digest,write_new as _write
from guardtel.calibration import metrics
from guardtel.mean_workload import load,DIRECTORY
from guardtel.mean_calibration import select,fit_selected
from guardtel.mean_policy import freeze
from guardtel.serving_artifacts import verify_bundle,UPSTREAM_COMMIT

OUT=ROOT/'runs/guardtel_calibration/mean_design_v1';ATTEMPT=OUT.with_suffix('.attempt.json')
PUBLIC=ROOT/'docs/results/mean_design_v1';REPORT=ROOT/'docs/MEAN_CALIBRATION_RESULTS.md'
OLD=ROOT/'runs/guardtel_calibration/value_reliability_v1'
REFERENCE=ROOT/'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'
SELECTION_FILES=('plan.json','baseline_rule.json','selection.json','selection_details.json','parameters.json')
DECISION_FILES=('selection_seal.json','synthetic.json','worker.log')
SOURCES=('docs/MEAN_CALIBRATION_PROTOCOL.md','scripts/build_mean_workload.py','scripts/collect_mean_design.py',
 'scripts/run_mean_design.py','src/guardtel/mean_workload.py','src/guardtel/mean_calibration.py','src/guardtel/mean_policy.py',
 'src/guardtel/reliability_score.py','src/guardtel/value_score.py','src/guardtel/value_features.py',
 'src/guardtel/value_fit.py','src/guardtel/value_protocol.py','src/guardtel/value_workload.py',
 'src/guardtel/calibration.py','src/guardtel/calibration_workload.py','src/guardtel/query_spec.py',
 'src/guardtel/gate_features.py','src/guardtel/gating.py','src/guardtel/saved_zero_consensus.py','src/guardtel/zero_support_gate.py',
 'src/guardtel/generator.py','src/guardtel/serving_artifacts.py','src/guardtel/offline_oracle.py',
 'scripts/collect_value_features.py','configs/evaluation/calibration_v1/calibration.json',
 'configs/evaluation/reliability_unseen_v1/operating_rule.json','configs/inference/team_model.json',
 'docs/datasets/nf_unsw_nb15_v2_profile.json')


def read(p):return json.loads(Path(p).read_text())
def write(p,value):_write(p,value);Path(p).chmod(0o600)
def require_unattempted():
    if any(p.exists() for p in (OUT,ATTEMPT,PUBLIC,REPORT)):raise FileExistsError('Preserve completed MEAN redesign attempt')


def verify_bindings(plan):
    for name,sha in {**plan['source_hashes'],**plan['old_calibration_input_hashes']}.items():
        if digest(ROOT/name)!=sha:raise ValueError('MEAN redesign source/calibration drift: '+name)
    if digest(ROOT/'runs/serving/consensus_v1/manifest.json')!=plan['serving_manifest_sha256']:raise ValueError('Serving identity drift')


def read_sealed(out,queries,study,baseline):
    for filename,names,flag in (('selection_seal.json',SELECTION_FILES,'fresh_features_collected'),
                                 ('decision_seal.json',DECISION_FILES,'raw_reference_opened')):
        seal=read(out/filename)
        if seal[flag] is not False or set(seal['sha256'])!=set(names):raise ValueError('Incomplete MEAN pre-label seal')
        for name,sha in seal['sha256'].items():
            if digest(out/name)!=sha:raise ValueError('MEAN sealed decision drift: '+name)
    payload=read(out/'synthetic.json');params=read(out/'parameters.json')
    expected={'role','reference_rows','inference_seeds','rows_per_seed','workload_sha256','feature_read_guard',
              'features','auxiliary','value_features','frozen'}
    if (set(payload)!=expected or payload['role']!=study['role'] or payload['reference_rows']!=20000
            or payload['rows_per_seed']!=4096 or payload['inference_seeds']!=study['inference_seeds']
            or payload['workload_sha256']!=digest(DIRECTORY/'queries.json') or payload['feature_read_guard'] is not True
            or any(f['sample_rows']!=20480 or f['replicates']!=5 for f in payload['features'])):
        raise ValueError('Wrong fresh MEAN sampling scope or budget')
    expected=freeze(queries,payload['features'],payload['auxiliary'],payload['value_features'],params['candidate'],params['coverage_control'],baseline)
    if payload['frozen']!=expected:raise ValueError('MEAN scores or answer sets differ from frozen policy')
    return payload


def evaluate(queries,payload,truth):
    frozen=payload['frozen'];n=frozen['matched']['defined_estimates']
    def score(ids):
        m=metrics(queries,payload['features'],truth,ids,20000)
        m['coverage_among_defined_estimates']=len(ids)/n if n else None
        return m
    fixed={name:score(ids) for name,ids in frozen['fixed_sets'].items()}
    matched={name:score(ids) for name,ids in frozen['matched']['answer_sets'].items()}
    if any(m['answered']!=frozen['matched']['quota'] for m in matched.values()):raise ValueError('MEAN matched quota drift')
    informative=frozen['matched']['ranking_comparison_informative']
    improved=informative and matched['candidate']['serious_answered']<matched['coverage_control']['serious_answered']
    return dict(fixed_operating_points=fixed,matched_comparison=dict(metrics=matched,
                defined_estimates=n,quota=frozen['matched']['quota'],boundary_ties=frozen['matched']['boundary_ties'],
                informative=informative),fresh_matched_ranking_improved=improved)


def render(s):
    def pct(x):return 'undefined' if x is None else f'{100*x:.1f}%'
    selection=s['selection'];cut=s['parameters']['candidate']['cutoff']
    lines=['# MEAN calibration redesign: results','',
           '**The calibration denominator is repaired; empirical accuracy is evaluated separately. No completed final was rerun.**','',
           f"Selection now ranks **{selection['quota']} of{selection['defined_means']} defined calibration MEAN estimates**, leaving{selection['defined_means']-selection['quota']} rejections. The old design required all30 defined estimates. Selected feature basis: **{selection['selected_basis']}**.",'',
           '| Calibration OOF basis | Answers / defined | Overall answers /60 | Serious | Rate |',
           '| --- | ---: | ---: | ---: | ---: |']
    for basis,row in selection['oof'].items():
        m=row['metrics'];lines.append(f"| {basis} | {row['accepted_defined']}/{row['defined_estimates']} | {m['answered']}/60 | {m['serious_answered']} | {pct(m['serious_error_rate'])} |")
    lines+=['',f"The selected strict per-query calibration cutoff accepts **{cut['calibration_accepted']}/{cut['defined_estimates']} defined estimates** and rejects{cut['calibration_rejected']}. Boundary ties abstain; quota shortfall from ties:{cut['quota_shortfall_due_to_ties']}. This is conditional coverage among defined estimates, not a50% all-question promise.",'',
            '## Fresh MEAN ranking at equal coverage','',
            '| Score | Answers | Serious | Rate | MEAN MAE (ms) |',
            '| --- | ---: | ---: | ---: | ---: |']
    for name,m in s['matched_comparison']['metrics'].items():
        lines.append(f"| {name} | {m['answered']} | {m['serious_answered']} | {pct(m['serious_error_rate'])} | {m['mae_by_aggregate']['mean']} |")
    lines+=['',f"Ranking comparison informative: **{s['matched_comparison']['informative']}**. Fewer candidate serious errors: **{s['fresh_matched_ranking_improved']}**. Both select half of fresh defined estimates (rounded up), with public canonical tie order; boundary ties are recorded in the JSON. This batch diagnostic is separate from the per-query cutoff.",'',
            '## Fixed per-query operating points','',
            '| Rule | Answers /180 | Overall coverage | Defined-estimate coverage | Serious | Rate | Within tolerance |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for name,m in s['fixed_operating_points'].items():
        lines.append(f"| {name} | {m['answered']}/180 | {pct(m['coverage'])} | {pct(m['coverage_among_defined_estimates'])} | {m['serious_answered']} | {pct(m['serious_error_rate'])} | {m['answered']-m['serious_answered']} |")
    lines+=['','Coverage control keeps original feature scores and changes only the cutoff denominator/tie handling. The candidate may change the feature basis, selected using calibration only. Legacy score retains its original threshold; consensus is unchanged. Lower error rate with fewer answers is a coverage tradeoff, not automatic ranking improvement. Undefined estimates always abstain; answered undefined truth is serious. Error remains absolute error/max(abs(truth),1)>0.5.','',
            '## Interpretation and scope','',
            'The calibration repair is structural: an interior quota creates rejection choices, and the strict cutoff cannot silently accept every defined calibration point through a boundary tie. It does not guarantee correctness. Calibration still has only30 defined MEAN examples, with small family-grouped training folds. Old three-mode OOF predictions are reused with their original seals; the baseline OOF control is fitted on the same held-out-family split. Scaling/fitting exclude each held-out fold. Minimum serious count selects the basis; ties prefer baseline, disagreement, concentration, combined.','',
            'COUNT and SUM delegate to the original frozen score and thresholds. No data augmentation, generator training, new feature definitions, hyperparameter search, probability calibration or API integration occurred. This is a separately versioned calibration design, not a modification or repeat of the earlier negative result.','',
            'The180 new MEAN definitions exclude824 prior identities and balance arities. Public categorical not-equal predicates expand the exhausted single-field pool, so this workload has a changed predicate mix. Field families and20k training/reference records are reused; identities are not semantically independent. No new final, unseen-family/record-level holdout, statistical significance or privacy guarantee is claimed.','',
            f"Frozen source revision: `{s['source_revision']}`. Selection seal: `{s['selection_seal_sha256']}`. Decision seal: `{s['decision_seal_sha256']}`.",'',
            'Candidate/control cutoffs were sealed before fresh synthetic inference, and every new score/decision was sealed before raw-reference access. Labels were computed once. Private records remain ignored and0600. Existing outputs and permanent attempt marker reject repetition. Preserve positive, negative or mixed findings without retuning this suite.','',
            'The completed final, both APIs/defaults, prior results, resource records and submission remain unchanged. No resource measurement, promotion or remote action is part of this focused repair.','',
            '[Protocol](MEAN_CALIBRATION_PROTOCOL.md). [Aggregate evidence](results/mean_design_v1/summary.json).','']
    return '\n'.join(lines)


def run():
    require_unattempted()
    if subprocess.check_output(['git','status','--porcelain'],cwd=ROOT).strip():raise ValueError('Commit the complete MEAN design before executing')
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    if subprocess.check_output(['git','-C',str(ROOT/'external/PrvTel'),'rev-parse','HEAD'],text=True).strip()!=UPSTREAM_COMMIT:raise ValueError('Wrong pinned generator')
    study,queries,manifest=load(enforce_exclusions=True)
    old_seal=read(OLD/'seal.json')
    for name,sha in old_seal['sha256'].items():
        if digest(OLD/name)!=sha:raise ValueError('Old calibration source run drift')
    for name,sha in read(OLD/'plan.json')['source_hashes'].items():
        if digest(ROOT/name)!=sha:raise ValueError('Old calibration implementation drift')
    cal=read(OLD/'calibration_synthetic.json');details=read(OLD/'selection_details.json')
    cal_path=ROOT/'configs/evaluation/calibration_v1/calibration.json';cal_queries=read(cal_path)['queries']
    if cal['role']!='calibration' or cal['workload_sha256']!=digest(cal_path):raise ValueError('Calibration-only source features required')
    oracle=ROOT/'runs/guardtel_calibration/oracle_v1';oracle_m=read(oracle/'manifest.json')
    if (oracle_m['reference_sha256']!=study['reference_sha256'] or oracle_m['reference_rows']!=20000
            or oracle_m['final_queries_evaluated'] or digest(oracle/'calibration_truth.json')!=oracle_m['sha256']['calibration']):raise ValueError('Wrong calibration truth identity')
    truth=read(oracle/'calibration_truth.json')
    if truth['role']!='calibration' or truth['workload_sha256']!=digest(cal_path) or truth['reference_sha256']!=study['reference_sha256']:raise ValueError('Wrong calibration labels')
    baseline=read(ROOT/'configs/evaluation/reliability_unseen_v1/operating_rule.json')
    bundle=ROOT/'runs/serving/consensus_v1';verify_bundle(bundle)
    sources=(*SOURCES,*(str((DIRECTORY/n).relative_to(ROOT)) for n in ('manifest.json','study.json','queries.json')))
    inputs=(OLD/'plan.json',OLD/'seal.json',OLD/'calibration_synthetic.json',OLD/'selection_details.json',oracle/'manifest.json',oracle/'calibration_truth.json')
    plan=dict(scope=study['role'],source_revision=revision,source_hashes={n:digest(ROOT/n) for n in sources},
              old_calibration_input_hashes={str(p.relative_to(ROOT)):digest(p) for p in inputs},
              serving_manifest_sha256=digest(bundle/'manifest.json'),final_queries_evaluated=False,
              runtime=dict(python=sys.version,platform=platform.platform(),packages={n:metadata.version(n) for n in ('torch','numpy','pandas')}))
    write(ATTEMPT,dict(status='started_do_not_repeat',source_revision=revision));OUT.mkdir(mode=0o700)
    write(OUT/'plan.json',plan);write(OUT/'baseline_rule.json',baseline)
    selection,selection_details=select(cal_queries,cal['features'],cal['auxiliary'],cal['value_features'],truth['labels'],study,baseline,details,role='calibration')
    candidate,control,diagnostic=fit_selected(cal_queries,cal['features'],cal['auxiliary'],cal['value_features'],truth['labels'],study,baseline,selection['selected_basis'])
    write(OUT/'selection.json',selection);write(OUT/'selection_details.json',selection_details)
    write(OUT/'parameters.json',dict(candidate=candidate,coverage_control=control,fit_diagnostics=diagnostic))
    verify_bindings(plan)
    write(OUT/'selection_seal.json',dict(fresh_features_collected=False,sha256={n:digest(OUT/n) for n in SELECTION_FILES}))
    print('Corrected selection frozen:',selection['selected_basis'],'quota',selection['quota'],'of',selection['defined_means'],'defined MEAN examples.',flush=True)
    with tempfile.TemporaryDirectory(prefix='guardtel-mean-design-') as scratch,(OUT/'worker.log').open('x') as log:
        env=dict(os.environ);env.pop('PYTHONPATH',None);env.pop('PYTHONHOME',None)
        env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',MPLCONFIGDIR=str(Path(scratch)/'mpl'))
        subprocess.run([sys.executable,'-B',str(ROOT/'scripts/collect_mean_design.py'),'--out',str(OUT)],cwd=scratch,env=env,
                       stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
    (OUT/'worker.log').chmod(0o600)
    write(OUT/'decision_seal.json',dict(raw_reference_opened=False,sha256={n:digest(OUT/n) for n in DECISION_FILES}))
    payload=read_sealed(OUT,queries,study,baseline);verify_bindings(plan)
    from guardtel.offline_oracle import read_reference,labels
    rows,identity=read_reference(REFERENCE)
    if len(rows)!=20000 or identity!=study['reference_sha256']:raise ValueError('Wrong fresh reference')
    new_truth=labels(rows,queries);write(OUT/'mean_truth.json',dict(role=study['role'],labels=new_truth,reference_sha256=identity))
    summary=dict(evaluate(queries,payload,new_truth),selection=selection,parameters=read(OUT/'parameters.json'),
                 source_revision=revision,source_hashes=plan['source_hashes'],runtime=plan['runtime'],
                 selection_seal_sha256=digest(OUT/'selection_seal.json'),decision_seal_sha256=digest(OUT/'decision_seal.json'),
                 calibration_design_fixed=True,final_queries_evaluated=False,api_promoted=False,privacy_guarantee_claimed=False)
    write(OUT/'comparison.json',summary);verify_bindings(plan);read_sealed(OUT,queries,study,baseline)
    write(OUT/'completed.json',dict(status='completed_development_do_not_repeat',final_queries_evaluated=False))
    write(OUT/'seal.json',dict(sha256={p.name:digest(p) for p in OUT.iterdir() if p.is_file()}))
    PUBLIC.mkdir(parents=True)
    with REPORT.open('x') as stream:stream.write(render(summary))
    _write(PUBLIC/'summary.json',dict(summary,run_seal_sha256=digest(OUT/'seal.json'),outputs={str(REPORT.relative_to(ROOT)):digest(REPORT)}))
    print('MEAN calibration repair and fresh-query check completed once.',flush=True)


if __name__=='__main__':argparse.ArgumentParser(description=__doc__).parse_args();run()
