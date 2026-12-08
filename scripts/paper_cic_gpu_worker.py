"""One admitted TITAN job or the independent CPU Copula baseline."""
import argparse
import importlib.metadata
import os
from pathlib import Path
import resource
import sys
import time
import subprocess

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src'), str(ROOT / 'scripts')]
from scripts.paper_cic_gpu_common import *


def native(job, p):
    import numpy as np
    import torch
    from app.native_bundle import NativeBundleGenerator
    from app.paper_stats import COLUMNS
    destination = OUT / 'jobs' / job['id']; training = destination / 'training'
    original = ROOT / 'scripts/run_prvtel_pilot.py'
    sys.argv = [str(original), '--config', str(DEFS / 'native' / (job['id'] + '.json')),
        '--out', str(training)]
    exec(compile(native_source(original.read_text()), str(original), 'exec'),
        dict(__file__=str(original), __name__='__main__'))
    summary = read(training / 'summary.json')
    if (summary['source_sha256'] != p['archive']['sha256'] or
        summary['dataset'] != p['dataset'] or summary['epochs'] != job['epochs'] or
        summary['training_rows'] != 100000 or not all(summary['checks'].values())):
        raise ValueError('Native training did not match the registered archive/budget')
    if job['profile']:
        return dict(profile=True, training_seconds=summary['elapsed_seconds'],
            torch_peak_mib=summary['gpu_peak_allocated_mib'])
    names = ['model.pth', 'model_init_params.pkl', 'preprocessors.pkl', 'resolved_config.json']
    names += [f'{kind}_dim10_trees100_{suffix}' for kind in ('PORT', 'PROTOCOL')
        for suffix in ('ann.ann', 'idx_map.json')]
    write(training / 'manifest.json', dict(artifact_version=job['id'], dataset=p['dataset'],
        archive_sha256=p['archive']['sha256'], files={name: dict(sha256=sha(training / name),
        bytes=(training / name).stat().st_size) for name in names}, **FLAGS), exclusive=True)
    generator = NativeBundleGenerator(training, sha(training / 'manifest.json'))
    deltas = []; draws = []
    # CPU generation after training. Each bank has five distinct latent batch seeds.
    generator.model.to('cpu'); torch.cuda.empty_cache()
    for batch in range(5):
        draw = DRAW_BASE + job['seed'] * 10 + batch; draws.append(draw)
        rows = generator.sample(draw, 20000)
        values = np.asarray([[r[c] for c in COLUMNS] for r in rows], dtype='int64')
        if values.shape != (20000, 8) or np.any(values < 0):
            raise ValueError('Invalid decoded bank')
        deltas.append(values)
    path = destination / 'bank.npz'; np.savez_compressed(path, values=np.concatenate(deltas))
    return dict(bank=str(path.relative_to(ROOT)), bank_sha256=sha(path), generated_rows=100000,
        generation_seeds=draws, archive=p['archive'], model=str(training.relative_to(ROOT)),
        training_seconds=summary['elapsed_seconds'], torch_peak_mib=summary['gpu_peak_allocated_mib'])


def tvae(job, p):
    import torch
    import scripts.paper_tvae_train as impl
    target = OUT / 'jobs' / job['id']; defs = DEFS / 'tvae' / job['id']
    write(defs / 'protocol.json', dict(archive=p['archive'], epochs=300, profile_epochs=2,
        retained=p['retained'], code_files=p['files'], base_files={}, **FLAGS), exclusive=True)
    impl.OUT = target; impl.DEFS = defs
    original_cap = torch.cuda.set_per_process_memory_fraction
    def cap(fraction, device=None):
        total = torch.cuda.get_device_properties(0).total_memory
        return original_cap(min(fraction, 700 * 2**20 / total), device=device)
    torch.cuda.set_per_process_memory_fraction = cap
    result = impl.run(job['seed'], profile=job['profile'])
    directory = target / 'models' / ('profile' if job['profile'] else f"seed{job['seed']}")
    return dict(profile=job['profile'], training_seconds=result['total_seconds'],
        torch_peak_mib=result['torch_peak_allocated_mib'], archive=p['archive'],
        bank=str((directory / 'bank.npz').relative_to(ROOT)), bank_sha256=result['bank_sha256'],
        generated_rows=result['generated_rows'], model=str(directory.relative_to(ROOT)))


