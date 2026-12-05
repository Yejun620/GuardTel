"""Resume only CPU evaluation; verify original hashes offline, retain raw-read denial."""
import argparse
import copy
import os
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_ton_common import OUT,DEFS,PYTHON,CPU_ENV,FLAGS,read,write,sha,verify,now

RECOVERY_OUT=OUT/'conditional_recovered_v1'
RECOVERY_DEFS=DEFS/'conditional_recovered_v1'


def partition_inputs(files):
    serving={};offline={}
    for name,checksum in files.items():
        path=Path(name)
        path=path if path.is_absolute() else ROOT/path
        if path==ROOT/'data' or ROOT/'data' in path.parents:offline[name]=checksum
        else:serving[name]=checksum
    return serving,offline


def prepare():
    original=read(DEFS/'conditional/protocol.json')
    training=read(DEFS/'protocol.json')
    verify(training['files']);verify(training['protected_files'])
    verify(original['files']);verify(original['protected_files'])
    target=RECOVERY_DEFS/'protocol.json'
    if target.exists():
        current=read(target)
        verify(current['files']);verify(current['offline_input_files']);return
    if (OUT/'conditional/serving/features.json').exists():
        raise RuntimeError('Original serving output exists; inspect before recovery')
    before=read(OUT/'state.json')
    if before.get('status')!='failed':raise RuntimeError('Only the recorded failed evaluation may be recovered')
    current=copy.deepcopy(original)
    serving,offline=partition_inputs(current['files'])
    if set(offline)!={training['archive']['path']}:raise ValueError('Unexpected offline dependency split')
    query_source=DEFS/'conditional/queries.json';queries=read(query_source)
    write(RECOVERY_DEFS/'queries.json',queries,exclusive=True)
    if sha(RECOVERY_DEFS/'queries.json')!=original['queries_sha256']:raise ValueError('Queries changed during recovery')
    extra=[Path(__file__).resolve(),ROOT/'tests/test_app_paper_ton_recovery.py',
           DEFS/'conditional/protocol.json',DEFS/'protocol.json',RECOVERY_DEFS/'queries.json']
    serving.update({str(p.relative_to(ROOT)):sha(p) for p in extra})
    current.update(files=serving,offline_input_files=offline,
                   recovery_scope='File verification boundary only; original questions, banks, methods, tolerances, calibration algorithm and numerical code unchanged',
                   recovery_registered_utc=now(),prior_protocol_sha256=sha(DEFS/'conditional/protocol.json'))
    for key in ('sources','gates','serious_error','semantics','bounds','methods','query_count','query_seed','queries_sha256'):
        if current[key]!=original[key]:raise ValueError('Scientific registration changed: '+key)
    write(target,current,exclusive=True)
    write(RECOVERY_OUT/'recovery_manifest.json',dict(prior_state=before,prior_protocol_sha256=sha(DEFS/'conditional/protocol.json'),
        recovered_protocol_sha256=sha(target),offline_files=offline,raw_read_denial_preserved=True,
        no_predictions_or_evaluation_labels_existed=True,utc=now(),**FLAGS),exclusive=True)


def bind():
    import scripts.paper_conditional_common as common
    common.OUT=RECOVERY_OUT;common.DEFS=RECOVERY_DEFS
    import scripts.paper_conditional_run as runner
    import scripts.paper_conditional_serve as server
    runner.OUT=server.OUT=RECOVERY_OUT
    runner.DEFS=server.DEFS=RECOVERY_DEFS
    runner.os=os
    def child(stage):
        with (RECOVERY_OUT/(stage+'.log')).open('a') as log:
            subprocess.run([PYTHON,'-B',str(Path(__file__).resolve()),'--stage',stage],
                           cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)
    runner.child=child
    return runner,server


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--stage',choices=['features','decisions']);args=parser.parse_args()
    if args.stage:
        runner,server=bind()
        {'features':server.extract,'decisions':server.decide}[args.stage]()
        return
    prepare()
    write(OUT/'state.json',dict(status='recovering_conditional_cpu_evaluation',pid=os.getpid(),
          results_path=str(RECOVERY_OUT.relative_to(ROOT)),utc=now(),**FLAGS))
    try:
        runner,server=bind();runner.run()
        current=read(RECOVERY_DEFS/'protocol.json');verify(current['files']);verify(current['offline_input_files']);verify(current['protected_files'])
        write(OUT/'completed.json',dict(status='completed',results=str((RECOVERY_OUT/'evaluation/summary.json').relative_to(ROOT)),
              cpu_recovery_manifest=str((RECOVERY_OUT/'recovery_manifest.json').relative_to(ROOT)),utc=now(),**FLAGS),exclusive=True)
        write(OUT/'state.json',dict(status='completed',results_path=str(RECOVERY_OUT.relative_to(ROOT)),utc=now(),**FLAGS))
    except BaseException as exc:
        write(OUT/'state.json',dict(status='failed_in_cpu_recovery',error=repr(exc),utc=now(),**FLAGS));raise


if __name__=='__main__':main()
