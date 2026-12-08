"""Final v2: claim-type and model-added-risk revision of the six-page report.

Text-only revision of the validated Final (figure review 2). It reruns no
experiment, query or training. All four tables, all figures and their plotted
values are unchanged; the prose makes claim types explicit and puts the
separately scored model-added risk at the centre. Every number in the new
prose either already appeared in the validated Final or is recomputed here from
bundled aggregate pointers. LaTeX comments mark slots for later CPU results.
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
OUT = ROOT / 'runs/paper_final_v2_2026-12-09'
ARCHIVE = PAPER / 'archive/final_before_v2_2026-12-09'
TEMPLATE = PAPER / 'final_v2_template.tex'
ENV = dict(CPU_ENV, XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')
TECTONIC = '/tmp/guard-paper-tex-20261203/tectonic'
PDF_NAME, ZIP_NAME = 'GuardTel Final v2.pdf', 'GuardTel Final v2 Overleaf.zip'
SLOTS = ('equal-budget', 'strict-tolerance', 'fresh-split', 'reproduce')
COHORTS = dict(UNSW='cpu_new100k', ToN='cpu_ton100k', CIC='cpu_cic100k')


def archive_previous():
    names = ['GuardTel Final.pdf', 'GuardTel Final Overleaf.zip', 'main.tex', 'final2_template.tex',
             'supplement.tex', 'authors.tex', 'finalization.json', 'results/final_validation.json']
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


def metric(evidence, archive, method):
    return evidence['metrics']['fresh'][COHORTS[archive]][method]['nonempty']


def derived_claims(evidence):
    """New or re-stated prose numbers, recomputed from evidence pointers."""
    pct = lambda value, digits=2: f'{100 * value:.{digits}f}'
    claims = []

    def add(text, value, pointer):
        claims.append(dict(text=text, value=value, pointer=pointer))

    for archive in COHORTS:
        large = metric(evidence, archive, 'large_histogram_summary')
        both = metric(evidence, archive, 'large_histogram_both')
        add(pct(large['numeric_coverage']) + r'\%', large['numeric_coverage'],
            f'/metrics/fresh/{COHORTS[archive]}/large_histogram_summary/nonempty/numeric_coverage')
        add(pct(both['numeric_coverage']) + r'\%', both['numeric_coverage'],
            f'/metrics/fresh/{COHORTS[archive]}/large_histogram_both/nonempty/numeric_coverage')
    unsw = metric(evidence, 'UNSW', 'large_histogram_both')
    add(f"with {unsw['model_added_unsafe']} of {unsw['model_added_answers']} added answers",
        [unsw['model_added_unsafe'], unsw['model_added_answers']],
        '/metrics/fresh/cpu_new100k/large_histogram_both/nonempty/model_added_{unsafe,answers}')
    add(f"add {unsw['model_added_answers']} answers on UNSW\n({unsw['model_added_unsafe']} unsafe, "
        f"{pct(unsw['model_added_unsafe'] / unsw['model_added_answers'], 1)}\\%)",
        unsw['model_added_unsafe'] / unsw['model_added_answers'], 'large_histogram_both UNSW unsafe/added')
    ton = metric(evidence, 'ToN', 'large_histogram_both')
    add(f"{ton['model_added_answers']} on ToN ({ton['model_added_unsafe']} unsafe)",
        [ton['model_added_unsafe'], ton['model_added_answers']], 'large_histogram_both ToN unsafe/added')
    assert metric(evidence, 'CIC', 'large_histogram_both')['model_added_answers'] == 0
    add('and none on CIC', 0, '/metrics/fresh/cpu_cic100k/large_histogram_both/nonempty/model_added_answers')
    small = metric(evidence, 'UNSW', 'histogram_both')
    add(f"risk is only {pct(small['numeric_risk'])}" + r'\%', small['numeric_risk'],
        '/metrics/fresh/cpu_new100k/histogram_both/nonempty/numeric_risk')
    add(f"{small['model_added_unsafe']} of {small['model_added_answers']} model-added answers\n"
        f"({pct(small['model_added_unsafe'] / small['model_added_answers'], 1)}\\%)",
        small['model_added_unsafe'] / small['model_added_answers'], 'histogram_both UNSW unsafe/added (abstract)')
    add(f"{small['model_added_unsafe']} unsafe outputs among {small['model_added_answers']} additions on UNSW "
        f"({pct(small['model_added_unsafe'] / small['model_added_answers'], 1)}\\%)",
        small['model_added_unsafe'] / small['model_added_answers'], 'histogram_both UNSW unsafe/added (results)')
    tsmall = metric(evidence, 'ToN', 'histogram_both')
    add(f"{tsmall['model_added_unsafe']} among\n{tsmall['model_added_answers']} on ToN "
        f"({pct(tsmall['model_added_unsafe'] / tsmall['model_added_answers'], 1)}\\%)",
        tsmall['model_added_unsafe'] / tsmall['model_added_answers'], 'histogram_both ToN unsafe/added')
    ton_off = metric(evidence, 'ToN', 'primary_off')
    ton_grid = metric(evidence, 'ToN', 'grid_both')
    add(f"from\n{pct(ton_off['numeric_risk'])}\\% to {pct(ton_grid['numeric_risk'])}\\% as coverage falls from "
        f"{pct(ton_off['numeric_coverage'])}\\% to {pct(ton_grid['numeric_coverage'])}\\%",
        [ton_off['numeric_risk'], ton_grid['numeric_risk']], 'ToN primary_off -> grid_both')
    return claims


def number_tokens(tex):
    body = tex.split(r'\begin{document}', 1)[1].split(r'\begin{thebibliography}', 1)[0]
    body = re.sub(r'%[^\n]*', '', body)
    return Counter(re.findall(r'(?<![\w.])\d[\d,]*(?:\.\d+)?', body))


def check_numbers(tex, previous, evidence):
    """Each numeric token is either in the validated Final or a recomputed derived claim."""
    claims = derived_claims(evidence)
    flat = ' '.join(tex.split())
    for item in claims:
        assert ' '.join(item['text'].split()) in flat, ('Derived claim not printed', item['text'])
    old = number_tokens(previous)
    derived_text = ' '.join(item['text'] for item in claims)
    new = [t for t in number_tokens(tex) if t not in old]
    unexplained = [t for t in new if t not in derived_text]
    assert not unexplained, ('Untraceable new numbers', unexplained)
    for slot in SLOTS:
        assert tex.count('% SLOT: ' + slot) == 1, slot
    return dict(derived_claims=claims, new_number_tokens=sorted(new),
                total_number_tokens=sum(number_tokens(tex).values()), untraceable=0,
                slots=list(SLOTS))


def compile_paper(stage):
    for stem in ('main', 'supplement'):
        result = subprocess.run([TECTONIC, '--keep-logs', stem + '.tex'], cwd=stage, env=ENV,
                                capture_output=True, text=True)
        (stage / (stem + '_compile.log')).write_text(result.stdout + result.stderr)
        if result.returncode:
            raise RuntimeError(result.stderr[-3000:])
        for flag, suffix in [('-layout', '_text.txt'), ('-bbox-layout', '_geometry.html')]:
            subprocess.run(['pdftotext', flag, str(stage / (stem + '.pdf')), str(stage / (stem + suffix))], check=True)
        subprocess.run(['pdftohtml', '-xml', '-fontfullname', '-i', '-zoom', '1', str(stage / (stem + '.pdf')),
                        str(stage / (stem + '_fonts.xml'))], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def package(stage, target):
    names = ['main.tex', 'supplement.tex', 'authors.tex', 'final_v2_template.tex',
             'figures/build_figures_final2.py', 'finalization.json',
             'results/draft9_evidence.json', 'results/draft9_claims.json',
             'results/final2_repeat_coverage.json', 'results/final2_plot_data.csv',
             'results/final2_figure_validation.json', 'results/final_v2_number_checks.json',
             'results/final_v2_validation.json']
    names += [f'figures/{name}_final2.{ext}' for name in ('architecture', 'coverage', 'retention', 'residual')
              for ext in ('pdf', 'svg')]
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as z:
        for name in names:
            z.write(stage / name, name)
        z.writestr('FINAL_README.txt',
            'Compile main.tex with pdfLaTeX in Overleaf. Six-page Final v2 (2026-12-09): text revision that '
            'separates verifiable answers from empirical estimates and reports model-added risk separately. '
            'Tables, figures and all plotted values are unchanged from the validated Final. '
            'LaTeX comments "% SLOT: ..." mark places reserved for pending CPU results. '
            'Regenerate vectors with: python figures/build_figures_final2.py (bundled aggregates only). '
            'Raw archives, trained weights, generated tables and per-question labels are separate '
            'dependencies, excluded from this ZIP. Non-private eight-field PrvTel adaptation; '
            'no DP, PrvTel benchmark reproduction, or empirical-gate risk guarantee is claimed.\n')


def build(publish=False):
    if (OUT / 'completed.json').exists():
        raise RuntimeError('Completed Final v2 snapshot is immutable; use a new namespace')
    archive_previous()
    stage = OUT / 'source'
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    with zipfile.ZipFile(ARCHIVE / 'GuardTel Final Overleaf.zip') as z:
        assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in z.namelist())
        z.extractall(stage)
    tex = TEMPLATE.read_text()
    previous = (ARCHIVE / 'main.tex').read_text()
    (stage / 'main.tex').write_text(tex)
    (stage / 'final_v2_template.tex').write_text(tex)
    (stage / 'final2_template.tex').unlink()
    evidence = read(stage / 'results/draft9_evidence.json')
    assert sha(stage / 'results/draft9_evidence.json') == sha(PAPER / 'results/draft9_evidence.json')
    numbers = check_numbers(tex, previous, evidence)
    write(stage / 'results/final_v2_number_checks.json', dict(numbers, utc=now(), **FLAGS))
    # Adapter marker for the existing comprehensive Draft9 verifier (stage only).
    write(stage / 'draft9_generation.json', dict(
        main_tex_sha256=sha(stage / 'main.tex'), supplement_tex_sha256=sha(stage / 'supplement.tex'),
        authors_tex_sha256=sha(stage / 'authors.tex'), evidence_sha256=sha(stage / 'results/draft9_evidence.json'),
        parent_revision='Validated Final (figure review 2); Final v2 text revision'))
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
    assert (stage / 'supplement.tex').read_bytes() == (ARCHIVE / 'supplement.tex').read_bytes()

    def csv_rows(path):
        with path.open() as f:
            return Counter(tuple(sorted(r.items())) for r in csv.DictReader(f))
    assert csv_rows(stage / 'results/final2_plot_data.csv') == csv_rows(PAPER / 'results/final2_plot_data.csv')
    figure_envs = lambda t: re.findall(r'\\begin\{figure\*?\}.*?\\end\{figure\*?\}', t, flags=re.S)
    table_envs = lambda t: re.findall(r'\\begin\{table\}.*?\\end\{table\}', t, flags=re.S)
    assert figure_envs(tex) == figure_envs(previous), 'Figures and captions must stay unchanged'
    assert table_envs(tex) == table_envs(previous), 'Tables must stay unchanged'
    report = dict(status='passed', revision='Final v2', source_validation=validation, all_table_checks=tables,
                  caption_checks=captions, number_checks=numbers, figures_and_tables_unchanged=True,
                  plotted_values_unchanged=True, main_pages=pages, new_training_runs=0,
                  new_query_executions=0, main_pdf_sha256=sha(stage / 'main.pdf'), utc=now(), **FLAGS)
    write(stage / 'results/final_v2_validation.json', report)
    manifest = dict(status='finalized', source_revision='Final v2', main_pages=pages, main_pdf=PDF_NAME,
                    main_pdf_sha256=sha(stage / 'main.pdf'),
                    parent_pdf_sha256=sha(ARCHIVE / 'GuardTel Final.pdf'),
                    main_tex_sha256=sha(stage / 'main.tex'), authors_tex_sha256=sha(stage / 'authors.tex'),
                    evidence_sha256=sha(stage / 'results/draft9_evidence.json'),
                    validation_sha256=sha(stage / 'results/final_v2_validation.json'),
                    pending_slots=list(SLOTS), supplement_optional=True,
                    new_training_runs=0, new_query_executions=0, utc=now(), **FLAGS)
    write(stage / 'finalization.json', manifest)
    target = OUT / ZIP_NAME
    package(stage, target)
    # Independent rebuild from the deliverable ZIP alone.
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
    write(stage / 'results/final_v2_validation.json', report)
    manifest.update(validation_sha256=sha(stage / 'results/final_v2_validation.json'), independent_source_rebuild=True)
    write(stage / 'finalization.json', manifest)
    package(stage, target)
    previews = OUT / 'previews'
    previews.mkdir(exist_ok=True)
    subprocess.run(['pdftoppm', '-png', '-r', '105', str(stage / 'main.pdf'), str(previews / 'page')],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if publish:
        for name in ('main.tex', 'finalization.json'):
            shutil.copyfile(stage / name, PAPER / name)
        for name in ('final_v2_number_checks.json', 'final_v2_validation.json'):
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
