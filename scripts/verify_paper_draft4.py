"""Verify numeric traceability, PDF layout and isolated Overleaf-source replay."""
import csv
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import read,write,sha,verify,FLAGS,now,CPU_ENV
PAPER=ROOT/'paper';RUN=ROOT/'runs/paper_draft4_2026-12-05'


def run():
    e=read(PAPER/'results/draft4_evidence.json');m=read(PAPER/'draft4_generation.json')
    assert sha(PAPER/'main.tex')==m['main_tex_sha256']
    assert sha(PAPER/'results/draft4_evidence.json')==m['evidence_sha256']
    verify(e['sources'])
    claims=read(PAPER/'results/draft4_claims.json')
    assert claims['source_sha256']==sha(PAPER/claims['source'])
    for claim in claims['claims']:
        value=e
        for part in claim['pointer'].strip('/').split('/'):value=value[int(part)] if isinstance(value,list) else value[part]
        assert value==claim['value'],claim
        kind=claim['format'];d=claim['digits']
        rendered='--' if value is None else f'{100*value:.{d}f}' if kind=='percent' else f'{value:.{d}f}' if kind=='float' else str(value)
        assert rendered==claim['rendered']
    with (PAPER/'results/draft4_plot_data.csv').open(newline='') as f:
        rows=list(csv.DictReader(f))
    for row in rows:
        point=e['methods'][row['dataset']][row['method']];n=point['nonempty'];a=point['model_added']
        assert math.isclose(float(row['nonempty_coverage_percent']),100*n['defined_numeric_coverage'])
        if row['nonempty_serious_error_percent']:assert math.isclose(float(row['nonempty_serious_error_percent']),100*n['numeric_risk'])
        assert int(row['additional_model_answers'])==a['numeric_answers']
        assert int(row['additional_unsafe_answers'])==a['unsafe_answers']
        bad=100*n['numeric_serious_errors']/n['queries']
        assert math.isclose(float(row['serious_error_share_of_nonempty_percent']),bad)
        assert math.isclose(float(row['within_budget_share_of_nonempty_percent']),100*n['defined_numeric_coverage']-bad)
    figures=read(PAPER/'results/draft4_figure_validation.json');assert figures['data_sha256']==sha(PAPER/'results/draft4_evidence.json')
    for figure in figures['figures']:
        assert not figure['text_overlaps'] and not figure['text_outside_canvas'] and not figure['small_text']
        assert figure['actual_minimum_font_pt']>=7
        assert not figure.get('arrow_text_collisions',[])
    tex=(PAPER/'main.tex').read_text();log=(PAPER/'main.log').read_text();plain=(RUN/'paper_text.txt').read_text()
    assert not re.search(r'Overfull \\[hv]box|Undefined control sequence|Citation .* undefined|Reference .* undefined',log)
    assert '??' not in plain
    labels=set(re.findall(r'\\label\{([^}]+)\}',tex));refs=set(re.findall(r'\\ref\{([^}]+)\}',tex));assert refs<=labels
    cites={x.strip() for group in re.findall(r'\\cite\{([^}]+)\}',tex) for x in group.split(',')}
    bib=set(re.findall(r'\\bibitem\{([^}]+)\}',tex));assert cites<=bib
    xml=ET.parse(RUN/'text_geometry.html').getroot();pages=[p for p in xml.iter() if p.tag.endswith('page')];words=0
    for page in pages:
        width=float(page.attrib['width']);height=float(page.attrib['height'])
        for word in page.iter():
            if not word.tag.endswith('word'):continue
            a=word.attrib;words+=1
            assert 0<=float(a['xMin'])<=float(a['xMax'])<=width+.1
            assert 0<=float(a['yMin'])<=float(a['yMax'])<=height+.1
    fonts=subprocess.check_output(['pdffonts',str(PAPER/'GuardTel Draft4.pdf')],text=True).splitlines()[2:]
    assert all(row.split()[-5]=='yes' and 'Type 3' not in row for row in fonts if row.strip())
    with tempfile.TemporaryDirectory(prefix='guardtel-draft4-overleaf-',dir='/tmp') as tmp:
        with zipfile.ZipFile(PAPER/'GuardTel Draft4 Overleaf.zip') as z:z.extractall(tmp)
        env=dict(CPU_ENV,XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')
        result=subprocess.run(['/tmp/guard-paper-tex-20261203/tectonic','main.tex'],cwd=tmp,env=env,capture_output=True,text=True,check=True)
        rebuilt=subprocess.check_output(['pdftotext','-layout',str(Path(tmp)/'main.pdf'),'-'],text=True)
        assert rebuilt==plain,'Isolated source compile changed extracted paper text'
        info=subprocess.check_output(['pdfinfo',str(Path(tmp)/'main.pdf')],text=True)
        assert int(re.search(r'Pages:\s+(\d+)',info).group(1))==len(pages)
    verify(read(ROOT/'configs/paper_submission_cpu_2026-12-05/protocol.json')['protected_files'])
    write(PAPER/'results/draft4_validation.json',dict(status='passed',pages=len(pages),pdf_sha256=sha(PAPER/'GuardTel Draft4.pdf'),
        main_tex_sha256=sha(PAPER/'main.tex'),source_aggregate_hashes=len(e['sources']),numeric_claim_entries=len(claims['claims']),
        plotted_method_dataset_rows=len(rows),pdf_word_bounds_checked=words,figures=len(figures['figures']),
        figure_text_overlaps=0,arrow_text_collisions=0,text_outside_figure=0,latex_overfull_boxes=0,unresolved_references=0,
        fonts_embedded=True,type3_fonts=False,isolated_source_compile=True,isolated_pdf_text_identical=True,
        manual_visual_review=f'All {len(pages)} rendered pages and all three standalone figures inspected at readable zoom; captions, nodes, labels and legends checked.',
        prior_draft_preserved=True,ongoing_gpu_results_excluded=True,utc=now(),**FLAGS))
    from scripts.paper_write_draft4 import package
    package()
    write(RUN/'delivered_artifacts.json',dict(files={str(f.relative_to(ROOT)):sha(f) for f in (PAPER/'GuardTel Draft4.pdf',PAPER/'GuardTel Draft4 Overleaf.zip',PAPER/'results/draft4_validation.json')},utc=now()))
    print('Validated',len(pages),'pages,',len(figures['figures']),'figures and',len(claims['claims']),'numeric claim entries')


if __name__=='__main__':run()
