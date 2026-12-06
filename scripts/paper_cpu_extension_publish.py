"""Export a completed-stage aggregate snapshot without changing the active queue."""
import argparse
from pathlib import Path
import shutil
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_cpu_extension_common import OUT,DEFS,NAME
from scripts.paper_common import read,write,sha,verify,now,FLAGS
from scripts.submission_publish import scored

DEST=ROOT/'docs/results'/NAME
ANALYSES={3:'03_gate_diagnosis',4:'04_fresh_workload',6:'06_off_on',7:'07_matched_residual',
    8:'08_stability',9:'09_auxiliary_ablation',10:'10_error_attribution',11:'11_sampling_replication',
    12:'12_richer_synopses',13:'13_official_fidelity',14:'14_checkpoint_loss_diagnosis',15:'15_third_dataset'}


def publish():
    protocol=read(DEFS/'protocol.json');verify(protocol['code_files']);verify(protocol['protected_files'])
    state=read(OUT/'state.json');done=set(state['completed']);manifest=DEST/'manifest.json'
    if manifest.exists():
        for name,digest in read(manifest)['files'].items():
            if sha(DEST/name)!=digest:raise ValueError('Edited public evidence preserved: '+name)
    files={};sources={}
    def export(source,relative,remove_examples=False):
        value=read(source)
        if remove_examples:
            value.pop('examples',None)
            value['publication_note']='Per-question failure examples omitted; aggregate attribution retained.'
        if scored(value):raise ValueError('Per-question scored data cannot be published: '+str(source))
        target=DEST/relative;write(target,value);files[relative]=sha(target)
        sources[relative]=dict(path=str(source.relative_to(ROOT)),sha256=sha(source),filtered=remove_examples)
    for stage,label in ANALYSES.items():
        if stage in done:export(OUT/'analysis'/(label+'.json'),'analysis/'+label+'.json',stage==10)
    for stage,workload,base in [(1,'aligned','grid'),(2,'aligned','histogram'),(5,'fresh','grid'),(5,'fresh','histogram')]:
        if stage not in done:continue
        for cohort in protocol['cohorts']:
            name=f'evaluation/{workload}/{cohort}_{base}.json'
            export(OUT/name,name)
    if 13 in done:
        for file in sorted((OUT/'fidelity').glob('*.json')):export(file,'fidelity/'+file.name)
    summary=dict(snapshot_utc=now(),queue_status_at_snapshot=state['status'],completed_stages=sorted(done),
        total_stages=15,active_stage_at_snapshot=state.get('active_stage'),
        failed_stages_at_snapshot=state['failed'],skipped_stages_at_snapshot=state['skipped'],
        registered_cohorts=len(protocol['cohorts']),fresh_query_count=len(read(DEFS/'fresh_queries.json')),
        query_splits_disjoint_by_parent_context=True,gpu_training_started_by_this_queue=0,
        protocol='configs/'+NAME+'/protocol.json',protocol_sha256=sha(DEFS/'protocol.json'),
        reproducibility='CPU queue/controller/worker and registered inputs are versioned; raw archives, checkpoints, generated banks and per-question labels are separate local dependencies.',
        status_note='This is a point-in-time snapshot of completed stages, not a live progress feed or a claim that all 15 stages are complete.',**FLAGS)
    write(DEST/'status.json',summary);files['status.json']=sha(DEST/'status.json')
    write(manifest,dict(files=files,sources=sources,snapshot_utc=now(),
        scope='Completed-stage aggregate results only; no raw records, weights, banks, per-question scored outputs, or smoke artifacts.',**FLAGS))
    print(__import__('json').dumps(dict(files=len(files),completed_stages=sorted(done),destination=str(DEST))))


if __name__=='__main__':
    argparse.ArgumentParser(description=__doc__).parse_args();publish()
