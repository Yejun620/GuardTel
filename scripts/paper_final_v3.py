"""Final v3: integrate the 2026-12-09 CPU review results into the six-page report.

Starts from the validated Final v2 Overleaf ZIP, fills the four reserved slots
(equal byte budget, stricter tolerance, held-out check, reproduction) and
adjusts abstract, contributions and conclusion. Tables, figures and plotted
values stay unchanged. Every new prose number is recomputed here from the
bundled review aggregates (results/review_cpu/*.json, byte-identical to
docs/results/paper_review_cpu_2026-12-09_v1) or the existing evidence file.
No experiment, query execution or training is run.
"""
from collections import Counter
import csv
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.paper_common import CPU_ENV, FLAGS, PYTHON, now, read, sha, write
from scripts.finalize_guardtel_paper import table_checks, caption_checks
from scripts.verify_paper_draft9 import validate
from scripts.paper_final_v2 import compile_paper, number_tokens, derived_claims as v2_claims

PAPER = ROOT / 'paper'
OUT = ROOT / 'runs/paper_final_v3_2026-12-09'
ARCHIVE = PAPER / 'archive/final_v2_before_v3_2026-12-09'
TEMPLATE = PAPER / 'final_v3_template.tex'
REVIEW = ROOT / 'docs/results/paper_review_cpu_2026-12-09_v1'
REVIEW_FILES = ['rescore_summary.json', 'recertify_summary.json', 'storage_summary.json',
                'fresh_split_results.json', 'preregistration.json', 'reproduce_smoke.json']
ENV = dict(CPU_ENV, XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')
PDF_NAME, ZIP_NAME = 'GuardTel Final v3.pdf', 'GuardTel Final v3 Overleaf.zip'
SLOTS = ('equal-budget', 'strict-tolerance', 'fresh-split', 'reproduce')
DATASETS = ('new100k', 'ton100k', 'cic100k')  # UNSW, ToN, CIC
PREREG_SHA = 'f1dc9efb40dd6a72e7da1b80483e75d6920cac9abbc1e3d1b85c8ee056844df0'


def archive_previous():
    names = ['GuardTel Final v2.pdf', 'GuardTel Final v2 Overleaf.zip', 'main.tex', 'final_v2_template.tex',
             'finalization.json', 'results/final_v2_validation.json', 'results/final_v2_number_checks.json']
    marker = ARCHIVE / 'snapshot.json'
    if marker.exists():
        for name, digest in read(marker)['files'].items():
            assert sha(ARCHIVE / name) == digest, name
        return
    assert read(PAPER / 'finalization.json')['main_pdf_sha256'] == sha(PAPER / 'GuardTel Final v2.pdf')
    for name in names:
        target = ARCHIVE / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PAPER / name, target)
    write(marker, dict(files={n: sha(ARCHIVE / n) for n in names}, utc=now()))


