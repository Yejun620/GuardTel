"""Export sealed development/validation evidence and an interrupted final inventory.

Never loads source records, invokes workers, or reads final error metrics.
Final files are inventoried by hash only; this export is not a final phase seal.
"""
import argparse
import collections
import json
import os
from pathlib import Path

from research import count_runner as runner
from research.report.build_count_results import aggregate, label


def build(run, out, report_path):
    plan = runner.plan_at(run)
    phases = {role: runner.verify_phase(run, role) for role in ('development', 'validation')}
    selection = runner.verify_selection(run)
    attempt = runner.read(run / 'final.attempt.json')
    if (run / 'final.json').exists() or (run / 'final_seal.json').exists():
        raise ValueError('Use the completed-results exporter for a completed final')
    try:
        os.kill(attempt['controller_pid'], 0)
    except ProcessLookupError:
        pass
    else:
        raise ValueError('Controller may still be alive; interruption cannot be asserted')
    if attempt['plan_sha256'] != runner.digest(run / 'plan.json'):
        raise ValueError('Final attempt does not match the frozen plan')
    claim = runner.final_claim_path(plan)
    if runner.read(claim)['run_id'] != plan['run_id']:
        raise ValueError('Final claim does not belong to this run')
    if out.exists() or report_path.exists():
        raise FileExistsError('Preserve previous exports')
    statuses = collections.Counter()
    for candidate, seed in attempt['jobs']:
        folder = run / 'jobs/final' / candidate / str(seed)
        log = folder / 'worker.log'
        if (folder / 'result.json').exists() and log.exists():
            status = 'result_present_unsealed'
        elif log.exists():
            status = ('cap_infeasible_unsealed' if
                      'Generator plus hybrid metadata exceeds retention cap' in log.read_text()
                      else 'other_terminal_log_unsealed')
        else:
            status = 'unfinished' if folder.exists() else 'not_started'
        statuses[status] += 1
    summary = {role: aggregate(plan, report, run) for role, report in phases.items()}
    by_id = {row['id']: row for row in summary['validation']}
    selected = []
    for epsilon in plan['config']['epsilons']:
        for cap in plan['config']['caps']:
            choice = selection['choices'][f'epsilon={epsilon};cap={cap}']
            selected.append(dict(epsilon=epsilon, cap_bytes=cap, choice=choice,
                                 validation=by_id[choice['candidate']] if choice else None))
    paths = ['plan.json', 'freeze.json', 'freeze.sha256', 'selection.json', 'selection_seal.json',
             'final.attempt.json', *[role+suffix for role in phases
                                    for suffix in ('.json', '_seal.json', '.attempt.json')]]
    manifest = dict(scope='Sealed development/validation only; interrupted final inventory is unsealed',
                    source_inputs={name: runner.digest(run/name) for name in paths},
                    final_claim_sha256=runner.digest(claim),
                    final_inventory_sha256=runner.tree_hashes(run/'jobs/final'),
                    final_status_counts=dict(statuses), final_complete=False,
                    final_metrics_exported=False, final_reselection=False, reran_scoring=False,
                    exporter_sha256=runner.digest(__file__),
                    aggregate_helper_sha256=runner.digest(Path(__file__).with_name('build_count_results.py')),
                    summary=summary, selected=selected)
    out.mkdir(parents=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10,
                         'axes.spines.top': False, 'axes.spines.right': False})
    colors = dict(flat='#087e8b', generator='#235789', hybrid='#d97706',
                  pgm_full='#7c3e9d', pgm_marginal='#c43d54')
    markers = dict(flat='s', generator='o', hybrid='^', pgm_full='D', pgm_marginal='P')
    fig, axes = plt.subplots(1, len(plan['config']['epsilons']), figsize=(12, 5), squeeze=False)
    for ax, epsilon in zip(axes[0], plan['config']['epsilons']):
        seen = set()
        for item in summary['validation']:
            if (item['epsilon'] != epsilon or item['successes'] != item['declared_seeds']
                    or item.get('query_coverage') != 1 or not item.get('full_schema')):
                continue
            arm = item['arm']; y = item['mean_count_mae']
            ax.errorbar(item['max_retained_bytes']/1024, y,
                        yerr=[[max(0, y-item['seed_mae_min'])], [max(0, item['seed_mae_max']-y)]],
                        fmt=markers[arm], color=colors[arm], capsize=3, alpha=.8,
                        label=arm if arm not in seen else None)
            seen.add(arm)
        for cap in plan['config']['caps']:
            ax.axvline(cap/1024, color='#64748b', alpha=.15, linewidth=.8)
        ax.set_xscale('log', base=2)
        ax.set_xlabel('Maximum complete retained size across seeds (KiB)')
        ax.set_ylabel('Mean COUNT absolute error (flows)')
        ax.set_title(f'Validation only, epsilon {epsilon:g}')
        ax.grid(alpha=.18); ax.legend(fontsize=8)
    fig.suptitle('NF-ToN-IoT: sealed validation evidence; final evaluation incomplete')
    fig.text(.5, .01, 'Whiskers span five seed means, not confidence intervals. Triple routing omitted: incomplete public schema.',
             ha='center', fontsize=9)
    fig.tight_layout(rect=[0, .06, 1, .94])
    for suffix in ('png', 'svg'):
        fig.savefig(out/f'validation_accuracy_storage.{suffix}', dpi=180)
    plt.close(fig)
    lines = ['# NF-ToN-IoT count-retention: interrupted final attempt', '',
             '**Step 6 is incomplete. Development, validation and selection are sealed; final is interrupted and closed.**', '',
             'The final controller PID no longer exists. No final report or final seal exists. The cause of the stop is unconfirmed.',
             'No phase was restarted, no final claim cleared, and no settings or validation choices changed.',
             'The frozen protocol consumes the final block on its first attempt, including failure. All rows in that block must be treated as spent.', '',
             f"Plan SHA-256: `{runner.digest(run/'plan.json')}`.",
             f"Selection SHA-256: `{runner.digest(run/'selection.json')}`.", '',
             '## Sealed execution', '',
             '| Phase | Declared jobs | Successful | Cap-infeasible | Elapsed seconds |',
             '| --- | ---: | ---: | ---: | ---: |']
    for role, report in phases.items():
        counts = collections.Counter(row['status'] for row in report['records'])
        failures = collections.Counter()
        for row in summary[role]:
            failures.update(row['failure_reasons'])
        if failures != {'cap_infeasible': 20}:
            raise ValueError('Unexpected sealed failure classification')
        lines.append(f"| {role} | {report['declared_jobs']} | {counts['ok']} | {failures['cap_infeasible']} | {report['elapsed_seconds']:.2f} |")
    lines += ['', 'The 20 cap-infeasible jobs in each sealed phase are width-16 hybrids at 16 KiB (two policies, two epsilons, five seeds).',
              '', '## Final interruption inventory', '',
              f"Declared jobs: {len(attempt['jobs'])}. Observed file statuses: `{dict(statuses)}`.", '',
              'These final files have no phase seal. Their hashes are preserved in the export manifest; their errors are not aggregated, ranked or plotted.',
              'Result presence is a file-status observation, not acceptance of a completed final evaluation.', '',
              '## Frozen validation choices', '',
              'MAE below is validation COUNT error averaged over five predetermined seeds and 135 validation queries. It is not a final result.', '',
              '| Epsilon | Cap KiB | Validation choice | Validation MAE | Maximum validation bytes |',
              '| --- | ---: | --- | ---: | ---: |']
    for row in selected:
        v = row['validation']; c = row['choice']
        lines.append(f"| {row['epsilon']:g} | {row['cap_bytes']//1024} | {label(v)} (`{v['id']}`) | {c['score']*plan['config']['public_n']:.4f} | {v['max_retained_bytes']} |")
    lines += ['', 'Flat was selected at 16/32/64 KiB and marginal Private-PGM at 128 KiB for both epsilons. No generator or hybrid was selected.',
              'This supports a validation-stage observation only. A final generalization claim or final winner is unavailable.', '',
              '## Validation figure and evidence', '',
              '![Validation accuracy and storage](report/ton_count_figures/validation_accuracy_storage.png)', '',
              'Aggregate sealed evidence and hashes: `research/report/ton_count_figures/source_manifest.json`.',
              'Local per-job results, raw source and oracles remain under ignored `research/runs/`; they are excluded from the Git review package.', '',
              '## Boundaries and next decision', '',
              '- Do not retry this attempt or reuse rows `[100000,150000)` as an untouched final, even under a new run name.',
              '- A follow-up needs a new explicit protocol and unused evaluation block/data. Preserve this failed attempt and use a controller that survives chat interruption.',
              '- No new DP algorithm, full PrvTel reproduction, AIM evaluation or certified end-to-end DP is established.',
              '- The generator is an upstream-architecture categorical CE+KL adaptation. Full-grid controls share one noisy input; marginal strategies form a separate comparison axis.',
              '- Fixed public N=50,000, seeded research noise and exact validation-error selection are not a deployable single-epsilon release.',
              '- Record-index blocks are disjoint but are not necessarily chronological or independent; query-family/arity mixtures differ.',
              '- Earlier CIDDS findings and team GuardTel evaluations remain separate and were not rerun.', '']
    report_path.write_text('\n'.join(lines))
    manifest['outputs'] = {p.name: runner.digest(p) for p in out.iterdir() if p.is_file()}
    manifest['report'] = dict(path=str(report_path.relative_to(runner.ROOT)), sha256=runner.digest(report_path))
    runner.write_new(out/'source_manifest.json', manifest)
    print(json.dumps(dict(final_complete=False, final_statuses=dict(statuses), report=str(report_path))))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--report', type=Path, required=True)
    args = parser.parse_args()
    build(args.run.resolve(), args.out.resolve(), args.report.resolve())
