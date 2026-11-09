"""One frozen unused-family development check; truth follows sealed decisions."""
import argparse
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from guardtel.calibration import metrics
from guardtel.calibration_workload import digest,write_new
from guardtel.unseen_workload import DIRECTORY,load,build,excluded_catalogues,family
from guardtel.unseen_protocol import validate_payload
from guardtel.serving_artifacts import verify_bundle,UPSTREAM_COMMIT

OUT=ROOT/'runs/guardtel_calibration/reliability_unseen_v1'
ATTEMPT=OUT.with_suffix('.attempt.json')
PUBLIC=ROOT/'docs/results/reliability_unseen_v1'
REPORT=ROOT/'docs/RELIABILITY_UNSEEN_RESULTS.md'
REFERENCE=ROOT/'data/processed/nf_unsw_nb15_v2/pilot_selected.csv'
SOURCE_NAMES=('docs/RELIABILITY_UNSEEN_PROTOCOL.md','scripts/build_unseen_workload.py',
              'scripts/collect_unseen_features.py','scripts/run_unseen_development.py',
              'src/guardtel/unseen_workload.py','src/guardtel/unseen_protocol.py',
              'src/guardtel/reliability_score.py','src/guardtel/query_spec.py',
              'src/guardtel/calibration.py','src/guardtel/calibration_workload.py',
              'src/guardtel/gate_features.py','src/guardtel/gating.py',
              'src/guardtel/saved_zero_consensus.py','src/guardtel/zero_support_gate.py',
              'src/guardtel/generator.py','src/guardtel/serving_artifacts.py',
              'src/guardtel/offline_oracle.py','configs/inference/team_model.json',
              'docs/datasets/nf_unsw_nb15_v2_profile.json')


def read(path):return json.loads(Path(path).read_text())


def require_unattempted():
    if any(p.exists() for p in (OUT,ATTEMPT,PUBLIC,REPORT)):
        raise FileExistsError('Preserve the one unused-family development attempt')


def verify_sources(plan):
    for name,sha in plan['source_hashes'].items():
        if digest(ROOT/name)!=sha:raise ValueError('Frozen source/input drift: '+name)
    if digest(ROOT/'runs/serving/consensus_v1/manifest.json')!=plan['serving_manifest_sha256']:
        raise ValueError('Serving manifest drift')
    if digest(ROOT/'docs/results/reliability_score_v1/summary.json')!=plan['original_score_summary_sha256']:
        raise ValueError('Original fitted-score evidence drift')


def read_sealed(out,queries,rule,study,workload_sha):
    seal=read(out/'decision_seal.json')
    if seal['raw_reference_opened'] is not False or set(seal['sha256'])!={'plan.json','synthetic.json','worker.log'}:
        raise ValueError('Complete pre-reference decision seal required')
    for name,sha in seal['sha256'].items():
        if digest(out/name)!=sha:raise ValueError('Pre-reference decision drift: '+name)
    payload=read(out/'synthetic.json')
    validate_payload(payload,queries,rule,study,workload_sha)
    return payload


def evaluate(queries,payload,truth):
    features=payload['features'];frozen=payload['frozen']
    def score(qs,ids):
        keys={q['id'] for q in qs}
        return metrics(qs,[f for f in features if f['query_id'] in keys],
                       [t for t in truth if t['query_id'] in keys],set(ids)&keys,20000)
    fixed={name:score(queries,ids) for name,ids in frozen['answer_sets'].items()}
    matched={name:score(queries,ids) for name,ids in frozen['matched'].items() if name in ('candidate','consensus')}
    for m in matched.values():
        if any(m['strata'][fn]['answered']!=count for fn,count in frozen['matched']['quotas'].items()):
            raise ValueError('Matched coverage/composition drift')
    candidate,baseline=fixed['candidate'],fixed['consensus']
    observed=(candidate['coverage']>=.5 and candidate['coverage']>=baseline['coverage']
              and candidate['serious_error_rate'] is not None and baseline['serious_error_rate'] is not None
              and candidate['serious_error_rate']<baseline['serious_error_rate'])
    families={'+'.join(fields):{name:score([q for q in queries if family(q)==fields],ids)
                               for name,ids in frozen['answer_sets'].items()}
              for fields in sorted({family(q) for q in queries})}
    return dict(fixed_operating_points=fixed,matched_coverage=dict(metrics=matched,
                quotas=frozen['matched']['quotas'],boundary_ties=frozen['matched']['ties']),
                family_results=families,observed_primary_success_criterion_met=observed)


