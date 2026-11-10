"""Calibrate a fixed MEAN model's cutoff on separate queries, then test once."""
import argparse
import hashlib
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
from guardtel.cutoff_workload import DIRECTORY,ROLES,load
from guardtel.cutoff_policy import freeze,new_rule_from_scores
from guardtel.mean_policy import risk
from guardtel.value_protocol import indexed
from guardtel.serving_artifacts import verify_bundle,UPSTREAM_COMMIT

OUT=ROOT/'runs/guardtel_calibration/mean_cutoff_v1';ATTEMPT=OUT.with_suffix('.attempt.json')
PUBLIC=ROOT/'docs/results/mean_cutoff_v1';REPORT=ROOT/'docs/MEAN_CUTOFF_TRANSFER_RESULTS.md'
REFERENCE=ROOT/'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'
MODEL_FILES=('plan.json','fixed_rule.json')
CUTOFF_FILES=('model_seal.json','cutoff_calibration_synthetic.json','cutoff_calibration_worker.log','parameters.json','calibration_decisions.json')
DECISION_FILES=('cutoff_seal.json','cutoff_test_synthetic.json','cutoff_test_worker.log')
SOURCES=('docs/MEAN_CUTOFF_TRANSFER_PROTOCOL.md','scripts/build_cutoff_workload.py','scripts/collect_cutoff_features.py',
 'scripts/run_cutoff_transfer.py','src/guardtel/cutoff_workload.py','src/guardtel/cutoff_policy.py',
 'src/guardtel/mean_workload.py','src/guardtel/mean_policy.py','src/guardtel/mean_calibration.py',
 'src/guardtel/value_workload.py','src/guardtel/value_score.py','src/guardtel/value_features.py','src/guardtel/value_protocol.py',
 'src/guardtel/value_fit.py','src/guardtel/reliability_score.py','src/guardtel/gate_features.py','src/guardtel/gating.py',
 'src/guardtel/query_spec.py','src/guardtel/saved_zero_consensus.py','src/guardtel/zero_support_gate.py',
 'src/guardtel/calibration.py','src/guardtel/calibration_workload.py','src/guardtel/generator.py',
 'src/guardtel/serving_artifacts.py','src/guardtel/offline_oracle.py','scripts/collect_value_features.py',
 'configs/inference/team_model.json','docs/datasets/nf_unsw_nb15_v2_profile.json')


def read(p):return json.loads(Path(p).read_text())
def write(p,value):_write(p,value);Path(p).chmod(0o600)
def model_sha(rule):return hashlib.sha256(json.dumps(rule['model'],sort_keys=True,separators=(',',':')).encode()).hexdigest()
def require_unattempted():
    if any(p.exists() for p in (OUT,ATTEMPT,PUBLIC,REPORT)):raise FileExistsError('Preserve separate cutoff/test attempt')


def verify_bindings(plan):
    for name,sha in plan['source_hashes'].items():
        if digest(ROOT/name)!=sha:raise ValueError('Separate cutoff frozen source drift: '+name)
    if digest(ROOT/'docs/results/mean_design_v1/summary.json')!=plan['source_candidate_summary_sha256']:
        raise ValueError('Original combined-model provenance drift')
    if digest(ROOT/'runs/serving/consensus_v1/manifest.json')!=plan['serving_manifest_sha256']:raise ValueError('Serving identity drift')


def validate_features(payload,qs,study,role,old_rule,new_rule=None):
    fields={'role','reference_rows','inference_seeds','rows_per_seed','workload_sha256','raw_truth_reads_denied',
            'features','auxiliary','value_features','scores'}
    if role=='cutoff_test':fields.add('frozen')
    if (set(payload)!=fields or payload['role']!=role or payload['reference_rows']!=20000
            or payload['rows_per_seed']!=4096 or payload['inference_seeds']!=study['inference_seeds'][role]
            or payload['workload_sha256']!=digest(DIRECTORY/(role+'.json')) or payload['raw_truth_reads_denied'] is not True
            or any(p['sample_rows']!=20480 or p['replicates']!=5 for p in payload['features'])):
        raise ValueError('Wrong separate cutoff/test feature scope')
    f,a,v=indexed(qs,payload['features'],payload['auxiliary'],payload['value_features'])
    expected={q['id']:risk(q,f[q['id']],a[q['id']],v[q['id']],old_rule) for q in qs}
    if payload['scores']!=expected:raise ValueError('Fixed-model score drift')
    if role=='cutoff_test':
        if new_rule is None:raise ValueError('Test requires a frozen cutoff')
        if payload['frozen']!=freeze(qs,payload['features'],payload['auxiliary'],payload['value_features'],old_rule,new_rule):
            raise ValueError('Frozen test decisions drift')
    return payload


