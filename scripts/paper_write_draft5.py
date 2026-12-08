"""Draft5: completed CPU portfolio, strong-summary residuals and third source."""
import argparse
import csv
import json
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import zipfile

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import read,write,sha,verify,now,FLAGS,PYTHON,CPU_ENV
PAPER=ROOT/'paper';RUN=ROOT/'runs/paper_draft5_2026-12-06'
STUDY=ROOT/'runs/paper_cpu_extension_2026-12-06_v1'
PUBLIC=ROOT/'docs/results/paper_cpu_extension_2026-12-06_v1'
CLAIMS=[]


def archive_previous():
    main=PAPER/'main.tex';marker=PAPER/'draft5_generation.json'
    previous=read(marker) if marker.exists() else read(PAPER/'draft4_generation.json')
    if sha(main)!=previous['main_tex_sha256']:raise ValueError('Human manuscript edits preserved; merge before rebuilding')
    archive=PAPER/'archive/draft4_2026-12-06'
    if archive.exists():return
    archive.mkdir(parents=True)
    for name in ('main.tex','draft4_template.tex','draft4_generation.json','GuardTel Draft4.pdf','GuardTel Draft4 Overleaf.zip',
                 'GuardTel Draft4 Compact.pdf','GuardTel Draft4 Compact Overleaf.zip'):
        if (PAPER/name).exists():shutil.copyfile(PAPER/name,archive/name)
    for folder,pattern in [('results','draft4*'),('figures','*_v4.*')]:
        target=archive/folder;target.mkdir(exist_ok=True)
        for source in (PAPER/folder).glob(pattern):shutil.copyfile(source,target/source.name)
    shutil.copyfile(PAPER/'figures/build_figures_v4.py',archive/'figures/build_figures_v4.py')


