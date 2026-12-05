"""Repeat serving cost measurements through a small independent exec launcher.

The old Python-parent measurements can inherit the parent's high-water RSS on
Linux. GNU time forks from its small exec image, so both inner getrusage and
wait4 RSS describe the serving child instead of the large audit parent.
"""
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import read,write,sha,verify,CPU_ENV,PYTHON,FLAGS,now
OUT=ROOT/'runs/paper_draft4_2026-12-05/resource_v2'


def run():
    OUT.mkdir(parents=True,exist_ok=True)
    paths=[Path(__file__),ROOT/'scripts/submission_cpu_audit.py',ROOT/'app/submission_stats.py',ROOT/'app/conditional_histogram.py',
        ROOT/'configs/paper_submission_cpu_2026-12-05/protocol.json',ROOT/'configs/paper_submission_cpu_2026-12-05/queries.json']
    registration=OUT/'registration.json'
    if not registration.exists():write(registration,dict(registered_utc=now(),variants=['clipped_summary','hist_65536','native','guard_both'],
        repeats=3,serving_queries=256,files={str(f.relative_to(ROOT)):sha(f) for f in paths},
        reason='Independent GNU-time launcher avoids Python-parent peak-RSS inheritance; no policy, bank, query, or accuracy changes',**FLAGS),exclusive=True)
    p=read(registration);verify(p['files'])
    if (OUT/'results.json').exists():return
    rows=[]
    for cohort in ('new100k','ton100k'):
        for variant in p['variants']:
            for repeat in range(p['repeats']):
                log=OUT/f'{cohort}_{variant}_{repeat}.rss'
                cmd=['/usr/bin/time','-f','%M','-o',str(log),PYTHON,'-B',str(ROOT/'scripts/submission_cpu_audit.py'),
                    '--stage','latency_worker','--cohort',cohort,'--variant',variant]
                result=subprocess.run(cmd,cwd=ROOT,env=CPU_ENV,capture_output=True,text=True,check=True)
                import json
                r=json.loads(result.stdout);r.update(repeat=repeat,external_peak_rss_kib=int(log.read_text().strip()))
                if r['external_peak_rss_kib']<r['process_peak_rss_kib']:raise AssertionError('External RSS below inner high-water mark')
                rows.append(r)
    verify(p['files']);write(OUT/'results.json',dict(rows=rows,
        measurement='Fresh Python objects in a GNU-time child; OS page cache not flushed; shared host under concurrent training load',
        old_measurements_preserved='runs/paper_submission_audit_2026-12-05/latency_results.json',utc=now(),**FLAGS),exclusive=True)


if __name__=='__main__':run()
