#!/usr/bin/env python3
"""Publish completed aggregate evidence; verification needs Python stdlib only."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]
PACKETS={
    'guard_automation_2026-11-27':[
        'report.json','state.json','design.json','controller_manifest.json','completion_analysis_2026-11-28.json',
        'independent_verification.json','gpu_independent_verification_2026-11-28.json','gpu_diagnostics.json',
        'resume_2026-11-28/manifest.json','resume_2026-11-28/original_failed_state.json',
        'stage1/report.json','stage2/policy.json','stage2/report.json','stage3/policy.json','stage3/report.json',
        'stage4/report.json','stage5/report.json','stage6/report.json','stage7/report.json','stage7/selection.json','stage8/report.json',
        'stage9/report.json','stage9/seed42/progress.json','stage9/seed42/evaluation/report.json',
        'stage10/report.json','stage10/seed42/progress.json','stage10/seed42/evaluation/report.json',
        'stage10/seed43/progress.json','stage10/seed43/evaluation/report.json',
        'stage10/seed44/progress.json','stage10/seed44/evaluation/report.json','stage11/report.json'],
    'guard_followup_2026-11-28':[
        'report.json','state.json','manifest.json','completion_evidence.json','independent_verification.json',
        'stage1/report.json','stage2/report.json','stage3/report.json','stage4/report.json',
        'stage4/error_fix/manifest.json','stage4/error_fix/report.json',
        'stage4/desktop.png','stage4/mobile.png','stage4/en_results.png','stage4/ko_results.png',
        'stage4/error_fix/ko_invalid_input.png','stage4/error_fix/worker_unavailable.png']}


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_packet(directory):
    manifest=json.loads((directory/'publication.json').read_text())
    for relative,entry in manifest['files'].items():
        path=directory/relative
        if path.is_symlink() or directory.resolve() not in path.resolve().parents:raise ValueError('Unsafe published evidence path')
        if digest(path)!=entry['sha256'] or path.stat().st_size!=entry['bytes']:raise ValueError('Published evidence changed: '+relative)
    return len(manifest['files'])


def main(verify_only):
    for name,names in PACKETS.items():
        target=ROOT/'docs/results'/name
        if verify_only:
            print(name,'verified files:',verify_packet(target));continue
        if target.exists():raise FileExistsError('Preserve published snapshot: '+str(target))
        source=ROOT/'runs'/name
        if json.loads((source/'state.json').read_text())['state']!='completed':raise ValueError('Only completed evidence can be shared')
        for relative in names:
            if not (source/relative).is_file():raise FileNotFoundError(source/relative)
        target.mkdir(parents=True);files={}
        for relative in names:
            src=source/relative;dst=target/relative;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
            files[relative]=dict(source_path=str(src.relative_to(ROOT)),sha256=digest(src),bytes=src.stat().st_size)
        manifest=dict(version='guardtel-aggregate-evidence-publication-v1',files=files,
            scope='Completed exploratory studies, aggregate diagnostics and rendered-demo checks; not a new final test.',
            local_reproduction='Training, generation and full diagnostic reruns require the hash-identified local run inputs. This publication can be verified without them.',
            raw_records_included=False,neural_weights_included=False,generated_banks_included=False,
            final_queries_executed=0,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
        (target/'publication.json').write_text(json.dumps(manifest,indent=2,allow_nan=False)+'\n')
        print(name,'published files:',verify_packet(target))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--verify',action='store_true');a=p.parse_args();main(a.verify)
