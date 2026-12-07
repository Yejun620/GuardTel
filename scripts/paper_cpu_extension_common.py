"""Versioned CPU-only follow-up. Never mutate or rerun legacy final suites."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts.paper_common import CPU_ENV, FLAGS, PYTHON, read, write, sha, verify, now

NAME = 'paper_cpu_extension_2026-12-06_v1'
_sandbox = os.environ.get('GUARDTEL_CPU_EXTENSION_SMOKE', '')
if _sandbox and _sandbox != 'integration': raise ValueError('Unknown smoke namespace')
_namespace = NAME + ('__smoke' if _sandbox else '')
OUT = ROOT / 'runs' / _namespace
DEFS = ROOT / 'configs' / _namespace
OLD = ROOT / 'configs/paper_submission_cpu_2026-12-05'
STUDY = ROOT / 'runs/paper_submission_cpu_2026-12-05'
ENV = dict(CPU_ENV, CUDA_VISIBLE_DEVICES='', OMP_NUM_THREADS='2',
           OPENBLAS_NUM_THREADS='2', MKL_NUM_THREADS='2', NUMEXPR_NUM_THREADS='2')
STAGES = [
    ('align_v2', []), ('histogram_residual', [1]), ('gate_diagnosis', [1, 2]),
    ('fresh_workload', []), ('fresh_calibration_evaluation', [4]),
    ('off_on', [1, 2, 5]), ('matched_comparison', [2, 5, 6]), ('stability', [2, 5]),
    ('auxiliary_ablation', [2, 5, 6]), ('error_attribution', [2, 5]),
    ('sampling_replication', [5]), ('richer_synopses', [4, 5]),
    ('official_fidelity', []), ('checkpoint_loss_diagnosis', []),
    ('third_dataset', []),
]
METHODS = ['primary_off', 'tvae_off', 'copula_off', 'simple_gate', 'cross_seed_gate',
           'grid_summary', 'histogram_summary'] + [
    f'{base}_{rule}' for base in ('grid', 'histogram')
    for rule in ('tvae', 'copula', 'both', 'calibrated', 'model_certificate')]


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def signature(q):
    return tuple(sorted((a['column'], a['operator'], a['value']) for a in q.get('predicates', [])))


def fresh_queries():
    """Broad public-literal stress workload; no data, model, or label inputs."""
    def atom(c, op, v): return dict(column=c, operator=op, value=int(v))
    parents = []
    for proto in (None, 6, 17):
        prefix = [] if proto is None else [atom('PROTOCOL', 'eq', proto)]
        for field, ranges in [
            ('L4_DST_PORT', [(0, 64), (64, 128), (128, 512), (512, 1024),
                             (1024, 4096), (4096, 16384), (16384, 65536)]),
            ('L4_SRC_PORT', [(0, 1024), (1024, 16384), (16384, 32768),
                             (32768, 49152), (49152, 65536)]),
            ('IN_PKTS', [(0, 3), (3, 9), (9, 33), (33, 129), (129, 65536)]),
        ]:
            for lo, hi in ranges:
                parents.append(prefix + [atom(field, 'ge', lo), atom(field, 'lt', hi)])
    ordered = sorted({digest(p)[:20] for p in parents}, key=lambda b: digest(['cpu-extension-split-v1', b]))
    calibration = set(ordered[:int(.7 * len(ordered))])
    result = []
    for parent in parents:
        block = digest(parent)[:20]
        for duration in (37, 419, 2381):
            for packets in (2, 11, 37):
                predicates = parent + [atom('FLOW_DURATION_MILLISECONDS', 'ge', duration),
                                       atom('OUT_PKTS', 'ge', packets)]
                specs = [dict(family='count'), dict(family='sum'),
                         dict(family='quantile', fields=['IN_BYTES'], q=.5),
                         dict(family='quantile', fields=['IN_BYTES'], q=.95),
                         dict(family='quantile', fields=['FLOW_DURATION_MILLISECONDS'], q=.95),
                         dict(family='frequency', fields=['IN_BYTES', 'OUT_PKTS'], bins=[3, 2])]
                for spec in specs:
                    q = dict(spec, predicates=predicates, block=block, group=digest(predicates)[:20],
                             template='public_broad_stress', grid_alignment='off_grid',
                             split='calibration' if block in calibration else 'evaluation')
                    q['id'] = digest(q)[:24]
                    result.append(q)
    assert len({q['id'] for q in result}) == len(result)
    return result


def freeze():
    target = DEFS / 'protocol.json'
    if target.exists():
        p = read(target); verify(p['code_files']); verify(p['protected_files'])
        return p
    old = read(OLD / 'protocol.json')
    verify(old['files']); verify(old['offline_input_files']); verify(old['protected_files'])
    cohorts = {}
    for label, spec in old['sources'].items():
        cohorts['cpu_' + label] = dict(spec, dataset=label, primary_generator='PrvTelCovarianceVAE', origin='cpu_v2')
    parents = [OLD / 'protocol.json']
    for platform in ('local', 'remote'):
        path = ROOT / f'configs/paper_submission_gpu_2026-12-05/{platform}/evaluation/protocol.json'
        gpu = read(path); verify(gpu['files']); verify(gpu['protected_files']); parents.append(path)
        for label, spec in gpu['sources'].items():
            cohorts[platform + '_' + label] = dict(spec, dataset='ton100k', origin=platform)
    archive_inputs = {}
    retained = {}
    summaries = {}
    for label, spec in old['sources'].items():
        archive_inputs[spec['archive']['path']] = spec['archive']['sha256']
        inventory = read(STUDY / f'synopses/{label}/selection.json')
        summaries[label] = dict(grid=str((STUDY / 'summaries' / spec['schema_source']).relative_to(ROOT)),
                                histogram=inventory['selected']['1048576']['histogram']['path'])
        for folder in summaries[label].values():
            retained.update({str(f.relative_to(ROOT)): sha(f) for f in (ROOT / folder).rglob('*') if f.is_file()})
    for spec in cohorts.values():
        for bank in spec['banks'].values():
            for name in bank.values(): retained[name] = sha(ROOT / name)
    fresh = fresh_queries()
    previous = [OLD / 'queries.json', ROOT / 'configs/paper_conditional_2026-12-04/queries.json',
                ROOT / 'configs/paper_calibration_expand_2026-12-05/queries.json',
                ROOT / 'configs/paper_submission_gpu_2026-12-05/queries.json']
    used = {signature(q) for f in previous for q in read(f)}
    if any(signature(q) in used for q in fresh): raise ValueError('Fresh predicate reused')
    write(DEFS / 'fresh_queries.json', fresh, exclusive=True)
    inputs = {str(f.relative_to(ROOT)): sha(f) for f in parents + previous + [DEFS / 'fresh_queries.json']}
    files = [ROOT / 'scripts' / n for n in ('paper_cpu_extension_common.py', 'paper_cpu_extension_worker.py', 'paper_cpu_extension_queue.py')]
    files += [ROOT / 'tests/test_app_cpu_extension.py', ROOT / 'app/submission_stats.py',
              ROOT / 'app/conditional_stats.py', ROOT / 'app/conditional_histogram.py',
              ROOT / 'scripts/paper_conditional_run.py', ROOT / 'scripts/paper_upstream.py']
    sampling_bundles={};diagnostic_inputs={}
    for cohort in ('cpu_ton100k','local_hidden256','remote_reg0'):
        sampling_bundles[cohort]={}
        for seed in (42,43,44):
            folder=bundle_for(cohorts[cohort]['banks'][str(seed)]['native'])
            manifest=read(folder/'manifest.json')
            sampling_bundles[cohort][str(seed)]=dict(path=str(folder.relative_to(ROOT)),manifest_sha256=sha(folder/'manifest.json'))
            diagnostic_inputs[str((folder/'manifest.json').relative_to(ROOT))]=sha(folder/'manifest.json')
            for name in manifest['files']:diagnostic_inputs[str((folder/name).relative_to(ROOT))]=sha(folder/name)
    for seed in (42,43,44):
        for epoch in (50,100,200,400):
            f=ROOT/f'runs/paper_submission_gpu_2026-12-05/local/out/trajectory_seed{seed}/checkpoint_epoch{epoch}.pth'
            diagnostic_inputs[str(f.relative_to(ROOT))]=sha(f)
        f=ROOT/f'runs/paper_submission_gpu_2026-12-05/local/payload/inputs/seed{seed}.npz'
        diagnostic_inputs[str(f.relative_to(ROOT))]=sha(f)
    files += [ROOT/'app/native_bundle.py',ROOT/'src/guardtel/generator.py',
              ROOT/'external/PrvTel/prvtel/models/VAE_corr.py',ROOT/'external/PrvTel/prvtel/models/VAE.py',
              ROOT/'scripts/build_grid_synopsis.py',ROOT/'scripts/build_submission_synopses.py']
    p = dict(version=NAME, registered_utc=now(), stages=[dict(number=i+1, name=n, depends_on=d) for i, (n,d) in enumerate(STAGES)],
             cohorts=cohorts, summaries=summaries, gates=old['gates'], serious_error=old['serious_error'],
             methods=METHODS, query_files=dict(aligned=str((OLD / 'queries.json').relative_to(ROOT)),
                 fresh=str((DEFS / 'fresh_queries.json').relative_to(ROOT))),
             inputs=inputs, retained_files=retained, archive_inputs=archive_inputs,
             sampling_bundles=sampling_bundles, offline_diagnostic_inputs=diagnostic_inputs,
             code_files={str(f.relative_to(ROOT)): sha(f) for f in files}, protected_files=old['protected_files'],
             scope='CPU-only registered follow-up. Aligned workload is post-hoc on explored questions; fresh public-broad stress workload is frozen before first scoring on explored archives. No independent-network or formal risk-guarantee claim.',
             statistical_scope='Context-block resampling conditional on each archive; overlapping predicates and repeated seeds are not independent Bernoulli trials.',
             selection='Evaluate all registered completed cohorts; no evaluation-label-based promotion or selective reporting.',
             resource_policy=dict(max_active_cpu_workers=1, blas_threads=2, torch_threads=1, cuda_visible_devices='', min_free_disk_gib=10),
             sampling=dict(cohorts=['cpu_ton100k', 'local_hidden256', 'remote_reg0'], seeds=[42,43,44],
                           generation_seeds=[2026120601,2026120602], rows=100000, batches=5),
             richer_summary=dict(levels=[1,2,3], budgets=[65536,131072,262144,1048576],
                 construction='Fixed public cut refinements, no workload/label inputs; choose finest feasible grid then largest archive-mass-ranked histogram prefix.'),
             external=dict(dataset='NF-CSE-CIC-IDS2018-v2', uuid='ce5161d0-ef9c-11ed-827d-e762de186848',
                 official_page='https://rdm.uq.edu.au/files/ce5161d0-ef9c-11ed-827d-e762de186848',
                 expected_rows=18893708, selected_rows=100000, selection_seed=2026120615,
                 compressed_limit_bytes=2*2**30, expanded_limit_bytes=20*2**30,
                 scope='Third-source synopsis-only validation; no third-source trained-model or DP claim.'), **FLAGS)
    write(target, p, exclusive=True)
    return p


def queries(workload): return read(ROOT / read(DEFS / 'protocol.json')['query_files'][workload])


def feature_path(bank, workload, batches=True):
    p = read(DEFS / 'protocol.json')
    key = digest([p['retained_files'][bank], sha(ROOT / p['query_files'][workload]), batches])[:32]
    return OUT / 'retained_features' / workload / (key + '.npz')


def nanfloat(x):
    import numpy as np
    return None if not np.isfinite(x) else float(x)


def evaluate_metric(points, status, truth, indices=None):
    """Rows may contain repeated training seeds; report their denominator explicitly."""
    import numpy as np
    point = np.asarray(points); status = np.asarray(status)
    reference = np.broadcast_to(truth['point'], point.shape)
    support = np.broadcast_to(truth['support'], point.shape)
    floor = np.broadcast_to(truth['floor'], point.shape)
    if indices is not None:
        point=point[...,indices];status=status[...,indices];reference=reference[...,indices]
        support=support[...,indices];floor=floor[...,indices]
    numeric=np.isfinite(point); defined=np.isfinite(reference); shown=status!=0
    wrong=numeric & defined & (np.abs(point-reference)>np.maximum(.5*np.abs(reference),floor))
    invalid=numeric & ~defined; false_empty=(status==2)&(support>0)
    unsafe=wrong|invalid|false_empty
    n=point.size; a=int(numeric.sum()); nd=int((numeric&defined).sum()); d=int(defined.sum()); served=int(shown.sum())
    return dict(query_seed_pairs=n,numeric_answers=a,numeric_coverage=a/n if n else None,
                defined_numeric_coverage=nd/d if d else None,serious_errors=int(wrong.sum()),
                numeric_risk=int(wrong.sum())/nd if nd else None,invalid_numeric_on_undefined=int(invalid.sum()),
                certified_empty_answers=int((status==2).sum()),service_answers=served,
                service_coverage=served/n if n else None,unsafe_answers=int(unsafe.sum()),
                service_risk=int(unsafe.sum())/served if served else None)


def bundle_for(bank):
    folder=(ROOT / bank).parent
    if (folder/'manifest.json').exists(): return folder
    if (folder/'training/manifest.json').exists(): return folder/'training'
    raise FileNotFoundError('No native sampling bundle: '+bank)
