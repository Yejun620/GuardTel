"""Repeat the original GMM_log 100-epoch recipe at seeds43/44 in sequence."""
from datetime import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import traceback

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'runs/nf_unsw_nb15_v2'
OUT = BASE / 'gmm100_stability_v1'
SESSION = 'cse310-prvtel-gmm-seeds'
QUERIES = ['tcp', 'udp', 'udp_destination_53', 'udp_in_bytes_under_1024', 'sum_in_bytes']
STATE = {}

def event(message):
    print(f'[{datetime.now():%Y-%m-%d %H:%M:%S}] [{SESSION}] {message}', flush=True)

def status(**updates):
    STATE.update(updates, updated_at=datetime.now().isoformat(timespec='seconds'))
    p = OUT / 'status.json.tmp'
    p.write_text(json.dumps(STATE, indent=2)+'\n')
    p.replace(OUT / 'status.json')

def checked(name):
    p = BASE / name
    s = json.loads((p/'summary.json').read_text())
    progress = json.loads((p/'progress.json').read_text())
    if progress['state'] != 'completed' or s['privacy'] != 'none' or not all(s['checks'].values()):
        raise RuntimeError('Incomplete or invalid run: '+name)
    q = {v['query']:v['relative_error'] for v in s['query_diagnostics']}
    return {'run':name, 'seed':s['seed'], 'score':statistics.mean(q[k] for k in QUERIES),
            'query_errors':q, 'training_reference_sha256':s['training_reference_sha256']}

def main():
    with (BASE/'gmm100_stability_v1.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
        if OUT.exists():
            raise RuntimeError('Output exists; refusing duplicate launch')
        for seed in (43,44):
            if (BASE/f'gmm100_seed{seed}').exists():
                raise RuntimeError('Run output exists; refusing overwrite')
        baseline = checked('pilot_nonprivate_seed42_e100')
        config_dir = ROOT/'configs/nf_unsw_nb15_v2/gmm100_stability_v1'
        frozen = json.loads((config_dir/'manifest.json').read_text())
        pin = subprocess.check_output(['git','-C',str(ROOT/'external/PrvTel'),'rev-parse','HEAD'], text=True).strip()
        if pin != frozen['upstream_commit']:
            raise RuntimeError('Upstream source pin changed')
        source = ROOT / frozen['input']
        if hashlib.sha256(source.read_bytes()).hexdigest() != baseline['training_reference_sha256']:
            raise RuntimeError('Input no longer matches seed42 archive')
        OUT.mkdir()
        status(state='running',stage='seed43',pid=os.getpid(),results=[baseline])
        for seed in (43,44):
            stage = f'seed{seed}'
            name = f'gmm100_seed{seed}'
            config = config_dir/f'seed{seed}.json'
            if hashlib.sha256(config.read_bytes()).hexdigest() != frozen['config_sha256'][str(seed)]:
                raise RuntimeError('Frozen configuration changed')
            status(stage=stage,current_run=name)
            event(stage+' start')
            env = dict(os.environ,GUARDTEL_TMUX_SESSION=SESSION,GUARDTEL_EPOCHS='100',
                       GUARDTEL_RUN_NAME=name,GUARDTEL_CONFIG=str(config),GUARDTEL_SEED=str(seed))
            subprocess.run(['bash','scripts/run_prvtel_tmux.sh'],cwd=ROOT,env=env,check=True)
            result = checked(name)
            resolved = json.loads((BASE/name/'resolved_config.json').read_text())
            actual = json.loads((BASE/name/'summary.json').read_text())
            if resolved != json.loads(config.read_text()) or result['seed'] != seed or actual['python_hash_seed'] != str(seed):
                raise RuntimeError('Resolved configuration or seed mismatch')
            if result['training_reference_sha256'] != baseline['training_reference_sha256']:
                raise RuntimeError('Input archive differs from seed42')
            status(results=STATE['results']+[result])
            event(stage+' done')
        event('comparison start')
        status(stage='comparison',current_run=None)
        scores = [r['score'] for r in STATE['results']]
        report = {'runs':STATE['results'],'mean_error':statistics.mean(scores),
                  'sample_std_error':statistics.stdev(scores),'development_queries':QUERIES,
                  'scope':'Non-private development archive queries; seed varies the entire embedding/preprocessing/training pipeline. No final-query results.'}
        (OUT/'comparison.json').write_text(json.dumps(report,indent=2)+'\n')
        lines = ['# Original GMM_log 100-epoch seed stability','','| Seed | Mean development relative error |','|---|---:|']
        lines += [f"| {r['seed']} | {r['score']:.2%} |" for r in report['runs']]
        lines += ['',f"Mean {report['mean_error']:.2%}; sample standard deviation {report['sample_std_error']:.2%}.",'',report['scope']]
        (OUT/'report.md').write_text('\n'.join(lines)+'\n')
        event('comparison done')
        event('diagnostics start')
        status(stage='diagnostics')
        cpu_env = dict(os.environ,CUDA_VISIBLE_DEVICES='',OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1')
        subprocess.run([str(Path.home()/'miniforge3/bin/conda'),'run','--no-capture-output','-n','cse310',
                        'python','scripts/analyze_prvtel_errors.py','--out',str(OUT/'diagnostics')],cwd=ROOT,env=cpu_env,check=True)
        event('diagnostics done')
        status(state='completed',stage='completed')
        event('queue completed')

if __name__ == '__main__':
    try:
        main()
    except BaseException as error:
        if STATE:
            status(state='failed',error=str(error))
        event(STATE.get('stage','initialization')+' FAILED')
        traceback.print_exc()
        raise
