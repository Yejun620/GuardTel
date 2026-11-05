"""Finish reporting an interrupted count study using sealed validation metrics.

No records, final metrics, model fitting, predictions or query scoring are read.
The earlier interruption export is preserved and checked, not overwritten.
"""
import argparse
import collections
from pathlib import Path

import numpy as np

from research import count_runner as runner
from research.report.build_count_results import aggregate, label


def fmt(value, digits=4):
    return '—' if value is None else f'{value:.{digits}f}'


def build(run, out, report):
    plan = runner.plan_at(run)
    phases = {role: runner.verify_phase(run, role) for role in ('development', 'validation')}
    selection = runner.verify_selection(run)
    previous = out/'source_manifest.json'
    old = runner.read(previous)
    if old['final_complete'] or old['final_metrics_exported'] or old['reran_scoring']:
        raise ValueError('Expected preserved interruption-only evidence')
    for name, expected in old['source_inputs'].items():
        if runner.digest(run/name) != expected:
            raise ValueError('Previous source changed: '+name)
    for name, expected in old['outputs'].items():
        if runner.digest(out/name) != expected:
            raise ValueError('Previous figure changed: '+name)
    if runner.digest(runner.ROOT/old['report']['path']) != old['report']['sha256']:
        raise ValueError('Previous report changed')
    if runner.tree_hashes(run/'jobs/final') != old['final_inventory_sha256']:
        raise ValueError('Interrupted final files changed')
    if runner.digest(runner.final_claim_path(plan)) != old['final_claim_sha256']:
        raise ValueError('Final claim changed')
    if (run/'final.json').exists() or (run/'final_seal.json').exists():
        raise ValueError('An interrupted final must not acquire a completed seal')
    outputs = [out/'selected_validation.png', out/'selected_validation.svg', out/'closeout_manifest.json', report]
    if any(p.exists() for p in outputs):
        raise FileExistsError('Closeout outputs already exist; preserve them')
    summaries = {role: aggregate(plan, phase, run) for role, phase in phases.items()}
    by_id = {s['id']: s for s in summaries['validation']}
    chosen_ids = list(dict.fromkeys(c['candidate'] for c in selection['choices'].values() if c))
    chosen = [by_id[cid] for cid in chosen_ids]
    n = plan['config']['public_n']

    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'axes.spines.top': False, 'axes.spines.right': False})
    fig, axes = plt.subplots(1, len(plan['config']['epsilons']), figsize=(10, 4.5), squeeze=False)
    for ax, epsilon in zip(axes[0], plan['config']['epsilons']):
        rows = [s for s in chosen if s['epsilon'] == epsilon]
        x = np.arange(len(rows)); y = [s['mean_count_mae'] for s in rows]
        ax.bar(x, y, color=['#087e8b' if s['arm'] == 'flat' else '#c43d54' for s in rows])
        ax.errorbar(x, y, yerr=[[s['mean_count_mae']-s['seed_mae_min'] for s in rows],
                              [s['seed_mae_max']-s['mean_count_mae'] for s in rows]],
                    fmt='none', ecolor='#25354a', capsize=5)
        ax.set_xticks(x, ['Flat\n16/32/64 KiB caps' if s['arm']=='flat' else 'Marginal PGM\n128 KiB cap' for s in rows])
        ax.set_ylabel('Validation mean COUNT absolute error (flows)')
        ax.set_title(f'Epsilon {epsilon:g}'); ax.grid(axis='y', alpha=.15)
        ax.set_ylim(bottom=0)
    fig.suptitle('Frozen validation choices: final comparison unavailable')
    fig.text(.5, .015, 'Five seeds; whiskers span seed means, not confidence intervals. Measurement strategies differ.',
             ha='center', fontsize=9)
    fig.tight_layout(rect=[0, .07, 1, .92])
    for p in outputs[:2]:
        fig.savefig(p, dpi=180)
    plt.close(fig)

    lines = ['# Step 6 reporting closeout: NF-ToN-IoT count retention', '',
             '**Reporting complete · November 5, 2026. The final evaluation remains interrupted and incomplete.**', '',
             'The user chose to finish reporting the interrupted run only. No replacement experiment, retry or new final block is authorized by this closeout.',
             'Development, validation and selection are sealed. The final attempt is closed without a phase report/seal; its partial errors are not used here.', '',
             'The useful result is a validation-stage comparison: flat summaries were selected at 16/32/64 KiB, and marginal Private-PGM at 128 KiB, for both epsilons.',
             'No generator or hybrid was selected. This supplies no completed final generalization result and establishes no new algorithmic or end-to-end DP claim.', '',
             '## Execution disposition', '',
             '| Item | Disposition |', '| --- | --- |',
             '| Development | Complete sealed grid: 220 jobs; 200 successful, 20 cap-infeasible |',
             '| Validation | Complete sealed grid: 220 jobs; 200 successful, 20 cap-infeasible |',
             '| Selection | Sealed once, unchanged; eight epsilon/cap choices |',
             '| Final | Interrupted: 148 unsealed result files, 10 cap-infeasible logs, 62 jobs not started |',
             '| Final report/seal | Absent; no completed final winner or pooled partial-final result |',
             '| Further evaluation | None; the original final block remains spent |', '',
             'The cause of the controller stop is unconfirmed. The missing final report also means parent-recorded final process timings cannot be reconstructed faithfully.',
             'The preserved [interruption report](COUNT_RESULTS.md) and its hash inventory record the observed failure. Its earlier “step 6 incomplete” wording describes execution, not this reporting closeout.', '',
             '## Fixed scope and evidence', '',
             '- Individual checksum-bound NF-ToN-IoT archive; four public grouped/clipped categorical fields, 8,568 cells, public N=50,000 per block.',
             '- File-order rows: development `[0,50000)`, validation `[50000,100000)`, spent final `[100000,150000)`. These are record-index splits, not necessarily independent or chronological traffic.',
             '- Public workload: 201 development, 135 validation, 864 final definitions. Field families are disjoint; all four-field definitions are final-only.',
             '- Six arms, 44 configurations, epsilons 1 and 2, seeds 7/17/27/37/47; widths, policies, caps, iterations and training settings remain frozen.',
             '- The pinned authors’ MBI estimator is actually executed in sealed development/validation. AIM is not executed. The neural arm is a categorical CE+KL adaptation of the upstream architecture, not full published PrvTel.',
             '- This closeout reads stored sealed aggregate metrics only. Median error was not persisted by the frozen evaluator and is unavailable here; no per-query rescore is performed.', '',
             f"Plan SHA-256: `{runner.digest(run/'plan.json')}`.",
             f"Selection SHA-256: `{runner.digest(run/'selection.json')}`.", '',
             '## Validation choices and storage tradeoff', '',
             'All numbers in the remaining tables and figures are validation results. MAE is averaged over all 135 queries for each seed, then over all five seeds. N-normalized MAE is MAE/50,000.', '',
             '| Epsilon | Selected at caps KiB | Method | Mean MAE | MAE/N | Seed MAE span | Max complete bytes |',
             '| --- | --- | --- | ---: | ---: | --- | ---: |']
    for s in chosen:
        caps = [str(cap//1024) for cap in plan['config']['caps']
                if selection['choices'][f"epsilon={s['epsilon']};cap={cap}"]['candidate']==s['id']]
        lines.append(f"| {s['epsilon']:g} | {', '.join(caps)} | {s['arm']} | {s['mean_count_mae']:.4f} | {s['mean_count_mae']/n:.7f} | {s['seed_mae_min']:.4f}–{s['seed_mae_max']:.4f} | {s['max_retained_bytes']} |")
    lines += ['', 'Marginal PGM uses different private measurements from flat. Its validation advantage therefore concerns the full measurement strategy plus inference, not an isolated estimator improvement on identical inputs.',
              'The full-grid PGM control shares the flat/generator/hybrid measurement axis and did not displace flat in the sealed selection.',
              'The small fixed neural training settings were not retuned. These results cannot establish that generators or hybrids generally fail.', '',
              '![Selected validation choices](report/ton_count_figures/selected_validation.png)', '',
              '## All 44 predeclared validation configurations', '',
              '`full` means the shared full-grid input; `marginal` means the separate low-dimensional strategy. Eligible caps apply the frozen all-seed, byte and public-schema requirements, not a new selection rule.',
              'All successful route jobs answer validation queries, but triple-only routing fails the full public schema because it cannot answer four-field queries. It is diagnostic-only.',
              'Failed jobs have no utility or retained-byte metric; “—” is unavailable, not zero.', '',
              '| Epsilon | Configuration | Axis | Successful seeds | MAE | Max bytes | Query coverage | Eligible caps KiB |',
              '| --- | --- | --- | ---: | ---: | ---: | ---: | --- |']
    for s in summaries['validation']:
        caps = [str(cap//1024) for cap in plan['config']['caps']
                if not phases['validation']['cap_eligibility'][f"epsilon={s['epsilon']};cap={cap}"][s['id']]]
        lines.append(f"| {s['epsilon']:g} | {label(s)} | {'full' if s['axis']=='shared_full_grid' else 'marginal'} | {s['successes']}/{s['declared_seeds']} | {fmt(s.get('mean_count_mae'))} | {s.get('max_retained_bytes','—')} | {fmt(s.get('query_coverage'),3)} | {', '.join(caps) or 'none'} |")
    lines += ['', '## Failures and coverage', '',
              'Each sealed phase has exactly 20 cap-infeasible jobs: width-16 hybrids at 16 KiB, two policies × two epsilons × five seeds. Complete generator-plus-hybrid metadata cannot fit. They were not trimmed, replaced, retried or excluded from the grid.',
              'The remaining 200 jobs per phase succeeded; no other failure or timeout classification is present in their sealed worker logs.',
              'Eligibility requires all five seeds, finite answers to all role queries, full public query-schema coverage and complete retained bytes within the cap. Diagnostic route eligibility is denied independently of its validation coverage.', '',
              '## Selected secondary metrics and timing', '',
              'P95 is the average of five per-seed p95 errors, not the p95 of pooled errors. Stabilized relative error uses `abs(error)/max(true_count,1)`. Build time includes worker initialization and retained reload. Process time also includes interpreter startup. Serving times omit offline truths; steady serving excludes each seed’s first answer. Timings are descriptive measurements on this host.', '',
              '| Epsilon | Method | Mean seed p95 | Stabilized relative MAE | Build s | Process s | Mean serving ms/query | Steady serving ms/query |',
              '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for s in chosen:
        rows = [r for r in phases['validation']['records'] if r['candidate']==s['id']]
        steady = float(np.mean([r['serving_latency']['steady_mean_seconds'] for r in rows]))
        lines.append(f"| {s['epsilon']:g} | {s['arm']} | {s['mean_seed_p95_absolute_error']:.4f} | {s['mean_stabilized_relative_mae']:.4f} | {s['mean_build_seconds']:.3f} | {s['mean_process_seconds']:.3f} | {1000*s['mean_serving_seconds']:.4f} | {1000*steady:.4f} |")
    lines += ['', '## Selected validation support and arity strata', '',
              'Zero: true count 0; rare: 1–50; common: >50. Strata are post-hoc descriptive oracle diagnostics and did not choose query families or amend the frozen rule. Query counts repeat across seeds; displayed MAE averages the seed-level stratum MAEs. Empty strata have no error value.', '',
              '| Epsilon | Method | Stratum | Queries | Covered | Mean MAE |',
              '| --- | --- | --- | ---: | ---: | ---: |']
    for s in chosen:
        for key, g in s['strata'].items():
            if g['queries_min'] != g['queries_max'] or g['covered_min'] != g['covered_max']:
                raise ValueError('Expected identical support across seeds on a fixed block')
            lines.append(f"| {s['epsilon']:g} | {s['arm']} | {key} | {g['queries_min']} | {g['covered_min']} | {fmt(g['mean_count_mae'])} |")
    lines += ['', '## Selected validation seeds', '',
              'Every predetermined seed is shown; no confidence interval or best-seed choice is inferred.', '',
              '| Epsilon | Method | Seed | COUNT MAE | Complete bytes |',
              '| --- | --- | ---: | ---: | ---: |']
    for s in chosen:
        for row in sorted((r for r in phases['validation']['records'] if r['candidate']==s['id']), key=lambda r:r['seed']):
            lines.append(f"| {s['epsilon']:g} | {s['arm']} | {row['seed']} | {row['metrics']['count_mae']:.4f} | {row['retained_bytes']} |")
    lines += ['', '## Claims retained and claims unavailable', '',
              '- Retained: fixed-cap validation favored simple summaries at smaller caps and marginal PGM at 128 KiB. No tested generator/hybrid was validation-selected.',
              '- Unavailable: completed final performance, a final ranking, confirmation on four-field final queries, or a generalization claim based on this interrupted run.',
              '- Unavailable: a new DP algorithm, state-of-the-art superiority, full original PrvTel numerical reproduction or an AIM comparison.',
              '- Privacy: ideal primitive replacement sensitivity 2 and public fixed N underlie the epsilon ledger. Seeded offline releases, exact validation-error selection and oracle outputs do not constitute certified end-to-end DP. Alternative arms/seeds are not jointly publishable at one printed epsilon.',
              '- Earlier CIDDS COUNT/SUM studies use different data blocks and estimands. Their findings remain separate from this count-only study and from the team’s GuardTel gate.', '',
              '## Closeout and reproducibility', '',
              'No further scoring is part of this step. The original final block stays consumed and all failed/infeasible outcomes remain in the record. Any future fresh evaluation requires a separately authorized and frozen protocol.',
              'The frozen source/environment, earlier artifacts, original claim and selection are verified unchanged. Report/figure hashes and exact sealed input bindings are in `research/report/ton_count_figures/closeout_manifest.json`.',
              'The candidate exporter supplies an exact research-only Git review package. It excludes raw source, serving artifacts, per-query truths/predictions and all ignored runs; it does not stage, commit or push.',
              'Rebuilding these reports needs the preserved local run artifacts and exact combined environment. Public hashes alone cannot reconstruct omitted records/models/results; clean-checkout software tests do not demonstrate full real-result regeneration.', '']
    report.write_text('\n'.join(lines))
    runner.write_new(outputs[2], dict(scope='Reporting closeout only; final evaluation incomplete',
                     reporting_complete=True, final_complete=False, new_evaluation_authorized=False,
                     reran_scoring=False, final_reselection=False,
                     prior_manifest_sha256=runner.digest(previous),
                     exporter_sha256=runner.digest(__file__),
                     aggregate_helper_sha256=runner.digest(Path(__file__).with_name('build_count_results.py')),
                     outputs={str(p.relative_to(runner.ROOT)):runner.digest(p) for p in [*outputs[:2], report]},
                     validation_configurations=len(summaries['validation']), selected_unique_configurations=chosen_ids))
    print(f'Closed reporting: {len(summaries["validation"])} validation configurations; no new scoring')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    build(args.run.resolve(), args.out.resolve(), args.report.resolve())
