"""Frozen third-source transfer experiment, separate from all consumed finals."""
import copy
import hashlib
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts.paper_common import (PYTHON, BASELINE_PYTHON, CPU_ENV, FLAGS,
    read, write, sha, now, verify, protected_snapshot)

NAME = 'paper_cic_gpu_2026-12-07_v2'
OUT = ROOT / 'runs' / NAME
DEFS = ROOT / 'configs' / NAME
SEEDS = [42, 43, 44]
GPU_UUID = 'GPU-931669ab-e4a3-5c5a-857e-63a16d065f8b'
DRAW_BASE = 202612070
ENV = dict(CPU_ENV, PYTHONUNBUFFERED='1', NUMEXPR_NUM_THREADS='2')
DATASET = 'cic100k'
COHORT = 'cpu_' + DATASET


def jobs():
    profiles = [dict(id='profile_' + family, family=family, seed=20261207,
        epochs=2, profile=True, expected_gpu_mib=1024, process_limit_mib=1024)
        for family in ('native', 'tvae')]
    full = [dict(id=f'cic_{family}_{seed}', family=family, seed=seed,
        epochs=200 if family == 'native' else 300, profile=False,
        expected_gpu_mib=1024, process_limit_mib=1024)
        for family in ('native', 'tvae') for seed in SEEDS]
    return profiles + full


def native_source(source):
    anchor = "'dataset': 'NF-UNSW-NB15-v2'"
    if source.count(anchor) != 1:
        raise ValueError('Unexpected native metadata anchor')
    return source.replace(anchor, "'dataset': 'NF-CSE-CIC-IDS2018-v2'")


def eligible(job, done):
    return job['profile'] or {'profile_native', 'profile_tvae'} <= set(done)


def generation_seeds(seed):
    draws = [DRAW_BASE + seed * 10 + batch for batch in range(5)]
    if any(not 0 <= value < 2**32 for value in draws):
        raise ValueError('Generation seeds must fit NumPy uint32')
    return draws


def feature_path(bank, workload, batches=True):
    key = hashlib.sha256((str(bank) + ':' + workload + ':' + str(batches)).encode()).hexdigest()
    return OUT / 'features' / (key + '.npz')


