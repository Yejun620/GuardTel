"""Export sealed resource measurements only; never start servers or score queries."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel.serving_artifacts import sha256
from guardtel.resource_audit import latency_summary


def export(run,out,report):
    run=Path(run).resolve();out=Path(out).resolve();report=Path(report).resolve()
    if out.exists() or report.exists():raise FileExistsError('Preserve prior resource exports')
    seal=json.loads((run/'seal.json').read_text())
    for name,sha in seal['sha256'].items():
        if sha256(run/name)!=sha:raise ValueError('Resource measurement drift: '+name)
    a=json.loads((run/'aggregate.json').read_text());plan=json.loads((run/'plan.json').read_text())
    if a['final_queries_evaluated'] or not a['no_oracle_scoring'] or a['thresholds_changed']:
        raise ValueError('Wrong resource-only scope')
    per_process=[]
    for i,r in enumerate(a['process_runs'],1):
        per_process.append(dict(process=i,startup_seconds=r['startup_seconds'],first_calibration_seconds=r['first_calibration_seconds'],
            first_validation_seconds=r['first_validation_seconds'],warm=latency_summary([q['seconds'] for q in r['warm_requests']]),
            peak_main_rss_bytes=r['peak_main_rss_bytes'],peak_tree_rss_bytes=r['peak_tree_rss_bytes'],
            memory_samples=r['samples'],maximum_sample_gap_seconds=r['maximum_sample_gap_seconds'],
            maximum_process_count=r['maximum_process_count'],phase_peak_rss_bytes=r['phase_peaks'],server_stopped=r['server_stopped']))
    summary={k:v for k,v in a.items() if k!='process_runs'};summary['per_process']=per_process
    summary['source_plan_sha256']=sha256(run/'plan.json');summary['source_seal_sha256']=sha256(run/'seal.json')
    summary['rss_definition_source']='https://raw.githubusercontent.com/giampaolo/psutil/release-6.1.0/psutil/__init__.py'
    lines=['# Frozen serving API: resource-cost audit','',
           'Three sequential process repetitions; development queries only. No oracle/accuracy scoring, final rerun or gate change.','',
           f"Artifact: `{a['artifact_version']}`. Platform: `{a['runtime']['platform']}`; Python3.12, psutil6.1.0. Hardware reports {a['hardware']['physical_cpus']} physical/{a['hardware']['logical_cpus']} logical CPUs and {a['hardware']['system_ram_bytes']/2**30:.1f} GiB system RAM.",'',
           '## Latency','',
           '| Phase | Samples | Minimum (ms) | Median (ms) | Nearest-rank p95 (ms) | Maximum (ms) |',
           '| --- | ---: | ---: | ---: | ---: | ---: |']
    for key,name in [('startup_to_health','Process creation to /health'),('first_calibration_request','First query: model + first role cache'),
                     ('first_validation_role_request','First query in second role'),('warm_all','Warm development requests')]:
        r=a[key];lines.append(f"| {name} | {r['n']} | {1000*r['minimum_seconds']:.2f} | {1000*r['median_seconds']:.2f} | {1000*r['p95_seconds']:.2f} | {1000*r['maximum_seconds']:.2f} |")
    lines+=['','The first query includes lazy imports/model loading, five4096-record batches, query/features/gate and HTTP round trip. Warm measurements reuse the sample cache, recompute the answer/features/auxiliary support, and include both Answer and Abstain. A new process does not reset filesystem/OS page caches. Three startup observations do not estimate a stable population tail.','',
            '| Warm query category | Samples | Median (ms) | p95 (ms) |','| --- | ---: | ---: | ---: |']
    for key,r in a['warm_by_aggregate_arity'].items():lines.append(f"| {key} | {r['n']} | {1000*r['median_seconds']:.2f} | {1000*r['p95_seconds']:.2f} |")
    lines+=['','## Sampled resident memory','',
            '| Process | Main peak (MiB) | Summed tree peak (MiB) | Samples | Largest interval (ms) | Max processes |',
            '| --- | ---: | ---: | ---: | ---: | ---: |']
    for r in per_process:
        lines.append(f"| {r['process']} | {r['peak_main_rss_bytes']/2**20:.2f} | {r['peak_tree_rss_bytes']/2**20:.2f} | {r['memory_samples']} | {1000*r['maximum_sample_gap_seconds']:.2f} | {r['maximum_process_count']} |")
    lines+=['','RSS is sampled every20ms from psutil `memory_info().rss`, reported in bytes by the [pinned6.1.0 implementation](https://raw.githubusercontent.com/giampaolo/psutil/release-6.1.0/psutil/__init__.py). These are observed resident-set peaks, not exact kernel high-water values, Python heap, unique private memory or RAM exclusively owned by the application. Shared pages can be counted more than once in tree sums. The observer process is excluded.','',
            '## Retained storage and environment','',
            '| Component | Bytes | Decimal MB |','| --- | ---: | ---: |']
    for key,n in a['bundle_storage_components'].items():lines.append(f'| {key} | {n:,} | {n/1e6:.3f} |')
    lines.append(f"| Complete49-file bundle | {a['bundle_bytes']:,} | {a['bundle_bytes']/1e6:.3f} |")
    e=a['environment_prefix']
    lines+=['',f"Environment prefix: {e['regular_file_paths']:,} regular-file paths; {e['logical_regular_path_bytes']:,} logical bytes ({e['logical_regular_path_bytes']/2**30:.3f} GiB); {e['unique_regular_inodes']:,} unique regular inodes; {e['unique_inode_allocated_bytes']:,} allocated bytes for those inodes. {e['symlinks_not_followed']:,} symlinks were not followed.",
            'Environment accounting is separate from the retained bundle. Hardlinks may be shared with conda caches outside the prefix, symlink targets/OS libraries are excluded, and the environment includes development dependencies. Do not interpret the sum as exclusively owned deployment storage or a minimal environment.','',
            '![Resource measurements](results/resource_audit_v1/costs.png)','',
            '## Scope and reproducibility','',
            'The fixed schedule selected the first public calibration query in each aggregate/arity category, warmed each once, then measured five cycles per process:135 warm requests. The second role was filled once per process. No records/labels were used to select queries; no slow requests were removed and repeated response hashes were stable. All three servers were stopped.',
            'The copied serving bundle ran from empty working directories with original-workspace and raw/offline-truth Python reads denied. These checks are not an OS sandbox. No final queries were sent, no oracle answers/errors were read, and all previous final artifacts remain unchanged.',
            'This is a small sequential local benchmark. CPU affinity, power/thermal conditions, hardware isolation and OS page-cache state were not controlled. Timing includes localhost/client overhead and the memory observer adds overhead. No concurrent-throughput, production-SLO, privacy or general portability claim follows. A separate baseline server was not measured; costs cannot be causally assigned solely to the consensus rule.',
            '', 'Protocol: [RESOURCE_AUDIT_PROTOCOL.md](RESOURCE_AUDIT_PROTOCOL.md). The ignored run preserves individual timings/logs; [summary.json](results/resource_audit_v1/summary.json) contains aggregate/per-process resources only. The exporter reads sealed measurements without rerunning requests.','']
    out.mkdir(parents=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(11,4.5))
    names=['Startup','First query','Warm median','Warm p95','New role']
    for r in per_process:
        values=[r['startup_seconds'],r['first_calibration_seconds'],r['warm']['median_seconds'],r['warm']['p95_seconds'],r['first_validation_seconds']]
        axes[0].plot(names,[1000*v for v in values],marker='o',label=f"Process {r['process']}")
    axes[0].set_yscale('log');axes[0].set_ylabel('Wall time (ms, logarithmic)');axes[0].set_title('Sequential development requests');axes[0].grid(alpha=.2);axes[0].legend()
    axes[1].bar([r['process'] for r in per_process],[r['peak_main_rss_bytes']/2**20 for r in per_process],color='#235789')
    axes[1].set_xticks([1,2,3]);axes[1].set_xlabel('Fresh server process');axes[1].set_ylabel('Observed peak RSS (MiB)');axes[1].set_title('20ms resident-memory sampling')
    fig.suptitle('Frozen GuardTel development API: local resource audit')
    fig.tight_layout(rect=[0,0,1,.94])
    for suffix in ('png','svg'):fig.savefig(out/f'costs.{suffix}',dpi=180)
    plt.close(fig)
    with report.open('x') as f:f.write('\n'.join(lines))
    summary['exporter_sha256']=sha256(__file__)
    summary['outputs']={str(p.relative_to(ROOT)):sha256(p) for p in [report,out/'costs.png',out/'costs.svg']}
    with (out/'summary.json').open('x') as f:json.dump(summary,f,indent=2,allow_nan=False);f.write('\n')
    print('Exported sealed resource audit:',report)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('run','out','report'):p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();export(a.run,a.out,a.report)
