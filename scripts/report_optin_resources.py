"""Export only sealed cost/integration aggregates; never execute queries."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel.serving_artifacts import sha256


def export(run,public,report):
    run,public,report=[Path(p).resolve() for p in (run,public,report)]
    if not run.is_relative_to(ROOT/'runs') or not public.is_relative_to(ROOT/'docs/results') or not report.is_relative_to(ROOT/'docs'):
        raise ValueError('Keep private inputs and public reports in their reviewed roots')
    if public.exists() or report.exists():raise FileExistsError('Preserve previous resource reports')
    seal=json.loads((run/'seal.json').read_text())
    for name,sha in seal['sha256'].items():
        if sha256(run/name)!=sha:raise ValueError('Resource seal drift: '+name)
    aggregate=json.loads((run/'aggregate.json').read_text());plan=json.loads((run/'plan.json').read_text())
    if aggregate['final_queries_evaluated'] or not aggregate['no_oracle_scoring'] or aggregate['thresholds_changed']:
        raise ValueError('Wrong resource-only scope')
    for name,sha in aggregate['source_hashes'].items():
        if sha256(ROOT/name)!=sha:raise ValueError('Resource source drift: '+name)
    summary={k:v for k,v in aggregate.items() if k!='process_runs'}
    summary['per_process']=[{k:v for k,v in r.items() if k!='warm_requests'} for r in aggregate['process_runs']]
    summary.update(source_revision=plan['source_revision'],source_plan_sha256=sha256(run/'plan.json'),
                   source_seal_sha256=sha256(run/'seal.json'),exporter_sha256=sha256(Path(__file__)))
    c=summary['modes']['consensus'];r=summary['modes']['reliability']
    def ms(value):return f'{value*1000:.2f}'
    def rss(values):return f'{min(values)/2**20:.2f}–{max(values)/2**20:.2f}'
    lines=['# Opt-in reliability API: paired resource results','',
           'The new bundle serves consensus by default and the frozen reliability rule only with `--policy reliability`. Its base is byte-identical to the original bundle. Six fresh CPU localhost processes ran in order C/R, R/C, C/R with identical common queries and cache budgets. All measurements are resource/integration checks on approved development requests, with no oracle/accuracy/final scoring.','',
           '| Common-workload observation | Default consensus | Opt-in reliability |',
           '| --- | ---: | ---: |',
           f"| Startup-to-health median, n=3 (ms) | {ms(c['startup']['median_seconds'])} | {ms(r['startup']['median_seconds'])} |",
           f"| First calibration request median, n=3 (s) | {c['first_calibration']['median_seconds']:.3f} | {r['first_calibration']['median_seconds']:.3f} |",
           f"| Warm request median, n=135 each (ms) | {ms(c['warm']['median_seconds'])} | {ms(r['warm']['median_seconds'])} |",
           f"| Warm nearest-rank p95, n=135 each (ms) | {ms(c['warm']['p95_seconds'])} | {ms(r['warm']['p95_seconds'])} |",
           f"| First validation-role request median, n=3 (s) | {c['first_validation']['median_seconds']:.3f} | {r['first_validation']['median_seconds']:.3f} |",
           f"| Sampled common two-role peak RSS range (MiB) | {rss(c['common_two_role_peak_main_rss_bytes'])} | {rss(r['common_two_role_peak_main_rss_bytes'])} |",'',
           '## Paired warm medians','',
           '| Pair | Process order | Consensus median (ms) | Reliability median (ms) | R minus C (ms) |',
           '| --- | --- | ---: | ---: | ---: |']
    for pair in summary['paired_warm_medians']:
        lines.append(f"| {pair['pair']} | {' then '.join(pair['order'])} | {ms(pair['warm_median_seconds']['consensus'])} | {ms(pair['warm_median_seconds']['reliability'])} | {ms(pair['reliability_minus_consensus_seconds'])} |")
    lines+=['','Every process contributes45 timed warm requests: five cycles across COUNT/SUM/MEAN ×arity1/2/3. All repeated responses within each process/mode were identical. Both modes rejected unknown definitions before model loading. The default rejected the new-family definition; the opt-in mode admitted it with the reviewed metadata.','',
            '## Additional role and retained bytes','',
            f"Reliability's third-role first-request median is **{r['first_new_development_role']['median_seconds']:.3f}s**, n=3. After that extra cache, full-process sampled peak RSS is **{rss(r['full_peak_main_rss_bytes'])}MiB**. These extra requests and samples are excluded from the common two-role comparisons.",'',
            f"The new bundle contains **{summary['bundle_bytes']:,} logical file bytes**, including the unchanged base's **{summary['unchanged_base_bytes']:,}bytes** and **{summary['overlay_and_manifest_bytes']:,} additional bytes** for overlay code, public rule/catalogue/config, guide and outer manifest. The compatible environment remains external and unchanged; this is not exclusive deployment storage or process memory.",'',
            '## Measurement scope','',
            'Three pairs are small desktop observations, not a statistical equivalence result or a production latency/throughput SLO. Alternating order reduces a simple order imbalance but does not reset OS caches or control host load, thermal state or affinity. First requests are process-cold and include model/cache initialization; warm requests recompute synthetic features, auxiliary counts and decisions. Differences include overlay verification/admission/metadata costs, not just score arithmetic.','',
            'RSS was sampled at intended20ms intervals with psutil, including descendants. It is not an exact kernel high-water mark, private heap or exclusive physical memory. Tree sums can double-count shared pages. Exact sample gaps/counts, phase peaks, maximum process counts, all categories, minima/maxima and runtime/hardware are in the aggregate JSON; no slow repetition was removed.','',
            'Both modes ran from a copied bundle outside the denied workspace, with raw/oracle reads blocked and no source-tree dependency. Servers were stopped after every process. The reliability mode remains explicit opt-in; the original API, scientific results, completed final and submission are unchanged. This measurement provides no additional accuracy or privacy claim.','',
            f"Source revision: `{summary['source_revision']}`. Opt-in artifact: `{summary['artifact_version']}`. Source seal SHA256: `{summary['source_seal_sha256']}`.",'',
            'Methods: [resource protocol](OPTIN_RESOURCE_PROTOCOL.md). Usage: [opt-in API guide](OPTIN_API.md). Evidence: [summary.json](results/optin_api_v1/summary.json).','']
    public.mkdir(parents=True)
    with report.open('x') as stream:stream.write('\n'.join(lines))
    summary['outputs']={str(report.relative_to(ROOT)):sha256(report)}
    with (public/'summary.json').open('x') as stream:json.dump(summary,stream,indent=2,allow_nan=False);stream.write('\n')
    print('Exported sealed opt-in resource/integration observations:',report)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('run','public','report'):parser.add_argument('--'+name,type=Path,required=True)
    args=parser.parse_args();export(args.run,args.public,args.report)
