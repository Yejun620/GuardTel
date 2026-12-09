"""Copy of verify_paper_draft9.py for Final v6: only the author-block check differs (one shared IEEE affiliation block,
then each author's full e-mail address in author order)."""
"""Check Draft9 aggregate arithmetic, compact vectors, authors and source replay."""
import csv
from collections import Counter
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

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts.paper_common import read,write,sha,verify,FLAGS,now,PYTHON,CPU_ENV


def resolve(value,path):
    for key in path.strip('/').split('/'):value=value[int(key)] if isinstance(value,list) else value[key]
    return value


def audit_layout(stage):
    root=ET.parse(stage/'main_fonts.xml').getroot()
    fonts={node.attrib['id']:node.attrib for node in root.iter('fontspec')}
    columns=[];fragments=[];hyphens=[]
    for page in root.findall('page'):
        for side,(lo,hi) in [('left',(45,300)),('right',(300,570))]:
            rows=[n for n in page.findall('text') if lo<=int(n.attrib['left'])<hi
                and fonts[n.attrib['font']]['family'].endswith('NimbusRomNo9L-Regu')
                and fonts[n.attrib['font']]['size']=='9' and ''.join(n.itertext()).strip()
                and not(page.attrib['number']=='1' and int(n.attrib['top'])<200)]
            if not rows:continue
            first=''.join(rows[0].itertext()).strip();last=''.join(rows[-1].itertext()).strip()
            if not first[0].isupper():fragments.append([int(page.attrib['number']),side,first])
            if last.endswith(('-', '\u2010')):hyphens.append([int(page.attrib['number']),side,last])
            columns.append(dict(page=int(page.attrib['number']),side=side,opening=first,ending=last))
    geometry=ET.parse(stage/'main_geometry.html').getroot();figures={};figure_positions={};tables={};references={};cost_reference=None;sections={}
    for page_no,page in enumerate([n for n in geometry.iter() if n.tag.endswith('page')],1):
        for line in [n for n in page.iter() if n.tag.endswith('line')]:
            text=' '.join(n.text or '' for n in line.iter() if n.tag.endswith('word'))
            match=re.match(r'Fig\.\s+(\d+)\.',text)
            if match:
                figures[match[1]]=page_no
                y=min(float(n.attrib['yMin']) for n in line.iter() if n.tag.endswith('word'))
                figure_positions[match[1]]=(page_no,0,y)
            else:
                for value in re.findall(r'\bFig\.\s+(\d+)\b',text):references.setdefault(value,page_no)
            match=re.fullmatch(r'TABLE\s+(I|II|III|IV)',text)
            if match:tables[match[1]]=page_no
            if 'Table IV reports serving measurements' in text:cost_reference=page_no
            compact=re.sub(r'\s+','',text.upper())
            for name,prefix in [('results','VI.RESULTS'),('limitations','VII.LIMITATIONSANDREPRODUCIBILITY'),('conclusion','VIII.CONCLUSION'),('references','REFERENCES')]:
                if compact.startswith(prefix):
                    words=[n for n in line.iter() if n.tag.endswith('word')]
                    y=min(float(n.attrib['yMin']) for n in words)
                    column=0 if min(float(n.attrib['xMin']) for n in words)<300 else 1
                    sections[name]=(page_no,column,y)
    def plot_rows(file):
        with file.open() as stream:return Counter(tuple(sorted(row.items())) for row in csv.DictReader(stream))
    old=ROOT/'paper/archive/draft8_before_redistribution_2026-12-08'
    assert plot_rows(old/'results/draft8_plot_data.csv')==plot_rows(stage/'results/draft9_plot_data.csv')
    record=dict(status='pending_validation',column_boundaries=columns,
        hyphenated_column_endings=hyphens,fragmentary_column_openings=fragments,figure_pages=figures,
        table_pages=tables,first_figure_reference_pages=references,first_cost_reference_page=cost_reference,
        section_positions=sections,
        all_138_plotted_values_identical=True,main_pdf_sha256=sha(stage/'main.pdf'))
    write(stage/'results/draft9_layout_audit.json',record)
    assert not hyphens,'Hyphenated column ending: '+str(hyphens)
    assert not fragments,'Fragmentary column opening: '+str(fragments)
    assert set(figures)=={'1','2','3','4'},figures
    assert len({figures[k] for k in ('2','3','4')})==3, 'Result figures still cluster: '+str(figures)
    assert all(0<=figures[k]-references[k]<=1 for k in figures), (figures,references)
    assert cost_reference is not None and 0<=tables['IV']-cost_reference<=1, (tables,cost_reference)
    assert all(figure_positions[k]<sections['limitations'] for k in ('2','3','4')), (figure_positions,sections)
    assert sections['results']<sections['limitations']<sections['conclusion']<sections['references'],sections
    record['status']='passed'
    write(stage/'results/draft9_layout_audit.json',record)
    return record


