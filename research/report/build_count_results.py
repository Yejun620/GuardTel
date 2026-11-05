"""Describe sealed, completed count results; never trains, predicts or scores rows."""
import argparse
import collections
import json
from pathlib import Path
import numpy as np
from research import count_runner as runner


def aggregate(plan, report, run):
    result = []
    for spec in plan['candidates']:
        rows = [r for r in report['records'] if r['candidate'] == spec['id']]
        ok = [r for r in rows if r['status'] == 'ok']
        item = dict(spec, successes=len(ok), declared_seeds=len(plan['config']['seeds']),
                    statuses=dict(collections.Counter(r['status'] for r in rows)))
        reasons=[]
        for r in rows:
            if r['status']=='ok':
                continue
            path=run/'jobs'/report['role']/r['candidate']/str(r['seed'])/'worker.log'
            log=path.read_text() if path.exists() else ''
            reasons.append('cap_infeasible' if 'Generator plus hybrid metadata exceeds retention cap' in log
                           else 'timeout' if r['status']=='timeout' else 'worker_error')
        item['failure_reasons']=dict(collections.Counter(reasons))
        if ok:
            errors = [r['metrics']['count_mae'] for r in ok]
            item.update(mean_count_mae=float(np.mean(errors)), seed_mae_min=min(errors), seed_mae_max=max(errors),
                        mean_seed_p95_absolute_error=float(np.mean([r['metrics']['p95_absolute_error'] for r in ok])),
                        mean_stabilized_relative_mae=float(np.mean([r['metrics']['stabilized_relative_mae'] for r in ok])),
                        max_retained_bytes=max(r['retained_bytes'] for r in ok),
                        query_coverage=min(r['metrics']['covered']/r['metrics']['total'] for r in ok),
                        full_schema=all(r['public_schema_full_coverage'] for r in ok),
                        mean_build_seconds=float(np.mean([r['seconds_build_reload_after_worker_start'] for r in ok])),
                        mean_process_seconds=float(np.mean([r['seconds_process_total'] for r in ok])),
                        mean_serving_seconds=float(np.mean([r['serving_latency']['mean_seconds'] for r in ok])))
            item['strata']={}
            for key in ok[0]['metrics']['strata']:
                group=[r['metrics']['strata'][key] for r in ok]
                values=[g['count_mae'] for g in group if g['count_mae'] is not None]
                item['strata'][key]=dict(queries_min=min(g['total'] for g in group),queries_max=max(g['total'] for g in group),
                                         covered_min=min(g['covered'] for g in group),covered_max=max(g['covered'] for g in group),
                                         mean_count_mae=float(np.mean(values)) if values else None)
        result.append(item)
    return result


