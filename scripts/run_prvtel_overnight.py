"""Bounded sequential non-private experiments after the current epoch sweep."""
from datetime import datetime
import copy
import fcntl
import json
import math
import os
from pathlib import Path
import subprocess
import time
import traceback

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'runs/nf_unsw_nb15_v2'
OUT = BASE / 'overnight_plan_v1'
SESSION = 'cse310-prvtel-overnight'
CONDA = Path.home() / 'miniforge3/bin/conda'
# Fixed development metric: no rare count=1 queries and no tautological all-flows count.
DEV_QUERIES = ['tcp', 'udp', 'udp_destination_53', 'udp_in_bytes_under_1024', 'sum_in_bytes']
STATUS = {}


def event(message):
    print(f'[{datetime.now():%Y-%m-%d %H:%M:%S}] [{SESSION}] {message}', flush=True)


def status(**updates):
    STATUS.update(updates)
    STATUS['updated_at'] = datetime.now().isoformat(timespec='seconds')
    temp = OUT / 'status.json.tmp'
    temp.write_text(json.dumps(STATUS, indent=2) + '\n')
    temp.replace(OUT / 'status.json')


def command(args, env=None):
    subprocess.run([str(a) for a in args], cwd=ROOT, env=env, check=True)


def cpu_script(name, *args):
    env = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1',
               PYTHONHASHSEED='42', CUDA_VISIBLE_DEVICES='')
    command([CONDA, 'run', '--no-capture-output', '-n', 'cse310', 'python', 'scripts/' + name, *args], env)


def summary(name):
    path = BASE / name
    progress = json.loads((path / 'progress.json').read_text())
    data = json.loads((path / 'summary.json').read_text())
    if progress['state'] != 'completed' or data['privacy'] != 'none' or not all(data['checks'].values()):
        raise RuntimeError(f'Run is incomplete/invalid: {name}')
    return data


def score(data):
    queries = {q['query']: q for q in data['query_diagnostics']}
    errors = []
    for name in DEV_QUERIES:
        q = queries[name]
        if q['true'] < 100 or q['relative_error'] is None or not math.isfinite(q['relative_error']):
            raise RuntimeError(f'Invalid/insufficient support for development score: {name}')
        errors.append(q['relative_error'])
    return sum(errors) / len(errors)


def train(stage, cfg):
    name = 'overnight_' + stage + '_seed' + str(cfg['seed'])
    config = OUT / (stage + '.json')
    config.write_text(json.dumps(cfg, indent=2) + '\n')
    status(stage=stage, current_run=name)
    event(stage + ' start')
    env = dict(os.environ, GUARDTEL_TMUX_SESSION=SESSION, GUARDTEL_EPOCHS=str(cfg['training']['epochs']),
               GUARDTEL_RUN_NAME=name, GUARDTEL_CONFIG=str(config), GUARDTEL_SEED=str(cfg['seed']))
    command(['bash', 'scripts/run_prvtel_tmux.sh'], env)
    data = summary(name)
    if (data['seed'] != cfg['seed'] or data['epochs'] != cfg['training']['epochs'] or
            data['python_hash_seed'] != str(cfg['seed'])):
        raise RuntimeError('Training seed/epoch mismatch')
    resolved = json.loads((BASE / name / 'resolved_config.json').read_text())
    if resolved['model'] != cfg['model'] or resolved['input'] != cfg['input']:
        raise RuntimeError('Resolved training configuration mismatch')
    result = {'run': name, 'score': score(data), 'config': copy.deepcopy(cfg)}
    results = STATUS.get('results', []) + [result]
    status(results=results)
    event(stage + ' done')
    return result


