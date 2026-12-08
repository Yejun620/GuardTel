"""Finalize the validated report: independent rebuild and all-table print checks.

This reads aggregate evidence and public workload definitions only. It never
loads original records, model weights, or the consumed legacy final suites.
"""
from collections import Counter
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.paper_common import CPU_ENV, FLAGS, PYTHON, now, read, sha, write
from scripts.verify_paper_draft9 import validate

PAPER = ROOT / 'paper'
OUT = ROOT / 'runs/paper_finalization_2026-12-08_v1'
ENV = dict(CPU_ENV, XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')


def normalized(text):
    text = unicodedata.normalize('NFKC', text)
    text = re.sub(r'[\u2010-\u2015\u2212-]+', '--', text)
    return ' '.join(text.split())


def table_checks(stage):
    evidence = read(stage / 'results/draft9_evidence.json')
    tex = (stage / 'main.tex').read_text()
    printed = normalized((stage / 'main_text.txt').read_text())
    results = []

    def check(label, rows, values):
        pos = tex.index('\\label{' + label + '}')
        start = tex.rfind(r'\begin{table}', 0, pos)
        end = tex.index(r'\end{table}', pos)
        block = re.sub(r'\s+', '', tex[start:end])
        for name, cells in rows:
            expected = name + ' & ' + ' & '.join(cells) + r' \\'
            assert re.sub(r'\s+', '', expected) in block, (label, expected)
            expected_printed = normalized(name + ' ' + ' '.join(cells))
            assert expected_printed in printed, ('Printed table differs', label, expected_printed)
        results.append(dict(label=label,rows=len(rows),numeric_values=values,
                            aggregate_values_match=True,printed_values_match=True))

    design = evidence['design']
    a, b = design['new100k']['aligned'], design['new100k']['fresh']
    ta, tb = design['ton100k']['aligned'], design['ton100k']['fresh']
    for first, second in ((a, ta), (b, tb)):
        for key in ('calibration_questions','evaluation_questions','calibration_contexts','evaluation_contexts'):
            assert first[key] == second[key]
    workload = ROOT / 'configs/paper_cic_five_seed_2026-12-08_v2/queries.json'
    queries = read(workload)
    splits = {s:[q for q in queries if q['split']==s] for s in ('calibration','evaluation')}
    contexts = {s:len({json.dumps(q['block'],sort_keys=True) for q in rows}) for s,rows in splits.items()}
    cic = evidence['metrics']['fresh']['cpu_cic100k']['primary_off']['nonempty']
    number = lambda value:f'{value:,}'
    check('tab:design', [
        ('Calibration requests',[number(a['calibration_questions']),number(b['calibration_questions']),number(len(splits['calibration']))]),
        ('Evaluation requests',[number(a['evaluation_questions']),number(b['evaluation_questions']),number(len(splits['evaluation']))]),
        ('Calibration/evaluation contexts',[f"{a['calibration_contexts']}/{a['evaluation_contexts']}",f"{b['calibration_contexts']}/{b['evaluation_contexts']}",f"{contexts['calibration']}/{contexts['evaluation']}"]),
        ('Nonempty requests, UNSW',[number(a['nonempty_questions']),number(b['nonempty_questions']),'--']),
        ('Nonempty requests, ToN',[number(ta['nonempty_questions']),number(tb['nonempty_questions']),'--']),
        ('Nonempty contexts, UNSW/ToN',[f"{a['nonempty_contexts']}/{ta['nonempty_contexts']}",f"{b['nonempty_contexts']}/{tb['nonempty_contexts']}",'--']),
        ('Nonempty requests, CIC',['--','--',number(cic['unique_questions'])]),
    ],21)
    corpora = [('UNSW','cpu_new100k'),('ToN','cpu_ton100k'),('CIC','cpu_cic100k')]
    rows=[]
    for name,cohort in corpora:
        cells=[]
        for family in ('native','tvae','copula'):
            item=evidence['fidelity'][cohort][family]
            assert item['repeats']==5
            cells.append(f"{item['mean_ks']:.3f}/{item['mean_cdf']:.3f}")
        rows.append((name,cells))
    check('tab:fidelity',rows,18)
    methods=[('primary_off','PrvTel only'),('tvae_off','TVAE only'),('copula_off','Copula only'),
        ('simple_gate','Simple gate'),('cross_seed_gate','Cross-seed gate'),('grid_summary','Grid certificate'),
        ('grid_both','Grid + checks'),('histogram_summary','Small histogram'),
        ('large_histogram_summary','Large histogram'),('large_histogram_both','Large + checks'),
        ('large_histogram_calibrated','Large + calibrated')]
    rows=[]
    for method,name in methods:
        cells=[]
        for _,cohort in corpora:
            item=evidence['metrics']['fresh'][cohort][method]['nonempty']
            cells.append(f"{100*item['numeric_coverage']:.2f}/{100*item['numeric_risk']:.2f}")
        rows.append((name,cells))
    check('tab:performance',rows,66)
    resources={(r['cohort'],r['variant']):r for r in evidence['extensions']['resources']['aggregate']}
    rows=[]
    for name,cohort in corpora:
        for method,label in [('primary_off','PrvTel'),('large_histogram_summary','Large hist.'),('large_histogram_both','Large + checks')]:
            item=resources[(cohort,method)]
            assert item['repeats']==3
            rows.append((name+', '+label,[f"{item['retained_bytes']/1024:.1f}",
                f"{item['median_warm_p95_ms']:.3f}",f"{item['median_peak_rss_mib']:.1f}"]))
    check('tab:cost',rows,27)
    assert sum(r['numeric_values'] for r in results)==132
    return dict(tables=results,numeric_values=132,printed_rows=30,
                public_workload_sha256=sha(workload),public_workload_questions_counted=len(queries))


def caption_checks(stage):
    geometry=ET.parse(stage/'main_geometry.html').getroot()
    fontroot=ET.parse(stage/'main_fonts.xml').getroot()
    specs={n.attrib['id']:n.attrib for n in fontroot.iter('fontspec')}
    fontpages={int(n.attrib['number']):n for n in fontroot.findall('page')}
    tables={};figures={};table_refs={}
    headers={'I':'Quantity','II':'Archive','III':'Method','IV':'Dataset'}
    for page_no,page in enumerate([n for n in geometry.iter() if n.tag.endswith('page')],1):
        words=[n for n in page.iter() if n.tag.endswith('word')]
        for line in [n for n in page.iter() if n.tag.endswith('line')]:
            text=' '.join(n.text or '' for n in line.iter() if n.tag.endswith('word'))
            for ref in re.findall(r'\bTable\s+(IV|III|II|I)\b',text):table_refs.setdefault(ref,page_no)
            linewords=[n for n in line.iter() if n.tag.endswith('word')]
            if not linewords:continue
            x=min(float(n.attrib['xMin']) for n in linewords);y=min(float(n.attrib['yMin']) for n in linewords)
            match=re.fullmatch(r'TABLE\s+(IV|III|II|I)',text)
            if match:
                label=match[1];column=0 if x<300 else 1
                candidates=[n for n in words if (n.text or '').rstrip(',')==headers[label]
                    and (0 if float(n.attrib['xMin'])<300 else 1)==column and float(n.attrib['yMin'])>y]
                assert candidates,('Table header missing',label)
                header_y=min(float(n.attrib['yMin']) for n in candidates)
                assert header_y>y
                tables[label]=dict(page=page_no,caption_above_header=True)
            match=re.match(r'Fig\.\s+(\d+)\.',text)
            if match:
                chart=[n for n in fontpages[page_no].findall('text') if 'LiberationSerif' in specs[n.attrib['font']]['family']]
                assert chart,('Chart text missing',page_no)
                chart_bottom=max(float(n.attrib['top'])+float(n.attrib['height']) for n in chart)
                assert y>chart_bottom,('Caption not below chart',match[1],y,chart_bottom)
                figures[match[1]]=dict(page=page_no,caption_below_chart=True)
    assert set(tables)==set(headers) and set(figures)=={'1','2','3','4'}
    for label,location in tables.items():
        assert 0<=location['page']-table_refs[label]<=1,(label,location,table_refs)
        location['first_reference_page']=table_refs[label]
    return dict(figures=figures,tables=tables,all_captions_positioned_correctly=True,
                all_tables_within_one_page_of_reference=True)


def finalize():
    marker=read(PAPER/'draft9_generation.json')
    for name,key in [('main.tex','main_tex_sha256'),('supplement.tex','supplement_tex_sha256'),
                     ('authors.tex','authors_tex_sha256'),('results/draft9_evidence.json','evidence_sha256')]:
        assert sha(PAPER/name)==marker[key], 'Manuscript changed since validation: '+name
    if (OUT/'completed.json').exists():raise RuntimeError('Preserve the completed finalization; choose a new snapshot for further revisions')
    OUT.mkdir(parents=True,exist_ok=True);stage=OUT/'source';stage.mkdir(exist_ok=True)
    archive=PAPER/'GuardTel Draft9 Overleaf.zip'
    with zipfile.ZipFile(archive) as z:
        assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in z.namelist())
        z.extractall(stage)
    for name in ('main.tex','supplement.tex','authors.tex','results/draft9_evidence.json'):
        assert sha(stage/name)==sha(PAPER/name),name
    subprocess.run([PYTHON,'-B','figures/build_figures_v9.py'],cwd=stage,env=ENV,check=True,capture_output=True,text=True)
    assert (stage/'results/draft9_plot_data.csv').read_bytes()==(PAPER/'results/draft9_plot_data.csv').read_bytes()
    for stem in ('main','supplement'):
        run=subprocess.run(['/tmp/guard-paper-tex-20261203/tectonic','--keep-logs',stem+'.tex'],cwd=stage,env=ENV,capture_output=True,text=True)
        (stage/(stem+'_compile.log')).write_text(run.stdout+run.stderr)
        if run.returncode:raise RuntimeError(run.stderr[-2500:])
        for flag,suffix in [('-layout','_text.txt'),('-bbox-layout','_geometry.html')]:
            subprocess.run(['pdftotext',flag,str(stage/(stem+'.pdf')),str(stage/(stem+suffix))],check=True)
        subprocess.run(['pdftohtml','-xml','-fontfullname','-i','-zoom','1',str(stage/(stem+'.pdf')),str(stage/(stem+'_fonts.xml'))],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    original=subprocess.check_output(['pdftotext','-layout',str(PAPER/'GuardTel Draft9.pdf'),'-'],text=True)
    assert (stage/'main_text.txt').read_text()==original,'Independent final rebuild changed visible content'
    source_validation=validate(stage,replay=False)
    assert source_validation['pdfs'][0]['pages']==6
    tables=table_checks(stage);captions=caption_checks(stage)
    preview=OUT/'previews';preview.mkdir(exist_ok=True)
    subprocess.run(['pdftoppm','-png','-r','105',str(stage/'main.pdf'),str(preview/'page')],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    report=dict(status='passed',scope='Final paper quality assurance; no training or query scoring',
        independent_source_rebuild=True,visible_content_identical_to_draft9=True,
        source_validation=source_validation,all_table_checks=tables,caption_checks=captions,
        main_pdf_sha256=sha(stage/'main.pdf'),new_training_runs=0,new_query_executions=0,utc=now(),**FLAGS)
    write(OUT/'final_validation.json',report)
    manifest=dict(status='finalized',source_revision='Draft9',
        source_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        main_pages=6,main_pdf='GuardTel Final.pdf',main_pdf_sha256=sha(stage/'main.pdf'),
        source_zip_sha256=sha(archive),main_tex_sha256=sha(stage/'main.tex'),
        authors_tex_sha256=sha(stage/'authors.tex'),evidence_sha256=sha(stage/'results/draft9_evidence.json'),
        validation_sha256=sha(OUT/'final_validation.json'),
        numeric_table_values_checked=132,plotted_values_checked=138,
        supplement_optional=True,course_supplement_requirement_confirmed=False,
        numeric_evidence_unchanged=True,new_training_runs=0,new_query_executions=0,
        visual_review='Draft9 reviewed on all six pages; independent rebuild has identical visible content',
        utc=now(),**FLAGS)
    write(OUT/'finalization.json',manifest)
    finalzip=OUT/'GuardTel Final Overleaf.zip'
    with zipfile.ZipFile(archive) as original,zipfile.ZipFile(finalzip,'w',zipfile.ZIP_DEFLATED) as z:
        for name in original.namelist():z.writestr(name,original.read(name))
        z.write(OUT/'finalization.json','finalization.json')
        z.write(OUT/'final_validation.json','results/final_validation.json')
        z.writestr('FINAL_README.txt','Main report: main.tex; compile with pdfLaTeX. The six-page report is finalized from the validated Draft9 source. Versioned filenames retain provenance. supplement.tex is optional supporting material, not a confirmed course requirement. Editable source/data are aggregate-only; raw archives, trained weights and generated tables remain separate dependencies.\n')
    shutil.copyfile(stage/'main.pdf',PAPER/'GuardTel Final.pdf')
    shutil.copyfile(finalzip,PAPER/finalzip.name)
    shutil.copyfile(OUT/'final_validation.json',PAPER/'results/final_validation.json')
    shutil.copyfile(OUT/'finalization.json',PAPER/'finalization.json')
    write(OUT/'completed.json',dict(status='completed',final_pdf_sha256=sha(PAPER/'GuardTel Final.pdf'),
        final_zip_sha256=sha(PAPER/finalzip.name),utc=now(),**FLAGS))
    print(json.dumps(dict(status='finalized',pages=6,numeric_table_values=132,plot_values=138,
                          caption_checks=8,independent_source_rebuild=True)))


if __name__=='__main__':finalize()
