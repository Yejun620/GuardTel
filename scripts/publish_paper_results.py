"""Publish aggregate paper evidence and registrations; never raw rows or banks."""
import json
from pathlib import Path
import shutil
import subprocess
from scripts.paper_common import ROOT,FLAGS,read,write,sha,now
DEST=ROOT/'docs/results/paper_2026-12-05'


def run():
    manifest=DEST/'manifest.json'
    previous=read(manifest)['files'] if manifest.exists() else {}
    for name,expected in previous.items():
        if sha(DEST/name)!=expected:raise ValueError('Human publication edits preserved: '+name)
    files=[]
    studies=['paper_benchmark_2026-12-02','paper_tvae_2026-12-03','paper_extra_2026-12-03','paper_followup_2026-12-03',
             'paper_reliability_2026-12-03','paper_five_seed_2026-12-03','paper_cpu_finish_2026-12-04',
             'paper_conditional_2026-12-04','paper_ton_models_2026-12-04',
             'paper_calibration_expand_2026-12-05','paper_ton_remote_ablation_2026-12-05']
    allowed={'summary.json','metrics.json','official_fidelity.json','results.json','ablations_summary.json','combined_results.json',
             'independent_verification.json','paired_bootstrap.json','sensitivity_sources.json','descriptive_report_v1.json',
             'completion_audit.json','completed.json','gpu_completed.json','cpu_completed.json','recovery_manifest.json'}
    for study in studies:
        root=ROOT/'runs'/study
        for p in root.rglob('*.json'):
            rel=p.relative_to(root)
            if any(v in rel.parts for v in ('jobs','models','training','offline_labels','serving','verification','retained','correlation','bundles','payload','setup_attempt_1')):continue
            if p.name in allowed or (p.parent.name=='evaluation' and p.name.endswith(('_metrics.json','_paired.json'))):files.append(p)
        for name in ('state.json','gpu_state.json','cpu_state.json'):
            p=root/name
            if p.exists():files.append(p)
    hashes={};excluded=[]
    for source in dict.fromkeys(files):
        # Assert the exported objects are aggregate records, not scored query rows.
        value=read(source)
        def scored(obj):
            if isinstance(obj,dict):
                if ('id' in obj or 'query_id' in obj) and any(k in obj for k in ('truth','reference','estimate','point')):
                    return True
                return any(scored(v) for v in obj.values())
            elif isinstance(obj,list):
                return any(scored(v) for v in obj)
            return False
        if scored(value):excluded.append(str(source.relative_to(ROOT)));continue
        relative=source.relative_to(ROOT/'runs');target=DEST/relative
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
        hashes[str(relative)]=sha(target)
    finished=read(ROOT/'runs/paper_ton_models_2026-12-04/conditional_recovered_v1/evaluation/summary.json')
    calibration_root=ROOT/'runs/paper_calibration_expand_2026-12-05'
    current=dict(latest_completed_generator_study='paper_ton_models_2026-12-04/conditional_recovered_v1',
        latest_generator_results=finished,
        calibration_expansion=read(calibration_root/'state.json') if (calibration_root/'state.json').exists() else {},
        remote_paired_ablation=read(ROOT/'runs/paper_ton_remote_ablation_2026-12-05/state.json'),
        notes=['Original archives were previously explored; new registered query sets are not unseen datasets.',
               'Seed replications are not independent datasets. Serious-error tolerances are not exact equality.',
               'Raw archives, generated banks, checkpoints, per-query truth and user credentials are excluded.',
               'Current machine paths and environment-specific launchers require adaptation on another host.'],
        utc=now(),**FLAGS)
    write(DEST/'current_summary.json',current);hashes['current_summary.json']=sha(DEST/'current_summary.json')
    write(manifest,dict(files=hashes,excluded_scored_files=excluded,source_repository_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        scope='Aggregate snapshots only; full execution needs separately identified inputs',utc=now(),**FLAGS))
    print('Published',len(hashes),'aggregate files')


if __name__=='__main__':run()
