#!/usr/bin/env python3
"""Persistent dependency queue: new seeds -> disjoint archive -> log-standard.

Explicit user authorization: start experiment1 now, then automatically 2 and3.
No calendar service or external messages. Never scores any final query suite.
"""
import argparse
import copy
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'src'))
OUT = ROOT / 'runs/team_experiment_sequence_2026-11-24'
STAGES = ('stage1_seed_extension', 'stage2_disjoint_archive', 'stage3_log_standard')
BASE_CONFIG = ROOT / 'configs/integration/team_resume_2026-11-21/native_scale100k_seed42.json'
CONTRACT = ROOT / 'configs/integration/team_scale_v2_2026-11-21/contract.json'
FLAGS = dict(final_queries_executed=0, privacy_guarantee_claimed=False,
             paper_numerical_reproduction_claimed=False)


def now():
    return datetime.now(timezone.utc).isoformat()


def digest(path):
    sha = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(2**20), b''):
            sha.update(block)
    return sha.hexdigest()


def write(path, value, exclusive=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, indent=2, allow_nan=False) + '\n'
    if exclusive:
        with path.open('x') as stream:
            stream.write(text)
    else:
        temporary = path.with_suffix(path.suffix + '.tmp')
        temporary.write_text(text)
        temporary.replace(path)


def verify(pins):
    for name, expected in pins.items():
        if digest(ROOT / name) != expected:
            raise ValueError('Sequence input changed: ' + name)


def source_pins():
    names = [BASE_CONFIG, CONTRACT, ROOT / 'configs/release/release_v1.json']
    names += [ROOT / p for p in (
        'scripts/run_team_experiment_sequence.py', 'scripts/team_sequence_worker.py',
        'scripts/team_sequence_postflight.py', 'scripts/run_prvtel_native_reference.py',
        'scripts/run_prvtel_pilot.py', 'scripts/native_reference_contract.py',
        'scripts/team_scale_postflight.py', 'scripts/check_team_integration.py',
        'scripts/analyze_team_uncertainty.py', 'scripts/build_team_summary.py',
        'scripts/build_team_tail_summary.py')]
    for directory in ('src/guardtel', 'app', 'studio', 'external/PrvTel/prvtel'):
        names.extend((ROOT / directory).rglob('*.py'))
    return {str(p.relative_to(ROOT)): digest(p) for p in names}


def config_for(stage, seed, archive_path, archive_sha):
    cfg = copy.deepcopy(json.loads(BASE_CONFIG.read_text()))
    cfg.update(name=f'{stage}_seed{seed}', seed=seed, input=archive_path, input_sha256=archive_sha,
               scope='Exploratory non-private sequence; public development/calibration only; no final scoring.')
    if stage == STAGES[2]:
        columns = cfg['transforms']['custom'][0]['columns']
        # Both custom passes use the same columns. Default standardizes embeddings.
        cfg['transforms'] = dict(default=[dict(method='standard')], custom=[
            dict(method='log', columns=columns), dict(method='standard', columns=columns)])
    return cfg


def choose_disjoint(total, excluded, count, seed):
    import numpy as np
    excluded = np.asarray(excluded, dtype=np.int64)
    if len(np.unique(excluded)) != len(excluded) or np.any(excluded < 0) or np.any(excluded >= total):
        raise ValueError('Invalid excluded source-row identities')
    eligible = np.ones(total, dtype=bool)
    eligible[excluded] = False
    if int(eligible.sum()) < count:
        raise ValueError('Insufficient disjoint source rows')
    return np.sort(np.random.default_rng(seed).choice(np.flatnonzero(eligible), count, replace=False))


def gpu_snapshot():
    raw = subprocess.check_output([
        'nvidia-smi', '--id=0', '--query-gpu=memory.free,memory.used,utilization.gpu',
        '--format=csv,noheader,nounits'], text=True, timeout=15)
    free, used, utilization = [int(v.strip()) for v in raw.strip().split(',')]
    return dict(free_mib=free, used_mib=used, utilization_percent=utilization)


