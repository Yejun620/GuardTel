"""Export aggregate development results/figures from one sealed run; no scoring."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel import calibration_workload as workload


def percentage(value):return '—' if value is None else f'{100*value:.1f}%'


def export(run,out,report_path):
    run=Path(run).resolve();out=Path(out).resolve();report_path=Path(report_path).resolve()
    seal=json.loads((run/'seal.json').read_text())
    for name,sha in seal['sha256'].items():
        if workload.digest(run/name)!=sha:raise ValueError('Run artifact drift: '+name)
    plan=json.loads((run/'plan.json').read_text());report=json.loads((run/'validation_report.json').read_text())
    for name,sha in plan['code_hashes'].items():
        if workload.digest(ROOT/name)!=sha:raise ValueError('Recorded implementation/workload drift: '+name)
    if report['final_queries_evaluated'] or report['validation_reselection'] or report['privacy_guarantee_claimed']:
        raise ValueError('Unexpected evaluation scope')
    if out.exists() or report_path.exists():raise FileExistsError('Preserve previous report exports')
    out.mkdir(parents=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    colors=dict(support_only='#087e8b',variance_only='#d97706',combined='#235789')
    fig,axes=plt.subplots(1,2,figsize=(12,5))
    for name,color in colors.items():
        rows=[r for r in report['matched_coverage'] if r['name']==name and r['metrics']['serious_error_rate'] is not None]
        axes[0].plot([100*r['metrics']['coverage'] for r in rows],[100*r['metrics']['serious_error_rate'] for r in rows],marker='o',label=name,color=color)
        rows=[r for k,r in report['fixed_policies'].items() if k.startswith(name+';') and r and r['metrics']['serious_error_rate'] is not None]
        axes[1].scatter([100*r['metrics']['coverage'] for r in rows],[100*r['metrics']['serious_error_rate'] for r in rows],label=name,color=color,s=35)
    baseline=report['answer_all']
    for ax in axes:
        if baseline['serious_error_rate'] is not None:
            ax.scatter([100*baseline['coverage']],[100*baseline['serious_error_rate']],marker='*',s=130,color='#334155',label='answer_all')
        ax.set_xlabel('Answered / all validation queries (%)');ax.set_ylabel('Serious errors / answered queries (%)')
        ax.set_xlim(0,102);ax.set_ylim(0,102);ax.grid(alpha=.2);ax.legend(fontsize=8)
    axes[0].set_title('Equal batch quotas; feature ranking only')
    axes[1].set_title('Calibration-fitted thresholds; achieved coverage')
    fig.suptitle(f'GuardTel development-validation: {report["backend"]} backend')
    fig.text(.5,.01,'One seed42 model, 180 validation queries; no confidence intervals or final evaluation. Quotas are offline comparisons.',ha='center',fontsize=9)
    fig.tight_layout(rect=[0,.06,1,.94])
    for suffix in ('png','svg'):fig.savefig(out/f'coverage_error.{suffix}',dpi=180)
    plt.close(fig)
    lines=['# GuardTel development gate comparison','',
           '**Development-validation only. The original96 final queries remain unscored.**','',
           f"Backend: `{report['backend']}`; fresh VAE inference: `{report['fresh_vae_inference']}`.",
           f"Model artifact: `{report['model_artifact_version']}`; training seeds represented: `{report['model_training_seeds']}`.",
           'The public workload has180 calibration and180 validation queries on disjoint predicate-field families. Exact identities exclude the original8 development and96 final definitions. The reference pilot checksum matches the original20k selected archive.',
           'Thresholds use calibration labels only. Validation uses five separate fresh sampling seeds,4096 rows each, on the same fixed retained model. Same-model sampling variability does not establish model bias bounds or variability across training seeds.',
           'Serious error is stabilized relative error >.5 with floor1 in each aggregate’s units. An answered undefined truth is a failure. Zero-truth ordinary relative error is undefined; empty estimates reduce achieved coverage instead of being removed from the denominator. No-answers risk is undefined.','',
           '## Answer-all reference','',
           f"Achieved coverage: {percentage(baseline['coverage'])}; serious-error rate among answered: {percentage(baseline['serious_error_rate'])}.",
           f"Undefined model estimates: {baseline['undefined_estimate_queries']}/180. Undefined oracle truths: {baseline['undefined_truth_queries']}/180. Answered undefined truths: {baseline['answered_undefined_truth']}.",'',
           '## Fixed calibration policies on validation','',
           'Requested coverage constrains the calibration fit. Validation coverage may differ; infeasible calibration targets remain explicitly unavailable. Thresholds are never selected again from validation errors.','',
           '| Policy | Calibration target | Min batch support | Max relative SE | Validation coverage | Serious error / answered | Answered |',
           '| --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for key,value in report['fixed_policies'].items():
        name,target=key.split(';target=')
        if value:
            p=value['policy'];m=value['metrics']
            lines.append(f"| {name} | {percentage(float(target))} | {p['min_support']} | {p['max_relative_se'] if p['max_relative_se'] is not None else 'unbounded'} | {percentage(m['coverage'])} | {percentage(m['serious_error_rate'])} | {m['answered']}/180 |")
        else:lines.append(f'| {name} | {percentage(float(target))} | — | — | unavailable | — | — |')
    lines+=['','## Matched batch-coverage comparison','',
            'Each method ranks the same answerable query pool using features only and answers the same fixed quota. This is an offline batch comparison, not a deployable per-query threshold gate. Query-ID tie breaks are public and deterministic; validation truths do not rank/select queries. Requested quotas above the answerable pool are capped and flagged.','',
            '| Requested coverage | Method | Achieved coverage | Serious error / answered | Answered | Quota limited |',
            '| --- | --- | ---: | ---: | ---: | --- |']
    for row in report['matched_coverage']:
        m=row['metrics'];lines.append(f"| {percentage(row['target_coverage'])} | {row['name']} | {percentage(m['coverage'])} | {percentage(m['serious_error_rate'])} | {m['answered']}/180 | {row['quota_limited']} |")
    relative=out.relative_to(ROOT/'docs')
    lines+=['',f'![Coverage and serious-error curves]({relative}/coverage_error.png)','',
            '## Boundaries and reproducibility','',
            '- Only the supplied nonprivate seed42 checkpoint is represented. No model retraining, native-DP fix, full PrvTel reproduction or final-performance result is claimed.',
            '- Synthetic support and sampling uncertainty can miss systematic model bias. Low estimated variance is not proof of accuracy; raw truths/support are forbidden serving inputs.',
            '- Feature collection runs in a separate Python process with raw/truth read guards. These checks are not an OS sandbox or end-to-end DP guarantee. Gate parameters contain thresholds and public metadata, not raw labels.',
            '- The original pilot is an archive-retention reference, not an independent chronological test set. Query-family separation does not make all query outcomes independent.',
            '- The downloaded source, raw labels, generated records/features and per-query errors remain under ignored data/runs. The public export contains aggregate metrics, thresholds, plots and provenance hashes only.',
            '- Fresh macOS CPU inference is exercised in this development run if marked fresh above. The separate temporary runtime preserves the existing research environment. This does not certify other platforms.',
            '- Validation has now been inspected as development evidence. Additional changes must be labeled as further development; keep the original96-query final untouched until an explicit freeze.',
            '', 'Code/protocol: [GATE_CALIBRATION_PROTOCOL.md](GATE_CALIBRATION_PROTOCOL.md).',
            f"Aggregate metrics and hashes: `{out.relative_to(ROOT)}/summary.json`.",'']
    report_path.write_text('\n'.join(lines))
    summary=dict(report,source_hashes={name:workload.digest(run/name) for name in ('plan.json','seal.json','fitted.json','validation_report.json','gate_parameters.json')},
                 exporter_sha256=workload.digest(__file__),outputs={str(p.relative_to(ROOT)):workload.digest(p) for p in [*out.iterdir(),report_path]})
    workload.write_new(out/'summary.json',summary)
    print('Exported development-only gate report:',report_path)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--report',type=Path,required=True)
    a=p.parse_args();export(a.run,a.out,a.report)