def validate(stage,replay=True):
    stage=Path(stage);e=read(stage/'results/draft9_evidence.json');marker=read(stage/'draft9_generation.json')
    verify(e['sources'])
    for name,key in [('main.tex','main_tex_sha256'),('supplement.tex','supplement_tex_sha256'),('authors.tex','authors_tex_sha256'),('results/draft9_evidence.json','evidence_sha256')]:
        if sha(stage/name)!=marker[key]:raise AssertionError('Generated source changed: '+name)
    claims=read(stage/'results/draft9_claims.json');assert claims['source_sha256']==sha(stage/claims['source'])
    for item in claims['claims']:
        value=resolve(e,item['pointer']);assert value==item['value'],item
        kind=item['format'];digits=item['digits']
        text='--' if value is None else f'{100*value:.{digits}f}' if kind=='percent' else f'{value:.{digits}f}' if kind=='float' else str(value)
        assert text==item['rendered'],item
    arithmetic=0
    for workload,cohorts in e['metrics'].items():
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
    assert e['extensions']['trained_archives']==3
    if e['extensions']['phase']=='final5seed':
        assert e['extensions']['cic_training_seeds']==[42,43,44,48,49]
        assert e['extensions']['all_four_new_gpu_jobs_complete'] is True
    assert e['extensions']['sampling_disjoint']['banks']==24
    assert e['extensions']['sampling_disjoint']['distinct_batch_seeds']==120
    assert len(e['extensions']['resources']['rows'])==45
    assert e['extensions']['resources']['all_decision_fingerprints_match'] is True
    plots=list(csv.DictReader((stage/'results/draft9_plot_data.csv').open()))
    for row in plots:assert math.isclose(float(row['value']),float(resolve(e,row['pointer'])))
    figures=read(stage/'results/draft9_figure_validation.json');assert figures['data_sha256']==sha(stage/'results/draft9_evidence.json')
    for figure in figures['figures']:
        assert not figure['text_overlaps'] and not figure['text_outside_canvas'] and not figure['small_text']
        assert figure['actual_minimum_font_pt']>=8
        assert not figure.get('arrow_text_collisions',[])
    # Final v6 (2026-12-09): one shared IEEE affiliation block, then the four full e-mail addresses in author order.
    affiliation='Dept. of Computer Science, Stony Brook University'
    location='Stony Brook, NY, USA'
    pdfs=[]
    for stem in ('main','supplement'):
        text=(stage/(stem+'_text.txt')).read_text();normalized=' '.join(unicodedata.normalize('NFKC',text).split())
        names=['Yejun Lee','Sunghyun Choo','Bilol Meliboev','Jungu Kang']
        positions=[normalized.index(name) for name in names];assert positions==sorted(positions)
        mails=[normalized.index(m+'@stonybrook.edu') for m in ['yejun.lee','sunghyun.choo','bilol.meliboev','jungu.kang']];assert mails==sorted(mails)
        assert normalized.count(affiliation)==1 and normalized.count(location)==1
        assert 'All authors contributed equally and share first authorship.' in normalized
        tex=(stage/(stem+'.tex')).read_text();log=(stage/(stem+'.log')).read_text()
        assert '@@' not in tex and '??' not in text
        if re.search(r'Overfull \\[hv]box|Undefined control sequence|Citation .* undefined|Reference .* undefined',log):
            raise AssertionError('LaTeX overflow/reference problem: '+stem)
        labels=set(re.findall(r'\\label\{([^}]+)\}',tex));refs=set(re.findall(r'\\ref\{([^}]+)\}',tex));assert refs<=labels,(refs-labels)
        cited={x.strip() for group in re.findall(r'\\cite\{([^}]+)\}',tex) for x in group.split(',')}
        bib=set(re.findall(r'\\bibitem\{([^}]+)\}',tex));assert cited<=bib
        root=ET.parse(stage/(stem+'_geometry.html')).getroot();pages=[p for p in root.iter() if p.tag.endswith('page')]
        for page in pages:
            for word in page.iter():
                if not word.tag.endswith('word'):continue
                a=word.attrib
                assert 0<=float(a['xMin'])<=float(a['xMax'])<=float(page.attrib['width'])+.1
                assert 0<=float(a['yMin'])<=float(a['yMax'])<=float(page.attrib['height'])+.1
        matches=[]
        for line in pages[0].iter():
            if not line.tag.endswith('line'):continue
            words=[w for w in line.iter() if w.tag.endswith('word')]
            text=' '.join(w.text or '' for w in words)
            if text==affiliation:
                matches.append((min(float(w.attrib['xMin']) for w in words)+max(float(w.attrib['xMax']) for w in words))/2)
        assert len(matches)==1 and abs(matches[0]-float(pages[0].attrib['width'])/2)<5
        fonts=subprocess.check_output(['pdffonts',str(stage/(stem+'.pdf'))],text=True).splitlines()[2:]
        assert all(line.split()[-5]=='yes' and 'Type 3' not in line for line in fonts if line.strip())
        assert not any('DejaVu' in line for line in fonts), 'Old sans-serif figure fonts remain'
        fontxml=ET.parse(stage/(stem+'_fonts.xml')).getroot()
        specs={node.attrib['id']:node.attrib for node in fontxml.iter('fontspec')}
        # Poppler truncates 10 TeX points (=9.9626 PDF points) to integer size 9.
        anchor='Operators ask retrospective' if stem=='main' else 'All 18 con'
        body=[node for node in fontxml.iter('text') if anchor in ''.join(node.itertext())]
        assert body and all(specs[node.attrib['font']]['size'] in ('9','10') for node in body), 'IEEE body must remain 10pt'
        assert r'\documentclass[10pt,conference' in tex
        assert not re.search(r'\\(?:geometry|fontsize|linespread|baselinestretch)\b',tex)
        assert not re.search(r'\\setlength\{\\(?:textfloatsep|dbltextfloatsep|floatsep|abovecaptionskip)',tex)
        pdfs.append(dict(stem=stem,pages=len(pages),sha256=sha(stage/(stem+'.pdf')),fonts_embedded=True,overfull_boxes=0,unresolved_references=0))
    layout=audit_layout(stage)
    if replay:
        with tempfile.TemporaryDirectory(prefix='guardtel-draft9-source-',dir='/tmp') as temp:
            with zipfile.ZipFile(stage/'GuardTel Draft9 Overleaf.zip') as archive:
                assert not any(name.startswith(('runs/','data/')) or name.endswith(('.pth','.pkl','.npz')) for name in archive.namelist())
                for name in ('main.tex','supplement.tex','authors.tex','results/draft9_evidence.json','results/draft9_claims.json'):
                    assert archive.read(name)==(stage/name).read_bytes()
                archive.extractall(temp)
            env=dict(CPU_ENV,XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')
            subprocess.run([PYTHON,'-B','figures/build_figures_v9.py'],cwd=temp,env=env,check=True,capture_output=True,text=True)
            assert (Path(temp)/'results/draft9_plot_data.csv').read_bytes()==(stage/'results/draft9_plot_data.csv').read_bytes()
            for stem in ('main','supplement'):
                subprocess.run(['/tmp/guard-paper-tex-20261203/tectonic',stem+'.tex'],cwd=temp,env=env,check=True,capture_output=True,text=True)
                rebuilt=subprocess.check_output(['pdftotext','-layout',str(Path(temp)/(stem+'.pdf')),'-'],text=True)
                assert rebuilt==(stage/(stem+'_text.txt')).read_text(),'Standalone replay differs: '+stem
    table=(stage/'main.tex').read_text()
    methods=[('primary_off','PrvTel only'),('tvae_off','TVAE only'),('copula_off','Copula only'),
        ('simple_gate','Simple gate'),('cross_seed_gate','Cross-seed gate'),('grid_summary','Grid certificate'),
        ('grid_both','Grid + checks'),('histogram_summary','Small histogram'),
        ('large_histogram_summary','Large histogram'),('large_histogram_both','Large + checks'),
        ('large_histogram_calibrated','Large + calibrated')]
    for method,label in methods:
        cells=[]
        for cohort in ('cpu_new100k','cpu_ton100k','cpu_cic100k'):
            r=e['metrics']['fresh'][cohort][method]['nonempty']
            cells.append(f"{100*r['numeric_coverage']:.2f}/{100*r['numeric_risk']:.2f}")
        assert label+' & '+' & '.join(cells)+r' \\' in table, 'Visible performance table differs: '+method
    parent_tex=(ROOT/'paper/archive/draft8_before_redistribution_2026-12-08/main.tex').read_text()
    for archive in ('UNSW','ToN','CIC'):
        cells=[]
        for generator in ('PrvTel','TVAE','Copula'):
            row=next(line for line in parent_tex.splitlines() if line.startswith(archive+', '+generator+' &'))
            fields=[value.strip() for value in row.split('&')]
            cells.append(fields[2]+'/'+fields[3].split()[0])
        assert archive+' & '+' & '.join(cells)+r' \\' in table, 'Compact fidelity table differs: '+archive
    parent=read(ROOT/'paper/archive/draft8_before_redistribution_2026-12-08/draft8_generation.json')
    assert sha(stage/'results/draft9_evidence.json')==parent['evidence_sha256'], 'Editorial review changed results'
    p=read(ROOT/'configs/paper_cpu_extension_2026-12-06_v1/protocol.json');verify(p['code_files']);verify(p['protected_files'])
    record=dict(status='passed',phase=e['extensions']['phase'],pdfs=pdfs,source_hashes=len(e['sources']),numeric_claim_entries=len(claims['claims']),
        metric_arithmetic_checks=arithmetic,plot_value_checks=len(plots),figures=len(figures['figures']),
        figure_text_overlaps=0,figure_arrow_collisions=0,figure_clipping=0,isolated_source_replay=replay,
        all_three_corpora_include_trained_models=True,large_synopsis_comparison=True,resource_children=45,
        sampling_banks=24,distinct_sampling_batch_seeds=120,affiliation_once_per_document=True,affiliation_centered=True,
        equal_first_authorship=True,body_font_points=10,figure_minimum_font_points=8,
        body_and_figure_fonts_times_compatible=True,ieeetran_fonts_margins_and_float_skips_preserved=True,
        natural_column_bottoms=True,hyphenated_column_endings=0,fragmentary_column_openings=0,
        column_boundary_checks=len(layout['column_boundaries']),
        figure_pages=layout['figure_pages'],result_figures_on_three_separate_pages=True,
        visible_performance_cells_checked=66,visible_fidelity_values_checked=18,numeric_evidence_unchanged=True,
        protected_files_unchanged=193,utc=now(),**FLAGS)
    write(stage/'results/draft9_validation.json',record)
    print(json.dumps(dict(status='passed',pages=[p['pages'] for p in pdfs],claims=len(claims['claims']),metric_checks=arithmetic,plot_values=len(plots))))
    return record


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('directory');a=parser.parse_args();validate(Path(a.directory))
