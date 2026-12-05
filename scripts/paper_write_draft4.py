"""Build a revised IEEE paper from completed, immutable aggregate evidence."""
import argparse
import copy
import json
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import zipfile
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import FLAGS,read,write,sha,verify,now,PYTHON,CPU_ENV
PAPER=ROOT/'paper';RUN=ROOT/'runs/paper_draft4_2026-12-05'
CPU=ROOT/'runs/paper_submission_cpu_2026-12-05';AUDIT=ROOT/'runs/paper_submission_audit_2026-12-05'
CLAIMS=[]


def collect():
    for root in (CPU,AUDIT):
        if read(root/'completed.json')['status']!='completed':raise ValueError('Incomplete CPU evidence')
    source_hashes={}
    def load(name):
        path=ROOT/name;value=read(path);source_hashes[name]=sha(path);return value
    protocol=load('configs/paper_submission_cpu_2026-12-05/protocol.json')
    verify(protocol['files']);verify(protocol['protected_files'])
    finished=load('runs/paper_submission_audit_2026-12-05/finishing_analysis.json')
    strict=load('runs/paper_submission_cpu_2026-12-05/evaluation/strict_tolerance_metrics.json')
    queries=load('configs/paper_submission_cpu_2026-12-05/queries.json')
    e=dict(version='GuardTel-Draft4',snapshot_utc=now(),methods={},design={},retention={},strict={},resources={},
        tolerance=protocol['strict_tolerance'],sources=source_hashes,**FLAGS)
    for cohort in ('new100k','ton100k'):
        metrics=load(f'runs/paper_submission_cpu_2026-12-05/evaluation/{cohort}_metrics.json')
        e['methods'][cohort]={r['method']:r for r in metrics['sources']}
        native=e['methods'][cohort]['native_off'];repeats=len(protocol['sources'][cohort]['seeds'])
        e['design'][cohort]=dict(archive_rows=protocol['sources'][cohort]['archive']['rows'],training_or_sampling_seeds=protocol['sources'][cohort]['seeds'],
            queries=len(queries),evaluation_queries=sum(q['split']=='evaluation' for q in queries),calibration_queries=sum(q['split']=='calibration' for q in queries),
            nonempty_evaluation_queries=native['nonempty']['queries']//repeats,
            nonempty_contexts=next(r['context_blocks'] for r in finished['paired'] if r['cohort']==cohort),
            evaluation_contexts=len({q['block'] for q in queries if q['split']=='evaluation'}),
            calibration_contexts=len({q['block'] for q in queries if q['split']=='calibration'}),
            archive_sha256=protocol['sources'][cohort]['archive']['sha256'])
        e['retention'][cohort]=load(f'runs/paper_submission_cpu_2026-12-05/synopses/{cohort}/selection.json')['selected']
        e['strict'][cohort]={r['method']:r for r in strict['rows'] if r['cohort']==cohort}
    resource=load('runs/paper_draft4_2026-12-05/resource_v2/results.json')
    for cohort in e['methods']:
        e['resources'][cohort]={}
        for name in ('clipped_summary','hist_65536','native','guard_both'):
            rows=[r for r in resource['rows'] if r['cohort']==cohort and r['variant']==name]
            if len(rows)!=3:raise ValueError('Missing timing repeats')
            e['resources'][cohort][name]=dict(repeats=3,retained_bytes=rows[0]['retained_bytes'],
                load_ms=statistics.median(r['initialization_ms'] for r in rows),
                warm_p95_ms=statistics.median(r['warm_p95_ms'] for r in rows),
                peak_rss_mib=statistics.median(r['external_peak_rss_kib']/1024 for r in rows))
    e['resource_measurement']=resource['measurement']
    e['per_seed']=[dict(cohort=r['cohort'],method=r['method'],metrics=r['per_seed']) for r in finished['summaries']]
    official={
        'new100k':['runs/paper_followup_2026-12-03/cohorts/disjoint100k/evaluation/official_fidelity.json',
                   'runs/paper_followup_2026-12-03/cohorts/disjoint100k/evaluation/tvae_fidelity.json'],
        'ton100k':['runs/paper_submission_2026-12-05/official_ton_fidelity.json']}
    e['fidelity']={}
    for cohort,paths in official.items():
        rows=[r for path in paths for r in load(path)['results']];e['fidelity'][cohort]={}
        for method in ('native','tvae','copula'):
            aliases={'native':('native',),'tvae':('tvae','TVAE-UniformPorts'),'copula':('copula','GaussianCopula')}
            selected=[r for r in rows if r['method'] in aliases[method]]
            if not selected:raise ValueError('Missing independent generator fidelity')
            e['fidelity'][cohort][method]=dict(repeats=len(selected),seeds=[r['seed'] for r in selected],
                mean_ks=statistics.mean(v['Max-quantile-difference'] for r in selected for v in r['upstream_ks'].values()),
                mean_cdf=statistics.mean(v['mean_quantile_error'] for r in selected for v in r['upstream_mean_cdf_distance'].values()))
    e['fixed_midpoint']={r['method']:r for r in load('runs/paper_cpu_finish_2026-12-04/interval_guard_ablation/results.json')['cohorts']['new100k'] if r['family']=='ALL'}
    e['prior_calibration']=load('runs/paper_submission_2026-12-05/error_attribution.json')['cohorts']
    prior=load('runs/paper_ton_models_2026-12-04/conditional_recovered_v1/evaluation/summary.json')
    e['prior_conditional']={k:{r['method']:r for r in v['source_breakdown'] if r['method'] in ('grid_certified','grid_then_native_veto','grid_then_tvae_veto')} for k,v in prior['cohorts'].items()}
    corr=load('runs/paper_ton_remote_ablation_2026-12-05/conditional/evaluation/summary.json')
    e['paired_regularizer']={k:{r['method']:r for r in v['source_breakdown'] if r['method'] in ('native_off','grid_then_native_veto')} for k,v in corr['cohorts'].items()}
    e['bootstrap']=finished['paired'];e['matched_primary']=finished['matched_primary']
    e['audits']={name:load('runs/paper_submission_audit_2026-12-05/'+name+'.json') for name in ('property_results','integrity_results','portable_replay_results')}
    e['pending_gpu']={p:read(ROOT/f'runs/paper_submission_gpu_2026-12-05/{p}/state.json') for p in ('local','remote')}
    (PAPER/'results').mkdir(exist_ok=True);write(PAPER/'results/draft4_evidence.json',e)
    return e


