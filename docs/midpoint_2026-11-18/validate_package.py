"""Check report numbers, export integrity and PDF content without running experiments."""
from pathlib import Path
import hashlib
import importlib.util
import json
import re
import subprocess
import zipfile

ROOT=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('midpoint_content',ROOT/'content.py')
content=importlib.util.module_from_spec(spec);spec.loader.exec_module(content)
pages={p['id']:p for p in content.PAGES}
evidence=json.loads((ROOT/'evidence.json').read_text())
checks=[]

def check(label,condition):
    assert condition,label
    checks.append(label)

check('15 bilingual pages',len(content.PAGES)==15)
check('FINAL remains unscored',evidence['validation']['final_labels_computed'] is False)
check('Context gain rounds to 23.7%',round(100*evidence['raw_mean_reduction_fraction'],1)==23.7)

context_table=next(b for b in pages['context']['blocks'] if b['kind']=='table')['rows']
for row,m in zip(context_table,evidence['raw_sum']):
    check(f'Context table seed {m["seed"]}',row[:3]==[str(m['seed']),
        f'{m["prior_sum_nae"]:.6f} → {m["context_sum_nae"]:.6f}',f'{m["prior_unsafe"]} → {m["context_unsafe"]}'])

gate_table=next(b for b in pages['gate-now']['blocks'] if b['kind']=='table')['rows']
for row,m in zip(gate_table,evidence['actual_gate_context_kl']):
    risk='N/A' if m['risk'] is None else f'{100*m["risk"]:.1f}%'
    check(f'Gate seed {m["seed"]} {m["profile"]}',row[2:]==[str(m['accepted']),f'{100*m["coverage"]:.1f}%',str(m['unsafe_answers']),risk])

storage_table=next(b for b in pages['storage']['blocks'] if b['kind']=='table')['rows']
bank=[b for b in evidence['draw_bank'] if b['method']=='kl_moments']
for row,m in zip(storage_table,bank):
    check(f'Storage table seed {m["seed"]}',row==[str(m['seed']),f'{m["model_bytes"]:,}',f'{m["bank_bytes"]:,}',f'{100*m["reduction_fraction"]:.1f}%'])

correction_table=next(b for b in pages['correction']['blocks'] if b['kind']=='table')['rows']
for row,m in zip(correction_table,evidence['summary_first_correction']):
    check(f'Correction seed {m["seed"]} {m["method"]}',row[2:]==[str(m['unsafe']),f'{m["mean_normalized_abs_error"]:.6f}',f'{round(m["ess"]):,}'])

original_heads=json.loads(Path('/home/yjlee/CSE310-yejun/docs/results/frozen_output_heads_2026-11-15.json').read_text())
expected=[('native_dense',[18,21,22]),('categorical',[2,13,15]),('byte_unconditioned',[4,13,13]),
          ('byte_conditioned',[2,8,9]),('retained_frequency',[2,11,17])]
for mode,vals in expected:
    d=original_heads['results'][mode]['development_assessment']
    check('Output-head figure '+mode,[d['positive_groups_missed'],d['routes']['model']['count']['unsafe'],d['routes']['model']['sum']['unsafe']]==vals)

for source in evidence['sources']:
    check('Source checksum '+source['id'],hashlib.sha256((ROOT/source['path']).read_bytes()).hexdigest()==source['sha256'])

doc=(ROOT/'GuardTel_Midpoint_KO_EN.html').read_text()
check('HTML has no external scripts',not re.search(r'<script[^>]+src=',doc,re.I))
check('HTML has no remote stylesheets',not re.search(r'<link[^>]+href=["\']https?://',doc,re.I))
for target in re.findall(r'href="([^"]+)"',doc):
    if not target.startswith(('#','data:','http:','https:')):check('Local link '+target,(ROOT/target).is_file())

pdfs=[]
for p in sorted(ROOT.glob('*.pdf')):
    info=subprocess.run(['pdfinfo',str(p)],capture_output=True,text=True,check=True).stdout
    count=int(re.search(r'^Pages:\s+(\d+)',info,re.M).group(1))
    expected_pages=8 if 'Core8' in p.name else 15
    check('PDF pages '+p.name,count==expected_pages)
    plain=subprocess.run(['pdftotext','-layout',str(p),'-'],capture_output=True,text=True,check=True).stdout
    (ROOT/'previews'/(p.stem+'.txt')).write_text(plain)
    for value in ['23.7%','144','92']:
        check('PDF content '+p.name+' '+value,value in plain)
    if '_KO' in p.name:check('Korean text '+p.name,'통계' in plain)
    check('No replacement characters '+p.name,'\ufffd' not in plain)
    pdfs.append(dict(file=p.name,pages=count,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()))

layout=json.loads((ROOT/'layout_check.json').read_text())
check('45 printed pages checked',sum(len(x) for x in layout.values())==45)
check('No printed footer overlap',all(not p['overflow'] for mode in layout.values() for p in mode))
browser=json.loads((ROOT/'browser_checks.json').read_text())
check('No browser errors',not browser['console_errors'])
check('320/390/768 widths fit',all(m['document']==m['viewport'] for m in browser['mobile']))
result=dict(status='passed',checks=len(checks),pdfs=pdfs,
            html_bytes=(ROOT/'GuardTel_Midpoint_KO_EN.html').stat().st_size,
            minimum_print_footer_gap_px=min(p['gap'] for mode in layout.values() for p in mode),
            scope='Document/browser/metric verification only. No training or FINAL scoring.')
(ROOT/'package_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')

archive=ROOT.parent/'GuardTel_Midpoint_2026-11-18_KO_EN.zip'
with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
    for p in sorted(ROOT.rglob('*')):
        if not p.is_file() or '__pycache__' in p.parts or p.name.startswith('.'):continue
        # Browser diagnostics and preview images are useful locally but unnecessary for sharing.
        if 'previews' in p.relative_to(ROOT).parts:continue
        z.write(p,arcname=ROOT.name+'/'+str(p.relative_to(ROOT)))
with zipfile.ZipFile(archive) as z:assert z.testzip() is None
print(json.dumps({**result,'zip':str(archive),'zip_bytes':archive.stat().st_size},ensure_ascii=False))
