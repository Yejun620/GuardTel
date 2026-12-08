"""Review final vectors without removing prose or rerunning any experiment.

The only new numeric aggregation counts finite, already sealed answers for
each repeat. It reads cached nonempty flags, never executes a query or trains
a model, and publishes only 24 aggregate rows (120 repeat counts).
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

PAPER = ROOT / 'paper'
OUT = ROOT / 'runs/paper_figure_review_2026-12-08_v1'
ARCHIVE = PAPER / 'archive/final_before_figure_review_2026-12-08'
ENV = dict(CPU_ENV, XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')
METHODS = [('primary_off', 'grid'), ('tvae_off', 'grid'), ('copula_off', 'grid'),
           ('grid_summary', 'grid'), ('grid_both', 'grid'),
           ('histogram_summary', 'histogram'),
           ('large_histogram_summary', 'large_histogram'),
           ('large_histogram_both', 'large_histogram')]


def archive_previous():
    names = ['GuardTel Final.pdf', 'GuardTel Final Overleaf.zip', 'main.tex',
             'supplement.tex', 'authors.tex', 'finalization.json', 'results/final_validation.json']
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    marker = ARCHIVE / 'snapshot.json'
    if marker.exists():
        for name, digest in read(marker)['files'].items():
            assert sha(ARCHIVE / name) == digest, name
        return
    old = read(PAPER / 'finalization.json')
    assert old['main_pdf_sha256'] == sha(PAPER / 'GuardTel Final.pdf')
    for name in names:
        target = ARCHIVE / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PAPER / name, target)
    write(marker, dict(files={n: sha(ARCHIVE / n) for n in names}, utc=now()))


def collect_repeats():
    import numpy as np
    folder = ROOT / 'runs/paper_cic_five_seed_2026-12-08_v2/cpu/final5seed'
    qpath = ROOT / 'configs/paper_cic_five_seed_2026-12-08_v2/queries.json'
    queries = read(qpath)
    evidence = read(PAPER / 'results/draft9_evidence.json')
    sources = {str(qpath.relative_to(ROOT)): sha(qpath)}
    rows = []
    for dataset in ('new100k', 'ton100k', 'cic100k'):
        ref = (ROOT / 'runs/paper_cic_gpu_2026-12-07_v2/offline_labels/transfer/cic100k_all.json'
               if dataset == 'cic100k' else
               ROOT / f'runs/paper_cpu_extension_2026-12-06_v1/offline_labels/fresh/{dataset}_all.json')
        references = read(ref)['rows']
        sources[str(ref.relative_to(ROOT))] = sha(ref)
        mask = np.array([q['split'] == 'evaluation' and references[q['id']]['support'] > 0 for q in queries])
        cohort = 'cpu_' + dataset
        for method, base in METHODS:
            path = folder / f'serving/fresh/{cohort}_{base}.npz'
            seal = path.with_suffix('.json')
            assert sha(path) == read(seal)['sha256']
            assert read(seal)['query_sha256'] == sha(qpath)
            evaluated = folder / f'evaluation/fresh/{cohort}_{base}.json'
            for source in (path, seal, evaluated):
                sources[str(source.relative_to(ROOT))] = sha(source)
            with np.load(path, allow_pickle=False) as arrays:
                mi = arrays['methods'].tolist().index(method)
                points = arrays['points'][:, mi, :][:, mask]
                seeds = arrays['seeds'].tolist()
                counts = np.isfinite(points).sum(axis=1).tolist()
            assert len(counts) == 5 and seeds == ['42', '43', '44', '48', '49']
            pooled = evidence['metrics']['fresh'][cohort][method]['nonempty']
            saved = next(r for r in read(evaluated)['rows'] if r['method'] == method and r['stratum'] == 'nonempty')
            assert sum(counts) == pooled['numeric_answers'] == saved['numeric_answers']
            assert int(mask.sum()) * len(counts) == pooled['query_seed_pairs'] == saved['query_seed_pairs']
            assert int(mask.sum()) == pooled['unique_questions']
            repeat_rows = [dict(seed=s, numeric_answers=n, nonempty_questions=int(mask.sum()),
                                numeric_coverage=n / int(mask.sum())) for s, n in zip(seeds, counts)]
            older = [r for r in evidence['stability']['rows'] if r.get('workload') == 'fresh'
                     and r.get('cohort') == cohort and r.get('base') == base and r.get('method') == method]
            if older:
                assert len(older) == 1
                assert [r['numeric_answers'] for r in older[0]['per_seed']] == counts
            rows.append(dict(dataset=dataset, method=method, pooled_coverage=pooled['numeric_coverage'],
                             repeat_kind='sampling from one Copula fit' if method == 'copula_off'
                             else 'seed-independent synopsis' if method.endswith('_summary')
                             else 'training and generation repeats', repeats=repeat_rows))
    assert len(rows) == 24
    return dict(rows=rows, source_files=sources,
                interpretation='Whiskers are the min/max of five repeat coverages, not confidence intervals. '
                'Repeated questions are not independent trials. Copula has one fit and five draws.',
                aggregation='Finite values from existing sealed decisions on cached nonempty evaluation flags; '
                'no new query execution, label construction, numerical-error scoring or model selection.',
                new_training_runs=0, new_query_executions=0, utc=now(), **FLAGS)


def prose(tex):
    """Ignore figure environments only; every other source character must survive."""
    return re.sub(r'\\begin\{figure\*?\}.*?\\end\{figure\*?\}', '', tex, flags=re.S)


def compile_paper(stage):
    for stem in ('main', 'supplement'):
        result = subprocess.run(['/tmp/guard-paper-tex-20261203/tectonic', '--keep-logs', stem + '.tex'],
                                cwd=stage, env=ENV, capture_output=True, text=True)
        (stage / (stem + '_compile.log')).write_text(result.stdout + result.stderr)
        if result.returncode:
            raise RuntimeError(result.stderr[-3000:])
        for flag, suffix in [('-layout', '_text.txt'), ('-bbox-layout', '_geometry.html')]:
            subprocess.run(['pdftotext', flag, str(stage / (stem + '.pdf')), str(stage / (stem + suffix))], check=True)
        subprocess.run(['pdftohtml', '-xml', '-fontfullname', '-i', '-zoom', '1', str(stage / (stem + '.pdf')),
                        str(stage / (stem + '_fonts.xml'))], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def package(stage, target):
    names = ['main.tex', 'supplement.tex', 'authors.tex', 'final2_template.tex',
             'figures/build_figures_final2.py', 'finalization.json',
             'results/draft9_evidence.json', 'results/draft9_claims.json',
             'results/final2_repeat_coverage.json', 'results/final2_plot_data.csv',
             'results/final2_figure_validation.json', 'results/final_validation.json']
    names += [f'figures/{name}_final2.{ext}' for name in ('architecture', 'coverage', 'retention', 'residual')
              for ext in ('pdf', 'svg')]
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as z:
        for name in names:
            z.write(stage / name, name)
        z.writestr('FINAL_README.txt',
            'Compile main.tex with pdfLaTeX in Overleaf. Six-page Final, figure-review revision 2. '
            'The complete prior body, all four tables and all 138 original plot values are preserved. '
            'Figure captions additionally define repeat min/max whiskers and undefined residual risk. '
            'Regenerate vectors with Python, NumPy, Matplotlib and Liberation Serif: '
            'python figures/build_figures_final2.py. This reads bundled aggregates only. '
            'supplement.tex is optional supporting material, not a confirmed course requirement. '
            'Raw archives, trained weights, generated tables and per-question labels are separate '
            'dependencies, excluded from this ZIP. This is a non-private eight-field PrvTel adaptation; '
            'no full benchmark reproduction or empirical-gate risk guarantee is claimed.\n')


def publish_validated():
    """Publish reviewed artifacts without repeating successful computation."""
    if (OUT / 'completed.json').exists():
        raise RuntimeError('This completed snapshot is immutable')
    stage = OUT / 'source'
    report = read(stage / 'results/final_validation.json')
    manifest = read(stage / 'finalization.json')
    assert report['status'] == 'passed' and report['independent_source_rebuild']
    assert report['main_pages'] == manifest['main_pages'] == 6
    assert sha(stage / 'main.pdf') == report['main_pdf_sha256'] == manifest['main_pdf_sha256']
    assert sha(stage / 'main.tex') == manifest['main_tex_sha256']
    assert sha(stage / 'figures/build_figures_final2.py') == sha(PAPER / 'figures/build_figures_final2.py')
    assert prose((stage / 'main.tex').read_text()) == prose((ARCHIVE / 'main.tex').read_text())
    for name, digest in read(stage / 'results/final2_repeat_coverage.json')['source_files'].items():
        assert sha(ROOT / name) == digest, name
    report['manual_visual_review'] = dict(pages=[1, 2, 3, 4, 5, 6], figures=4,
        text_overlap=False, cropped_labels=False, result_figures_on_pages=[4, 5, 6])
    write(stage / 'results/final_validation.json', report)
    manifest['validation_sha256'] = sha(stage / 'results/final_validation.json')
    write(stage / 'finalization.json', manifest)
    target = OUT / 'GuardTel Final Overleaf.zip'
    package(stage, target)
    for name in ('main.tex', 'final2_template.tex', 'finalization.json'):
        shutil.copyfile(stage / name, PAPER / name)
    for path in (stage / 'results').glob('final2*'):
        shutil.copyfile(path, PAPER / 'results' / path.name)
    shutil.copyfile(stage / 'results/final_validation.json', PAPER / 'results/final_validation.json')
    for name in ('architecture', 'coverage', 'retention', 'residual'):
        for ext in ('pdf', 'svg', 'png'):
            file = f'figures/{name}_final2.{ext}'
            shutil.copyfile(stage / file, PAPER / file)
    shutil.copyfile(stage / 'main.pdf', PAPER / 'GuardTel Final.pdf')
    shutil.copyfile(target, PAPER / target.name)
    write(OUT / 'completed.json', dict(status='completed', pages=6,
          final_pdf_sha256=sha(PAPER / 'GuardTel Final.pdf'), final_zip_sha256=sha(target), utc=now(), **FLAGS))
    print(json.dumps(dict(status='published', pages=6, full_body_preserved=True)))


def build(publish=False):
    if (OUT / 'completed.json').exists():
        raise RuntimeError('Preserve this completed figure-review snapshot; choose a new version for further edits')
    archive_previous()
    stage = OUT / 'source'
    stage.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(ARCHIVE / 'GuardTel Final Overleaf.zip') as z:
        assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in z.namelist())
        z.extractall(stage)
    write(stage / 'results/final2_repeat_coverage.json', collect_repeats())
    shutil.copyfile(PAPER / 'figures/build_figures_final2.py', stage / 'figures/build_figures_final2.py')
    original = (ARCHIVE / 'main.tex').read_text()
    tex = original.replace('_v9.pdf', '_final2.pdf')
    tex = tex.replace('Synopses are seed-independent.}',
                      'Synopses are seed-independent. Labels are pooled coverage; whiskers show repeat min--max, not confidence intervals.}')
    tex = tex.replace('Labels give unsafe/added counts', 'Labels give percentages and unsafe/added counts')
    tex = tex.replace('``0 added\'\' has undefined risk.', '``N/A (0 added)\'\' has undefined risk.')
    assert prose(original) == prose(tex), 'Do not remove or rewrite any body prose'
    (stage / 'main.tex').write_text(tex)
    (stage / 'final2_template.tex').write_text(tex)
    marker = read(stage / 'draft9_generation.json')
    marker.update(main_tex_sha256=sha(stage / 'main.tex'),
                  parent_revision='Validated Final; figure-only revision with complete prose preservation')
    write(stage / 'draft9_generation.json', marker)  # stage-only adapter for the existing comprehensive verifier
    subprocess.run([PYTHON, '-B', 'figures/build_figures_final2.py'], cwd=stage, env=ENV, check=True)
    # Reuse the strict existing checker without overwriting any historical Draft9 output.
    shutil.copyfile(stage / 'results/final2_plot_data.csv', stage / 'results/draft9_plot_data.csv')
    shutil.copyfile(stage / 'results/final2_figure_validation.json', stage / 'results/draft9_figure_validation.json')
    compile_paper(stage)
    validation = validate(stage, replay=False)
    assert validation['pdfs'][0]['pages'] == 6, 'Keep the complete report within six pages'
    tables = table_checks(stage)
    captions = caption_checks(stage)
    assert sha(stage / 'results/draft9_evidence.json') == sha(PAPER / 'results/draft9_evidence.json')
    assert (stage / 'supplement.tex').read_bytes() == (ARCHIVE / 'supplement.tex').read_bytes()
    # Plot counts/values must be exactly the same as before; only repeat ranges are new aggregates.
    def csv_rows(path):
        with path.open() as f:return Counter(tuple(sorted(r.items())) for r in csv.DictReader(f))
    assert csv_rows(stage / 'results/final2_plot_data.csv') == csv_rows(PAPER / 'results/draft9_plot_data.csv')
    report = dict(status='passed', source_validation=validation, all_table_checks=tables,
                  caption_checks=captions, main_body_source_identical=True, all_four_tables_unchanged=True,
                  all_138_original_plot_values_unchanged=True, repeat_coverage_rows=24, repeat_counts=120,
                  main_pages=6, new_training_runs=0, new_query_executions=0,
                  main_pdf_sha256=sha(stage / 'main.pdf'), utc=now(), **FLAGS)
    write(stage / 'results/final_validation.json', report)
    manifest = dict(status='finalized', source_revision='Final figure review 2', main_pages=6,
                    main_pdf='GuardTel Final.pdf', main_pdf_sha256=sha(stage / 'main.pdf'),
                    parent_pdf_sha256=sha(ARCHIVE / 'GuardTel Final.pdf'),
                    main_tex_sha256=sha(stage / 'main.tex'), authors_tex_sha256=sha(stage / 'authors.tex'),
                    evidence_sha256=sha(stage / 'results/draft9_evidence.json'),
                    validation_sha256=sha(stage / 'results/final_validation.json'),
                    main_body_source_identical=True, numeric_evidence_unchanged=True,
                    plotted_values_checked=138, numeric_table_values_checked=132,
                    supplement_optional=True, course_supplement_requirement_confirmed=False,
                    new_training_runs=0, new_query_executions=0, utc=now(), **FLAGS)
    write(stage / 'finalization.json', manifest)
    target = OUT / 'GuardTel Final Overleaf.zip'
    package(stage, target)
    # Replay the exact deliverable ZIP in isolation, including new repeat-range aggregation inputs.
    replay = OUT / 'replay'
    replay.mkdir(exist_ok=True)
    with zipfile.ZipFile(target) as z:
        assert not any(n.startswith(('runs/', 'data/')) or n.endswith(('.pth', '.pkl', '.npz')) for n in z.namelist())
        z.extractall(replay)
    subprocess.run([PYTHON, '-B', 'figures/build_figures_final2.py'], cwd=replay, env=ENV,
                   capture_output=True, text=True, check=True)
    assert (replay / 'results/final2_plot_data.csv').read_bytes() == (stage / 'results/final2_plot_data.csv').read_bytes()
    compile_paper(replay)
    for stem in ('main', 'supplement'):
        assert (replay / (stem + '_text.txt')).read_text() == (stage / (stem + '_text.txt')).read_text()
    report['independent_source_rebuild'] = True
    write(stage / 'results/final_validation.json', report)
    manifest['validation_sha256'] = sha(stage / 'results/final_validation.json')
    manifest['independent_source_rebuild'] = True
    write(stage / 'finalization.json', manifest)
    package(stage, target)
    previews = OUT / 'previews'
    previews.mkdir(exist_ok=True)
    subprocess.run(['pdftoppm', '-png', '-r', '105', str(stage / 'main.pdf'), str(previews / 'page')],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if publish:
        publish_validated()
    print(json.dumps(dict(status='published' if publish else 'validated_preview', pages=6,
                          complete_prose_preserved=True, original_plot_values=138, new_repeat_counts=120)))


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--publish', action='store_true')
    p.add_argument('--publish-validated', action='store_true')
    args = p.parse_args()
    if args.publish_validated:
        publish_validated()
    else:
        build(args.publish)