def verify_seal(out,filename,names,flag):
    seal=read(out/filename)
    if seal[flag] is not False or set(seal['sha256'])!=set(names):raise ValueError('Incomplete separate-cutoff seal')
    for n,sha in seal['sha256'].items():
        if digest(out/n)!=sha:raise ValueError('Separate-cutoff seal drift: '+n)


def read_sealed(out,queries,study,old_rule):
    verify_seal(out,'model_seal.json',MODEL_FILES,'calibration_features_collected')
    verify_seal(out,'cutoff_seal.json',CUTOFF_FILES,'test_features_collected')
    verify_seal(out,'decision_seal.json',DECISION_FILES,'raw_reference_opened')
    params=read(out/'parameters.json')
    if model_sha(old_rule)!=params['fixed_model_sha256'] or old_rule['model']!=params['new_rule']['model']:
        raise ValueError('The combined score model changed')
    payload=read(out/'cutoff_test_synthetic.json')
    return validate_features(payload,queries['cutoff_test'],study,'cutoff_test',old_rule,params['new_rule'])


def evaluate(qs,payload,decisions,truth):
    n=decisions['defined_estimates'];result={}
    for name,ids in decisions['fixed_sets'].items():
        m=metrics(qs,payload['features'],truth,ids,20000)
        m['coverage_among_defined_estimates']=len(ids)/n if n else None;result[name]=m
    rank=decisions['identical_ranking_control']
    if rank['old_score_top_ids']!=rank['new_score_top_ids']:raise ValueError('Cutoff-only experiment changed ranking')
    return dict(defined_estimates=n,operating_points=result,identical_matched_ranking_verified=True)


