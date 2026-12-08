"""Analysis (5): run the cheap reproduction steps and record pass/fail (smoke level, CPU only).
Writes only under runs/paper_review_cpu_2026-12-09_v1/reproduce/. Never touches existing run folders."""
from paper_review_cpu_common import *  # noqa: F401,F403
import shutil
import subprocess
import time
import numpy as np

R = OUT / 'reproduce'; PY = '/home/yjlee/miniforge3/envs/cse310/bin/python'
ENV = dict(os.environ, CUDA_VISIBLE_DEVICES='', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2', OPENBLAS_NUM_THREADS='2')
steps = []


def step(name, fn):
    t = time.time()
    try:
        detail = fn(); ok = True
    except Exception as e:  # record failure, keep going
        detail = repr(e)[:800]; ok = False
    steps.append(dict(step=name, ok=ok, seconds=round(time.time() - t, 1), detail=detail)); print(name, ok, detail if not ok else '', flush=True)


def raw_unsw():
    m = read(ROOT / 'data/raw/nf_unsw_nb15_v2/manifest.json')
    assert sha(ROOT / 'data/raw/nf_unsw_nb15_v2/NF-UNSW-NB15-v2.zip') == m['archive_sha256']
    assert sha(ROOT / 'data/raw/nf_unsw_nb15_v2/NF-UNSW-NB15-v2.csv') == m['csv_sha256']
    return 'zip and csv sha256 match data/raw/nf_unsw_nb15_v2/manifest.json'


def archives():
    p = read(FIVE / 'config/protocol.json')['cohorts']; out = {}
    for c, s in p.items():
        assert sha(ROOT / s['archive']['path']) == s['archive']['sha256']; out[c] = s['archive']['path']
    return out


def subset_rows():
    base = ROOT / 'data/processed/nf_unsw_nb15_v2/followup_disjoint_2026-12-03'
    a, b = np.load(base / '100000/source_rows.npy'), np.load(ROOT / 'data/processed/nf_unsw_nb15_v2/overnight_100k/source_rows.npy')
    import pandas as pd
    raw = pd.read_csv(ROOT / 'data/raw/nf_unsw_nb15_v2/NF-UNSW-NB15-v2.csv', usecols=['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES',
                      'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS'])
    sel = pd.read_csv(base / '100000/selected.csv')[list(raw.columns)]
    assert np.array_equal(raw.to_numpy()[a], sel.to_numpy()), 'selected rows differ from raw[source_rows]'
    return f'UNSW 100k archive equals raw rows at source_rows.npy; overlap with overnight_100k = {len(np.intersect1d(a, b))}'


def questions():
    from scripts.paper_cpu_extension_common import fresh_queries
    assert fresh_queries() == read(QUERIES); return 'fresh_queries() regenerates the registered 2,754-question workload exactly'


def grid_rebuild():
    from scripts.paper_baselines import source
    from scripts.build_grid_synopsis import build, public_cuts
    spec = read(FIVE / 'config/protocol.json')['cohorts']['cpu_new100k']
    d = R / 'grid_rebuild'
    if d.exists(): shutil.rmtree(d)
    build(source(spec), public_cuts('fine'), d / 'fine_grid', spec['archive']['sha256'])
    old, new = np.load(ROOT / 'runs/paper_submission_cpu_2026-12-05/summaries/new100k/fine_grid/cells.npz'), np.load(d / 'fine_grid/cells.npz')
    assert sorted(old.files) == sorted(new.files) and all(np.array_equal(old[k], new[k]) for k in old.files)
    return 'public fine grid rebuilt from the UNSW archive is array-identical to the retained one'


def features_and_scoring():
    r = subprocess.run([PY, '-B', 'paper_review_cpu_rescore.py'], cwd=ROOT / 'scripts', env=ENV, capture_output=True, text=True)
    assert r.returncode == 0 and 'all_ok True' in r.stdout, r.stderr[-500:]
    st = read(OUT / 'storage/storage_results.json')['checks']; assert all(c['prefix100k_matches_sealed_primary_points'] for c in st)
    return 'sealed decisions re-scored -> 69/69 paper Table III/Fig.4 rows identical; re-executing all 2,754 questions on every 100k bank reproduces sealed model points'


def tests():
    r = subprocess.run([PY, '-B', '-m', 'unittest', 'tests.test_app_cpu_extension', 'tests.test_app_cic5', 'tests.test_app_cic5_evaluation',
                        'tests.test_app_cic_gpu'], cwd=ROOT, env=ENV, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]; return r.stderr.strip().splitlines()[-1]


def figures():
    d = R / 'paper_copy'
    if d.exists(): shutil.rmtree(d)
    shutil.copytree(ROOT / 'paper', d, ignore=shutil.ignore_patterns('archive', '*.zip', '*.pdf'))
    shutil.copytree(ROOT / 'paper/figures', d / 'figures', dirs_exist_ok=True)
    r = subprocess.run([PY, '-B', 'figures/build_figures_final2.py'], cwd=d, env=ENV, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    import csv
    rows = lambda p: sorted(tuple(sorted(x.items())) for x in csv.DictReader(open(p)))
    assert rows(d / 'results/final2_plot_data.csv') == rows(ROOT / 'paper/results/final2_plot_data.csv')
    return 'build_figures_final2.py on a copy of paper/ regenerates identical plot data (final2_plot_data.csv)'


def prvtel_smoke():
    cfg = read(ROOT / 'configs/paper_cic_five_seed_2026-12-08_v2/native/cic_native_48.json')
    cfg.update(name='review_smoke', input=read(FIVE / 'config/protocol.json')['cohorts']['cpu_new100k']['archive']['path'])
    write(R / 'prvtel_smoke.json', cfg)
    out = R / 'prvtel_smoke_out'
    if out.exists(): shutil.rmtree(out)
    r = subprocess.run([PY, '-B', 'scripts/run_prvtel_pilot.py', '--config', str(R / 'prvtel_smoke.json'), '--out', str(out),
                        '--epochs', '2', '--limit-rows', '2000', '--generate-rows', '200'], cwd=ROOT, env=ENV, capture_output=True, text=True, timeout=1800)
    (R / 'prvtel_smoke.log').write_text(r.stdout[-5000:] + r.stderr[-5000:])
    assert r.returncode == 0, r.stderr[-800:]
    return '2-epoch, 2,000-row CPU PrvTel-adapted training + 200-row generation finished: ' + ', '.join(sorted(p.name for p in out.iterdir())[:8])


if __name__ == '__main__':
    R.mkdir(parents=True, exist_ok=True)
    for n, f in [('raw_unsw_checksums', raw_unsw), ('archive_checksums', archives), ('unsw_archive_from_raw', subset_rows),
                 ('question_workload', questions), ('grid_synopsis_rebuild', grid_rebuild), ('rescore_and_features', features_and_scoring),
                 ('pipeline_unit_tests', tests), ('paper_figures_on_copy', figures), ('prvtel_cpu_smoke', prvtel_smoke)]:
        step(n, f)
    write(R / 'smoke_results.json', dict(steps=steps, utc=now(), **FLAGS)); shutil.copyfile(R / 'smoke_results.json', PUB / 'reproduce_smoke.json')