def copula(p):
    import random
    import numpy as np
    from sdv.metadata import SingleTableMetadata
    from sdv.single_table import GaussianCopulaSynthesizer
    from scripts.paper_baselines import source
    from app.paper_stats import COLUMNS
    directory = OUT / 'copula'
    if directory.exists(): raise FileExistsError('Preserve Copula attempt')
    directory.mkdir(parents=True); start = time.monotonic()
    frame = source(p); metadata = SingleTableMetadata(); metadata.detect_from_dataframe(frame)
    if metadata.primary_key is not None: metadata.remove_primary_key()
    for col in COLUMNS:
        metadata.update_column(column_name=col, sdtype='categorical' if col in COLUMNS[:3] else 'numerical')
    metadata.validate(); metadata.validate_data(frame)
    np.random.seed(202612025); random.seed(202612025)
    model = GaussianCopulaSynthesizer(metadata, default_distribution='beta',
        enforce_min_max_values=True, enforce_rounding=True)
    model.fit(frame); model.save(filepath=str(directory / 'model.pkl'))
    metadata.save_to_json(filepath=str(directory / 'metadata.json'))
    fit_seconds = time.monotonic() - start; banks = []
    for seed in SEEDS:
        values = []; draws = []
        for batch in range(5):
            draw = DRAW_BASE + seed * 10 + batch; draws.append(draw); model._set_random_state(draw)
            sampled = model.sample(num_rows=20000, batch_size=20000)
            a = sampled[list(COLUMNS)].to_numpy(dtype=float)
            if not np.isfinite(a).all() or np.any(a < 0) or np.any(a >= 2**63):
                raise ValueError('Invalid Copula sample; no silent clipping')
            values.append(np.rint(a).astype('int64'))
        path = directory / f'seed{seed}.npz'; np.savez_compressed(path, values=np.concatenate(values))
        banks.append(dict(seed=seed, path=str(path.relative_to(ROOT)), sha256=sha(path),
            rows=100000, generation_seeds=draws))
    write(directory / 'completed.json', dict(status='completed', fit_rows=len(frame),
        fit_seconds=fit_seconds, total_seconds=time.monotonic() - start,
        peak_rss_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
        model_sha256=sha(directory / 'model.pkl'), banks=banks,
        note=p['copula'], **FLAGS), exclusive=True)


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--id'); parser.add_argument('--copula', action='store_true')
    args = parser.parse_args(); p = read(DEFS / 'protocol.json')
    verify(p['files']); verify(p['protected_files'])
    if args.copula:
        copula(p); verify(p['files']); return
    job = next(j for j in p['jobs'] if j['id'] == args.id)
    sys.path.insert(0, '/home/yjlee/Main/Research/scheduling')
    from gpu_admission import wait_for_slot
    wait_for_slot(budget_mib=job['expected_gpu_mib'])
    uuid = subprocess.check_output(['nvidia-smi', '--id=0', '--query-gpu=uuid', '--format=csv,noheader'], text=True).strip()
    if uuid != p['gpu_uuid']: raise RuntimeError('Wrong physical GPU')
    directory = OUT / 'jobs' / job['id']
    directory.mkdir(parents=True, exist_ok=False)
    write(directory / 'started.json', dict(job=job, pid=os.getpid(), gpu_uuid=uuid, utc=now()), exclusive=True)
    start = time.monotonic()
    try:
        result = native(job, p) if job['family'] == 'native' else tvae(job, p)
        if not job['profile'] and result['generated_rows'] != 100000: raise ValueError('Wrong retained size')
        if result['torch_peak_mib'] >= job['process_limit_mib']: raise MemoryError('Profile allocation limit exceeded')
        verify(p['files']); verify(p['protected_files'])
        write(directory / 'completed.json', dict(status='completed', job=job, result=result,
            seconds=time.monotonic()-start, utc=now(), **FLAGS), exclusive=True)
    except BaseException as exc:
        write(directory / 'failed.json', dict(error=repr(exc), utc=now()), exclusive=True); raise


if __name__ == '__main__': main()