def freeze():
    target = DEFS / 'protocol.json'
    if target.exists():
        p = read(target); verify(p['files']); verify(p['protected_files'])
        return p
    for job in jobs(): generation_seeds(job['seed'])
    registration = ROOT / 'runs/paper_cpu_extension_2026-12-06_v1/analysis/15_third_dataset.json'
    external = read(registration)
    archive = external['selected_archive']
    if sha(ROOT / archive['path']) != archive['sha256']:
        raise ValueError('Third-source archive changed')
    old_defs = ROOT / 'configs/paper_cpu_extension_2026-12-06_v1'
    previous = read(old_defs / 'protocol.json')
    query_source = ROOT / previous['query_files']['fresh']
    questions = read(query_source)
    write(DEFS / 'queries.json', questions, exclusive=True)
    inventory_path = ROOT / 'runs/paper_cpu_extension_2026-12-06_v1/external/synopses/selection.json'
    inventory = read(inventory_path)
    summaries = {kind: item['path'] for kind, item in inventory['selected']['1048576'].items()}
    for job in jobs():
        if job['family'] != 'native': continue
        cfg = copy.deepcopy(read(ROOT / 'configs/paper_ton_models_2026-12-04/native_template.json'))
        cfg.update(name=job['id'], seed=job['seed'], input=archive['path'],
            dataset='NF-CSE-CIC-IDS2018-v2',
            scope='Non-private eight-field CIC transfer; not a full PrvTel reproduction.')
        cfg['training']['epochs'] = job['epochs']
        cfg['generation']['rows'] = 200  # Smoke decode only; retained bank is sampled separately on CPU.
        write(DEFS / 'native' / (job['id'] + '.json'), cfg, exclusive=True)
    protected, missing = protected_snapshot()
    paths = [ROOT / 'scripts' / n for n in (
        'paper_cic_gpu_common.py', 'paper_cic_gpu_worker.py', 'paper_cic_gpu_queue.py',
        'paper_cic_gpu_evaluate.py', 'paper_common.py', 'paper_baselines.py',
        'paper_tvae_common.py', 'paper_tvae_train.py', 'run_prvtel_pilot.py',
        'prvtel_progress.py', 'paper_cpu_extension_worker.py', 'paper_cpu_extension_common.py',
        'paper_conditional_run.py', 'paper_serving_worker.py')]
    paths += [ROOT / 'app' / n for n in ('native_bundle.py', 'submission_stats.py',
        'conditional_histogram.py', 'conditional_stats.py', 'paper_stats.py')]
    paths += [ROOT / 'tests/test_app_cic_gpu.py', registration, inventory_path,
        ROOT / archive['path'], query_source, old_defs / 'protocol.json']
    paths += list((DEFS / 'native').glob('*.json')) + [DEFS / 'queries.json']
    paths += [f for folder in ('prvtel', 'scripts/port2vec')
        for f in (ROOT / 'external/PrvTel' / folder).rglob('*.py')]
    retained = {str(f.relative_to(ROOT)): sha(f) for name in summaries.values()
        for f in (ROOT / name).rglob('*') if f.is_file()}
    paths += [ROOT / name for name in retained]
    gates = copy.deepcopy(previous['gates'])
    # This rule requires three *other* models, as in the five-seed study.
    # With only three training seeds it must abstain; never silently relax it.
    p = dict(version=NAME, registered_utc=now(), archive=archive,
        dataset='NF-CSE-CIC-IDS2018-v2', seeds=SEEDS, jobs=jobs(), gpu_uuid=GPU_UUID,
        max_active_gpu_jobs=3, physical_reserve_mib=2048,
        deadline='2026-12-08T12:00:00+09:00',
        training=dict(native_epochs=200, tvae_epochs=300,
            recipe='Exact previous ToN hyperparameters, refit preprocessors on CIC for each seed.',
            checkpoint='Unchanged upstream best reconstruction checkpoint within the fixed budget.',
            selection='All registered seeds/methods reported; no held-out-label tuning or automatic promotion.'),
        retained=dict(batches=5, rows_per_batch=20000, total_rows=100000, latent_seed_base=DRAW_BASE),
        query_files={'transfer': str((DEFS / 'queries.json').relative_to(ROOT))},
        serious_error=previous['serious_error'], gates=gates,
        summaries={DATASET: summaries}, retained_files=retained,
        scope=('Exploratory third-source extension. Public query blocks, archive and synopsis-only '
            'results have already been examined. Frozen transfer of existing model/policy recipes, '
            'not an unseen-dataset or independent-confirmation claim. Calibration labels only '
            'set cutoffs; serving is sealed before independent scoring. Three seeds are repeated '
            'training runs, not independent query observations.'),
        copula='One deterministic fit, three generation repeats; not three independent model fits.',
        cross_seed_gate='Unchanged min_defined_native_peers=3; with 3 total seeds it abstains.',
        amendment=dict(previous='paper_cic_gpu_2026-12-07_v1',
            reason='Initial generation seed exceeded NumPy uint32 range. No full training had started.',
            prior_inputs='runs/paper_cic_gpu_2026-12-07_v1/frozen_inputs',
            previous_protocol_sha256=sha(ROOT/'configs/paper_cic_gpu_2026-12-07_v1/protocol.json')),
        files={str(f.relative_to(ROOT)): sha(f) for f in dict.fromkeys(paths)},
        protected_files=protected, previously_missing_files=missing,
        source_commit='6cbe6fa', upstream_main_commit='358a3569d2c94f7c1dfb2106eb0c32686c51d3e3',
        **FLAGS)
    write(target, p, exclusive=True)
    return p