def codec_preflight():
    """Check the proposed codec on the archive, without model/query evaluation."""
    import contextlib
    import dask
    import dask.dataframe as dd
    import numpy as np
    import pandas as pd
    sys.path.insert(0, str(ROOT / 'external/PrvTel'))
    from prvtel.data.preprocessing import preprocess_large_data
    cfg = config_for(STAGES[2], 42, 'unused', 'unused')
    columns = cfg['transforms']['custom'][0]['columns']
    original = json.loads(BASE_CONFIG.read_text())
    raw = pd.read_csv(ROOT / original['input'])[columns]
    with dask.config.set(scheduler='synchronous'), contextlib.redirect_stdout(sys.stderr):
        encoded, transforms, _, _ = preprocess_large_data(
            dd.from_pandas(raw, npartitions=1), cont_cols=columns, cat_cols=[],
            pre_proc_config=dict(custom=copy.deepcopy(cfg['transforms']['custom']), default=[]))
        decoded = encoded.compute().astype('float32')
        for transform in reversed(transforms):
            decoded = transform.inverse_transform(decoded)
    results = {}
    for column in columns:
        recovered = np.rint(decoded[column].to_numpy()).clip(0)
        values = raw[column].to_numpy()
        error = float(abs(recovered.sum()-values.sum()) / max(1, values.sum()))
        if not np.isfinite(recovered).all() or error > 1e-4:
            raise ValueError('Proposed codec failed its predefined roundtrip check: ' + column)
        results[column] = dict(sum_relative_error=error, fraction_exact=float(np.mean(recovered == values)))
    return dict(passed=True, columns=results, mechanism='Numeric-only native log then standard, float32 roundtrip',
                no_model_trained=True, no_query_suite_loaded=True, **FLAGS)


def prepare():
    if OUT.exists():
        raise FileExistsError('Sequence output already exists; never overwrite an earlier queue')
    from guardtel.contract import load_contract
    load_contract(require_frozen=True)
    contract = json.loads(CONTRACT.read_text())
    cfg = json.loads(BASE_CONFIG.read_text())
    raw = ROOT / 'data/raw/nf_unsw_nb15_v2/NF-UNSW-NB15-v2.csv'
    raw_meta = json.loads((raw.parent / 'manifest.json').read_text())
    if digest(raw) != raw_meta['csv_sha256']:
        raise ValueError('Original source archive changed')
    if digest(ROOT / cfg['input']) != cfg['input_sha256']:
        raise ValueError('Original 100k archive changed')
    release = json.loads((ROOT / 'configs/release/release_v1.json').read_text())
    missing = []
    protected = {}
    for path, expected in release['files'].items():
        if not (ROOT / path).exists():
            missing.append(path)
        elif digest(ROOT / path) != expected:
            raise ValueError('Existing release-pinned file changed: ' + path)
        else:
            protected[path] = expected
    final_dir = ROOT / 'runs/team_final_2026-11-22'
    for path in final_dir.glob('*.json'):
        protected[str(path.relative_to(ROOT))] = digest(path)
    # Old final artifacts are checksum protected only, never imported as evidence.
    codec_check = codec_preflight()
    metadata = dict(
        version='team-followup-sequence-v1', created_utc=now(),
        authorization='User requested immediate experiment1, then automatic2, then automatic3.',
        order=list(STAGES), seeds={STAGES[0]: [45, 46, 47], STAGES[1]: [42, 43, 44], STAGES[2]: [42, 43, 44]},
        epochs=200, batch_size=128, per_stage_jobs=3,
        original_archive=dict(path=cfg['input'], sha256=cfg['input_sha256']),
        second_archive=dict(source_path=str(raw.relative_to(ROOT)), source_sha256=raw_meta['csv_sha256'],
                            source_rows=raw_meta['csv_rows'], rows=100000, sampling_seed=20261124,
                            exclude_source_rows='data/processed/nf_unsw_nb15_v2/overnight_100k/source_rows.npy',
                            exclusion_sha256=digest(ROOT / 'data/processed/nf_unsw_nb15_v2/overnight_100k/source_rows.npy'),
                            scope='Disjoint records from the same dataset; not an external dataset or a temporal shift'),
        stage3_intervention='Replace GMM_log with log then standard for all five numeric fields; native model/loss unchanged',
        stage3_expected_codec_sum_relative_error_max=1e-4,
        metric_contract_sha256=digest(CONTRACT), calibration_rule=contract['threshold_rule'],
        summary_rule=contract['summary_rule'], checkpoint_rule='Same native training/checkpoint rule; no query-based checkpoint choice',
        quality_policy='Keep every seed/outcome; continue after technical success regardless of accuracy; no automatic promotion',
        resources=dict(allocator_cap=None, group_budget=None,
                       scheduling='Up to the three jobs belonging to the current stage; stages are sequential',
                       actual_free_memory_start_prerequisite_mib=1024,
                       headroom_basis='Previous whole-device three-process peak998MiB; start one job at a time with at least1GiB free'),
        files=source_pins(), protected_files=protected, preexisting_legacy_release_missing=missing,
        final_scoring_enabled=False, **FLAGS)
    OUT.mkdir(parents=True)
    write(OUT / 'codec_preflight.json', codec_check, exclusive=True)
    write(OUT / 'execution_manifest.json', metadata, exclusive=True)
    write(OUT / 'execution_manifest.sha256.json', dict(sha256=digest(OUT / 'execution_manifest.json')), exclusive=True)
    write(OUT / 'state.json', dict(state='prepared', stage=None,
                                  stages={name: 'queued' for name in STAGES}, **FLAGS))
    print(json.dumps(dict(state='prepared', path=str(OUT), order=list(STAGES)), indent=2))