def val(e,path,kind='percent',digits=2):
    value=e
    for part in path.split('/'):value=value[int(part)] if isinstance(value,list) else value[part]
    rendered='--' if value is None else f'{value*100:.{digits}f}' if kind=='percent' else f'{value:.{digits}f}' if kind=='float' else str(value)
    CLAIMS.append(dict(pointer='/'+path,value=value,format=kind,digits=digits,rendered=rendered))
    return rendered


def render(e):
    main=PAPER/'main.tex';marker=PAPER/'draft4_generation.json'
    old=read(marker) if marker.exists() else read(PAPER/'draft3_generation.json')
    if sha(main)!=old['main_tex_sha256']:raise ValueError('Human manuscript edits preserved; merge them before rebuilding')
    archive=PAPER/'archive/draft3_2026-12-05'
    if not archive.exists():
        archive.mkdir(parents=True)
        for name in ('main.tex','GuardTel Draft3.pdf','GuardTel Draft3 Overleaf.zip','draft3_generation.json'):
            shutil.copyfile(PAPER/name,archive/name)
        shutil.copytree(PAPER/'figures',archive/'figures',ignore=shutil.ignore_patterns('*_v4.*','build_figures_v4.py'))
    text=(PAPER/'draft4_template.tex').read_text()
    def pct(cohort,method,field='defined_numeric_coverage'):
        return val(e,f'methods/{cohort}/{method}/nonempty/{field}')
    replacements={}
    for cohort,tag in [('new100k','U'),('ton100k','T')]:
        for method,short in [('native_off','NATIVE'),('budget_65536_grid','GRID'),('budget_65536_histogram','HIST'),('guard_both','BOTH'),('guard_calibrated','CAL')]:
            replacements[tag+'_'+short+'_COV']=pct(cohort,method)
            replacements[tag+'_'+short+'_RISK']=pct(cohort,method,'numeric_risk')
        for key in ('nonempty_evaluation_queries','nonempty_contexts'):
            replacements[tag+'_'+key.upper()]=val(e,'design/'+cohort+'/'+key,'int')
        for method,short in [('strict_clipped','GRID'),('strict_histogram','HIST')]:
            replacements[tag+'_STRICT_'+short+'_COV']=val(e,f'strict/{cohort}/{method}/nonempty/defined_numeric_coverage')
        for method,short in [('guard_both','BOTH'),('guard_calibrated','CAL')]:
            for key,suffix in [('numeric_answers','N'),('unsafe_answers','BAD')]:
                replacements[tag+'_'+short+'_'+suffix]=val(e,f'methods/{cohort}/{method}/model_added/{key}','int')
    fidelity=[]
    for cohort,title in [('new100k','UNSW'),('ton100k','ToN-IoT')]:
        for method,label in [('native','PrvTel'),('tvae','TVAE'),('copula','Copula')]:
            path=f'fidelity/{cohort}/{method}'
            fidelity.append(f"{title}, {label} & {val(e,path+'/repeats','int')} & {val(e,path+'/mean_ks','float',3)} & {val(e,path+'/mean_cdf','float',3)}"+r' \\')
    replacements['FIDELITY_ROWS']='\n'.join(fidelity)
    performance=[]
    for method,label in [('native_off','PrvTel only'),('tvae_off','TVAE only'),('copula_off','Copula only'),('native_simple','Simple gate'),
            ('native_g2','Cross-seed gate'),('budget_65536_grid','Grid certificate'),('guard_tvae_only','Grid + TVAE check'),
            ('guard_copula_only','Grid + Copula check'),('guard_both','Grid + both checks'),('guard_calibrated','Grid + calibrated'),('budget_65536_histogram','Histogram certificate')]:
        performance.append(label+' & '+' & '.join(pct(c,method,'numeric_risk') for c in ('new100k','ton100k'))+r' \\')
    replacements['PERFORMANCE_ROWS']='\n'.join(performance)
    cost=[]
    for cohort,title in [('new100k','UNSW'),('ton100k','ToN-IoT')]:
        for variant,label in [('clipped_summary','Grid (original file)'),('hist_65536','Histogram'),('native','PrvTel table'),('guard_both','Grid + both checks')]:
            r=e['resources'][cohort][variant];path=f'resources/{cohort}/{variant}'
            cost.append(f"{title}, {label} & {r['retained_bytes']/1024:.1f} & {val(e,path+'/load_ms','float',1)} & {val(e,path+'/warm_p95_ms','float',2)} & {val(e,path+'/peak_rss_mib','float',1)}"+r' \\')
    replacements['COST_ROWS']='\n'.join(cost)
    same=[]
    for method,title in [('midpoint_off','No interval check'),('same_midpoint_guard_on','Same point + check'),('projected_certificate','Projection + check')]:
        p='fixed_midpoint/'+method
        same.append(title+' & '+val(e,p+'/answered','int')+' & '+val(e,p+'/serious_errors','int')+' & '+val(e,p+'/coverage')+r' \\')
    replacements['SAME_POINT_ROWS']='\n'.join(same)
    for name,replacement in replacements.items():text=text.replace('@@'+name+'@@',replacement)
    if re.search('@@[A-Z_]+@@',text):raise ValueError('Unresolved template token')
    main.write_text(text)
    write(PAPER/'results/draft4_claims.json',dict(source='results/draft4_evidence.json',source_sha256=sha(PAPER/'results/draft4_evidence.json'),
        claims=CLAIMS,note='Percent values are fractions before formatting. Figure data use the same evidence snapshot. Raw/evaluation inputs were not rerun.',**FLAGS))
    write(marker,dict(main_tex_sha256=sha(main),evidence_sha256=sha(PAPER/'results/draft4_evidence.json'),
        source_builder_sha256=sha(Path(__file__)),figure_builder_sha256=sha(PAPER/'figures/build_figures_v4.py'),
        earlier_draft_preserved='paper/archive/draft3_2026-12-05',utc=now(),**FLAGS))


