"""Preregistered component ablation plus explicitly post-hoc CPU diagnostics."""
from pathlib import Path
from scripts.paper_common import ROOT,OUT as BASE,DEFS as BASE_DEFS,PYTHON,BASELINE_PYTHON,FLAGS,CPU_ENV,read,write,sha,now
from scripts.paper_tvae_common import OUT as TVAE
OUT=ROOT/'runs/paper_extra_2026-12-03'
DEFS=ROOT/'configs/paper_extra_2026-12-03'
SEEDS=[42,43,44]


def freeze():
    path=DEFS/'protocol.json'
    if path.exists():return read(path)
    files=[ROOT/'scripts'/n for n in ('paper_extra_common.py','paper_extra_cpu.py','paper_corr_ablation.py','paper_extra_queue.py')]
    files += [ROOT/'tests/test_app_paper_extra.py',ROOT/'external/PrvTel/prvtel/models/VAE_corr.py',
              ROOT/'external/PrvTel/prvtel/ml/training.py']
    sources={}
    for seed in SEEDS:
        source=ROOT/f'runs/team_scale100k_2026-11-21/native_seed{seed}'
        bundle=ROOT/f'runs/team_seed_stability_2026-11-21/100k/models/seed{seed}'
        if sha(source/'model.pth')!=sha(bundle/'model.pth'):raise ValueError('Matched baseline checkpoint differs')
        for name in ('preprocessors.pkl','model_init_params.pkl'):
            if sha(source/name)!=sha(bundle/name):raise ValueError('Matched preprocessing/initialization differs: '+name)
        manifest=read(bundle/'manifest.json')
        names=['training.parquet','model_init_params.pkl','preprocessors.pkl','resolved_config.json','summary.json']
        files += [source/n for n in names]
        files += [bundle/'manifest.json']+[bundle/n for n in manifest['files']]
        sources[str(seed)]=dict(training=str(source.relative_to(ROOT)),bundle=str(bundle.relative_to(ROOT)),
             encoded_sha256=sha(source/'training.parquet'),preprocessor_sha256=sha(source/'preprocessors.pkl'))
    protocol=dict(version='paired-correlation-penalty-off-v1',created_utc=now(),**FLAGS,
        seeds=SEEDS,epochs=200,batch_size=128,lr=.0005,
        hypothesis='Ablate covariance-matching penalties in the unchanged PrvTel covariance decoder; not an independent vanilla VAE implementation.',
        changes=dict(numeric_correlation_coefficient=[10,0],categorical_correlation_coefficient=[10,0]),
        unchanged=['Exact encoded training matrix','Frozen embedding/GMM preprocessors','Architecture and inference',
                   'Seed and initialization recipe','Batch order and optimizer','200 epochs','Upstream best-reconstruction checkpoint rule'],
        sample=dict(rows=100000,draws=5,rows_per_draw=20000,seed_base=202612020),
        scope='Supplemental component study registered after the base evaluation; no primary policy promotion or modification.',
        cpu_diagnostics='Post-hoc explanation and performance profiling; no policy fitting and no fresh final accuracy claim.',
        sources=sources,profile_seed=42,profile_epochs=2,
        scheduling=dict(max_ablation_jobs=2,max_before_tvae_training_completion=1,
            own_exclusive_job_cap=4,shared_own_job_cap=2,min_free_mib=2048,process_limit_mib=1024),
        files={str(f.relative_to(ROOT)):sha(f) for f in files})
    write(path,protocol,exclusive=True);return protocol


def verify(protocol):
    from scripts.paper_common import verify as checks
    checks(protocol['files'])
    base=read(BASE_DEFS/'protocol.json');checks(base['pinned_inputs']);checks(base['protected_files'])