def review_claims(stage):
    """Prose claims recomputed from the bundled review aggregates."""
    folder = stage / 'results/review_cpu'
    rescore, recert = read(folder / 'rescore_summary.json'), read(folder / 'recertify_summary.json')
    storage, split = read(folder / 'storage_summary.json'), read(folder / 'fresh_split_results.json')
    smoke = read(folder / 'reproduce_smoke.json')
    assert sha(folder / 'preregistration.json') == PREREG_SHA == split['preregistration_sha256']
    for name in ('rescore_summary.json', 'recertify_summary.json', 'storage_summary.json', 'fresh_split_results.json'):
        assert read(folder / name)['privacy_guarantee_claimed'] is False
    claims = []
    add = lambda text, source, value: claims.append(dict(text=text, source=source, value=value))
    p1, p2 = lambda v: f'{100 * v:.1f}', lambda v: f'{100 * v:.2f}'

    def rs(dataset, method, rho):
        rows = [r for r in rescore['rows'] if r['dataset'] == dataset and r['method'] == method
                and r['floors'] == 'primary' and r['rho'] == rho]
        assert len(rows) == 1, (dataset, method, rho)
        return rows[0]
    # (3) stricter tolerance: ordering, large histogram risk, model-only range, recertification
    rhos = (0.25, 0.1, 0.05)
    add('at 25\\%,\n10\\%, and 5\\%', 'rescore rho values', [0.25, 0.1, 0.05])
    triples = ['/'.join(p1(rs(d, 'large_histogram_summary', rho)['numeric_risk']) for d in DATASETS) + '\\%'
               for rho in rhos]
    add(f'becomes {triples[0]}, {triples[1]}, and {triples[2]}', 'rescore large_histogram_summary primary', triples)
    models = [rs(d, m, rho)['numeric_risk'] for d in DATASETS for m in ('primary_off', 'tvae_off', 'copula_off')
              for rho in rhos]
    for rho in rhos:  # ordering: every model-only risk exceeds every summary/checked policy risk
        for d in DATASETS:
            worst_summary = max(rs(d, m, rho)['numeric_risk'] for m in
                                ('grid_summary', 'histogram_summary', 'large_histogram_summary', 'large_histogram_both'))
            assert worst_summary < min(rs(d, m, rho)['numeric_risk'] for m in ('primary_off', 'tvae_off', 'copula_off'))
    add(f'against {round(100 * min(models))}--{round(100 * max(models))}\\% for model-only tables',
        'rescore primary/tvae/copula_off rho<=0.25', [min(models), max(models)])
    calibrated = rs('new100k', 'grid_calibrated', 0.1)
    assert rs('new100k', 'grid_calibrated', 0.5)['model_added_unsafe'] == 23
    add(f"reach {calibrated['model_added_unsafe']} unsafe of {calibrated['model_added_answers']} "
        f"({p1(calibrated['model_added_risk'])}\\%) at 10\\%", 'rescore new100k grid_calibrated rho=0.1',
        calibrated['model_added_risk'])

    def rc(dataset, rho):
        rows = [r for r in recert['rows'] if r['dataset'] == dataset and r['base'] == 'large_histogram'
                and r['floors'] == 'primary' and r['rho'] == rho]
        assert len(rows) == 1 and rows[0]['serious_errors'] == 0
        return rows[0]['coverage']
    ten = [rc(d, 0.1) for d in DATASETS]
    add('/'.join(p2(v) for v in ten) + '\\%\nat 10\\%', 'recertify large_histogram primary rho=0.1', ten)
    add(f'at {p2(min(ten))}--{p2(max(ten))}\\% coverage', 'recertify range (abstract)', [min(ten), max(ten)])
    # (2) equal byte budgets
    caps = [c for c in storage['caps'] if c.get('available')]

    def cap(dataset, kib, kind):
        rows = [c for c in caps if c['dataset'] == dataset and c['cap_kib'] == kib and c['kind'] == kind]
        assert len(rows) == 1, (dataset, kib, kind)
        return rows[0]['evaluation']
    model_caps = [c for c in caps if c['kind'].startswith('model_only')]
    assert min(c['cap_kib'] for c in model_caps) == 32 and max(c['cap_kib'] for c in model_caps) == 8192
    cov = [c['evaluation']['coverage'] for c in model_caps]
    risk = [c['evaluation']['risk'] for c in model_caps]
    add(f'reach\n{round(100 * min(cov))}--{round(100 * max(cov))}\\% coverage but '
        f'{round(100 * min(risk))}--{round(100 * max(risk))}\\% shown-answer risk at every cap from 32KiB to\n8MiB',
        'storage caps model_only_*', [min(cov), max(cov), min(risk), max(risk)])
    for kib in (256, 1024):
        values = [cap(d, kib, 'summary_only') for d in DATASETS]
        assert all(v['serious'] == 0 for v in values)
        add('/'.join(p1(v['coverage']) for v in values) + '\\%', f'storage summary_only {kib}KiB',
            [v['coverage'] for v in values])
    for kib in (256, 512):
        for d in DATASETS:
            assert cap(d, kib, 'guardtel_summary_then_both')['coverage'] < cap(d, kib, 'summary_only')['coverage']
    both, alone = cap('new100k', 512, 'guardtel_summary_then_both'), cap('new100k', 512, 'summary_only')
    add(f"UNSW {p1(both['coverage'])}\\% versus {p1(alone['coverage'])}\\% at 512KiB", 'storage new100k 512KiB',
        [both['coverage'], alone['coverage']])
    big = cap('new100k', 1024, 'guardtel_summary_then_both')
    gains = {d: [cap(d, k, 'guardtel_summary_then_both')['coverage'] - cap(d, k, 'summary_only')['coverage']
                 for k in (1024, 2048, 4096, 8192)] for d in DATASETS}
    assert all(0.005 < g < 0.015 for g in gains['new100k'])
    other = max(max(gains['ton100k']), max(gains['cic100k']))
    add(f"(97.0\\% at 1MiB, risk {p2(big['risk'])}\\%) and at most {100 * other:.2f} points\nelsewhere",
        'storage guardtel vs summary >=1MiB', [big['coverage'], big['risk'], other])
    assert p1(big['coverage']) == '97.0'
    # (4) pre-registered held-out check
    primary = next(m for m in split['metrics'] if m['method'] == 'grid_calibrated'
                   and m['stratum'] == 'evaluation_nonempty')['added']
    add(f"added {primary['n']} model answers with {primary['k']} serious errors ({p2(primary['rate'])}\\%;",
        'fresh_split grid_calibrated evaluation_nonempty added', primary['rate'])
    add(f"{p2(primary['cp95_lower'])}--{p2(primary['cp95_upper'])}\\%", 'fresh_split CP95',
        [primary['cp95_lower'], primary['cp95_upper']])
    rates = [s['added']['rate'] for s in split['sensitivity'] if s['stratum'] == 'evaluation_nonempty']
    assert len(rates) == 15
    add(f'gave {100 * min(rates):.0f}--{p1(max(rates))}\\%', 'fresh_split sensitivity 15 combos', [min(rates), max(rates)])
    # (5) reproduction
    steps = {s['step']: s['ok'] for s in smoke['steps']}
    assert all(ok for name, ok in steps.items() if name != 'prvtel_cpu_smoke') and steps['prvtel_cpu_smoke'] is False
    assert 'about 30 GPU-hours' in (ROOT / 'docs/REPRODUCE.md').read_text()
    add('about 30 GPU-hours', 'docs/REPRODUCE.md', 30)
    return claims