def compile_pdf():
    RUN.mkdir(parents=True,exist_ok=True);env=dict(CPU_ENV,XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')
    with (RUN/'compile.log').open('w') as log:
        subprocess.run(['/tmp/guard-paper-tex-20261203/tectonic','--keep-logs','main.tex'],cwd=PAPER,env=env,stdout=log,stderr=log,check=True)
    shutil.copyfile(PAPER/'main.pdf',PAPER/'GuardTel Draft4.pdf')
    preview=RUN/'previews';preview.mkdir(exist_ok=True)
    subprocess.run(['pdftoppm','-png','-r','115',str(PAPER/'main.pdf'),str(preview/'page')],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    subprocess.run(['pdftotext','-bbox-layout',str(PAPER/'main.pdf'),str(RUN/'text_geometry.html')],check=True)
    subprocess.run(['pdftotext','-layout',str(PAPER/'main.pdf'),str(RUN/'paper_text.txt')],check=True)


def package():
    with zipfile.ZipFile(PAPER/'GuardTel Draft4 Overleaf.zip','w',zipfile.ZIP_DEFLATED) as z:
        for name in ['main.tex','draft4_generation.json','results/draft4_evidence.json','results/draft4_claims.json','results/draft4_figure_validation.json','results/draft4_plot_data.csv','figures/build_figures_v4.py']:
            z.write(PAPER/name,name)
        for stem in ('architecture_v4','coverage_v4','residual_risk_v4'):
            for suffix in ('pdf','svg'):z.write(PAPER/'figures'/(stem+'.'+suffix),'figures/'+stem+'.'+suffix)
        validation=PAPER/'results/draft4_validation.json'
        if validation.exists() and read(validation)['pdf_sha256']==sha(PAPER/'GuardTel Draft4.pdf'):
            z.write(validation,'results/draft4_validation.json')
        z.writestr('README.txt','Open main.tex as the main document in Overleaf; use the default pdfLaTeX compiler. Figures are vector PDFs with editable SVG copies. To rebuild figures locally, use Python 3.10+, NumPy and Matplotlib, then run python figures/build_figures_v4.py. All plot inputs are in results/draft4_evidence.json. No raw archives, checkpoints, generated records or grading labels are bundled. The evidence snapshot excludes ongoing GPU studies. Author names/affiliations and venue-specific limits remain to be confirmed.\n')
    print('Draft4 PDF and Overleaf sources generated',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--collect-only',action='store_true')
    parser.add_argument('--reuse-evidence',action='store_true',help='Keep the existing scientific snapshot for layout-only revisions')
    args=parser.parse_args()
    e=read(PAPER/'results/draft4_evidence.json') if args.reuse_evidence else collect()
    if not args.collect_only:
        subprocess.run([PYTHON,'-B',str(PAPER/'figures/build_figures_v4.py')],cwd=ROOT,env=CPU_ENV,check=True)
        render(e);compile_pdf();package()
