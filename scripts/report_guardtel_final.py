"""Export one sealed final's aggregate metrics/figures. Never score or fit queries."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.calibration_workload import digest, write_new

RUN = ROOT / 'runs/guardtel_final/consensus_96_v1'
OUT = ROOT / 'docs/results/guardtel_final_v1'
REPORT = ROOT / 'docs/GUARDTEL_FINAL_RESULTS.md'


def pct(value): return 'undefined' if value is None else f'{100*value:.1f}%'
def number(value): return 'undefined' if value is None else f'{value:.6g}'


def render(result, plan):
    c = result['candidate']; p = result['primary_zero_partition']
    lines = ['# GuardTel 96-query final: frozen retained configuration', '',
             '**The reserved96-query final has now been evaluated once. It is closed to reruns and retuning.**', '',
             'This is the branch-local nonprivate, single-primary-model retained-archive evaluation defined in [the final protocol](GUARDTEL_FINAL_PROTOCOL.md). The numerical model/gate components were fixed before scoring; the HTTP API remains development-only and still rejects final queries.', '',
             '| Fixed configuration | Answered /96 | Coverage | Serious /answered | Serious-error rate | Within tolerance |',
             '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name, m in [('Answer-all defined points', result['answer_all']), ('Frozen v1 combined', result['v1']),
                    ('Zero-support v2 diagnostic', result['zero_support_v2']), ('Chosen saved-output consensus', c)]:
        lines.append(f"| {name} | {m['answered']}/96 | {pct(m['coverage'])} | {m['serious_answered']}/{m['answered']} | {pct(m['serious_error_rate'])} | {m['answered']-m['serious_answered']} |")
    lines += ['', f"Candidate coverage >=50%: **{result['coverage_criterion_met']}**. Serious-error rate strictly below frozen v1: **{result['risk_criterion_met']}**. Both predeclared descriptive criteria met: **{result['joint_descriptive_criterion_met']}**.",
              'These are achieved coverage/risk points, not equal-coverage or equal-cost claims. No configuration is selected or promoted from this final result. Serious error retains absolute error/max(abs(truth),1) >0.5, or an answered undefined truth. Within tolerance does not imply exact. No-answer risk is undefined.', '',
              '## Error metrics and undefined answers', '',
              '| Configuration | COUNT MAE (flows) | SUM MAE (bytes) | MEAN MAE (ms) | COUNT MAE /20k | Mean relative error, nonzero truth |',
              '| --- | ---: | ---: | ---: | ---: | ---: |']
    for name, m in [('Answer-all', result['answer_all']), ('v1', result['v1']), ('v2', result['zero_support_v2']), ('Consensus', c)]:
        native = m['mae_by_aggregate']
        lines.append(f"| {name} | {number(native['count'])} | {number(native['sum'])} | {number(native['mean'])} | {number(m['normalized_count_mae'])} | {number(m['mean_relative_error_nonzero_truth'])} |")
    lines += ['', f"Undefined primary estimates: {c['undefined_estimate_queries']}/96. Undefined reference truths: {c['undefined_truth_queries']}/96. Candidate answers to undefined truths: {c['answered_undefined_truth']}. All96 queries remain in coverage denominators. MAE/relative errors above describe only answered queries with defined truth; answered undefined truths are counted in serious-error risk instead.",
              'Zero-truth ordinary relative error is undefined and is excluded only from that named metric, not from coverage or serious-error counts. Native absolute units are never pooled across aggregates.', '',
              '## Primary-zero failure partition', '',
              '| V1 accepted primary-zero group | Queries | Serious | Within tolerance | Exact correct zeros |',
              '| --- | ---: | ---: | ---: | ---: |']
    for key, name in [('total','All'), ('auxiliary_consensus','Both auxiliary outputs zero: retained'),
                      ('auxiliary_disagreement','Auxiliary match: abstained')]:
        row = p[key]; lines.append(f"| {name} | {row['queries']} | {row['serious']} | {row['within_tolerance']} | {row['exact_correct_zeros']} |")
    lines += ['', '## Aggregate, arity and reference-support strata', '',
              '| Stratum | All | V1 answered | V1 serious | Consensus answered | Consensus serious |',
              '| --- | ---: | ---: | ---: | ---: | ---: |']
    for key in ('count','sum','mean','arity1','arity2','arity3','support_0','support_1-9','support_10-99','support_100+'):
        if key not in c['strata']: continue
        b = result['v1']['strata'][key]; row = c['strata'][key]
        lines.append(f"| {key} | {row['total']} | {b['answered']} | {b['serious']} | {row['answered']} | {row['serious']} |")
    lines += ['', 'Reference support is offline reporting only, never a gate or ranking input.', '',
              '## Original calibration-selected fixed policies', '',
              'All policies retain their original thresholds. Unavailable targets were infeasible during calibration and were not refitted from final answers.', '',
              '| Policy and calibration target | Min batch support | Max relative SE | Final answered | Coverage | Serious-error rate |',
              '| --- | ---: | ---: | ---: | ---: | ---: |']
    for key, row in result['fixed_policies'].items():
        if row is None: lines.append(f'| {key} | — | — | unavailable | — | — |'); continue
        policy = row['policy']; m = row['metrics']
        lines.append(f"| {key} | {policy['min_support']} | {policy['max_relative_se'] if policy['max_relative_se'] is not None else 'unbounded'} | {m['answered']} | {pct(m['coverage'])} | {pct(m['serious_error_rate'])} |")
    lines += ['', '## Matched batch-quota baseline curves', '',
              'The three original feature rankings use the same defined-estimate pool and answer the same capped quota at each requested coverage. Ranking and public-ID ties were sealed before labels. These are offline batch comparisons, not new deployable per-query thresholds or a quota version of consensus.', '',
              '| Requested coverage | Ranking | Actual answered | Actual coverage | Serious-error rate | Quota capped |',
              '| --- | --- | ---: | ---: | ---: | --- |']
    for row in result['matched_coverage']:
        m = row['metrics']
        lines.append(f"| {pct(row['target_coverage'])} | {row['name']} | {m['answered']} | {pct(m['coverage'])} | {pct(m['serious_error_rate'])} | {row['quota_limited']} |")
    lines += ['', '![Final coverage/error curves](results/guardtel_final_v1/coverage_error.png)', '',
              '## Frozen provenance and limits', '',
              f"Bundle: `{result['bundle_artifact_version']}`. Primary training seed42; auxiliary training seeds43/44 use the same fixed saved20k synthetic outputs each. Primary fresh inference seeds: `{result['inference_seeds']}`,4096 rows each; pooled20,480 rows. No final training-seed choice, model retraining or auxiliary fresh inference occurred.",
              'This is one fixed primary model. A mean/SD across primary training seeds was not estimated, and the original broad multi-training-seed benchmark remains unfulfilled. The five inference seeds measure sampling dispersion on the same model, not variation across trained models.',
              'The reference is the original20k training archive. The held-out unit is query identity, not rows/time/dataset. Query outcomes can be correlated; no independent-trial confidence interval, external generalization, chronological benchmark, broad PrvTel reproduction, new DP mechanism or state-of-the-art claim is justified.',
              'The candidate uses40k extra saved synthetic records and1,170,534 CSV bytes beyond the primary model/features. The retained development bundle contains49 files/44,395,977 bytes; its Python environment and memory caches are additional. Comparisons do not isolate inference at equal retained storage or latency.',
              'Raw reference labels/support and per-query outputs remain in ignored runs. The feature process blocked raw/offline-truth reads, and every answer set was hash-sealed before the oracle computed final labels. Python guards are engineering checks, not an OS sandbox. The model, auxiliary outputs and exact-label calibration are nonprivate; no certified DP or accuracy guarantee is claimed.',
              'All previous development and retention-study runs/source bindings were preserved. The original query catalogue still carries its immutable creation-time `not_evaluated` annotation; [completion.json](results/guardtel_final_v1/completion.json) and this report now record the completed final. Do not regenerate or rewrite that old catalogue to change its annotation.',
              'This final is now closed. Further development cannot reuse these scored queries as an untouched final. The global attempt marker and tracked completion record reject another execution. Report export reads sealed aggregate results only and does not rerun queries, sample, train or fit.', '',
              f"Pre-scoring source revision: `{plan['source_revision']}`. Branch: `{plan['branch']}`.",
              'Frozen inputs/runtime/policies: [freeze.json](results/guardtel_final_v1/freeze.json). Aggregate metrics and output hashes: [summary.json](results/guardtel_final_v1/summary.json).', '']
    return '\n'.join(lines)


def export():
    if REPORT.exists() or (OUT / 'summary.json').exists(): raise FileExistsError('Preserve the original final export')
    if not (RUN / 'completed.json').exists(): raise ValueError('Only completed sealed results may be reported')
    seal = json.loads((RUN / 'seal.json').read_text())
    for name, sha in seal['sha256'].items():
        if digest(RUN / name) != sha: raise ValueError('Final run artifact drift: ' + name)
    complete = json.loads((OUT / 'completion.json').read_text())
    if complete['result_seal_sha256'] != digest(RUN / 'seal.json'): raise ValueError('Final completion seal mismatch')
    result = json.loads((RUN / 'results.json').read_text()); plan = json.loads((RUN / 'plan.json').read_text())
    if result['phase'] != 'final' or not result['final_queries_evaluated'] or result['threshold_refitting']:
        raise ValueError('Wrong stored final result scope')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for name, color, marker in [('support_only','#087e8b','o'),('variance_only','#d97706','s'),('combined','#235789','x')]:
        rows = [row for row in result['matched_coverage'] if row['name']==name and row['metrics']['serious_error_rate'] is not None]
        axes[0].plot([100*r['metrics']['coverage'] for r in rows], [100*r['metrics']['serious_error_rate'] for r in rows],
                     marker=marker, label=name, color=color, alpha=.8)
        rows = [row for key,row in result['fixed_policies'].items() if key.startswith(name+';') and row and row['metrics']['serious_error_rate'] is not None]
        axes[1].scatter([100*r['metrics']['coverage'] for r in rows], [100*r['metrics']['serious_error_rate'] for r in rows],
                        marker=marker, label=name, color=color)
    for ax in axes:
        for key, label, marker, color in [('answer_all','answer-all','D','#334155'),('candidate','chosen consensus','*','#7c3aed'),('zero_support_v2','zero-support v2','v','#64748b')]:
            m = result[key]
            if m['serious_error_rate'] is not None:
                ax.scatter([100*m['coverage']],[100*m['serious_error_rate']],marker=marker,color=color,s=100,label=label)
        ax.set_xlim(0,102); ax.set_ylim(0,102); ax.grid(alpha=.2); ax.legend(fontsize=7)
        ax.set_xlabel('Answered / all96 final queries (%)'); ax.set_ylabel('Serious errors / answered queries (%)')
    axes[0].set_title('Equal capped batch quotas; feature-only ranks'); axes[1].set_title('Unchanged calibration-selected thresholds')
    fig.suptitle('GuardTel frozen96-query final: one retained primary model')
    fig.text(.5,.01,'Nonprivate retained-archive evaluation; correlated query identities; no multi-training-seed or DP guarantee.',ha='center',fontsize=8)
    fig.tight_layout(rect=[0,.05,1,.94])
    for suffix in ('png','svg'):
        path = OUT / ('coverage_error.'+suffix)
        if path.exists(): raise FileExistsError('Preserve prior figure export')
        fig.savefig(path,dpi=180)
    plt.close(fig)
    with REPORT.open('x') as stream: stream.write(render(result,plan))
    outputs = [REPORT,OUT/'coverage_error.png',OUT/'coverage_error.svg',OUT/'completion.json',OUT/'freeze.json']
    write_new(OUT / 'summary.json',dict(result, run_seal_sha256=digest(RUN/'seal.json'),
              exporter_sha256=digest(__file__), outputs={str(p.relative_to(ROOT)):digest(p) for p in outputs}))
    print('Exported aggregate final report without re-executing queries:',REPORT)


if __name__ == '__main__': export()