def disjoint_archive(stage, manifest):
    import numpy as np
    import pandas as pd
    from guardtel.query import COLUMNS
    spec = manifest['second_archive']
    source = ROOT / spec['source_path']
    if digest(source) != spec['source_sha256'] or digest(ROOT / spec['exclude_source_rows']) != spec['exclusion_sha256']:
        raise ValueError('Second-archive sampling inputs changed')
    excluded = np.load(ROOT / spec['exclude_source_rows'])
    selected = choose_disjoint(spec['source_rows'], excluded, spec['rows'], spec['sampling_seed'])
    destination = stage / 'archive'
    destination.mkdir()
    parts, offset = [], 0
    for chunk in pd.read_csv(source, usecols=list(COLUMNS), chunksize=100000):
        lo, hi = np.searchsorted(selected, [offset, offset + len(chunk)])
        if hi > lo:
            parts.append(chunk.iloc[selected[lo:hi]-offset][list(COLUMNS)])
        offset += len(chunk)
    frame = pd.concat(parts, ignore_index=True)
    if offset != spec['source_rows'] or len(frame) != spec['rows'] or np.intersect1d(selected, excluded).size:
        raise ValueError('Disjoint sample failed row-identity checks')
    values = frame.to_numpy(float)
    if not np.isfinite(values).all() or np.any(values < 0) or not np.all(values == np.floor(values)):
        raise ValueError('Invalid sampled flow values')
    target = destination / 'selected.csv'
    frame.astype('int64').to_csv(target, index=False)
    np.save(destination / 'source_rows.npy', selected)
    write(destination / 'provenance.json', dict(**spec, selected_sha256=digest(target),
                                              overlap_with_original_100k=0,
                                              selected_rows_sha256=digest(destination / 'source_rows.npy'), **FLAGS))
    return target, digest(target)


def stage_manifest(name, manifest):
    stage = OUT / name
    path = stage / 'stage_manifest.json'
    if path.exists():
        specification = json.loads(path.read_text())
        verify(specification['files'])
        return specification
    stage.mkdir(parents=True)
    if name == STAGES[1]:
        archive, archive_sha = disjoint_archive(stage, manifest)
        import pandas as pd
        from scripts.build_team_summary import build_cells
        from scripts.build_team_tail_summary import build
        frame = pd.read_csv(archive)
        historical = dict(meta=dict(version='sequence-research-summary', archive_rows=len(frame),
                                    archive_sha256=archive_sha, epsilon_count=.5, epsilon_sum=.5,
                                    noise_seed=20261116, **{k: v for k, v in FLAGS.items() if k != 'final_queries_executed'}),
                          cells=build_cells(frame))
        summary = stage / 'summary_tail.json'
        write(summary, build(frame, historical, archive_sha), exclusive=True)
    else:
        archive = ROOT / manifest['original_archive']['path']
        archive_sha = manifest['original_archive']['sha256']
        summary = ROOT / 'runs/team_followup_2026-11-21/summary_tail_100k.json'
    contract = copy.deepcopy(json.loads(CONTRACT.read_text()))
    contract.update(archive_path=str(archive.relative_to(ROOT)), archive_sha256=archive_sha,
                    training_seeds=manifest['seeds'][name], reserved_final_scoring_enabled=False)
    jobs, pins = {}, {str(archive.relative_to(ROOT)): archive_sha,
                      str(summary.relative_to(ROOT)): digest(summary)}
    for seed in manifest['seeds'][name]:
        cfg_path = stage / 'configs' / f'seed{seed}.json'
        cfg = config_for(name, seed, str(archive.relative_to(ROOT)), archive_sha)
        write(cfg_path, cfg, exclusive=True)
        pins[str(cfg_path.relative_to(ROOT))] = digest(cfg_path)
        jobs[str(seed)] = dict(config=str(cfg_path.relative_to(ROOT)), config_sha256=digest(cfg_path),
                               out=str((stage / 'training' / f'seed{seed}').relative_to(ROOT)))
    specification = dict(stage=name, seeds=manifest['seeds'][name], archive_sha256=archive_sha,
                         contract=contract, summary=str(summary.relative_to(ROOT)),
                         jobs=jobs, files=pins, created_utc=now(), **FLAGS)
    write(path, specification, exclusive=True)
    return specification