def worker(role):
    with tempfile.TemporaryDirectory(prefix='guardtel-cutoff-transfer-') as scratch,(OUT/(role+'_worker.log')).open('x') as log:
        env=dict(os.environ);env.pop('PYTHONPATH',None);env.pop('PYTHONHOME',None)
        env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',MPLCONFIGDIR=str(Path(scratch)/'mpl'))
        subprocess.run([sys.executable,'-B',str(ROOT/'scripts/collect_cutoff_features.py'),'--out',str(OUT),'--role',role],
                       cwd=scratch,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
    (OUT/(role+'_worker.log')).chmod(0o600)


def render(s):
    def pct(v):return 'undefined' if v is None else f'{100*v:.1f}%'
    cut=s['new_rule']['cutoff'];test=s['roles']['cutoff_test']['operating_points']
    old,new=test['old_cutoff'],test['new_cutoff']
    lines=['# Separate MEAN cutoff calibration: results','',
           '**The combined score model is unchanged. Only the cutoff was recalibrated on separate query identities.**','',
           f"The new cutoff uses **{cut['defined_estimates']} defined estimates** from360 calibration questions, versus the old cutoff's30. It accepts{cut['calibration_accepted']} and rejects{cut['calibration_rejected']} calibration estimates using a strict boundary. No error labels chose that quantile.",'',
           '## Untouched test operating points','',
           '| Rule | Answers /180 | Overall coverage | Defined coverage | Serious | Error rate | Within tolerance | MEAN MAE (ms) |',
           '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for name,m in test.items():
        lines.append(f"| {name} | {m['answered']}/180 | {pct(m['coverage'])} | {pct(m['coverage_among_defined_estimates'])} | {m['serious_answered']} | {pct(m['serious_error_rate'])} | {m['answered']-m['serious_answered']} | {m['mae_by_aggregate']['mean']} |")
    lines+=['',f"Useful answers (within tolerance) change from **{old['answered']-old['serious_answered']} to{new['answered']-new['serious_answered']}**, while serious errors change from **{old['serious_answered']} to{new['serious_answered']}**. These are different operating points; increased coverage is not an automatic accuracy improvement.",'',
            '## Calibration diagnostics, after the cutoff freeze','',
            '| Rule | Answers /360 | Defined coverage | Serious | Rate | Within tolerance |',
            '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name,m in s['roles']['cutoff_calibration']['operating_points'].items():
        lines.append(f"| {name} | {m['answered']}/360 | {pct(m['coverage_among_defined_estimates'])} | {m['serious_answered']} | {pct(m['serious_error_rate'])} | {m['answered']-m['serious_answered']} |")
    lines+=['','## Isolation and interpretation','',
            'The score coefficients, scaling, features and point estimates are exactly the previously selected combined model. No model or generator was fitted. Old and new score rankings at identical quotas are exactly identical, as required: this experiment changes the operating cutoff, not the ranking algorithm. No matched-ranking accuracy gain is claimed.','',
            'The new calibration and test pools share a declared arity/category-regime mix and were randomly split from common public candidate pools. Neither pool was filtered by synthetic support or truth. They exclude all1,004 prior canonical identities. Larger public categorical grids and power-of-two thresholds avoid pool exhaustion; overlapping predicates and shared records still create correlations. This new mix does not reproduce the old test distribution or represent every real query workload.','',
            'Fresh features were collected from independent fixed sampling seeds for the two roles, using the same nonprivate seed42 checkpoint and saved seed43/44 outputs. The20k reference was also the model-training data. This is separate-query development on the same data/model, not a new final, independent-record holdout, formal risk/coverage guarantee or privacy claim.','',
            'The cutoff targets half the defined calibration estimates, rounded up; boundary ties abstain. Calibration success does not guarantee the same conditional test coverage. No error budget was promised. Serious error remains absolute error/max(abs(truth),1)>0.5, with answered undefined truth counted as serious. Undefined estimates always abstain; MAE uses each rule’s answered subset with defined truth. Report the coverage/error tradeoff, not an unqualified improvement.','',
            '## Seals and stopping','',
            f"Frozen source revision: `{s['source_revision']}`. Exact combined-model identity: `{s['fixed_model_sha256']}`. Cutoff seal: `{s['cutoff_seal_sha256']}`. Pre-truth decision seal: `{s['decision_seal_sha256']}`.",'',
            'Both public pools and fixed model were committed before new features. A model seal preceded calibration generation; the cutoff and calibration decisions were sealed before test generation; all test decisions were sealed before reference access. Labels for each pool were computed once afterward and never selected the cutoff. Private per-query files remain ignored and0600; existing attempts/outputs reject repeats.','',
            'No API promotion, resource benchmarking, archive replacement, remote mutation or scored final execution occurred. COUNT/SUM, both API defaults and all old scientific outputs remain unchanged. Preserve negative/mixed results without retuning this test.','',
            '[Protocol](MEAN_CUTOFF_TRANSFER_PROTOCOL.md). [Aggregate evidence](results/mean_cutoff_v1/summary.json).','']
    return '\n'.join(lines)


def run():
    require_unattempted()
    if subprocess.check_output(['git','status','--porcelain'],cwd=ROOT).strip():raise ValueError('Commit the cutoff study before execution')
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    if subprocess.check_output(['git','-C',str(ROOT/'external/PrvTel'),'rev-parse','HEAD'],text=True).strip()!=UPSTREAM_COMMIT:raise ValueError('Wrong pinned generator source')
    study,old_rule,queries,manifest=load(enforce_exclusions=True)
    origin=ROOT/'docs/results/mean_design_v1/summary.json'
    if digest(origin)!=manifest['source_candidate_summary_sha256'] or old_rule!=read(origin)['parameters']['candidate']:
        raise ValueError('Combined model or old cutoff changed')
    profile=read(ROOT/'docs/datasets/nf_unsw_nb15_v2_profile.json')
    if profile['selected_sha256']!=study['reference_sha256'] or profile['sample_rows']!=20000:raise ValueError('Wrong reference scope')
    bundle=ROOT/'runs/serving/consensus_v1';verify_bundle(bundle)
    names=(*SOURCES,*(str((DIRECTORY/n).relative_to(ROOT)) for n in ('manifest.json','study.json','fixed_rule.json',*(r+'.json' for r in ROLES))))
    plan=dict(source_revision=revision,scope=study['scope'],source_hashes={n:digest(ROOT/n) for n in names},
              source_candidate_summary_sha256=digest(origin),fixed_model_sha256=model_sha(old_rule),
              serving_manifest_sha256=digest(bundle/'manifest.json'),final_queries_evaluated=False,
              runtime=dict(python=sys.version,platform=platform.platform(),packages={n:metadata.version(n) for n in ('torch','numpy','pandas')}))
    write(ATTEMPT,dict(status='started_do_not_repeat',source_revision=revision));OUT.mkdir(mode=0o700)
    write(OUT/'plan.json',plan);write(OUT/'fixed_rule.json',old_rule)
    write(OUT/'model_seal.json',dict(calibration_features_collected=False,sha256={n:digest(OUT/n) for n in MODEL_FILES}))
    print('Collecting separate cutoff calibration scores; fixed model, no label access.',flush=True)
    worker('cutoff_calibration');cal=read(OUT/'cutoff_calibration_synthetic.json')
    validate_features(cal,queries['cutoff_calibration'],study,'cutoff_calibration',old_rule)
    defined=sum(s is not None for s in cal['scores'].values())
    if defined<=old_rule['cutoff']['defined_estimates']:
        write(OUT/'insufficient.json',dict(defined_estimates=defined,test_not_opened=True))
        raise ValueError('Separate calibration did not provide a larger defined sample; test stays closed')
    new_rule=new_rule_from_scores(old_rule,cal['scores'])
    if model_sha(old_rule)!=model_sha(new_rule):raise ValueError('Cutoff calibration altered model')
    write(OUT/'parameters.json',dict(new_rule=new_rule,fixed_model_sha256=model_sha(old_rule)))
    cal_decisions=freeze(queries['cutoff_calibration'],cal['features'],cal['auxiliary'],cal['value_features'],old_rule,new_rule)
    write(OUT/'calibration_decisions.json',cal_decisions);verify_bindings(plan)
    write(OUT/'cutoff_seal.json',dict(test_features_collected=False,sha256={n:digest(OUT/n) for n in CUTOFF_FILES}))
    print('New cutoff frozen from',defined,'defined calibration estimates; collecting untouched test features.',flush=True)
    worker('cutoff_test')
    write(OUT/'decision_seal.json',dict(raw_reference_opened=False,sha256={n:digest(OUT/n) for n in DECISION_FILES}))
    test=read_sealed(OUT,queries,study,old_rule);verify_bindings(plan)
    from guardtel.offline_oracle import read_reference,labels
    rows,identity=read_reference(REFERENCE)
    if len(rows)!=20000 or identity!=study['reference_sha256']:raise ValueError('Wrong reference identity')
    roles={}
    for role,payload,decisions in (('cutoff_calibration',cal,cal_decisions),('cutoff_test',test,test['frozen'])):
        truth=labels(rows,queries[role]);write(OUT/(role+'_truth.json'),dict(role=role,reference_sha256=identity,labels=truth))
        roles[role]=evaluate(queries[role],payload,decisions,truth)
    summary=dict(roles=roles,new_rule=new_rule,old_cutoff=old_rule['cutoff'],fixed_model_sha256=model_sha(old_rule),
                 model_unchanged=True,cutoff_uses_labels=False,source_revision=revision,source_hashes=plan['source_hashes'],runtime=plan['runtime'],
                 cutoff_seal_sha256=digest(OUT/'cutoff_seal.json'),decision_seal_sha256=digest(OUT/'decision_seal.json'),
                 final_queries_evaluated=False,api_promoted=False,privacy_guarantee_claimed=False)
    write(OUT/'comparison.json',summary);verify_bindings(plan);read_sealed(OUT,queries,study,old_rule)
    write(OUT/'completed.json',dict(status='completed_development_do_not_repeat',final_queries_evaluated=False))
    write(OUT/'seal.json',dict(sha256={p.name:digest(p) for p in OUT.iterdir() if p.is_file()}))
    PUBLIC.mkdir(parents=True)
    with REPORT.open('x') as stream:stream.write(render(summary))
    _write(PUBLIC/'summary.json',dict(summary,run_seal_sha256=digest(OUT/'seal.json'),outputs={str(REPORT.relative_to(ROOT)):digest(REPORT)}))
    print('Separate cutoff calibration/test completed once; no final or API changes.',flush=True)


if __name__=='__main__':argparse.ArgumentParser(description=__doc__).parse_args();run()
