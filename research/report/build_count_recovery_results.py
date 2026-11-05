"""Report an explicitly amended recovered final; never runs fitting or scoring."""
import argparse
import collections
from pathlib import Path

import numpy as np

from research import count_recovery as recovery
from research import count_runner as runner
from research.report.build_count_results import label


def aggregate(plan, report, base, resumed):
    result=[]
    for spec in plan['candidates']:
        rows=[r for r in report['records'] if r['candidate']==spec['id']]
        ok=[r for r in rows if r['status']=='ok'];failures=collections.Counter()
        for row in rows:
            if row['status']=='ok':continue
            root=resumed if row.get('provenance')=='new_previously_unstarted' else base
            log=(root/'jobs'/report['role']/row['candidate']/str(row['seed'])/'worker.log').read_text()
            failures['cap_infeasible' if recovery.CAP_ERROR in log else 'timeout' if row['status']=='timeout' else 'worker_error']+=1
        item=dict(spec,successes=len(ok),declared_seeds=len(plan['config']['seeds']),
                  statuses=dict(collections.Counter(r['status'] for r in rows)),failure_reasons=dict(failures))
        if ok:
            errors=[r['metrics']['count_mae'] for r in ok]
            known_process=[r['seconds_process_total'] for r in ok if r['seconds_process_total'] is not None]
            item.update(mean_count_mae=float(np.mean(errors)),seed_mae_min=min(errors),seed_mae_max=max(errors),
                        max_retained_bytes=max(r['retained_bytes'] for r in ok),
                        query_coverage=min(r['metrics']['covered']/r['metrics']['total'] for r in ok),
                        full_schema=all(r['public_schema_full_coverage'] for r in ok),
                        mean_seed_p95_absolute_error=float(np.mean([r['metrics']['p95_absolute_error'] for r in ok])),
                        mean_stabilized_relative_mae=float(np.mean([r['metrics']['stabilized_relative_mae'] for r in ok])),
                        mean_build_seconds=float(np.mean([r['seconds_build_reload_after_worker_start'] for r in ok])),
                        mean_serving_seconds=float(np.mean([r['serving_latency']['mean_seconds'] for r in ok])),
                        mean_steady_serving_seconds=float(np.mean([r['serving_latency']['steady_mean_seconds'] for r in ok])),
                        mean_process_seconds=float(np.mean(known_process)) if len(known_process)==len(ok) else None,
                        process_timing_seeds=len(known_process),strata={})
            for key in ok[0]['metrics']['strata']:
                group=[r['metrics']['strata'][key] for r in ok]
                values=[g['count_mae'] for g in group if g['count_mae'] is not None]
                if len({(g['total'],g['covered']) for g in group})!=1:
                    raise ValueError('Support/query counts differ across fixed-block seeds')
                item['strata'][key]=dict(queries=group[0]['total'],covered=group[0]['covered'],
                                        mean_count_mae=float(np.mean(values)) if values else None)
        result.append(item)
    return result


def fmt(value,digits=4):
    return '—' if value is None else f'{value:.{digits}f}'


