"""Final v7 (2026-12-09): standalone submission. The report is submitted without the supplement, so the two
sentences that pointed to it are rewritten (final_v7_template.tex); authors.tex as in Final v6. Otherwise as below.

Final v6 (2026-12-09): Final v4 text unchanged; authors.tex in the IEEE order name -> shared affiliation -> e-mail,
with each author's full address listed in author order (Final v5 used a compressed {a, b}@ line). Built like Final v4.

Final v4: editorial polish of the six-page Final v3 report (2026-12-09).

Starts from the validated Final v3 Overleaf ZIP and swaps in final_v4_template.tex:
wording, precision of claims (equal-budget feasibility, held-out cutoff pairing,
reproduction scope, gate risk, fidelity wording), undefined-term and reference fixes.
Tables, figures and plotted values stay unchanged. Every prose number is either
in Final v3 or recomputed by the Final v3 review_claims() from the bundled review
aggregates. No experiment, query execution or training is run.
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
from scripts.verify_paper_final_v6 import validate
from scripts.paper_final_v2 import compile_paper, number_tokens, derived_claims as v2_claims
from scripts.paper_final_v3 import review_claims, REVIEW_FILES, SLOTS

PAPER = ROOT / 'paper'
OUT = ROOT / 'runs/paper_final_v7_2026-12-09'
ARCHIVE = PAPER / 'archive/final_v3_before_v4_2026-12-09'
TEMPLATE = PAPER / 'final_v7_template.tex'
ENV = dict(CPU_ENV, XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')
PDF_NAME, ZIP_NAME = 'GuardTel Final v7.pdf', 'GuardTel Final v7 Overleaf.zip'


def archive_previous():
    """Copy (never move) the Final v3 files; paper/ keeps its v3 PDF, ZIP and template."""
    names = ['GuardTel Final v3.pdf', 'GuardTel Final v3 Overleaf.zip', 'main.tex', 'final_v3_template.tex',
             'finalization.json', 'results/final_v3_validation.json', 'results/final_v3_number_checks.json']
    marker = ARCHIVE / 'snapshot.json'
    if marker.exists():
        for name, digest in read(marker)['files'].items():
            assert sha(ARCHIVE / name) == digest, name
        return
    assert read(PAPER / 'finalization.json')['main_pdf_sha256'] == sha(PAPER / 'GuardTel Final v3.pdf')
    for name in names:
        target = ARCHIVE / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(PAPER / name, target)
    write(marker, dict(files={n: sha(ARCHIVE / n) for n in names}, utc=now()))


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
    names = ['main.tex', 'supplement.tex', 'authors.tex', 'final_v7_template.tex',
             'figures/build_figures_final2.py', 'finalization.json',
             'results/draft9_evidence.json', 'results/draft9_claims.json',
             'results/final2_repeat_coverage.json', 'results/final2_plot_data.csv',
             'results/final2_figure_validation.json', 'results/final_v7_number_checks.json',
             'results/final_v7_validation.json'] + [f'results/review_cpu/{n}' for n in REVIEW_FILES]
    names += [f'figures/{name}_final2.{ext}' for name in ('architecture', 'coverage', 'retention', 'residual')
              for ext in ('pdf', 'svg')]
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as z:
        for name in names:
            z.write(stage / name, name)
        z.writestr('FINAL_README.txt',
            'Compile main.tex with pdfLaTeX in Overleaf. Six-page Final v7 (2026-12-09): standalone report (no supplement '
            'is submitted or referenced; supplement.tex is kept only as an archive); text of Final v4 otherwise; no new numbers. results/review_cpu holds the '
            'aggregate sources of the CPU review numbers. '
            'Tables, figures and plotted values are unchanged. Regenerate vectors with: '
            'python figures/build_figures_final2.py. Raw archives, weights, generated tables and '
            'per-question labels are separate dependencies. Non-private eight-field PrvTel adaptation; '
            'no DP, PrvTel benchmark reproduction, or finite-sample risk guarantee is claimed.\n')


def build(publish=False):
    if (OUT / 'completed.json').exists():
        raise RuntimeError('Completed Final v7 snapshot is immutable; use a new namespace')
    archive_previous()
    stage = OUT / 'source'
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    with zipfile.ZipFile(ARCHIVE / 'GuardTel Final v3 Overleaf.zip') as z:
        assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in z.namelist())
        z.extractall(stage)
    shutil.copyfile(PAPER / 'authors.tex', stage / 'authors.tex')   # Final v6: shared affiliation, individual e-mails
    for name in REVIEW_FILES:
        assert sha(stage / 'results/review_cpu' / name) == sha(ROOT / 'docs/results/paper_review_cpu_2026-12-09_v1' / name)
    tex = TEMPLATE.read_text()
    previous = (ARCHIVE / 'main.tex').read_text()
    (stage / 'main.tex').write_text(tex)
    (stage / 'final_v7_template.tex').write_text(tex)
    for old in ('final_v3_template.tex', 'results/final_v3_number_checks.json', 'results/final_v3_validation.json'):
        (stage / old).unlink()
    assert sha(stage / 'results/draft9_evidence.json') == sha(PAPER / 'results/draft9_evidence.json')
    numbers = check_numbers(stage, tex, previous)
    write(stage / 'results/final_v7_number_checks.json', dict(numbers, utc=now(), **FLAGS))
    write(stage / 'draft9_generation.json', dict(
        main_tex_sha256=sha(stage / 'main.tex'), supplement_tex_sha256=sha(stage / 'supplement.tex'),
        authors_tex_sha256=sha(stage / 'authors.tex'), evidence_sha256=sha(stage / 'results/draft9_evidence.json'),
        parent_revision='Final v3; Final v4 editorial polish; Final v6 author block; Final v7 standalone text'))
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
    report = dict(status='passed', revision='Final v7', source_validation=validation, all_table_checks=tables,
                  caption_checks=captions, number_checks=numbers, figures_and_tables_unchanged=True,
                  plotted_values_unchanged=True, main_pages=pages, review_sources={
                      n: sha(stage / 'results/review_cpu' / n) for n in REVIEW_FILES},
                  new_training_runs=0, new_query_executions=0, main_pdf_sha256=sha(stage / 'main.pdf'),
                  utc=now(), statistical_guarantee_claimed=False, **FLAGS)
    write(stage / 'results/final_v7_validation.json', report)
    manifest = dict(status='finalized', source_revision='Final v7', main_pages=pages, main_pdf=PDF_NAME,
                    main_pdf_sha256=sha(stage / 'main.pdf'), parent_pdf_sha256=sha(ARCHIVE / 'GuardTel Final v3.pdf'),
                    main_tex_sha256=sha(stage / 'main.tex'), authors_tex_sha256=sha(stage / 'authors.tex'),
                    evidence_sha256=sha(stage / 'results/draft9_evidence.json'),
                    validation_sha256=sha(stage / 'results/final_v7_validation.json'),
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
    write(stage / 'results/final_v7_validation.json', report)
    manifest.update(validation_sha256=sha(stage / 'results/final_v7_validation.json'), independent_source_rebuild=True)
    write(stage / 'finalization.json', manifest)
    package(stage, target)
    previews = OUT / 'previews'
    previews.mkdir(exist_ok=True)
    subprocess.run(['pdftoppm', '-png', '-r', '105', str(stage / 'main.pdf'), str(previews / 'page')],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if publish:
        for name in ('main.tex', 'finalization.json'):
            shutil.copyfile(stage / name, PAPER / name)
        for name in ('final_v7_number_checks.json', 'final_v7_validation.json'):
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