def check_numbers(stage, tex, previous):
    evidence = read(stage / 'results/draft9_evidence.json')
    flat = ' '.join(tex.split())
    claims = review_claims(stage)
    for item in claims:
        assert ' '.join(item['text'].split()) in flat, ('Derived claim not printed', item['text'])
    kept = [c for c in v2_claims(evidence) if ' '.join(c['text'].split()) in flat]
    old = number_tokens(previous)
    derived_text = ' '.join(c['text'] for c in claims)
    new = [t for t in number_tokens(tex) if t not in old]
    unexplained = [t for t in new if t not in derived_text]
    assert not unexplained, ('Untraceable new numbers', unexplained)
    for slot in SLOTS:
        assert tex.count(f'% SLOT: {slot} (filled, Final v3)') == 1, slot
    return dict(review_claims=claims, v2_claims_still_printed=len(kept), new_number_tokens=sorted(new),
                untraceable=0, slots_filled=list(SLOTS))


def package(stage, target):
    names = ['main.tex', 'supplement.tex', 'authors.tex', 'final_v3_template.tex',
             'figures/build_figures_final2.py', 'finalization.json',
             'results/draft9_evidence.json', 'results/draft9_claims.json',
             'results/final2_repeat_coverage.json', 'results/final2_plot_data.csv',
             'results/final2_figure_validation.json', 'results/final_v3_number_checks.json',
             'results/final_v3_validation.json'] + [f'results/review_cpu/{n}' for n in REVIEW_FILES]
    names += [f'figures/{name}_final2.{ext}' for name in ('architecture', 'coverage', 'retention', 'residual')
              for ext in ('pdf', 'svg')]
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as z:
        for name in names:
            z.write(stage / name, name)
        z.writestr('FINAL_README.txt',
            'Compile main.tex with pdfLaTeX in Overleaf. Six-page Final v3 (2026-12-09): Final v2 plus the '
            'CPU review results (equal byte budgets, stricter tolerances, pre-registered held-out check, '
            'reproduction notes). results/review_cpu holds the aggregate sources of the new numbers. '
            'Tables, figures and plotted values are unchanged. Regenerate vectors with: '
            'python figures/build_figures_final2.py. Raw archives, weights, generated tables and '
            'per-question labels are separate dependencies. Non-private eight-field PrvTel adaptation; '
            'no DP, PrvTel benchmark reproduction, or finite-sample risk guarantee is claimed.\n')