def main():
    BASE.mkdir(parents=True, exist_ok=True)
    with (BASE / 'overnight_plan_v1.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        OUT.mkdir(exist_ok=False)
        status(state='waiting', stage='dependency', pid=os.getpid(), results=[],
               development_queries=DEV_QUERIES, max_new_training_runs=6)
        event('dependency start')
        while not (BASE / 'epoch_comparison/report.md').exists():
            running = subprocess.run(['tmux', 'has-session', '-t', '=cse310-prvtel-sweep'], capture_output=True).returncode == 0
            if not running:
                raise RuntimeError('Dependency sweep ended without a completed comparison; inspect its logs')
            time.sleep(15)
        runs = ['pilot_nonprivate_seed42', 'pilot_nonprivate_seed42_e50', 'pilot_nonprivate_seed42_e100']
        originals = [summary(name) for name in runs]
        if len({s['training_reference_sha256'] for s in originals}) != 1:
            raise RuntimeError('Dependency runs have different reference data')
        event('dependency done')
        status(state='running', stage='audit')
        event('audit start')
        args = []
        for name in runs:
            args += ['--run', str(BASE / name)]
        try:
            cpu_script('audit_prvtel_pipeline.py', *args, '--out', str(OUT / 'pipeline_audit.json'))
        except subprocess.CalledProcessError:
            audit = json.loads((OUT / 'pipeline_audit.json').read_text())
            failures = [key for r in audit['runs'] for key, passed in r['checks'].items() if not passed]
            if not failures or any(not key.startswith('inverse_') for key in failures):
                raise RuntimeError('Audit has failures outside numeric inverse transforms; stop for inspection')
            event('audit: numeric inversion loss detected; validate explicit log_minmax configuration variant')
        cpu_script('probe_overnight_transforms.py', '--out', str(OUT / 'transform_probe.json'))
        probe = json.loads((OUT / 'transform_probe.json').read_text())
        if not probe['passed']:
            raise RuntimeError('Alternative transform probe failed')
        event('audit done')
        # Use an audited config variant for every new run; do not mix GMM baselines.
        cfg = probe['config']
        cfg['training']['epochs'] = 100
        cfg['generation']['rows'] = 20000
        baseline = train('logminmax_base', cfg)
        cpu_script('audit_prvtel_pipeline.py', '--run', str(BASE / baseline['run']),
                   '--out', str(OUT / 'variant_pipeline_audit.json'))
        status(baseline=baseline)
        candidates = [baseline]
        for stage, lr in [('lr300', 0.0003), ('lr100', 0.0001)]:
            candidate = copy.deepcopy(cfg)
            candidate['model']['model_kwargs']['lr'] = lr
            candidates.append(train(stage, candidate))
        chosen_lr = min(candidates, key=lambda x: x['score'])
        status(selected_learning_rate=chosen_lr)
        event('sample100k start')
        status(stage='sample100k')
        cpu_script('prepare_overnight_100k.py')
        event('sample100k done')
        scaled = copy.deepcopy(chosen_lr['config'])
        scaled['input'] = 'data/processed/nf_unsw_nb15_v2/overnight_100k/selected.csv'
        large = train('scale100k', scaled)
        # Audit new preprocessing artifacts before repeating the selected configuration.
        event('scale_audit start')
        cpu_script('audit_prvtel_pipeline.py', '--run', str(BASE / large['run']),
                   '--out', str(OUT / 'scale_pipeline_audit.json'))
        event('scale_audit done')
        selected = min([chosen_lr, large], key=lambda x: x['score'])
        status(selected_setting=selected)
        repeats = [selected]
        for seed in (43, 44):
            repeated = copy.deepcopy(selected['config'])
            repeated['seed'] = seed
            repeats.append(train('repeat' + str(seed), repeated))
        event('report start')
        import statistics
        scores = [r['score'] for r in repeats]
        result = {'selected_setting': selected, 'repetitions': repeats,
                  'mean_development_score': statistics.mean(scores),
                  'sample_std_development_score': statistics.stdev(scores),
                  'scope': 'Non-private developmental archive fidelity; no final held-out evaluation. Selection on seed42 is optimistic; repeats measure pipeline variability.',
                  'data_scale_caveat': 'Same epochs means 100k receives about 5x optimizer steps; data amount and update budget both change.',
                  'limitations': 'Only five common development queries; seed repetitions also change embeddings/preprocessing. No guarantee errors improve; no unbounded retraining.'}
        (OUT / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
        lines = ['# Overnight non-private experiment report', '', result['scope'], '',
                 'Score: mean absolute relative error on ' + ', '.join(DEV_QUERIES) + '.', '',
                 '| Run | Development score |', '|---|---:|']
        for r in STATUS['results']:
            lines.append(f"| {r['run']} | {r['score']:.2%} |")
        lines += ['', f"Selected: {selected['run']}",
                  f"Seed42/43/44 mean: {statistics.mean(scores):.2%}; sample standard deviation: {statistics.stdev(scores):.2%}.",
                  '', result['data_scale_caveat'], '', result['limitations']]
        (OUT / 'report.md').write_text('\n'.join(lines) + '\n')
        event('report done')
        status(state='completed', stage='completed', current_run=None)
        event('overnight completed')


if __name__ == '__main__':
    try:
        main()
    except BaseException as error:
        # Never overwrite a preexisting plan's status on a duplicate invocation.
        if STATUS:
            status(state='failed', error=str(error))
        event(STATUS.get('stage', 'initialization') + ' FAILED')
        event('overnight FAILED: ' + str(error))
        traceback.print_exc()
        raise