def build(resumed,out,report_path):
    plan,amendment,final=recovery.verify_report(resumed)
    base=Path(amendment['base_run'])
    phases={r:runner.verify_phase(base,r) for r in ('development','validation')}
    phases['final']=final
    selection=runner.verify_selection(base)
    if out.exists() or report_path.exists():
        raise FileExistsError('Preserve earlier exports')
    summary={r:aggregate(plan,p,base,resumed) for r,p in phases.items()}
    by_id={r['id']:r for r in summary['final']}
    selected=[]
    for epsilon in plan['config']['epsilons']:
        for cap in plan['config']['caps']:
            key=f'epsilon={epsilon};cap={cap}';choice=selection['choices'][key]
            selected.append(dict(epsilon=epsilon,cap_bytes=cap,choice=choice,
                                 final=by_id[choice['candidate']] if choice else None,
                                 final_eligible=final['selected_final_eligible'][key]))
    unique=list(dict.fromkeys(row['choice']['candidate'] for row in selected if row['choice']))
    inputs=[base/name for name in ('plan.json','freeze.json','freeze.sha256','development.json','development_seal.json',
                                   'validation.json','validation_seal.json','selection.json','selection_seal.json','final.attempt.json')]
    inputs += [resumed/name for name in ('amendment.json','amendment_seal.json','recovery.attempt.json','recovered_final.json','recovered_final_seal.json')]
    manifest=dict(scope='Amended recovered final; 158 original terminal jobs reused and 62 previously unstarted jobs executed',
                  source_inputs={str(p.relative_to(runner.ROOT)):runner.digest(p) for p in inputs},
                  exporter_sha256=runner.digest(__file__),reporting_complete=True,complete_grid=final['complete_grid'],
                  amended_recovery=True,fresh_untouched_final=False,reran_started_jobs=False,final_reselection=False,
                  summary=summary,selected=selected,
                  original_process_elapsed_timing_available=False,
                  continuation_elapsed_seconds=final['continuation_elapsed_seconds'])
    out.mkdir(parents=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,
                         'axes.spines.top':False,'axes.spines.right':False})
    colors=dict(flat='#087e8b',generator='#235789',hybrid='#d97706',pgm_full='#7c3e9d',pgm_marginal='#c43d54')
    markers=dict(flat='s',generator='o',hybrid='^',pgm_full='D',pgm_marginal='P')
    fig,axes=plt.subplots(1,len(plan['config']['epsilons']),figsize=(12,5),squeeze=False)
    for ax,epsilon in zip(axes[0],plan['config']['epsilons']):
        seen=set()
        for s in summary['final']:
            if s['epsilon']!=epsilon or s['successes']!=s['declared_seeds'] or s.get('query_coverage')!=1 or not s.get('full_schema'):
                continue
            y=s['mean_count_mae'];arm=s['arm']
            ax.errorbar(s['max_retained_bytes']/1024,y,
                        yerr=[[max(0,y-s['seed_mae_min'])],[max(0,s['seed_mae_max']-y)]],
                        fmt=markers[arm],color=colors[arm],capsize=3,alpha=.8,label=arm if arm not in seen else None)
            seen.add(arm)
        for cap in plan['config']['caps']:
            ax.axvline(cap/1024,color='#64748b',alpha=.15,linewidth=.8)
        ax.set_xscale('log',base=2);ax.set_yscale('log')
        ax.set_xlabel('Maximum complete retained size across seeds (KiB)')
        ax.set_ylabel('Final mean COUNT absolute error (flows; log scale)')
        ax.set_title(f'Epsilon {epsilon:g}');ax.legend(fontsize=8);ax.grid(alpha=.18)
    fig.suptitle('NF-ToN-IoT: amended recovered final, complete configurations')
    fig.text(.5,.01,'Whiskers span five seed means, not confidence intervals. Triple route omitted: incomplete coverage.',ha='center',fontsize=9)
    fig.tight_layout(rect=[0,.06,1,.94])
    for suffix in ('png','svg'):fig.savefig(out/f'accuracy_storage.{suffix}',dpi=180)
    plt.close(fig)
    fig,axes=plt.subplots(1,len(plan['config']['epsilons']),figsize=(12,5),squeeze=False)
    for ax,epsilon in zip(axes[0],plan['config']['epsilons']):
        rows=[r for r in selected if r['epsilon']==epsilon];x=np.arange(len(rows));width=.36
        validation=[r['choice']['score']*plan['config']['public_n'] if r['choice'] else np.nan for r in rows]
        values=[r['final']['mean_count_mae'] if r['final'] and r['final_eligible'] else np.nan for r in rows]
        ax.bar(x-width/2,validation,width,label='Validation',color='#8faac5')
        ax.bar(x+width/2,values,width,label='Recovered final',color='#235789')
        ax.set_xticks(x,[str(r['cap_bytes']//1024)+' KiB' for r in rows]);ax.legend(fontsize=8)
        ax.set_title(f'Fixed validation choices, epsilon {epsilon:g}')
        ax.set_ylabel('Mean COUNT absolute error (flows)');ax.grid(axis='y',alpha=.15)
    fig.suptitle('Validation selection preserved through the amended recovery')
    fig.text(.5,.01,'Records and query-family/arity mixtures differ across phases; no final reselection.',ha='center',fontsize=9)
    fig.tight_layout(rect=[0,.06,1,.94])
    for suffix in ('png','svg'):fig.savefig(out/f'selected_validation_final.{suffix}',dpi=180)
    plt.close(fig)

    lines=['# Step 6 completed under an explicit recovery amendment','',
           '**November 5, 2026. All 220 final jobs now have terminal outcomes; original scored jobs were not rerun.**','',
           'The user explicitly authorized “restart it - finish it as needed” after the reporting-only closeout. The separately sealed amendment reuses158 terminal jobs and executes only62 originally absent jobs.',
           'This completes an **amended recovered evaluation**, not the original single uninterrupted attempt or a new untouched final. The original run, claim, reports and artifacts remain byte-identical.',
           'See [recovery protocol](COUNT_RECOVERY_PROTOCOL.md), the preserved [interruption report](COUNT_RESULTS.md) and earlier [reporting-only closeout](COUNT_CLOSEOUT.md).','',
           '## Execution outcomes','',
           '| Phase | Declared jobs | Successful | Failure classifications |','| --- | ---: | ---: | --- |']
    for role,p in phases.items():
        counts=collections.Counter(r['status'] for r in p['records']);failure=collections.Counter()
        for row in summary[role]:failure.update(row['failure_reasons'])
        lines.append(f"| {role} | {p['declared_jobs']} | {counts['ok']} | {dict(failure)} |")
    lines+=['',f"Final provenance: {final['reused_jobs']} original terminal jobs + {final['new_jobs']} newly executed, previously unstarted jobs.",
            f"New execution segment elapsed: {final['continuation_elapsed_seconds']:.2f} seconds. Original parent process timings and continuous elapsed time remain unavailable.",
            'The original four-hour continuous-phase limit cannot be verified after interruption. The disclosed continuation has its own14,400-second budget and unchanged300-second per-job bound. No final-error-driven settings, stopping, retries or reselection were used.',
            'All cap-infeasible jobs remain terminal failures. Original failures were not retried. The actual status counts above, not a claim that every job succeeded, define completion.','',
            '## Frozen validation choices evaluated on final','',
            'Every choice was sealed before any final scoring and remains unchanged. MAE averages all864 final queries for each seed and then all five seeds, for full-coverage methods. Validation uses135 queries on different records/families; phase mean differences combine both changes.','',
            '| Epsilon | Cap KiB | Fixed method | Validation MAE | Final MAE | Seed MAE span | Final bytes max | Final eligible |',
            '| --- | ---: | --- | ---: | ---: | --- | ---: | --- |']
    for row in selected:
        s=row['final'];choice=row['choice']
        if s:
            lines.append(f"| {row['epsilon']:g} | {row['cap_bytes']//1024} | {s['arm']} | {choice['score']*plan['config']['public_n']:.4f} | {fmt(s.get('mean_count_mae'))} | {fmt(s.get('seed_mae_min'))}–{fmt(s.get('seed_mae_max'))} | {s.get('max_retained_bytes','—')} | {row['final_eligible']} |")
    lines+=['','![Selected validation and recovered final](report/ton_count_recovery_figures/selected_validation_final.png)','',
            '## All 44 predeclared final comparators','',
            'The shared-full-grid controls use identical private input per epsilon/seed. Marginal routing/PGM form a separate measurement strategy. A cross-axis difference does not isolate inference alone.',
            'Coverage below is the minimum across successful seeds. Covered-only route error excludes unsupported queries and must not be ranked against full-workload error. Failed configurations have unavailable errors, not zero. No final comparator replaces a sealed validation choice.','',
            '| Epsilon | Configuration | Axis | Successful seeds | Query coverage | Mean COUNT MAE | Max bytes |',
            '| --- | --- | --- | ---: | ---: | ---: | ---: |']
    for s in summary['final']:
        lines.append(f"| {s['epsilon']:g} | {label(s)} | {'full' if s['axis']=='shared_full_grid' else 'marginal'} | {s['successes']}/{s['declared_seeds']} | {fmt(s.get('query_coverage'),3)} | {fmt(s.get('mean_count_mae'))} | {s.get('max_retained_bytes','—')} |")
    lines+=['','![Final accuracy versus retained bytes](report/ton_count_recovery_figures/accuracy_storage.png)','',
            '## Selected secondary metrics','',
            'P95 is the mean of per-seed p95 errors, not a pooled p95. Stabilized-relative MAE uses `abs(error)/max(true_count,1)`. Build/reload and serving times are stored worker measurements. Process means remain unavailable if any original seed lacks parent timing. Steady serving excludes each seed’s first answer; it excludes offline truth computation.','',
            '| Epsilon | Method | Mean seed p95 | Stabilized relative MAE | Build s | Mean serving ms/query | Steady serving ms/query | Process-timed seeds |',
            '| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |']
    for cid in unique:
        s=by_id[cid]
        if s['successes']:
            lines.append(f"| {s['epsilon']:g} | {s['arm']} | {s['mean_seed_p95_absolute_error']:.4f} | {s['mean_stabilized_relative_mae']:.4f} | {s['mean_build_seconds']:.3f} | {1000*s['mean_serving_seconds']:.4f} | {1000*s['mean_steady_serving_seconds']:.4f} | {s['process_timing_seeds']}/{s['declared_seeds']} |")
    lines+=['','## Selected final support and arity strata','',
            'Zero: true count0; rare:1–50; common:>50. These are post-hoc diagnostics of fixed queries, not inputs to selection. Empty strata have no MAE. Median error was not persisted and is not recomputed.','',
            '| Epsilon | Method | Stratum | Queries | Covered | Mean MAE |','| --- | --- | --- | ---: | ---: | ---: |']
    for cid in unique:
        s=by_id[cid]
        for name,g in s.get('strata',{}).items():
            lines.append(f"| {s['epsilon']:g} | {s['arm']} | {name} | {g['queries']} | {g['covered']} | {fmt(g['mean_count_mae'])} |")
    lines+=['','## Selected final seeds','',
            '| Epsilon | Method | Seed | COUNT MAE | Complete bytes | Provenance |','| --- | --- | ---: | ---: | ---: | --- |']
    for cid in unique:
        for row in sorted((r for r in final['records'] if r['candidate']==cid),key=lambda r:r['seed']):
            if row['status']=='ok':
                lines.append(f"| {by_id[cid]['epsilon']:g} | {by_id[cid]['arm']} | {row['seed']} | {row['metrics']['count_mae']:.4f} | {row['retained_bytes']} | {row['provenance']} |")
    lines+=['','## Evidence and claim boundaries','',
            f"Original plan SHA-256: `{amendment['plan_sha256']}`.",
            f"Unchanged selection SHA-256: `{amendment['selection_sha256']}`.",
            f"Recovery amendment SHA-256: `{runner.digest(resumed/'amendment.json')}`.",
            f"Recovered final report SHA-256: `{runner.digest(resumed/'recovered_final.json')}`.",'',
            '- The post-interruption protocol amendment is explicit. Earlier interrupted outputs were not phase-sealed at the time; their bytes were captured and bound before remaining jobs ran. This is not a new independent final.',
            '- Count-only four-field categorical encoding, public clipping/grouping, public fixed N=50,000 and record-index-disjoint blocks do not establish chronological/independent traffic or user/IP privacy.',
            '- Pinned MBI is actual Private-PGM-family inference; AIM is unexecuted. The categorical CE+KL generator reuses upstream architecture with fixed small widths/training, not the full PrvTel pipeline. Its observed Torch zero-element warnings remain in logs; architecture/settings were not repaired or retuned after scoring.',
            '- Seeded research releases, exact validation-error selection and offline oracles do not establish certified end-to-end DP. Alternative arms/seeds are not jointly publishable at one printed epsilon. No new DP algorithm or state-of-the-art claim follows.',
            '- All final records/queries are now spent. Future tuning must acknowledge reuse and use an honestly new protocol for any fresh evaluation claim.',
            '- Earlier CIDDS COUNT/SUM studies and team GuardTel evaluations remain separate and were not rerun.',
            '- The export uses saved metrics and hashes only, without new fitting, predictions or rescoring. Public manifests omit raw data, models and per-query truths/predictions. Fresh-checkout full-result regeneration remains unproven.','']
    report_path.write_text('\n'.join(lines))
    manifest['outputs']={str(p.relative_to(runner.ROOT)):runner.digest(p) for p in [*out.iterdir(),report_path] if p.is_file()}
    runner.write_new(out/'source_manifest.json',manifest)
    print('Exported amended recovered final report: '+str(report_path))
    for row in selected:
        s=row['final']
        print(dict(epsilon=row['epsilon'],cap=row['cap_bytes'],method=s['arm'] if s else None,
                   final_mae=s.get('mean_count_mae') if s else None,eligible=row['final_eligible']))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--recovery',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True);args=parser.parse_args()
    build(args.recovery.resolve(),args.out.resolve(),args.report.resolve())