def build(publish=False):
    if (OUT / 'completed.json').exists():
        raise RuntimeError('Completed Final v3 snapshot is immutable; use a new namespace')
    archive_previous()
    stage = OUT / 'source'
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    with zipfile.ZipFile(ARCHIVE / 'GuardTel Final v2 Overleaf.zip') as z:
        assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in z.namelist())
        z.extractall(stage)
    for name in REVIEW_FILES:
        target = stage / 'results/review_cpu' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REVIEW / name, target)
    tex = TEMPLATE.read_text()
    previous = (ARCHIVE / 'main.tex').read_text()
    (stage / 'main.tex').write_text(tex)
    (stage / 'final_v3_template.tex').write_text(tex)
    for old in ('final_v2_template.tex', 'results/final_v2_number_checks.json', 'results/final_v2_validation.json'):
        (stage / old).unlink()
    assert sha(stage / 'results/draft9_evidence.json') == sha(PAPER / 'results/draft9_evidence.json')
    numbers = check_numbers(stage, tex, previous)
    write(stage / 'results/final_v3_number_checks.json', dict(numbers, utc=now(), **FLAGS))
    write(stage / 'draft9_generation.json', dict(
        main_tex_sha256=sha(stage / 'main.tex'), supplement_tex_sha256=sha(stage / 'supplement.tex'),
        authors_tex_sha256=sha(stage / 'authors.tex'), evidence_sha256=sha(stage / 'results/draft9_evidence.json'),
        parent_revision='Final v2; Final v3 CPU-review integration'))
    subprocess.run([PYTHON, '-B', 'figures/build_figures_final2.py'], cwd=stage, env=ENV, check=True,
                   capture_output=True, text=True)
    shutil.copyfile(stage / 'results/final2_plot_data.csv', stage / 'results/draft9_plot_data.csv')
    shutil.copyfile(stage / 'results/final2_figure_validation.json', stage / 'results/draft9_figure_validation.json')
    compile_paper(stage)
    validation = validate(stage, replay=False)
    pages = validation['pdfs'][0]['pages']
    assert pages == 6, f'Keep the report within six pages (got {pages})'
    tables = table_checks(stage)
    captions = caption_checks(stage)

    def csv_rows(path):
        with path.open() as f:
            return Counter(tuple(sorted(r.items())) for r in csv.DictReader(f))
    assert csv_rows(stage / 'results/final2_plot_data.csv') == csv_rows(PAPER / 'results/final2_plot_data.csv')
    figure_envs = lambda t: re.findall(r'\\begin\{figure\*?\}.*?\\end\{figure\*?\}', t, flags=re.S)
    table_envs = lambda t: re.findall(r'\\begin\{table\}.*?\\end\{table\}', t, flags=re.S)
    assert figure_envs(tex) == figure_envs(previous), 'Figures and captions must stay unchanged'
    assert table_envs(tex) == table_envs(previous), 'Tables must stay unchanged'
    report = dict(status='passed', revision='Final v3', source_validation=validation, all_table_checks=tables,
                  caption_checks=captions, number_checks=numbers, figures_and_tables_unchanged=True,
                  plotted_values_unchanged=True, main_pages=pages, review_sources={
                      n: sha(stage / 'results/review_cpu' / n) for n in REVIEW_FILES},
                  new_training_runs=0, new_query_executions=0, main_pdf_sha256=sha(stage / 'main.pdf'),
                  utc=now(), statistical_guarantee_claimed=False, **FLAGS)
    write(stage / 'results/final_v3_validation.json', report)
    manifest = dict(status='finalized', source_revision='Final v3', main_pages=pages, main_pdf=PDF_NAME,
                    main_pdf_sha256=sha(stage / 'main.pdf'), parent_pdf_sha256=sha(ARCHIVE / 'GuardTel Final v2.pdf'),
                    main_tex_sha256=sha(stage / 'main.tex'), authors_tex_sha256=sha(stage / 'authors.tex'),
                    evidence_sha256=sha(stage / 'results/draft9_evidence.json'),
                    validation_sha256=sha(stage / 'results/final_v3_validation.json'),
                    filled_slots=list(SLOTS), supplement_optional=True,
                    new_training_runs=0, new_query_executions=0, utc=now(), **FLAGS)
    write(stage / 'finalization.json', manifest)
    target = OUT / ZIP_NAME
    package(stage, target)
    replay = OUT / 'replay'
    if replay.exists():
        shutil.rmtree(replay)
    replay.mkdir()
    with zipfile.ZipFile(target) as z:
        assert not any(n.startswith(('runs/', 'data/')) or n.endswith(('.pth', '.pkl', '.npz')) for n in z.namelist())
        z.extractall(replay)
    subprocess.run([PYTHON, '-B', 'figures/build_figures_final2.py'], cwd=replay, env=ENV,
                   capture_output=True, text=True, check=True)
    assert (replay / 'results/final2_plot_data.csv').read_bytes() == (stage / 'results/final2_plot_data.csv').read_bytes()
    compile_paper(replay)
    for stem in ('main', 'supplement'):
        assert (replay / (stem + '_text.txt')).read_text() == (stage / (stem + '_text.txt')).read_text(), stem
    report['independent_source_rebuild'] = True
    write(stage / 'results/final_v3_validation.json', report)
    manifest.update(validation_sha256=sha(stage / 'results/final_v3_validation.json'), independent_source_rebuild=True)
    write(stage / 'finalization.json', manifest)
    package(stage, target)
    previews = OUT / 'previews'
    previews.mkdir(exist_ok=True)
    subprocess.run(['pdftoppm', '-png', '-r', '105', str(stage / 'main.pdf'), str(previews / 'page')],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if publish:
        for name in ('main.tex', 'finalization.json'):
            shutil.copyfile(stage / name, PAPER / name)
        for name in ('final_v3_number_checks.json', 'final_v3_validation.json'):
            shutil.copyfile(stage / 'results' / name, PAPER / 'results' / name)
        shutil.copyfile(stage / 'main.pdf', PAPER / PDF_NAME)
        shutil.copyfile(target, PAPER / ZIP_NAME)
        write(OUT / 'completed.json', dict(status='completed', pages=pages, pdf=PDF_NAME,
              pdf_sha256=sha(PAPER / PDF_NAME), zip_sha256=sha(PAPER / ZIP_NAME), utc=now(), **FLAGS))
    print(json.dumps(dict(status='published' if publish else 'validated_preview', pages=pages,
                          new_number_tokens=numbers['new_number_tokens'])))


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--publish', action='store_true')
    build(p.parse_args().publish)