def collect():
    finished=read(STUDY/'completed.json')
    if finished['status']!='completed' or len(finished['steps'])!=15:raise ValueError('All 15 CPU stages must complete first')
    p=read(ROOT/'configs/paper_cpu_extension_2026-12-06_v1/protocol.json')
    verify(p['code_files']);verify(p['protected_files'])
    manifest=read(PUBLIC/'manifest.json')
    for name,digest in manifest['files'].items():
        if sha(PUBLIC/name)!=digest:raise ValueError('Public evidence hash mismatch '+name)
    sources={}
    def load(path):
        file=Path(path);file=file if file.is_absolute() else ROOT/file
        sources[str(file.relative_to(ROOT))]=sha(file);return read(file)
    def pub(name):return load(PUBLIC/name)
    old=load('paper/results/draft4_evidence.json');verify(old['sources']);sources.update(old['sources'])
    load('configs/paper_cpu_extension_2026-12-06_v1/protocol.json');load(STUDY/'completed.json')
    fresh=pub('analysis/04_fresh_workload.json');load('configs/paper_cpu_extension_2026-12-06_v1/fresh_queries.json')
    old_queries=load('configs/paper_submission_cpu_2026-12-05/queries.json')
    e=dict(version='GuardTel-Draft5',snapshot_utc=now(),sources=sources,metrics={},cohorts={},design={},
           resources=old['resources'],strict=old['strict'],audits=old['audits'],metrics_scope=p['scope'],
           statistical_scope=p['statistical_scope'],gates=p['gates'],serious_error=p['serious_error'],
           completed_cpu_stages=15,registered_cohorts=len(p['cohorts']),**FLAGS)
    for workload in ('aligned','fresh'):
        e['metrics'][workload]={}
        for cohort,spec in p['cohorts'].items():
            e['cohorts'][cohort]=dict(dataset=spec['dataset'],primary_generator=spec['primary_generator'],
                seeds=spec['seeds'],seed_count=len(spec['seeds']),origin=spec['origin'])
            e['metrics'][workload][cohort]={}
            for base in ('grid','histogram'):
                r=pub(f'evaluation/{workload}/{cohort}_{base}.json')
                for row in r['rows']:e['metrics'][workload][cohort].setdefault(row['method'],{})[row['stratum']]=row
    for dataset in ('new100k','ton100k'):
        e['design'][dataset]={}
        for workload,qs,ncal,calcontexts,evalcontexts in [('aligned',old_queries,6120,41,11),
                ('fresh',read(ROOT/p['query_files']['fresh']),1890,35,16)]:
            r=e['metrics'][workload]['cpu_'+dataset]['primary_off']['nonempty']
            e['design'][dataset][workload]=dict(total_queries=len(qs),calibration_questions=ncal,
                evaluation_questions=sum(q['split']=='evaluation' for q in qs),
                calibration_contexts=calcontexts,evaluation_contexts=evalcontexts,
                nonempty_questions=r['unique_questions'],nonempty_contexts=r['unique_positive_contexts'])
    e['fresh_calibration']=fresh['cohorts'];e['budgets']={}
    richer=pub('analysis/12_richer_synopses.json')
    for dataset in ('new100k','ton100k'):
        inventory=load(ROOT/f'runs/paper_submission_cpu_2026-12-05/synopses/{dataset}/selection.json')
        e['budgets'][dataset]={}
        for workload in ('aligned','fresh'):
            values={}
            for kind,method in [('grid','grid_summary'),('histogram','histogram_summary')]:
                item=inventory['selected']['65536'][kind];metrics=e['metrics'][workload]['cpu_'+dataset][method]['nonempty']
                values['original_'+kind]=dict(bytes=item['bytes'],kib=item['bytes']/1024,coverage=metrics['numeric_coverage'],
                    serious_errors=metrics['serious_errors'],cap=65536,family='original')
            for row in richer['rows']:
                if row['dataset']!=dataset or row['workload']!=workload:continue
                key='refined_'+str(row['budget']//1024)+'_'+row['kind']
                values[key]=None if not row['available'] else dict(bytes=row['candidate']['bytes'],kib=row['candidate']['bytes']/1024,
                    coverage=row['nonempty']['numeric_coverage'],serious_errors=row['nonempty']['serious_errors'],
                    cap=row['budget'],family='refined',candidate=row['candidate'])
            e['budgets'][dataset][workload]=values
    e['third']=pub('analysis/15_third_dataset.json')
    inventory=load(STUDY/'external/synopses/selection.json')
    e['third']['methods']={}
    for r in e['third']['rows']:
        entry=inventory['selected']['1048576'][r['kind']]
        e['third']['methods'][r['kind']]=dict(r,bytes=entry['bytes'],kib=entry['bytes']/1024)
    e['third']['nonempty_questions']=e['third']['rows'][0]['nonempty']['query_seed_pairs']
    e['third']['evaluation_questions']=e['third']['rows'][0]['all']['query_seed_pairs']
    e['fidelity']={};fidelity=pub('analysis/13_official_fidelity.json');e['unique_fidelity_banks']=fidelity['unique_banks']
    for cohort,spec in e['cohorts'].items():
        e['fidelity'][cohort]={}
        for kind in ('native','tvae','copula'):
            items=[x for x in fidelity['rows'] if x['cohort']==cohort and x['slot']==kind]
            rows=[pub('fidelity/'+Path(x['metrics_path']).name) for x in items]
            e['fidelity'][cohort][kind]=dict(repeats=len(rows),
                mean_ks=statistics.mean(v['Max-quantile-difference'] for r in rows for v in r['upstream_ks'].values()),
                mean_cdf=statistics.mean(v['mean_quantile_error'] for r in rows for v in r['upstream_mean_cdf_distance'].values()))
    e['stability']=pub('analysis/08_stability.json');e['matched']=pub('analysis/07_matched_residual.json')
    e['loss_diagnostics']=pub('analysis/14_checkpoint_loss_diagnosis.json')
    e['sampling']=pub('analysis/11_sampling_replication.json')
    e['sampling']['independence_caveat']='The two start seeds are consecutive and each bank uses start+b for five batches. Four of five 20k-row batch RNG seeds overlap; these are correlated sampling perturbations, not independent draws. No inferential sample size is increased.'
    e['calibration_diagnostics']={}
    for dataset in ('new100k','ton100k'):
        cohort='cpu_'+dataset;e['calibration_diagnostics'][dataset]={}
        for base in ('grid','histogram'):
            original=load(STUDY/f'calibration/fresh/{cohort}_{base}.json');families={}
            for family in ('count','sum','quantile','frequency'):
                rules=[x[family] for x in original['rules'].values()]
                families[family]=dict(candidates=[r['residual_candidates'] for r in rules],
                    candidate_contexts=[r['candidate_blocks'] for r in rules],chosen_answers=[r['chosen']['answers'] for r in rules],
                    candidates_passing_size_and_context=[sum(not any(reason in a['rejected_by'] for reason in ('insufficient_answers','insufficient_context_blocks')) for a in r['attempts']) for r in rules])
            e['calibration_diagnostics'][dataset][base]=families
    e['storage_mib']={d:{'rich_hist':e['budgets'][d]['fresh']['refined_1024_histogram']['bytes']/2**20} for d in e['budgets']}
    write(PAPER/'results/draft5_evidence.json',e)
    return e


def val(e,path,kind='percent',digits=2):
    value=e
    for part in path.split('/'):value=value[int(part)] if isinstance(value,list) else value[part]
    rendered='--' if value is None else f'{value*100:.{digits}f}' if kind=='percent' else f'{value:.{digits}f}' if kind=='float' else str(value)
    CLAIMS.append(dict(pointer='/'+path,value=value,format=kind,digits=digits,rendered=rendered))
    return rendered


LABELS={'cpu_new100k':'UNSW reference','cpu_ton100k':'ToN reference','local_hidden256':'Hidden256',
    'local_hidden1024':'Hidden1024','local_diagonal':'Diagonal VAE','local_ctgan':'CTGAN+UniformPorts',
    'remote_reg10':'Remote coefficient10','remote_reg0':'Remote coefficient0','remote_continuous_off':'Continuous term off',
    'remote_categorical_off':'Categorical term off','remote_lambda1':'Both coefficients1','remote_lambda3':'Both coefficients3',
    'local_same_environment_control3':'Local control3','remote_same_environment_control3':'Remote control3',
    **{'local_trajectory_'+str(t):'Trajectory '+str(t) for t in (50,100,200,400)}}


def render(e):
    archive_previous();CLAIMS.clear()
    def m(dataset,method,field,workload='fresh'):
        return val(e,f'metrics/{workload}/cpu_{dataset}/{method}/nonempty/{field}',
            'int' if field in ('model_added_answers','model_added_unsafe','serious_errors','numeric_answers') else 'percent')
    replacements={}
    for dataset,tag in [('new100k','U'),('ton100k','T')]:
        for method,short in [('primary_off','RAW'),('grid_summary','GRID'),('grid_both','GBOTH'),('grid_calibrated','GCAL'),
                             ('histogram_summary','HIST'),('histogram_both','HBOTH'),('histogram_calibrated','HCAL')]:
            for field,suffix in [('numeric_coverage','COV'),('numeric_risk','RISK'),('model_added_answers','ADD'),('model_added_unsafe','BAD')]:
                replacements[tag+'_'+short+'_'+suffix]=m(dataset,method,field)
            if method in ('histogram_summary','grid_summary'):
                replacements[tag+'_OLD_'+short+'_COV']=m(dataset,method,'numeric_coverage','aligned')
        for key in ('nonempty_questions','nonempty_contexts'):
            replacements[tag+'_FRESH_'+key.upper()]=val(e,f'design/{dataset}/fresh/{key}','int')
        for size in (256,1024):
            for field,suffix in [('coverage','COV'),('kib','KIB')]:
                replacements[tag+'_REF'+str(size)+'_'+suffix]=val(e,f'budgets/{dataset}/fresh/refined_{size}_histogram/{field}', 'percent' if field=='coverage' else 'float',2 if field=='coverage' else 1)
        replacements[tag+'_HIST_KIB']=val(e,f'budgets/{dataset}/fresh/original_histogram/kib','float',1)
    replacements['THIRD_N']=val(e,'third/nonempty_questions','int')
    for kind,tag in [('grid','GRID'),('histogram','HIST')]:
        replacements['THIRD_'+tag+'_COV']=val(e,'third/methods/'+kind+'/nonempty/numeric_coverage')
        replacements['THIRD_'+tag+'_KIB']=val(e,'third/methods/'+kind+'/kib','float',1)
        replacements['THIRD_'+tag+'_N']=val(e,'third/methods/'+kind+'/nonempty/numeric_answers','int')
    replacements['FIDELITY_BANKS']=val(e,'unique_fidelity_banks','int')
    performance=[]
    for method,label in [('primary_off','PrvTel only'),('tvae_off','TVAE only'),('copula_off','Copula only'),
        ('simple_gate','Simple gate'),('cross_seed_gate','Cross-seed gate'),('grid_summary','Grid certificate'),
        ('grid_both','Grid + both checks'),('grid_calibrated','Grid + calibrated'),('histogram_summary','Histogram certificate'),
        ('histogram_both','Histogram + both checks'),('histogram_calibrated','Histogram + calibrated')]:
        performance.append(label+' & '+' & '.join(m(d,method,field) for d in ('new100k','ton100k') for field in ('numeric_coverage','numeric_risk'))+r' \\')
    replacements['PERFORMANCE_ROWS']='\n'.join(performance)
    fidelity=[]
    for cohort,slot,label in [('cpu_new100k','native','UNSW, PrvTel'),('cpu_new100k','tvae','UNSW, TVAE'),('cpu_new100k','copula','UNSW, Copula'),
        ('cpu_ton100k','native','ToN, PrvTel'),('cpu_ton100k','tvae','ToN, TVAE'),('cpu_ton100k','copula','ToN, Copula'),
        ('local_ctgan','native','ToN, CTGAN'),('local_diagonal','native','ToN, diagonal VAE'),('remote_reg0','native','ToN, coefficient0')]:
        path=f'fidelity/{cohort}/{slot}';fidelity.append(label+' & '+val(e,path+'/repeats','int')+' & '+val(e,path+'/mean_ks','float',3)+' & '+val(e,path+'/mean_cdf','float',3)+r' \\')
    replacements['FIDELITY_ROWS']='\n'.join(fidelity)
    portfolio=[]
    for cohort,label in [('local_same_environment_control3','Local control'),('local_hidden256','Hidden256'),('local_hidden1024','Hidden1024'),
        ('local_diagonal','Diagonal VAE'),('local_ctgan','CTGAN'),('remote_reg10','Remote coefficient10'),('remote_reg0','Remote coefficient0')]:
        cells=[]
        for method in ('primary_off','grid_both','histogram_both'):
            path=f'metrics/fresh/{cohort}/{method}/nonempty';cells.append(val(e,path+'/numeric_coverage')+'/'+val(e,path+'/numeric_risk'))
        portfolio.append(label+' & '+val(e,'cohorts/'+cohort+'/seed_count','int')+' & '+' & '.join(cells)+r' \\')
    replacements['PORTFOLIO_ROWS']='\n'.join(portfolio)
    cost=[]
    for dataset,title in [('new100k','UNSW'),('ton100k','ToN')]:
        for name,label in [('hist_65536','Histogram'),('guard_both','Grid + both checks')]:
            path=f'resources/{dataset}/{name}';r=e['resources'][dataset][name]
            cost.append(title+', '+label+' & '+f"{r['retained_bytes']/1024:.1f}"+' & '+val(e,path+'/warm_p95_ms','float',2)+' & '+val(e,path+'/peak_rss_mib','float',1)+r' \\')
    replacements['COST_ROWS']='\n'.join(cost)
    text=(PAPER/'draft5_template.tex').read_text()
    for key,value in replacements.items():text=text.replace('@@'+key+'@@',value)
    if re.search(r'@@[A-Z0-9_]+@@',text):raise ValueError('Unresolved Draft5 token '+str(re.findall(r'@@[A-Z0-9_]+@@',text)))
    (PAPER/'main.tex').write_text(text)
    supplement(e)
    write(PAPER/'results/draft5_claims.json',dict(source='results/draft5_evidence.json',source_sha256=sha(PAPER/'results/draft5_evidence.json'),claims=CLAIMS,
        note='All percentages are formatted from fraction-valued aggregates. Main and supplemental table entries share this evidence snapshot.',**FLAGS))
    write(PAPER/'draft5_generation.json',dict(main_tex_sha256=sha(PAPER/'main.tex'),supplement_tex_sha256=sha(PAPER/'supplement.tex'),
        authors_tex_sha256=sha(PAPER/'authors.tex'),
        evidence_sha256=sha(PAPER/'results/draft5_evidence.json'),builder_sha256=sha(Path(__file__)),
        previous_draft='paper/archive/draft4_2026-12-06',utc=now(),**FLAGS))


def supplement(e):
    lines=[r'\documentclass[conference,onecolumn]{IEEEtran}',r'\usepackage[T1]{fontenc}',r'\usepackage{booktabs,url,amsmath}',
        r'\usepackage[hidelinks]{hyperref}',r'\IEEEoverridecommandlockouts',r'\title{GuardTel: Supplementary Evaluation Tables}',
        r'\input{authors}',
        r'\begin{document}\maketitle\renewcommand{\arraystretch}{0.96}',r'\section{Scope and interpretation}',
        'All 18 configurations are reported, including shared controls and duplicate checkpoints. Cov./risk conditions on nonempty subsets, pooled over the indicated repeats, not independent networks. Model outputs preserve each cohort\'s primary point; certified summaries use separate points. This eight-field adaptation is non-private.',
        ]
    for workload,title in [('fresh','Fresh public-broad stress workload'),('aligned','Previously explored aligned workload')]:
        lines += [r'\section{'+title+'}',r'\begin{center}\footnotesize',r'\begin{tabular}{lrrrrr}\toprule Configuration & Repeats & Primary cov./risk & Grid+both cov./risk & Hist.+both cov./risk & Hist.+cal. additions\\\midrule']
        for cohort,spec in e['cohorts'].items():
            cells=[]
            for method in ('primary_off','grid_both','histogram_both'):
                path=f'metrics/{workload}/{cohort}/{method}/nonempty';cells.append(val(e,path+'/numeric_coverage')+'/'+val(e,path+'/numeric_risk'))
            path=f'metrics/{workload}/{cohort}/histogram_calibrated/nonempty'
            lines.append(LABELS[cohort]+' & '+val(e,'cohorts/'+cohort+'/seed_count','int')+' & '+' & '.join(cells)+' & '+val(e,path+'/model_added_answers','int')+r' \\')
        lines += [r'\bottomrule\end{tabular}\end{center}']
        if workload=='fresh':lines += ['UNSW reference uses UNSW; other rows use ToN. Shared controls are not independent repeats. Three-seed groups cannot meet the three-other-peer eligibility rule.']
    lines += [r'\section{Primary-point-preserving auxiliary ablation}',r'\begin{center}\footnotesize',
        r'\begin{tabular}{lllrrr}\toprule Dataset & Base & Check & Nonempty coverage & Overall risk & Unsafe/additional\\\midrule']
    for dataset,label in [('new100k','UNSW'),('ton100k','ToN')]:
        for base in ('grid','histogram'):
            for rule in ('tvae','copula','both','calibrated'):
                path=f'metrics/fresh/cpu_{dataset}/{base}_{rule}/nonempty'
                lines.append(label+' & '+base+' & '+rule+' & '+val(e,path+'/numeric_coverage')+' & '+val(e,path+'/numeric_risk')+' & '+val(e,path+'/model_added_unsafe','int')+'/'+val(e,path+'/model_added_answers','int')+r' \\')
    lines += [r'\bottomrule\end{tabular}\end{center}',r'\section{Retained representations}',
        'Original and refined candidate families are separately prespecified. Refined candidates exceed 64/128KiB, while the original histogram fits 64KiB. Selecting a finer grid can displace histograms and reduce coverage; this is not an optimal or monotone allocation curve.',
        r'\begin{center}\footnotesize\begin{tabular}{lllrrr}\toprule Dataset & Workload & Representation & Bytes & Cov.(\%) & Errors\\\midrule']
    for dataset,label in [('new100k','UNSW'),('ton100k','ToN')]:
        for workload in ('aligned','fresh'):
            for key in ('original_grid','original_histogram','refined_256_grid','refined_256_histogram','refined_1024_grid','refined_1024_histogram'):
                path=f'budgets/{dataset}/{workload}/{key}';item=e['budgets'][dataset][workload][key]
                lines.append(label+' & '+workload+' & '+key.replace('_',' ')+ ' & '+val(e,path+'/bytes','int')+' & '+val(e,path+'/coverage')+' & '+val(e,path+'/serious_errors','int')+r' \\')
    lines += [r'\bottomrule\end{tabular}\end{center}',r'\section{Seed variability and descriptive uncertainty}',
        'Fresh-workload intervals use 2,000 parent-context bootstrap draws, conditional on each archive. Overlapping predicates limit inference; these are not deployment guarantees. Seed order: 42,43,44,48,49.',
        r'\begin{center}\footnotesize\begin{tabular}{llrrr}\toprule Dataset & Policy & Cov. interval (\%) & Risk interval (\%) & Additional unsafe/answers by seed\\\midrule']
    for dataset,label in [('new100k','UNSW'),('ton100k','ToN')]:
        for method in ('grid_both','grid_calibrated','histogram_both'):
            i=next(i for i,r in enumerate(e['stability']['rows']) if r['workload']=='fresh' and r['cohort']=='cpu_'+dataset and r['method']==method)
            path=f'stability/rows/{i}';r=e['stability']['rows'][i]
            cov='--'.join(val(e,path+f'/block_bootstrap/coverage_ci95/{j}') for j in (0,1))
            risk='--'.join(val(e,path+f'/block_bootstrap/risk_ci95/{j}') for j in (0,1))
            counts=', '.join(str(x['model_added_unsafe'])+'/'+str(x['model_added_answers']) for x in r['per_seed'])
            lines.append(label+' & '+method.replace('_',' ')+' & '+cov+' & '+risk+' & '+counts+r' \\')
    lines += [r'\bottomrule\end{tabular}\end{center}',r'\section{Sampling and checkpoint caveats}',
        'Eighteen sampling banks use nine checkpoints, two start seeds each, and five 20k-row batches. Consecutive seeds share four batches: these correlated perturbations do not increase independent sample size or narrow uncertainty. Independent resampling requires disjoint batch seeds.',
        'All three trajectory seeds have identical 50/100 best-so-far weights; seeds 42/43 remain unchanged through 400. Snapshots share a 400-epoch beta schedule and are not endpoints. On 128 encoded rows per seed at beta 0.01, removing the active argmax-based categorical penalty changes loss but not gradients; continuous-term gradient changes are nonzero. This diagnoses the pinned implementation, not all PrvTel models.',
        r'\end{document}']
    (PAPER/'supplement.tex').write_text('\n'.join(lines)+'\n')


def compile_pdf():
    RUN.mkdir(parents=True,exist_ok=True);env=dict(CPU_ENV,XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')
    for stem,filename in [('main','GuardTel Draft5.pdf'),('supplement','GuardTel Draft5 Supplement.pdf')]:
        with (RUN/(stem+'_compile.log')).open('w') as stream:
            subprocess.run(['/tmp/guard-paper-tex-20261203/tectonic','--keep-logs',stem+'.tex'],cwd=PAPER,env=env,stdout=stream,stderr=stream,check=True)
        shutil.copyfile(PAPER/(stem+'.pdf'),PAPER/filename)
        preview=RUN/'previews'/stem;preview.mkdir(parents=True,exist_ok=True)
        for old in preview.glob('page-*.png'):
            if re.fullmatch(r'page-\d+\.png',old.name):old.unlink()
        subprocess.run(['pdftoppm','-png','-r','105',str(PAPER/filename),str(preview/'page')],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        subprocess.run(['pdftotext','-layout',str(PAPER/filename),str(RUN/(stem+'_text.txt'))],check=True)
        subprocess.run(['pdftotext','-bbox-layout',str(PAPER/filename),str(RUN/(stem+'_geometry.html'))],check=True)


def package():
    files=['main.tex','supplement.tex','authors.tex','draft5_generation.json','figures/build_figures_v5.py']
    files += [str(p.relative_to(PAPER)) for p in (PAPER/'results').glob('draft5*') if p.is_file()]
    for stem in ('architecture_v5','coverage_v5','residual_v5','retention_v5'):
        files += ['figures/'+stem+'.'+suffix for suffix in ('pdf','svg')]
    with zipfile.ZipFile(PAPER/'GuardTel Draft5 Overleaf.zip','w',zipfile.ZIP_DEFLATED) as z:
        for name in sorted(set(files)):z.write(PAPER/name,name)
        z.writestr('README.txt','Set main.tex as the main file in Overleaf and use pdfLaTeX. Compile supplement.tex separately for complete cohort/budget tables. Edit authors.tex to update the shared author block. The ordered authors are Yejun Lee, Sunghyun Choo, Bilol Meliboev and Jungu Kang; all share first authorship. Shared affiliation, centered once below the names and individual emails: Department of Computer Science, Stony Brook University, NY, 11794, USA. Vector PDF figures have editable SVG copies. Rebuild locally with Python, NumPy and Matplotlib: python figures/build_figures_v5.py. Evidence and claims are fixed aggregate snapshots from completed experiments, not raw archives, weights, generated banks or scored question labels. External input dependencies are recorded by SHA256. The sampling perturbation banks overlap in four of five batch seeds and do not support independent-replicate inference. Venue page limits still need confirmation.\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--collect-only',action='store_true');parser.add_argument('--reuse-evidence',action='store_true');args=parser.parse_args()
    archive_previous();e=read(PAPER/'results/draft5_evidence.json') if args.reuse_evidence else collect()
    if not args.collect_only:
        subprocess.run([PYTHON,'-B',str(PAPER/'figures/build_figures_v5.py')],cwd=ROOT,env=CPU_ENV,check=True)
        render(e);compile_pdf();package()