def completed_job(job, epochs=200):
    path = ROOT / job['out']
    if not (path / 'summary.json').exists():
        return False
    summary = json.loads((path / 'summary.json').read_text())
    progress = json.loads((path / 'progress.json').read_text())
    return (summary['epochs'] == epochs and summary['training_rows'] == 100000
            and all(summary['checks'].values()) and progress['state'] == 'completed'
            and summary.get('runtime_resource_override', {}).get('allocator_cap', 'missing') is None)


def run_training(stage, specification, manifest, state):
    processes, handles = {}, []
    try:
        while True:
            verify(manifest['files'])
            verify(specification['files'])
            states, pending, live = {}, [], []
            starting = False
            for seed in specification['seeds']:
                job = specification['jobs'][str(seed)]
                path = ROOT / job['out'] / 'progress.json'
                progress = json.loads(path.read_text()) if path.exists() else dict(state='not_started')
                process = processes.get(seed)
                if process is not None:
                    code = process.poll()
                    if code not in (None, 0) or progress['state'] == 'failed':
                        raise RuntimeError(f'{stage.name} seed{seed} failed; see preserved seed log')
                    if code == 0 and not completed_job(job):
                        raise RuntimeError(f'{stage.name} seed{seed} exited without valid completion')
                    if code is None:
                        live.append(seed)
                        if not path.exists():
                            starting = True
                if completed_job(job) and (process is None or process.poll() == 0):
                    progress['state'] = 'completed'
                elif process is None:
                    if (ROOT / job['out']).exists():
                        raise RuntimeError('Incomplete previous run preserved; refusing duplicate training: ' + job['out'])
                    pending.append(seed)
                states[str(seed)] = {key: progress.get(key) for key in
                                     ('state', 'phase', 'completed_epochs', 'current_epoch', 'total_epochs',
                                      'elapsed_seconds', 'pid', 'batch', 'batches')}
            snapshot = gpu_snapshot()
            state.update(stage=stage.name, gpu=snapshot, jobs=states,
                         state='training' if live else 'waiting_for_gpu', updated_utc=now())
            if not pending and not live:
                return
            if pending and not starting and snapshot['free_mib'] >= 1024:
                seed = pending[0]
                job = specification['jobs'][str(seed)]
                log = (stage / f'seed{seed}_training.log').open('a')
                handles.append(log)
                env = {**os.environ, 'CUDA_VISIBLE_DEVICES': '0', 'PYTHONHASHSEED': str(seed),
                       'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUNBUFFERED': '1',
                       'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'}
                process = subprocess.Popen([sys.executable, '-B', 'scripts/team_sequence_worker.py',
                    '--config', job['config'], '--config-sha256', job['config_sha256'], '--out', job['out'],
                    '--minimum-free-mib', '1024'],
                    cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
                processes[seed] = process
                write(stage / f'seed{seed}_process.json', dict(pid=process.pid, started_utc=now(), **FLAGS))
                print(now(), 'Started', stage.name, seed, process.pid, flush=True)
            write(OUT / 'state.json', state)
            time.sleep(10)
    finally:
        # Never leave partially failed sibling jobs silently advancing the chain.
        if sys.exc_info()[0] is not None:
            for process in processes.values():
                if process.poll() is None:
                    process.terminate()
        for handle in handles:
            handle.close()


def run_cpu(stage, specification, state):
    handles, processes = [], []
    state.update(state='cpu_bank_generation', updated_utc=now())
    write(OUT / 'state.json', state)
    env = {**os.environ, 'CUDA_VISIBLE_DEVICES': '', 'PYTHONDONTWRITEBYTECODE': '1',
           'OMP_NUM_THREADS': '1', 'OPENBLAS_NUM_THREADS': '1', 'MKL_NUM_THREADS': '1'}
    try:
        for seed in specification['seeds']:
            log = (stage / f'seed{seed}_cpu.log').open('a'); handles.append(log)
            processes.append(subprocess.Popen([sys.executable, '-B', 'scripts/team_sequence_postflight.py',
                '--stage', str(stage), '--bank-seed', str(seed)], cwd=ROOT, env=env,
                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT))
        while any(p.poll() is None for p in processes):
            if any(p.poll() not in (None, 0) for p in processes):
                raise RuntimeError('CPU bank worker failed; see preserved per-seed log')
            time.sleep(5)
        if any(p.returncode != 0 for p in processes):
            raise RuntimeError('CPU bank worker failed')
    finally:
        if sys.exc_info()[0] is not None:
            for process in processes:
                if process.poll() is None:
                    process.terminate()
        for handle in handles:
            handle.close()
    if stage.name == STAGES[2]:
        for seed in specification['seeds']:
            codec = json.loads((stage / 'runtime' / f'seed{seed}' / 'codec_roundtrip.json').read_text())
            if any(v['sum_relative_error'] > 1e-4 for v in codec['columns'].values()):
                raise ValueError('Actual trained log-standard codec failed its predefined roundtrip check')
    state.update(state='cpu_evaluation', updated_utc=now())
    write(OUT / 'state.json', state)
    with (stage / 'cpu_evaluation.log').open('a') as log:
        subprocess.run([sys.executable, '-B', 'scripts/team_sequence_postflight.py', '--stage', str(stage)],
                       cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, check=True)
    result = json.loads((stage / 'comparison.json').read_text())
    if result['final_queries_executed'] != 0 or not result['all_seeds_reported']:
        raise ValueError('Stage did not satisfy the public-only/all-seed protocol')


def run():
    lock = (OUT / 'controller.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    manifest_path = OUT / 'execution_manifest.json'
    if digest(manifest_path) != json.loads((OUT / 'execution_manifest.sha256.json').read_text())['sha256']:
        raise ValueError('Execution manifest changed')
    manifest = json.loads(manifest_path.read_text())
    state = json.loads((OUT / 'state.json').read_text())
    state.update(pid=os.getpid(), started_utc=now(), **FLAGS)
    try:
        verify(manifest['files']); verify(manifest['protected_files'])
        for name in manifest['order']:
            if state['stages'][name] == 'completed':
                continue
            state.update(stage=name, state='preparing_stage', updated_utc=now())
            write(OUT / 'state.json', state)
            specification = stage_manifest(name, manifest)
            state['stages'][name] = 'running'
            run_training(OUT / name, specification, manifest, state)
            verify(manifest['files']); verify(specification['files'])
            run_cpu(OUT / name, specification, state)
            verify(manifest['files']); verify(specification['files']); verify(manifest['protected_files'])
            state['stages'][name] = 'completed'
            state.update(state='stage_completed', updated_utc=now())
            write(OUT / 'state.json', state)
            print(now(), 'Completed', name, flush=True)
        state.update(state='completed', stage=None, jobs={}, completed_utc=now(), updated_utc=now())
        write(OUT / 'state.json', state)
    except BaseException as error:
        state.update(state='failed', error=f'{type(error).__name__}: {error}', updated_utc=now())
        write(OUT / 'state.json', state)
        raise
    finally:
        lock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument('--prepare', action='store_true')
    action.add_argument('--run', action='store_true')
    action.add_argument('--status', action='store_true')
    args = parser.parse_args()
    if args.prepare:
        prepare()
    elif args.status:
        print((OUT / 'state.json').read_text())
    else:
        run()


if __name__ == '__main__':
    main()
