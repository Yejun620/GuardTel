"""Validate Draft5 arithmetic, source hashes, plots, PDF layout and source replay."""
import argparse
import csv
import json
import math
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import read,write,sha,verify,FLAGS,now,CPU_ENV,PYTHON
PAPER=ROOT/'paper';RUN=ROOT/'runs/paper_draft5_2026-12-06'


def resolve(value,pointer):
    for key in pointer.strip('/').split('/'):value=value[int(key)] if isinstance(value,list) else value[key]
    return value


def validate(visual_reviewed):
    if not visual_reviewed:raise ValueError('Inspect all main/supplement pages and figures before --visual-reviewed')
    e=read(PAPER/'results/draft5_evidence.json');marker=read(PAPER/'draft5_generation.json')
    assert sha(PAPER/'main.tex')==marker['main_tex_sha256']
    assert sha(PAPER/'supplement.tex')==marker['supplement_tex_sha256']
    assert sha(PAPER/'authors.tex')==marker['authors_tex_sha256']
    assert sha(PAPER/'results/draft5_evidence.json')==marker['evidence_sha256'];verify(e['sources'])
    assert e['completed_cpu_stages']==15 and e['registered_cohorts']==18
    claims=read(PAPER/'results/draft5_claims.json');assert claims['source_sha256']==sha(PAPER/claims['source'])
    for claim in claims['claims']:
        value=resolve(e,claim['pointer']);assert value==claim['value'],claim
        kind=claim['format'];digits=claim['digits']
        rendered='--' if value is None else f'{100*value:.{digits}f}' if kind=='percent' else f'{value:.{digits}f}' if kind=='float' else str(value)
        assert rendered==claim['rendered'],claim
    arithmetic=0
    for workload,cohorts in e['metrics'].items():
        assert set(cohorts)==set(e['cohorts'])
        for cohort,methods in cohorts.items():
            for method,strata in methods.items():
                for stratum,r in strata.items():
                    n=r['query_seed_pairs'];a=r['numeric_answers'];bad=r['serious_errors'];defined=a-r['invalid_numeric_on_undefined']
                    if n:assert math.isclose(r['numeric_coverage'],a/n)
                    if defined:assert math.isclose(r['numeric_risk'],bad/defined)
                    else:assert r['numeric_risk'] is None
                    assert 0<=r['model_added_unsafe']<=r['model_added_answers']
                    if method.endswith('_summary'):assert r['unsafe_answers']==0
                    arithmetic+=1
    assert e['third']['trained_models_evaluated'] is False
    assert e['third']['methods']['histogram']['nonempty']['numeric_answers']==339
    assert e['third']['nonempty_questions']==774
    assert all(g['categorical_penalty_branch_active'] and g['categorical_exactly_same_gradient'] for g in e['loss_diagnostics']['gradients'])
    assert len(e['sampling']['rows'])==18 and 'Four of five' in e['sampling']['independence_caveat']
    rows=list(csv.DictReader((PAPER/'results/draft5_plot_data.csv').open(newline='')))
    for r in rows:assert math.isclose(float(r['value']),float(resolve(e,r['pointer'])))
    figures=read(PAPER/'results/draft5_figure_validation.json');assert figures['data_sha256']==sha(PAPER/'results/draft5_evidence.json')
    for f in figures['figures']:
        assert not f['text_overlaps'] and not f['text_outside_canvas'] and not f['small_text']
        assert f['actual_minimum_font_pt']>=7 and not f.get('arrow_text_collisions',[])
    pdf_checks=[]
    for stem,filename in [('main','GuardTel Draft5.pdf'),('supplement','GuardTel Draft5 Supplement.pdf')]:
        tex=(PAPER/(stem+'.tex')).read_text();log=(PAPER/(stem+'.log')).read_text();plain=(RUN/(stem+'_text.txt')).read_text()
        normalized=' '.join(unicodedata.normalize('NFKC',plain).split())
        authors=['Yejun Lee','Sunghyun Choo','Bilol Meliboev','Jungu Kang']
        positions=[normalized.index(name) for name in authors]
        assert positions==sorted(positions),'Author order differs in '+stem
        for email in ['yejun.lee@stonybrook.edu','sunghyun.choo@stonybrook.edu','bilol.meliboev@stonybrook.edu','jungu.kang@stonybrook.edu']:
            assert email in normalized,(stem,email)
        affiliation='Department of Computer Science, Stony Brook University, NY, 11794, USA'
        assert normalized.count(affiliation)==1,'Shared affiliation must appear once in '+stem
        assert 'All authors contributed equally and share first authorship.' in normalized
        assert not re.search(r'Overfull \\[hv]box|Undefined control sequence|Citation .* undefined|Reference .* undefined',log),stem
        assert '@@' not in tex and '??' not in plain
        labels=set(re.findall(r'\\label\{([^}]+)\}',tex));refs=set(re.findall(r'\\ref\{([^}]+)\}',tex));assert refs<=labels
        cites={x.strip() for group in re.findall(r'\\cite\{([^}]+)\}',tex) for x in group.split(',')}
        bib=set(re.findall(r'\\bibitem\{([^}]+)\}',tex));assert cites<=bib
        xml=ET.parse(RUN/(stem+'_geometry.html')).getroot();pages=[p for p in xml.iter() if p.tag.endswith('page')];words=0
        affiliation_lines=[]
        for line in pages[0].iter():
            if not line.tag.endswith('line'):continue
            line_words=[w for w in line.iter() if w.tag.endswith('word')]
            if ' '.join(w.text or '' for w in line_words)==affiliation:
                left=min(float(w.attrib['xMin']) for w in line_words)
                right=max(float(w.attrib['xMax']) for w in line_words)
                affiliation_lines.append((left+right)/2)
        assert len(affiliation_lines)==1,'Shared affiliation must occupy one line in '+stem
        assert abs(affiliation_lines[0]-float(pages[0].attrib['width'])/2)<5,'Affiliation not centered in '+stem
        for page in pages:
            width=float(page.attrib['width']);height=float(page.attrib['height'])
            for word in page.iter():
                if not word.tag.endswith('word'):continue
                a=word.attrib;words+=1
                assert 0<=float(a['xMin'])<=float(a['xMax'])<=width+.1,(stem,a)
                assert 0<=float(a['yMin'])<=float(a['yMax'])<=height+.1,(stem,a)
        fonts=subprocess.check_output(['pdffonts',str(PAPER/filename)],text=True).splitlines()[2:]
        assert all(line.split()[-5]=='yes' and 'Type 3' not in line for line in fonts if line.strip())
        pdf_checks.append(dict(file=filename,pages=len(pages),words_checked=words,pdf_sha256=sha(PAPER/filename),
            fonts_embedded=True,no_type3_fonts=True,latex_overfull_boxes=0,unresolved_references=0))
    archive=PAPER/'archive/draft4_2026-12-06';old=read(archive/'results/draft4_validation.json')
    assert sha(archive/'GuardTel Draft4.pdf')==old['pdf_sha256'];assert sha(archive/'main.tex')==old['main_tex_sha256']
    with tempfile.TemporaryDirectory(prefix='guardtel-draft5-replay-',dir='/tmp') as tmp:
        with zipfile.ZipFile(PAPER/'GuardTel Draft5 Overleaf.zip') as z:
            names=z.namelist()
            assert not any(name.startswith(('runs/','data/')) or name.endswith(('.npz','.pth','.pkl')) for name in names)
            for name in ('main.tex','supplement.tex','authors.tex','draft5_generation.json','results/draft5_evidence.json','results/draft5_claims.json'):
                assert z.read(name)==(PAPER/name).read_bytes(),'Source ZIP is stale: '+name
            z.extractall(tmp)
        env=dict(CPU_ENV,XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')
        subprocess.run([PYTHON,'-B','figures/build_figures_v5.py'],cwd=tmp,env=env,check=True,capture_output=True,text=True)
        replay=read(Path(tmp)/'results/draft5_figure_validation.json');assert replay['data_sha256']==figures['data_sha256']
        assert (Path(tmp)/'results/draft5_plot_data.csv').read_text()==(PAPER/'results/draft5_plot_data.csv').read_text()
        for stem in ('main','supplement'):
            subprocess.run(['/tmp/guard-paper-tex-20261203/tectonic',stem+'.tex'],cwd=tmp,env=env,check=True,capture_output=True,text=True)
            rebuilt=subprocess.check_output(['pdftotext','-layout',str(Path(tmp)/(stem+'.pdf')),'-'],text=True)
            assert rebuilt==(RUN/(stem+'_text.txt')).read_text(),'Source replay changed '+stem
    protocol=read(ROOT/'configs/paper_cpu_extension_2026-12-06_v1/protocol.json');verify(protocol['code_files']);verify(protocol['protected_files'])
    record=dict(status='passed',pdfs=pdf_checks,source_hashes=len(e['sources']),numeric_claim_entries=len(claims['claims']),
        metric_arithmetic_checks=arithmetic,plot_value_checks=len(rows),figures=len(figures['figures']),
        figure_text_overlaps=0,figure_arrow_collisions=0,figure_clipping=0,isolated_figure_rebuild=True,
        isolated_main_and_supplement_compile=True,isolated_pdf_text_identical=True,previous_draft_preserved=True,
        all_15_cpu_stages_complete=True,third_source_scope='synopsis only',sampling_overlap_explicitly_disclosed=True,
        authors=['Yejun Lee','Sunghyun Choo','Bilol Meliboev','Jungu Kang'],author_order_and_emails_verified=True,
        equal_first_authorship=True,affiliation='Department of Computer Science, Stony Brook University, NY, 11794, USA',
        affiliation_once_per_document=True,affiliation_centered=True,
        manual_visual_review='All main/supplement pages and four standalone figures inspected; captions, table edges, node labels, legends and whitespace checked.',
        utc=now(),**FLAGS)
    write(PAPER/'results/draft5_validation.json',record)
    from scripts.paper_write_draft5 import package
    package()
    write(RUN/'delivered_artifacts.json',dict(files={str(f.relative_to(ROOT)):sha(f) for f in (PAPER/'GuardTel Draft5.pdf',PAPER/'GuardTel Draft5 Supplement.pdf',PAPER/'GuardTel Draft5 Overleaf.zip',PAPER/'results/draft5_validation.json')},utc=now()))
    print(json.dumps(dict(status='passed',pages=[x['pages'] for x in pdf_checks],numeric_claims=len(claims['claims']),metric_checks=arithmetic,plot_checks=len(rows))))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--visual-reviewed',action='store_true');args=parser.parse_args();validate(args.visual_reviewed)