def pct(value):return 'undefined' if value is None else f'{100*value:.1f}%'


def render(s):
    fixed=s['fixed_operating_points'];candidate=fixed['candidate'];base=fixed['consensus']
    lines=['# Frozen reliability rule: unused development families','',
           '**New-family development check only. The completed96-query final was not evaluated or retuned.**','',
           'The existing aggregate-specific score and per-query thresholds were frozen without fitting or threshold adjustment. The180 new public queries use three field combinations absent from all earlier catalogues. All features, scores and answer sets were sealed before raw-reference access.','',
           '## Primary: fixed per-query operating rules','',
           '| Rule | Answers /180 | Coverage | Serious | Serious-error rate | Within tolerance |',
           '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name,m in fixed.items():
        lines.append(f"| {name} | {m['answered']}/180 | {pct(m['coverage'])} | {m['serious_answered']} | {pct(m['serious_error_rate'])} | {m['answered']-m['serious_answered']} |")
    lines+=['',f"Prespecified descriptive success criterion met: **{s['observed_primary_success_criterion_met']}**. It requires>=50% coverage, at least consensus coverage, and strictly lower answered serious-error rate. This is not a significance test. Candidate/consensus coverages are{pct(candidate['coverage'])}/{pct(base['coverage'])}; different operating points must not be described as matched coverage.",'',
            '## Native error and aggregate behavior','',
            '| Aggregate | Consensus answers | Candidate answers | Consensus serious | Candidate serious | Consensus MAE | Candidate MAE |',
            '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for fn in ('count','sum','mean'):
        b,c=base['strata'][fn],candidate['strata'][fn]
        lines.append(f"| {fn} | {b['answered']} | {c['answered']} | {b['serious']} | {c['serious']} | {base['mae_by_aggregate'][fn]} | {candidate['mae_by_aggregate'][fn]} |")
    lines+=['','MAE units are flows, bytes and milliseconds respectively. Native errors are separate and use each rule’s answered set, so differing coverage/composition also matters within each aggregate. Serious error is absolute error/max(abs(truth),1)>0.5; answered undefined truth is serious. Undefined estimates always abstain.','',
            '## Secondary: exact coverage/composition diagnostic','',
            '| Rule/ranking | Answers | Serious | Rate | Within tolerance |',
            '| --- | ---: | ---: | ---: | ---: |']
    for name,m in s['matched_coverage']['metrics'].items():
        lines.append(f"| {name} | {m['answered']} | {m['serious_answered']} | {pct(m['serious_error_rate'])} | {m['answered']-m['serious_answered']} |")
    lines+=['','The frozen score ranks primary-defined estimates at exactly the consensus per-aggregate quotas. This batch diagnostic was sealed before labels and is separate from the main per-query rule; it is not selected as a replacement policy.','',
            '```json',json.dumps(dict(quotas=s['matched_coverage']['quotas'],boundary_ties=s['matched_coverage']['boundary_ties']),indent=2),'```','',
            '## Family breakdown for the fixed operating rule','',
            '| Family | Queries | Consensus answers | Candidate answers | Consensus serious | Candidate serious |',
            '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name,rows in s['family_results'].items():
        b,c=rows['consensus'],rows['candidate']
        lines.append(f"| {name} | {c['total_queries']} | {b['answered']} | {c['answered']} | {b['serious_answered']} | {c['serious_answered']} |")
    lines+=['','## Scope, limitations and stopping','',
            'The new catalogue has60 COUNT,60 SUM and60 MEAN queries;60 queries have arity2 and120 arity3. Each family contains ten selective and ten range conjunctions, each shared across the three aggregates. These are correlated queries, not180 independent trials. Only three previously unused combinations remain, so these results do not cover the old workload mix.','',
            'The same20k reference records were used to train the primary model. This is family transfer within the same data/model, not an independent-record holdout or a new final. Feature/design choices came from earlier development; the new identities were constructed from public constants only and all family exclusions were fixed before new inference or truth.','',
            'Five fresh4096-row batches use fixed new sampling seeds; they are not five trained models. Auxiliary seed43/44 CSVs are unchanged saved outputs from the same data/model family. No training, refitting, threshold search, probability calibration, formal risk bound, DP or broad generalization claim is made. Missing support in all outputs remains compatible with shared omissions.','',
            'The original final, current API, research report and verified submission remain unchanged. No API promotion or remote action occurred. Preserve this result whether positive, negative or mixed; no new candidate was selected after labels. The attempt marker and outputs forbid repeating this check.','',
            '## Provenance','',f"Frozen source revision: `{s['source_revision']}`. Decision seal SHA256: `{s['decision_seal_sha256']}`.",'',
            'The plan binds source/config/workload, old score identity, trusted serving bundle, intended reference identity, pinned upstream revision and runtime. A guarded worker denies raw, oracle, old experiment and final reads. Decisions are revalidated and sealed before opening the reference. Only then are new labels computed once by the offline controller. Private per-query artifacts stay ignored and0600; public exports contain aggregate evidence and hashes.','',
            'Recorded one-time command after the freeze commit:','',
            '```bash','/tmp/guardtel-calibration-runtime/bin/python -B scripts/run_unseen_development.py','```','',
            'Do not repeat this completed command. Read [summary.json](results/reliability_unseen_v1/summary.json) for all frozen aggregates, native errors and source hashes. [Protocol](RELIABILITY_UNSEEN_PROTOCOL.md).','']
    return '\n'.join(lines)


def run():
    require_unattempted()
    if subprocess.check_output(['git','status','--porcelain'],cwd=ROOT).strip():
        raise ValueError('Commit the complete development freeze before running')
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    upstream=subprocess.check_output(['git','-C',str(ROOT/'external/PrvTel'),'rev-parse','HEAD'],text=True).strip()
    if upstream!=UPSTREAM_COMMIT:raise ValueError('Wrong pinned upstream revision')
    study,rule,queries,manifest=load()
    excluded,hashes=excluded_catalogues()
    if queries!=build(excluded) or hashes!=manifest['exclusion_catalogues_sha256']:
        raise ValueError('New queries differ from the public exclusion-only construction')
    original=read(ROOT/'docs/results/reliability_score_v1/summary.json')
    if (rule['source_summary_sha256']!=digest(ROOT/'docs/results/reliability_score_v1/summary.json')
            or rule['model']!=original['models']['per_aggregate']
            or rule['thresholds']!=original['thresholds']['per_aggregate']):
        raise ValueError('Per-query model or thresholds were changed')
    if read(ROOT/'docs/datasets/nf_unsw_nb15_v2_profile.json')['selected_sha256']!=study['reference_sha256']:
        raise ValueError('Wrong intended reference identity')
    bundle=ROOT/'runs/serving/consensus_v1';verified=verify_bundle(bundle)
    names=(*SOURCE_NAMES,*(str((DIRECTORY/name).relative_to(ROOT)) for name in ('manifest.json','study.json','operating_rule.json','queries.json')))
    plan=dict(role='unseen_development',source_revision=revision,upstream_revision=upstream,
              source_hashes={name:digest(ROOT/name) for name in names},
              serving_manifest_sha256=digest(bundle/'manifest.json'),
              serving_artifact_version=verified['manifest']['artifact_version'],
              original_score_summary_sha256=rule['source_summary_sha256'],reference_sha256=study['reference_sha256'],
              exclusions_used_public_definitions_only=True,final_queries_evaluated=False,
              runtime=dict(python=sys.version,platform=platform.platform(),
                           packages={name:importlib.metadata.version(name) for name in ('torch','numpy','pandas')}))
    write_new(ATTEMPT,dict(status='started_do_not_repeat',source_revision=revision));ATTEMPT.chmod(0o600)
    OUT.mkdir(mode=0o700);write_new(OUT/'plan.json',plan)
    with tempfile.TemporaryDirectory(prefix='guardtel-unseen-worker-') as scratch, (OUT/'worker.log').open('x') as log:
        env=dict(os.environ);env.pop('PYTHONPATH',None);env.pop('PYTHONHOME',None)
        env.update(PYTHONDONTWRITEBYTECODE='1',PYTHONNOUSERSITE='1',MPLCONFIGDIR=str(Path(scratch)/'matplotlib'))
        subprocess.run([sys.executable,'-B',str(ROOT/'scripts/collect_unseen_features.py'),'--out',str(OUT)],
                       cwd=scratch,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)
    payload=read(OUT/'synthetic.json')
    validate_payload(payload,queries,rule,study,digest(DIRECTORY/'queries.json'))
    write_new(OUT/'decision_seal.json',dict(raw_reference_opened=False,
              sha256={name:digest(OUT/name) for name in ('plan.json','synthetic.json','worker.log')}))
    payload=read_sealed(OUT,queries,rule,study,digest(DIRECTORY/'queries.json'))
    verify_sources(plan)
    # This import and raw read deliberately occur only after the decision seal passes.
    from guardtel.offline_oracle import read_reference,labels
    rows,identity=read_reference(REFERENCE)
    if identity!=study['reference_sha256'] or len(rows)!=20000:raise ValueError('Wrong reference scope')
    truth=labels(rows,queries)
    write_new(OUT/'unseen_truth.json',dict(role='unseen_development',reference_rows=len(rows),
              reference_sha256=identity,workload_sha256=digest(DIRECTORY/'queries.json'),labels=truth))
    summary=dict(evaluate(queries,payload,truth),role='unseen_development',source_revision=revision,
                 decision_seal_sha256=digest(OUT/'decision_seal.json'),source_hashes=plan['source_hashes'],
                 workload_sha256=digest(DIRECTORY/'queries.json'),reference_sha256=identity,
                 frozen_operating_rule_sha256=digest(DIRECTORY/'operating_rule.json'),
                 raw_reference_opened_after_decision_seal=True,threshold_refitting=False,new_training=False,
                 new_primary_sampling=True,final_queries_evaluated=False,api_promoted=False,
                 privacy_guarantee_claimed=False,runtime=plan['runtime'])
    write_new(OUT/'comparison.json',summary)
    verify_sources(plan);read_sealed(OUT,queries,rule,study,digest(DIRECTORY/'queries.json'))
    write_new(OUT/'completed.json',dict(status='completed_development_do_not_repeat',
              final_queries_evaluated=False,comparison_sha256=digest(OUT/'comparison.json')))
    write_new(OUT/'seal.json',dict(sha256={p.name:digest(p) for p in OUT.iterdir() if p.is_file()}))
    for path in OUT.iterdir():path.chmod(0o600)
    PUBLIC.mkdir()
    with REPORT.open('x') as stream:stream.write(render(summary))
    write_new(PUBLIC/'summary.json',dict(summary,run_seal_sha256=digest(OUT/'seal.json'),
              outputs={str(REPORT.relative_to(ROOT)):digest(REPORT)}))
    print(json.dumps(summary['fixed_operating_points'],indent=2))


if __name__=='__main__':
    argparse.ArgumentParser(description=__doc__).parse_args();run()
