"""Build the editorial IEEE revision without training, queries, or label access.

The completed Draft8 snapshot is immutable input. Editable v9 TeX and figure
sources are the only manuscript inputs; all numerical evidence is copied intact.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.paper_common import CPU_ENV, FLAGS, PYTHON, now, read, sha, write

PAPER = ROOT / 'paper'
STAGE = ROOT / 'runs/paper_redistribution_2026-12-08_v1'
ARCHIVE = PAPER / 'archive/draft8_before_redistribution_2026-12-08'
ENV = dict(CPU_ENV, XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')


def package(stage):
    names = ['main.tex', 'supplement.tex', 'authors.tex', 'draft9_template.tex',
             'draft9_supplement_template.tex', 'draft9_generation.json',
             'figures/build_figures_v9.py']
    names += [str(f.relative_to(stage)) for f in (stage / 'results').glob('draft9*')]
    for stem in ('architecture', 'coverage', 'retention', 'residual'):
        names += [f'figures/{stem}_v9.{ext}' for ext in ('pdf', 'svg')]
    with zipfile.ZipFile(stage / 'GuardTel Draft9 Overleaf.zip', 'w', zipfile.ZIP_DEFLATED) as z:
        for name in sorted(set(names)):
            z.write(stage / name, name)
        z.writestr('README.txt',
            'Use main.tex as the Overleaf main document and pdfLaTeX as compiler. '
            'Compile supplement.tex separately. Edit authors.tex for the shared '
            'IEEE author block. The affiliation is shared; the listed author order '
            'and equal-contribution footnote are intentional. IEEEtran determines '
            'body fonts, spacing and margins. Figures use embedded Times-compatible '
            'Liberation Serif at >=8 points; regenerate with Python, NumPy, Matplotlib '
            'and Liberation Serif installed: python figures/build_figures_v9.py. '
            'Draft9 distributes the result figures near their discussion; '
            'numeric evidence is unchanged. All evidence is aggregate-only. Raw data, '
            'generated tables and weights are separate dependencies; this ZIP does '
            'not reproduce training. No DP or full PrvTel numerical reproduction '
            'is claimed. Confirm the target venue page and anonymization rules '
            'before submission.\n')


def prepare():
    STAGE.mkdir(exist_ok=True)
    for folder in ('results', 'figures'):
        (STAGE / folder).mkdir(exist_ok=True)
    for template, name in [('draft9_template.tex', 'main.tex'),
                           ('draft9_supplement_template.tex', 'supplement.tex')]:
        shutil.copyfile(PAPER / template, STAGE / template)
        shutil.copyfile(PAPER / template, STAGE / name)
    shutil.copyfile(PAPER / 'authors.tex', STAGE / 'authors.tex')
    source = ARCHIVE / 'results/draft8_evidence.json'
    assert sha(source) == read(ARCHIVE / 'draft8_generation.json')['evidence_sha256']
    shutil.copyfile(source, STAGE / 'results/draft9_evidence.json')
    claims = read(ARCHIVE / 'results/draft8_claims.json')
    claims.update(source='results/draft9_evidence.json', source_sha256=sha(source))
    write(STAGE / 'results/draft9_claims.json', claims)
    shutil.copyfile(PAPER / 'figures/build_figures_v9.py', STAGE / 'figures/build_figures_v9.py')
    write(STAGE / 'draft9_generation.json', dict(
        main_tex_sha256=sha(STAGE / 'main.tex'),
        supplement_tex_sha256=sha(STAGE / 'supplement.tex'),
        authors_tex_sha256=sha(STAGE / 'authors.tex'),
        evidence_sha256=sha(source), builder_sha256=sha(Path(__file__)),
        parent_revision='Draft8 distributed-results review',
        parent_main_pdf_sha256=sha(ARCHIVE / 'GuardTel Draft8.pdf'),
        parent_source_sha256=sha(ARCHIVE / 'main.tex'),
        numeric_evidence_unchanged=True, new_training_runs=0, new_query_executions=0,
        phase='final5seed', utc=now(), **FLAGS))


def build(publish=False, replay=True):
    if publish:
        current = PAPER / 'draft9_generation.json'
        if not current.exists():
            current = PAPER / 'draft8_generation.json'
        marker = read(current)
        for name, key in [('main.tex', 'main_tex_sha256'), ('supplement.tex', 'supplement_tex_sha256')]:
            if sha(PAPER / name) != marker[key]:
                raise RuntimeError('Preserve team manuscript edits; merge them into the v9 template first: ' + name)
    prepare()
    subprocess.run([PYTHON, '-B', 'figures/build_figures_v9.py'], cwd=STAGE, env=ENV, check=True)
    for stem in ('main', 'supplement'):
        run = subprocess.run(['/tmp/guard-paper-tex-20261203/tectonic', '--keep-logs', stem + '.tex'],
                             cwd=STAGE, env=ENV, capture_output=True, text=True)
        (STAGE / (stem + '_compile.log')).write_text(run.stdout + run.stderr)
        if run.returncode:
            raise RuntimeError(run.stderr[-4000:])
        for option, suffix in [('-layout', '_text.txt'), ('-bbox-layout', '_geometry.html')]:
            subprocess.run(['pdftotext', option, str(STAGE / (stem + '.pdf')),
                            str(STAGE / (stem + suffix))], check=True)
        subprocess.run(['pdftohtml', '-xml', '-fontfullname', '-i', '-zoom', '1',
                        str(STAGE / (stem + '.pdf')), str(STAGE / (stem + '_fonts.xml'))],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        preview = STAGE / 'previews' / stem
        preview.mkdir(parents=True, exist_ok=True)
        subprocess.run(['pdftoppm', '-png', '-r', '105', str(STAGE / (stem + '.pdf')),
                        str(preview / 'page')], check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    package(STAGE)
    from scripts.verify_paper_draft9 import validate
    record = validate(STAGE, replay=replay)
    package(STAGE)
    if publish:
        for name in ('main.tex', 'supplement.tex', 'draft9_generation.json'):
            shutil.copyfile(STAGE / name, PAPER / name)
        for f in (STAGE / 'results').glob('draft9*'):
            shutil.copyfile(f, PAPER / 'results' / f.name)
        for stem in ('architecture', 'coverage', 'retention', 'residual'):
            for ext in ('pdf', 'svg', 'png'):
                shutil.copyfile(STAGE / 'figures' / f'{stem}_v9.{ext}', PAPER / 'figures' / f'{stem}_v9.{ext}')
        for source, target in [('main.pdf', 'GuardTel Draft9.pdf'),
                               ('supplement.pdf', 'GuardTel Draft9 Supplement.pdf'),
                               ('GuardTel Draft9 Overleaf.zip', 'GuardTel Draft9 Overleaf.zip')]:
            shutil.copyfile(STAGE / source, PAPER / target)
    print(json.dumps(dict(status='published' if publish else 'validated_preview',
                          stage=str(STAGE), pages=[p['pages'] for p in record['pdfs']])))


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--publish', action='store_true')
    parser.add_argument('--fast', action='store_true')
    args=parser.parse_args()
    if args.publish and args.fast:raise ValueError('Publishing requires isolated source replay')
    build(args.publish, replay=not args.fast)