def label(spec):
    text = spec['arm']
    if spec['hidden'] is not None:
        text += ' h' + str(spec['hidden'])
    if spec['policy']:
        text += ' ' + spec['policy']
    if spec['target_cap']:
        text += ' ' + str(spec['target_cap']//1024) + 'KiB'
    return text


def build(run, out, report_path):
    plan = runner.plan_at(run)
    phases = {r: runner.verify_phase(run, r) for r in runner.ROLES}
    selection = runner.verify_selection(run)
    if plan['config']['mode'] != 'real' or phases['final']['selection_sha256'] != runner.digest(run/'selection.json'):
        raise ValueError('Requires the sealed real final evaluation with original validation choice')
    if out.exists() or report_path.exists():
        raise FileExistsError('Export directory/report already exists; preserve prior exports')
    summary = {role: aggregate(plan, report, run) for role, report in phases.items()}
    selected = []
    by_id = {r['id']: r for r in summary['final']}
    for epsilon in plan['config']['epsilons']:
        for cap in plan['config']['caps']:
            key = f'epsilon={epsilon};cap={cap}'
            choice = selection['choices'][key]
            item = dict(epsilon=epsilon, cap_bytes=cap, validation_choice=choice,
                        final_eligible=phases['final']['selected_final_eligible'][key])
            if choice:
                item['final'] = by_id[choice['candidate']]
            selected.append(item)
    paths = ['plan.json', 'freeze.json', 'freeze.sha256', 'selection.json', 'selection_seal.json',
             *[r+suffix for r in runner.ROLES for suffix in ('.json', '_seal.json', '.attempt.json')]]
    manifest = dict(scope='Descriptive exports of already sealed results; no new evaluation/selection',
                    source_inputs={str(run/name): runner.digest(run/name) for name in paths},
                    exporter_sha256=runner.digest(__file__), summary=summary, selected=selected,
                    reran_scoring=False, final_reselection=False)
    out.mkdir(parents=True, exist_ok=False)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Sans', 'font.size':10,
                         'axes.spines.top':False, 'axes.spines.right':False})
    colors = dict(flat='#087e8b',generator='#235789',hybrid='#d97706',pgm_full='#7c3e9d',pgm_marginal='#c43d54')
    markers = dict(flat='s',generator='o',hybrid='^',pgm_full='D',pgm_marginal='P')
    fig, axes = plt.subplots(1, len(plan['config']['epsilons']), figsize=(12,5), squeeze=False)
    for ax, epsilon in zip(axes[0], plan['config']['epsilons']):
        seen = set()
        for item in summary['final']:
            if item['epsilon'] != epsilon or item['successes'] != item['declared_seeds'] or item.get('query_coverage') != 1 or not item.get('full_schema'):
                continue
            arm = item['arm']; y = item['mean_count_mae']
            ax.errorbar(item['max_retained_bytes']/1024, y,
                        yerr=[[max(0,y-item['seed_mae_min'])],[max(0,item['seed_mae_max']-y)]],
                        fmt=markers[arm], color=colors[arm], capsize=3, alpha=.8,
                        label=arm if arm not in seen else None)
            seen.add(arm)
        for cap in plan['config']['caps']:
            ax.axvline(cap/1024, color='#64748b', alpha=.15, linewidth=.8)
        ax.set_xscale('log', base=2)
        ax.set_xlabel('Maximum complete retained size across seeds (KiB)')
        ax.set_ylabel('Mean COUNT absolute error (flows)')
        ax.set_title(f'Final workload, epsilon {epsilon:g}')
        ax.grid(alpha=.18); ax.legend(fontsize=8)
    fig.suptitle('NF-ToN-IoT: final error versus retained bytes, full-coverage configurations')
    fig.text(.5,.01,'Whiskers span the five seed means, not confidence intervals. Triple routing omitted: incomplete coverage.',ha='center',fontsize=9)
    fig.tight_layout(rect=[0,.06,1,.94])
    for suffix in ('png','svg'):
        fig.savefig(out/f'accuracy_storage.{suffix}',dpi=180)
    plt.close(fig)
    fig, axes = plt.subplots(1,len(plan['config']['epsilons']),figsize=(12,5),squeeze=False)
    for ax, epsilon in zip(axes[0],plan['config']['epsilons']):
        rows = [x for x in selected if x['epsilon']==epsilon]
        x = np.arange(len(rows)); width=.36
        validation=[r['validation_choice']['score']*plan['config']['public_n'] if r['validation_choice'] else np.nan for r in rows]
        final=[r.get('final',{}).get('mean_count_mae',np.nan)
               if r.get('final',{}).get('successes')==len(plan['config']['seeds']) else np.nan for r in rows]
        ax.bar(x-width/2,validation,width,label='Validation',color='#8faac5')
        ax.bar(x+width/2,final,width,label='Final',color='#235789')
        ax.set_xticks(x,[str(r['cap_bytes']//1024)+' KiB' for r in rows])
        ax.set_ylabel('Mean COUNT absolute error (flows)'); ax.set_title(f'Validation-selected, epsilon {epsilon:g}')
        ax.legend(fontsize=8); ax.grid(axis='y',alpha=.15)
    fig.text(.5,.01,'Selection fixed; records and arity mixtures differ. Incomplete-seed final bars omitted; failures remain in tables.',ha='center',fontsize=9)
    fig.tight_layout(rect=[0,.06,1,.97])
    for suffix in ('png','svg'):
        fig.savefig(out/f'selected_validation_final.{suffix}',dpi=180)
    plt.close(fig)
    manifest['outputs']={p.name:runner.digest(p) for p in out.iterdir() if p.is_file()}
    lines=['# Frozen NF-ToN-IoT count-retention results','',
           'Completed real-data evaluation of the step-5 frozen plan. No final reselection or retuning.',
           '', '## Execution and evidence', '',
           f"Plan SHA-256: `{runner.digest(run/'plan.json')}`.",
           '','| Phase | Declared jobs | Status counts | Elapsed seconds |','| --- | ---: | --- | ---: |']
    for role in runner.ROLES:
        p=phases[role]
        lines.append(f"| {role} | {p['declared_jobs']} | {dict(collections.Counter(r['status'] for r in p['records']))} | {p['elapsed_seconds']:.1f} |")
    lines+=['','Failure classifications from sealed worker logs:']
    for role in runner.ROLES:
        reasons=collections.Counter()
        for row in summary[role]:
            reasons.update(row['failure_reasons'])
        lines.append(f'- {role}: {dict(reasons)}')
    lines+=['','## Validation-selected configurations','',
            'MAE is mean absolute COUNT error over all queries, averaged across five predetermined release seeds.',
            'If final seeds fail, the available-seed mean is explicitly incomplete and final eligibility is false.',
            '', '| Epsilon | Cap KiB | Selected configuration | Validation MAE | Final MAE | Final seeds | Maximum final bytes | Final eligible |',
            '| --- | ---: | --- | ---: | ---: | ---: | ---: | --- |']
    for row in selected:
        if not row['validation_choice']:
            lines.append(f"| {row['epsilon']:g} | {row['cap_bytes']//1024} | none eligible | — | — | — | — | no |")
            continue
        c=row['validation_choice']; f=row['final']
        lines.append(f"| {row['epsilon']:g} | {row['cap_bytes']//1024} | {label(f)} (`{f['id']}`) | {c['score']*plan['config']['public_n']:.4f} | {f.get('mean_count_mae',float('nan')):.4f} | {f['successes']}/{f['declared_seeds']} | {f.get('max_retained_bytes','—')} | {row['final_eligible']} |")
    lines+=['','## Selected secondary metrics','',
            'P95 below is the mean of per-seed p95 absolute errors, not a pooled p95. Build time includes worker model initialization/reload; process totals in the manifest also include startup. Serving time excludes offline truth computation.',
            '', '| Epsilon | Cap KiB | Mean seed p95 | Stabilized-relative MAE | Build seconds | Serving ms/query |',
            '| --- | ---: | ---: | ---: | ---: | ---: |']
    for row in selected:
        if row['validation_choice']:
            f=row['final']
            lines.append(f"| {row['epsilon']:g} | {row['cap_bytes']//1024} | {f.get('mean_seed_p95_absolute_error',float('nan')):.4f} | {f.get('mean_stabilized_relative_mae',float('nan')):.4f} | {f.get('mean_build_seconds',float('nan')):.3f} | {1000*f.get('mean_serving_seconds',float('nan')):.3f} |")
    lines+=['','## Predeclared final comparators','',
            'Covered-only error for incomplete methods is explicitly labeled and is not directly comparable to full-workload error.',
            '', '| Epsilon | Configuration | Successful seeds | Final coverage | Mean COUNT MAE | Max bytes |',
            '| --- | --- | ---: | ---: | ---: | ---: |']
    for item in summary['final']:
        lines.append(f"| {item['epsilon']:g} | {label(item)} | {item['successes']}/{item['declared_seeds']} | {item.get('query_coverage',0):.3%} | {item.get('mean_count_mae',float('nan')):.4f} | {item.get('max_retained_bytes','—')} |")
    relative = out.relative_to(runner.ROOT) if out.is_relative_to(runner.ROOT) else out
    lines+=['','## Figures and reproducibility','',
            f'![Final accuracy/storage]({relative.as_posix().removeprefix("research/")}/accuracy_storage.png)',
            '',f'![Selected validation/final]({relative.as_posix().removeprefix("research/")}/selected_validation_final.png)',
            '', f'Aggregate figure data and input/output hashes: `{relative}/source_manifest.json`.',
            '', '## Interpretation boundaries','',
            '- This is a count-only categorical, clipped, grouped four-field case study, not full PrvTel reproduction or a new DP algorithm.',
            '- Generator is an upstream-architecture categorical CE+KL adaptation; AIM is not implemented. Shared-full-grid and low-dimensional measurement strategies are labeled separately.',
            '- Fixed public N=50,000, record replacement, seeded research noise, offline exact validation-error selection: no certified end-to-end DP or jointly publishable single-epsilon suite.',
            '- File-order record blocks are disjoint indices, not necessarily independent/chronological traffic. Validation/final query arity mixtures differ.',
            '- Comparisons apply only to these complete retained artifacts and predetermined seeds/settings; covered-only and full-workload errors are not interchangeable.',
            '- Every final block here is now scored. Further tuning requires an honestly new evaluation plan/data; preserve negative and infeasible outcomes.',
            '- Earlier CIDDS and the team GuardTel final suite remain separate; no old final evaluation was rerun.', '']
    report_path.parent.mkdir(parents=True,exist_ok=True)
    report_path.write_text('\n'.join(lines))
    manifest['report']=dict(path=str(report_path),sha256=runner.digest(report_path))
    runner.write_new(out/'source_manifest.json',manifest)
    print(json.dumps({'selected':selected,'report':str(report_path),'figure_directory':str(out)},indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    args=parser.parse_args()
    build(args.run.resolve(),args.out.resolve(),args.report.resolve())
