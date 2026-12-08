"""Build the updated IEEE paper from completed three-corpus aggregate evidence."""
import argparse
import copy
import importlib.util
import json
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_cic5_common import OUT,DEFS,PYTHON,ENV,FLAGS,read,write,sha,verify,now
from scripts.paper_cic5_eval_common import phase_dir

PAPER=ROOT/'paper';RUN=OUT/'paper_build';EXTRA_CLAIMS=[]


def value(e,path,kind='percent',digits=2):
    item=e
    for part in path.split('/'):item=item[int(part)] if isinstance(item,list) else item[part]
    rendered='--' if item is None else f'{100*item:.{digits}f}' if kind=='percent' else f'{item:.{digits}f}' if kind=='float' else str(item)
    EXTRA_CLAIMS.append(dict(pointer='/'+path,value=item,format=kind,digits=digits,rendered=rendered))
    return rendered


def collect(phase):
    folder=phase_dir(phase)
    if read(folder/'completed.json')['status']!='completed':raise RuntimeError('Requested CPU phase incomplete')
    old=read(PAPER/'results/draft5_evidence.json');verify(old['sources']);e=copy.deepcopy(old)
    e.update(version='GuardTel-Draft6',snapshot_utc=now(),sources=dict(old['sources']))
    def load(file):
        file=Path(file);file=file if file.is_absolute() else ROOT/file
        e['sources'][str(file.relative_to(ROOT))]=sha(file);return read(file)
    load(PAPER/'results/draft5_evidence.json')
    cfg=load(folder/'config/protocol.json');allrows=load(folder/'evaluation/summary.json')
    for cohort in cfg['cohorts']:
        for row in [r for r in allrows['rows'] if r['cohort']==cohort]:
            clean={k:v for k,v in row.items() if k not in ('cohort','dataset','seeds')}
            if cohort in old['metrics']['fresh'] and row['method'] in old['metrics']['fresh'][cohort]:
                if clean!=old['metrics']['fresh'][cohort][row['method']][row['stratum']]:
                    raise AssertionError('Existing two-corpus reference result changed')
            e['metrics']['fresh'].setdefault(cohort,{}).setdefault(row['method'],{})[row['stratum']]=clean
    closeout=ROOT/'docs/results/paper_cpu_closeout_2026-12-08_v1'
    sampling=load(closeout/'06_disjoint_sampling.json');strict=load(closeout/'07_error_sensitivity.json')
    resources=load(folder/'resources/results.json');sampling_summary=[]
    for cohort in sorted({r['cohort'] for r in sampling['rows']}):
        for method in ('primary_off','grid_both','histogram_both'):
            rows=[r for r in sampling['rows'] if r['cohort']==cohort and r['method']==method]
            n=sum(r['query_seed_pairs'] for r in rows);a=sum(r['numeric_answers'] for r in rows);bad=sum(r['serious_errors'] for r in rows)
            sampling_summary.append(dict(cohort=cohort,method=method,repeats=len(rows),queries=n,answers=a,unsafe=bad,
                coverage=a/n,risk=bad/a if a else None))
    ext=dict(phase=phase,trained_archives=3,cic_training_seeds=cfg['cohorts']['cpu_cic100k']['seeds'],
        cic_repeats=len(cfg['cohorts']['cpu_cic100k']['seeds']),resources=resources,
        sampling_disjoint=sampling,sampling_summary=sampling_summary,strict_cic=strict,
        retention={},large_storage={},scope=cfg['scope'],all_four_new_gpu_jobs_complete=phase=='final5seed')
    for dataset in ('new100k','ton100k','cic100k'):
        folderpath=ROOT/cfg['summaries'][dataset]['large_histogram'];size=sum(f.stat().st_size for f in folderpath.rglob('*') if f.is_file())
        ext['large_storage'][dataset]=dict(bytes=size,kib=size/1024)
        if dataset!='cic100k':
            ext['retention'][dataset]=[dict(name=k,bytes=e['budgets'][dataset]['fresh'][k]['bytes'],coverage=e['budgets'][dataset]['fresh'][k]['coverage'])
                for k in ('original_histogram','refined_256_histogram','refined_1024_histogram')]
        else:
            rich=load(closeout/'04_cic_richer_synopses.json')
            original=e['metrics']['fresh']['cpu_cic100k']['histogram_summary']['nonempty']
            ext['retention'][dataset]=[dict(name='original_histogram',bytes=49850,coverage=original['numeric_coverage'])]
            for key in ('262144_histogram','1048576_histogram'):
                item=next(r for r in rich['rows'] if r['candidate']==key)
                ext['retention'][dataset].append(dict(name=key,bytes=item['bytes'],coverage=item['numeric_coverage']))
    # Reuse the nine completed original CIC fidelity results; score only six new banks.
    fidelity=load(closeout/'05_cic_official_fidelity.json')['rows'];fidelity=copy.deepcopy(fidelity)
    spec=cfg['cohorts']['cpu_cic100k'];new_rows=[]
    if phase=='final5seed':
        from scripts.paper_baselines import source
        from scripts.paper_followup_analysis import fidelity as score
        import numpy as np
        raw=source(spec)
        for seed in (48,49):
            for kind,name in spec['banks'][str(seed)].items():
                file=OUT/f'paper_inputs/fidelity_{kind}_{seed}.json'
                if not file.exists():write(file,score(np.load(ROOT/name,allow_pickle=False)['values'],raw,kind,seed),exclusive=True)
                result=load(file)
                new_rows.append(dict(training_or_sampling_seed=str(seed),kind=kind,bank_sha256=sha(ROOT/name),metrics=result))
    fidelity+=new_rows
    e['fidelity']['cpu_cic100k']={}
    for kind in ('native','tvae','copula'):
        rows=[r['metrics'] for r in fidelity if r['kind']==kind]
        e['fidelity']['cpu_cic100k'][kind]=dict(repeats=len(rows),
            mean_ks=statistics.mean(v['Max-quantile-difference'] for r in rows for v in r['upstream_ks'].values()),
            mean_cdf=statistics.mean(v['mean_quantile_error'] for r in rows for v in r['upstream_mean_cdf_distance'].values()))
    e['unique_fidelity_banks']=old['unique_fidelity_banks']+len(fidelity)
    ext['cic_fidelity']=fidelity;e['extensions']=ext
    e['third']['original_snapshot_trained_models_evaluated']=False
    e['third']['trained_models_evaluated']=True
    e['third']['current_model_scope']='Matched-recipe trained-model extension; original synopsis counts preserved as historical construction evidence.'
    return e


def replace_float(text,label,replacement,kind='table'):
    token=r'\label{'+label+'}'
    if text.count(token)!=1:raise ValueError('Expected one float label '+label)
    middle=text.index(token);start=text.rfind('\\begin{'+kind,0,middle)
    closing='\\end{'+kind+('*' if text[start:].startswith('\\begin{'+kind+'*}') else '')+'}'
    end=text.index(closing,middle)+len(closing)
    return text[:start]+replacement+text[end:]


def prepare_template(e):
    text=(PAPER/'draft5_template.tex').read_text()
    text=text.replace(r'\IEEEoverridecommandlockouts',r'\IEEEoverridecommandlockouts'+'\n'+r'\setlength{\textfloatsep}{8pt}\setlength{\dbltextfloatsep}{8pt}\setlength{\floatsep}{7pt}',1)
    abstract=r'''\begin{abstract}
Synthetic flow records permit retrospective network-statistics queries without
online access to original rows, but plausible estimates can be seriously wrong.
GuardTel separates answers certified by retained bounds, empirical model
estimates, certified emptiness, and abstention. We evaluate conditional counts,
byte sums, quantiles, and joint-bin frequencies on three100k-record archives,
using an eight-field, non-private adaptation of PrvTel, independent generators,
and compact synopses. On ToN-IoT, fixed-primary grid-first verification reduces
serious-error risk among shown numbers from @@T_RAW_RISK@@\% to
@@T_GBOTH_RISK@@\%, while coverage falls from @@T_RAW_COV@@\% to
@@T_GBOTH_COV@@\%. Stronger public-grid histograms answer
@@U_REF1024_COV@@\%, @@T_REF1024_COV@@\%, and @@6_C_LARGE_COV@@\% of
nonempty UNSW, ToN, and CIC requests at @@U_REF1024_KIB@@,
@@T_REF1024_KIB@@, and @@6_C_LARGE_KIB@@KiB, without observed serious
errors under the configured tolerance. We isolate model additions beyond those
synopses, repeat sampling with disjoint random seeds, and measure serving costs.
The evidence supports explicit certificates and strong retention baselines;
it does not establish universal model necessity, privacy, or a finite-sample
risk guarantee for empirical gates.
\end{abstract}'''
    a=text.index(r'\begin{abstract}');b=text.index(r'\end{abstract}',a)+len(r'\end{abstract}');text=text[:a]+abstract+text[b:]
    text=text.replace('on two100k-record archives','on three100k-record archives')
    # The original paragraph is retained except for its obsolete third-source scope.
    text=text.replace('The completed extension adds an independently acquired 100k-row sample of\nNF-CSE-CIC-IDS2018-v2~\\cite{cicdata} for synopsis-only validation. No generator\nis trained or evaluated on that third source.',
        'We also use a 100k-row NF-CSE-CIC-IDS2018-v2 sample~\\cite{cicdata}. Its original synopsis-only check is extended with @@6_C_REPEATS@@ PrvTel/TVAE training seeds and matched Copula sampling repeats. These additional model runs follow earlier exploration of the same archive; they are not an unseen-data test.')
    text=text.replace('Third/B','CIC/B').replace('Calibration requests & 6,120 & 1,890 & --','Calibration requests & 6,120 & 1,890 & 1,890')
    text=text.replace('Calibration/evaluation contexts & 41/11 & 35/16 & --/16','Calibration/evaluation contexts & 41/11 & 35/16 & 35/16')
    text=text.replace('Nonempty requests, third source','Nonempty requests, CIC')
    text=text.replace('Reference PrvTel and TVAE models have five training seeds (42,43,44,48,49) per\narchive, with 200 and 300 training epochs; Copula has five sampling repeats.',
        'UNSW and ToN reference PrvTel/TVAE models have five training seeds (42,43,44,48,49); CIC has @@6_C_REPEATS@@. Budgets remain 200/300 epochs. Copula uses one deterministic fit per archive and matched generation repeats, not independent training fits.')
    text=text.replace('The 18 registered configurations include shared controls and checkpoints,','The18 earlier configurations and the added CIC reference include shared controls and checkpoints,')
    text=text.replace('We integrate all available generator banks','We evaluate the registered reference and GPU-portfolio banks')
    text=text.replace('Simple variability and cross-seed gates retain substantial errors.',
        'Simple variability and cross-seed gates do not uniformly eliminate errors.')
    text=text.replace('third-source synopsis validation.','three-corpus empirical evaluation.')
    text=text.replace('No refined candidate fits 64 or 128KiB; the original family already does.',
        'For UNSW and ToN, no refined candidate fits 64 or 128KiB; their original families already fit 64KiB.')
    text=text.replace('Predictions and input hashes are sealed before evaluation labels. A separate\nSQLite implementation checks masks, counts, sums, quantiles, and frequencies.',
        'Serving outputs and input hashes are sealed before offline scoring. The CIC extension and stronger-synopsis comparisons reuse previously examined questions and stored independent references; they are post-hoc, not new unseen labels. A separate SQLite implementation checks masks, counts, sums, quantiles, and frequencies.')
    text=text.replace('@@FIDELITY_ROWS@@','@@FIDELITY_ROWS@@\n@@6_CIC_FIDELITY_ROWS@@')
    # Updated main table shows the three current reference cohorts.
    performance=r'''\begin{table*}[t]\centering\footnotesize
\caption{Public-broad workload on nonempty requests: numeric coverage (C) and serious-error risk among shown numbers (R), both in percent. Same primary samples within each corpus/policy comparison.}
\label{tab:performance}
\begin{tabular}{lrrrrrr}\toprule & \multicolumn{2}{c}{UNSW} & \multicolumn{2}{c}{ToN} & \multicolumn{2}{c}{CIC}\\
Method & C & R & C & R & C & R\\\midrule
@@6_PERFORMANCE_ROWS@@
\bottomrule\end{tabular}\end{table*}'''
    text=replace_float(text,'tab:performance',performance)
    text=replace_float(text,'fig:coverage',r'''\begin{figure*}[t]\centering\setlength{\abovecaptionskip}{3pt}
\includegraphics[width=\textwidth]{figures/coverage_v6.pdf}
\caption{UNSW/ToN:684 nonempty requests each; CIC:774. UNSW/ToN use five training/sampling repeats and CIC uses @@6_C_REPEATS@@. Red portions divide serious errors by all nonempty requests; Table~\ref{tab:performance} instead divides by shown numbers.}
\label{fig:coverage}\end{figure*}''',kind='figure')
    text=replace_float(text,'fig:residual',r'''\begin{figure*}[t]\centering\setlength{\abovecaptionskip}{3pt}
\includegraphics[width=\textwidth]{figures/residual_v6.pdf}
\caption{Residual-model risk after progressively stronger synopses. Labels are unsafe/additional model counts pooled over repeats, not independent Bernoulli trials. ``0 added'' has undefined residual risk. Every accepted model point is unchanged.}
\label{fig:residual}\end{figure*}''',kind='figure')
    text=replace_float(text,'fig:retention',r'''\begin{figure}[t]\centering\setlength{\abovecaptionskip}{3pt}
\includegraphics[width=\columnwidth]{figures/retention_v6.pdf}
\caption{Certificate coverage against actual histogram bytes for the original and selected256KiB/1MiB-cap representations. Lines connect fixed candidates; they are not optimal-allocation or monotonicity guarantees. All shown certificate outputs meet the primary error budget.}
\label{fig:retention}\end{figure}''',kind='figure')
    text=text.replace('summaries change the comparison and expose unreliable residual model answers.','summaries change the comparison and expose unreliable or very small residual model contributions.')
    marker='\n\\subsection{Additional generators and training diagnostics}'
    added=r'''
With the larger histograms held fixed, both-check model additions are
@@6_U_LARGE_BAD@@/@@6_U_LARGE_ADD@@ (unsafe/additional) on UNSW,
@@6_T_LARGE_BAD@@/@@6_T_LARGE_ADD@@ on ToN, and
@@6_C_LARGE_BAD@@/@@6_C_LARGE_ADD@@ on CIC. Their overall coverage becomes
@@6_U_LARGE_BOTH_COV@@\%, @@6_T_LARGE_BOTH_COV@@\%, and
@@6_C_LARGE_BOTH_COV@@\%. Separately recalibrated large-synopsis rules add
@@6_U_LCAL_ADD@@, @@6_T_LCAL_ADD@@, and @@6_C_LCAL_ADD@@ model numbers.
These direct strong-baseline comparisons limit the additional-model claim;
they do not show a universal ordering for other queries or generator uses.
'''
    text=text.replace(marker,'\n'+added+marker,1)
    # Portfolio details remain completely available in the supplement.
    text=replace_float(text,'tab:portfolio','')
    text=text.replace('Table~\\ref{tab:portfolio} reports fresh ToN results from the completed GPU\nportfolio under the same CPU serving policies.',
        'The supplement reports the full completed ToN GPU portfolio under the same CPU serving policies.')
    text=text.replace('Eighteen CPU-generated perturbation banks reuse four of five batch RNG seeds\nbetween each pair. They are correlated, not independent repeats, and do not\nnarrow uncertainty. The supplement records this limitation.',
        'The earlier18 perturbation banks shared four of five batch seeds per pair; their correlation is preserved and disclosed. A separate closeout adds24 banks from12 fixed checkpoints with120 disjoint batch RNG seeds. Auxiliary tables, peers, and calibration stay fixed. These are sampling diagnostics, not new training runs, independent networks, or grounds to enlarge inferential sample size.')
    start=text.index(r'\subsection{Third-source validation and serving costs}')
    end=text.index(r'\section{Limitations and Reproducibility}',start)
    replacement=r'''\subsection{CIC model extension, strict criteria, and serving costs}
The CIC comparison uses the same100k archive, public-broad predicates,
fixed200/300-epoch recipes and original error contract. It is an exploratory
extension, not a blind generalization claim. Its PrvTel coverage/risk is
@@6_C_RAW_COV@@/@@6_C_RAW_RISK@@\%; grid-first both-check verification gives
@@6_C_GRID_COV@@/@@6_C_GRID_RISK@@\%. Extending to five seeds restores
eligibility for the unchanged three-other-peer gate; eligibility is not accuracy.

The original CIC histogram certifies @@THIRD_HIST_N@@/@@THIRD_N@@ requests,
whereas the @@6_C_LARGE_KIB@@KiB histogram certifies @@6_C_LARGE_COV@@\%.
With $\rho=0.1$ and floors1,1,024 bytes,1,and0.0001, its certificate coverage is
@@6_C_STRICT_COV@@\%, with zero observed serious errors. This recertification
uses retained intervals; empirical model cutoffs are not retrospectively tuned.

Table~\ref{tab:cost} reports new measurements:45 fresh GNU-time Python children,
all864 evaluation questions per corpus, fixed seed42 and three repeats. Before
reusing early measurements after the seed extension, every measured path's
points and statuses are checked against the final sealed decisions. The
policy-specific both-check path needs one primary table and two auxiliary
tables; peer disagreement is not part of this measured variant. Initial load,
first-query and warm measurements are retained in the artifacts. OS caches are
not flushed, and shared CPU/GPU load prevents isolated latency guarantees.

@@6_COST_TABLE@@

Independent SQLite masks/aggregates and sorted-quantile references check the
sealed answers. Source hashes, retained bounds, protected files, corruption
rejection and earlier certificate/property/replay checks remain part of the
audit. These are engineering checks, not formal verification or privacy proofs.

'''
    text=text[:start]+replacement+text[end:]
    text=text.replace('Two trained-model archives and a third synopsis-only source do not establish\noperational generalization.',
        'Three explored archives and repeated model seeds do not establish operational generalization. The CIC model extension followed earlier archive/query analysis; its extra seeds do not create a new holdout.')
    text=text.replace('The primary tolerance is permissive;','The earlier two-corpus bootstrap is conditional on those archives, not a new independent-network confidence claim. The primary tolerance is permissive;')
    # Keep citations and method mathematics intact; fill only new aggregate pointers.
    tokens={}
    def m(dataset,method,field):
        return value(e,f'metrics/fresh/cpu_{dataset}/{method}/nonempty/{field}',
            'int' if field in ('model_added_answers','model_added_unsafe') else 'percent')
    tokens['6_C_REPEATS']=value(e,'extensions/cic_repeats','int')
    tokens['6_C_LARGE_KIB']=value(e,'extensions/large_storage/cic100k/kib','float',1)
    tokens['6_C_LARGE_COV']=m('cic100k','large_histogram_summary','numeric_coverage')
    tokens['6_C_RAW_COV']=m('cic100k','primary_off','numeric_coverage');tokens['6_C_RAW_RISK']=m('cic100k','primary_off','numeric_risk')
    tokens['6_C_GRID_COV']=m('cic100k','grid_both','numeric_coverage');tokens['6_C_GRID_RISK']=m('cic100k','grid_both','numeric_risk')
    strict_index=next(i for i,r in enumerate(e['extensions']['strict_cic']['recertified_synopses']) if r['setting']=='strict_10pct' and r['candidate']=='1048576_histogram')
    tokens['6_C_STRICT_COV']=value(e,f'extensions/strict_cic/recertified_synopses/{strict_index}/numeric_coverage')
    for dataset,tag in [('new100k','U'),('ton100k','T'),('cic100k','C')]:
        tokens['6_'+tag+'_LARGE_BAD']=m(dataset,'large_histogram_both','model_added_unsafe')
        tokens['6_'+tag+'_LARGE_ADD']=m(dataset,'large_histogram_both','model_added_answers')
        tokens['6_'+tag+'_LARGE_BOTH_COV']=m(dataset,'large_histogram_both','numeric_coverage')
        tokens['6_'+tag+'_LCAL_ADD']=m(dataset,'large_histogram_calibrated','model_added_answers')
    methods=[('primary_off','PrvTel only'),('tvae_off','TVAE only'),('copula_off','Copula only'),('simple_gate','Simple gate'),
        ('cross_seed_gate','Cross-seed gate'),('grid_summary','Grid certificate'),('grid_both','Grid + both checks'),
        ('histogram_summary','Small histogram'),('large_histogram_summary','Large histogram'),
        ('large_histogram_both','Large hist. + both'),('large_histogram_calibrated','Large hist. + calibrated')]
    rows=[]
    for method,label in methods:
        rows.append(label+' & '+' & '.join(m(d,method,f) for d in ('new100k','ton100k','cic100k') for f in ('numeric_coverage','numeric_risk'))+r' \\')
    tokens['6_PERFORMANCE_ROWS']='\n'.join(rows)
    tokens['6_CIC_FIDELITY_ROWS']='\n'.join('CIC, '+label+' & '+value(e,f'fidelity/cpu_cic100k/{kind}/repeats','int')+
        ' & '+value(e,f'fidelity/cpu_cic100k/{kind}/mean_ks','float',3)+' & '+value(e,f'fidelity/cpu_cic100k/{kind}/mean_cdf','float',3)+r' \\'
        for kind,label in [('native','PrvTel'),('tvae','TVAE'),('copula','Copula')])
    costs=[]
    for dataset,label in [('new100k','UNSW'),('ton100k','ToN'),('cic100k','CIC')]:
        for variant,method_label in [('primary_off','PrvTel'),('large_histogram_summary','Large hist.'),('large_histogram_both','Large + checks')]:
            i=next(i for i,r in enumerate(e['extensions']['resources']['aggregate']) if r['cohort']=='cpu_'+dataset and r['variant']==variant)
            path=f'extensions/resources/aggregate/{i}'
            retained=e['extensions']['resources']['aggregate'][i]['retained_bytes']/1024
            costs.append(label+', '+method_label+' & '+f'{retained:.1f}'+' & '+value(e,path+'/median_warm_p95_ms','float',3)+' & '+value(e,path+'/median_peak_rss_mib','float',1)+r' \\')
    tokens['6_COST_TABLE']=r'''\begin{table}[t]\centering\footnotesize
\caption{New seed42 serving measurements under shared-host load. Retained KiB excludes code/configuration and generator weights; peak RSS includes libraries and decoded data.}
\label{tab:cost}\begin{tabular}{lrrr}\toprule Dataset, method & KiB & p95 ms & RSS MiB\\\midrule
'''+ '\n'.join(costs)+r'\bottomrule\end{tabular}\end{table}'
    for key,rendered in tokens.items():text=text.replace('@@'+key+'@@',rendered)
    for a,b in [('three100k','three 100k'),('same100k','same 100k'),('fixed200/300','fixed 200/300'),
        ('The18','The 18'),('larger histograms','larger histograms'),('earlier18','earlier 18'),('adds24','adds 24'),
        ('from12','from 12'),('with120','with 120'),('measurements:45','measurements: 45'),('all864','all 864'),
        ('seed42','seed 42'),('fixed200','fixed 200'),('floors1,1,024 bytes,1,and0.0001','floors 1, 1,024 bytes, 1, and 0.0001'),
        ('selected256KiB','selected 256KiB'),('UNSW/ToN:684','UNSW/ToN: 684'),('CIC:774','CIC: 774')]:text=text.replace(a,b)
    if 'No generator\nis trained' in text or 'third synopsis-only source' in text:raise AssertionError('Obsolete third-source scope remained')
    return text


def extra_supplement(e):
    lines=[r'\section{Updated three-corpus policies and strong-synopsis residuals}',
        'The added CIC study is exploratory on previously examined data/questions. PrvTel and TVAE use '+value(e,'extensions/cic_repeats','int')+
        ' CIC training seeds; Copula retains one fit with matched sampling repeats. Earlier portfolio tables below still report all 18 registered configurations.',
        r'\begin{center}\footnotesize\begin{tabular}{llrrrrr}\toprule Dataset & Policy & Coverage & Overall risk & Added & Unsafe added & Added risk\\\midrule']
    for dataset,label in [('new100k','UNSW'),('ton100k','ToN'),('cic100k','CIC')]:
        for method in ('primary_off','tvae_off','copula_off','simple_gate','cross_seed_gate','grid_summary','grid_both','grid_calibrated',
                'histogram_summary','histogram_both','histogram_calibrated','large_histogram_summary','large_histogram_both','large_histogram_calibrated'):
            path=f'metrics/fresh/cpu_{dataset}/{method}/nonempty'
            fields=[value(e,path+'/'+key,'int' if key in ('model_added_answers','model_added_unsafe') else 'percent')
                for key in ('numeric_coverage','numeric_risk','model_added_answers','model_added_unsafe','model_added_risk')]
            lines.append(label+' & '+method.replace('_',' ')+ ' & '+' & '.join(fields)+r' \\')
    lines += [r'\bottomrule\end{tabular}\end{center}',
        'Coverage and risk are percentages on nonempty questions. Zero additions have undefined additional risk. Certified summary answers and empirical additions use separate points; each accepted empirical point equals its fixed primary-model estimate.',
        r'\section{New serving-resource measurements}',
        'All 45 fresh GNU-time children execute all 864 evaluation questions. Three repetitions per corpus/method use fixed seed 42. Conditional on the shared host, report the median within-run p95; OS caches are not flushed. Code, configuration, query payloads and optional generator weights are excluded from retained bytes. Whole-process RSS includes Python/libraries and decoded arrays. The calibrated path eagerly loads its auxiliary tables; an all-abstaining empirical branch could avoid that cost. These are measured implementation costs, not intrinsic overhead bounds.',
        r'\begin{center}\footnotesize\begin{tabular}{llrrrr}\toprule Dataset & Path & KiB & Init. ms & p95 ms & RSS MiB\\\midrule']
    labels={'primary_off':'PrvTel table','histogram_summary':'Small histogram','large_histogram_summary':'Large histogram',
        'large_histogram_both':'Large histogram + both','large_histogram_calibrated':'Large histogram + calibrated'}
    for i,item in enumerate(e['extensions']['resources']['aggregate']):
        path=f'extensions/resources/aggregate/{i}';dataset={'cpu_new100k':'UNSW','cpu_ton100k':'ToN','cpu_cic100k':'CIC'}[item['cohort']]
        lines.append(dataset+' & '+labels[item['variant']]+' & '+f"{item['retained_bytes']/1024:.1f}"+' & '+
            value(e,path+'/median_initialization_ms','float',2)+' & '+value(e,path+'/median_warm_p95_ms','float',3)+' & '+value(e,path+'/median_peak_rss_mib','float',1)+r' \\')
    lines += [r'\bottomrule\end{tabular}\end{center}',r'\section{Disjoint sampling diagnostic}',
        'The 24 new banks use 120 non-overlapping batch RNG seeds on 12 fixed checkpoints: three training seeds for each listed family, two sample repeats per checkpoint, five 20k-row batches per bank. The original CIC 42/43/44 checkpoints are included; its newly added 48/49 models are not part of this diagnostic. Auxiliary tables, other peers and calibrated rules remain fixed. Pooled results below do not create independent training runs, networks, or binomial trials.',
        r'\begin{center}\footnotesize\begin{tabular}{llrrr}\toprule Fixed checkpoints & Policy & Repeats & Coverage & Risk\\\midrule']
    cohort_labels={'cpu_ton100k':'ToN reference','local_hidden256':'ToN hidden256','remote_reg0':'ToN coefficient0','cpu_cic100k':'CIC original3'}
    for i,row in enumerate(e['extensions']['sampling_summary']):
        path=f'extensions/sampling_summary/{i}'
        lines.append(cohort_labels[row['cohort']]+' & '+row['method'].replace('_',' ')+' & '+value(e,path+'/repeats','int')+' & '+value(e,path+'/coverage')+' & '+value(e,path+'/risk')+r' \\')
    lines += [r'\bottomrule\end{tabular}\end{center}',r'\section{Strict CIC synopsis contract}',
        'The stricter contract simultaneously changes relative tolerance to 10 percent and absolute floors to 1 count, 1,024 bytes, 1 native quantile unit, and 0.0001 frequency. The retained-only certificate is recomputed; empirical gates are not retuned on evaluation outcomes. The 481.3KiB histogram answers 82.17 percent with no observed serious error on this previously examined workload. This is not exact equality or a deployment guarantee.']
    return '\n'.join(lines)+'\n'


def render(e,stage):
    EXTRA_CLAIMS.clear();stage.mkdir(parents=True,exist_ok=True);(stage/'results').mkdir(exist_ok=True);(stage/'figures').mkdir(exist_ok=True)
    write(stage/'results/draft6_evidence.json',e)
    shutil.copyfile(stage/'results/draft6_evidence.json',stage/'results/draft5_evidence.json')
    shutil.copyfile(PAPER/'authors.tex',stage/'authors.tex')
    template=prepare_template(e);(stage/'draft6_template.tex').write_text(template);(stage/'draft5_template.tex').write_text(template)
    source=ROOT/'scripts/paper_write_draft5.py';b=type(sys)('_draft6_legacy_renderer');b.__file__=str(source)
    exec(compile(source.read_text(),str(source),'exec'),b.__dict__)
    b.PAPER=stage;b.RUN=stage;b.archive_previous=lambda:None
    b.render(e)
    supp=(stage/'supplement.tex').read_text();extra=extra_supplement(e)
    supp=supp.replace('Refined candidates exceed 64/128KiB,','For the earlier UNSW/ToN families, refined candidates exceed 64/128KiB,')
    anchor=r'\section{Fresh public-broad stress workload}'
    if supp.count(anchor)!=1:raise AssertionError('Supplement insertion anchor changed')
    supp=supp.replace(anchor,extra+anchor,1)
    (stage/'supplement.tex').write_text(supp)
    write(stage/'results/draft6_claims.json',dict(source='results/draft6_evidence.json',source_sha256=sha(stage/'results/draft6_evidence.json'),
        claims=b.CLAIMS+EXTRA_CLAIMS,note='Values resolve into the bundled aggregate evidence; repeated predicates/seeds are not independent trials.',**FLAGS))
    write(stage/'draft6_generation.json',dict(main_tex_sha256=sha(stage/'main.tex'),supplement_tex_sha256=sha(stage/'supplement.tex'),
        authors_tex_sha256=sha(stage/'authors.tex'),evidence_sha256=sha(stage/'results/draft6_evidence.json'),
        builder_sha256=sha(Path(__file__)),old_renderer_sha256=sha(source),phase=e['extensions']['phase'],utc=now(),**FLAGS))
    for name in ('build_figures_v5.py','build_figures_v6.py'):shutil.copyfile(PAPER/'figures'/name,stage/'figures'/name)
    subprocess.run([PYTHON,'-B','figures/build_figures_v6.py'],cwd=stage,env=ENV,check=True)


def compile_pdfs(stage):
    env=dict(ENV,XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')
    for stem in ('main','supplement'):
        with (stage/(stem+'_compile.log')).open('w') as log:
            subprocess.run(['/tmp/guard-paper-tex-20261203/tectonic','--keep-logs',stem+'.tex'],cwd=stage,env=env,stdout=log,stderr=log,check=True)
        subprocess.run(['pdftotext','-layout',str(stage/(stem+'.pdf')),str(stage/(stem+'_text.txt'))],check=True)
        subprocess.run(['pdftotext','-bbox-layout',str(stage/(stem+'.pdf')),str(stage/(stem+'_geometry.html'))],check=True)
        preview=stage/'previews'/stem;preview.mkdir(parents=True,exist_ok=True)
        subprocess.run(['pdftoppm','-png','-r','105',str(stage/(stem+'.pdf')),str(preview/'page')],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)


def package(stage):
    names=['main.tex','supplement.tex','authors.tex','draft6_template.tex','draft6_generation.json',
        'figures/build_figures_v5.py','figures/build_figures_v6.py']
    names += [str(f.relative_to(stage)) for f in (stage/'results').glob('draft6*') if f.is_file()]
    for stem in ('architecture_v5','coverage_v6','residual_v6','retention_v6'):
        names += ['figures/'+stem+'.'+suffix for suffix in ('pdf','svg')]
    with zipfile.ZipFile(stage/'GuardTel Draft6 Overleaf.zip','w',zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(set(names)):archive.write(stage/name,name)
        archive.writestr('README.txt','Set main.tex as main in Overleaf and use pdfLaTeX; compile supplement.tex separately. Edit authors.tex for the shared author block. Figures can be regenerated with Python, NumPy and Matplotlib: python figures/build_figures_v6.py. The v5 helper supplies the unchanged architecture and geometry checks. All data are aggregate evidence; raw archives, weights, generated banks and scored per-question labels are separate dependencies. This is an eight-field non-private PrvTel adaptation, not the full official numerical benchmark or a DP claim. All repeated-seed/overlapping-predicate/sampling limitations remain in the paper. Venue-specific page limits are not confirmed.\n')


def publish(stage):
    prior=read(PAPER/'draft5_generation.json')
    if (PAPER/'draft6_generation.json').exists():raise RuntimeError('Preserve existing Draft6; choose a new revision')
    if sha(PAPER/'main.tex')!=prior['main_tex_sha256'] or sha(PAPER/'supplement.tex')!=prior['supplement_tex_sha256']:
        raise RuntimeError('Human manuscript edits preserved; merge before replacing main sources')
    archive=PAPER/'archive/draft5_before_draft6_2026-12-08'
    archive.mkdir(parents=True,exist_ok=False)
    for name in ('main.tex','supplement.tex','authors.tex','draft5_template.tex','draft5_generation.json',
        'GuardTel Draft5.pdf','GuardTel Draft5 Supplement.pdf','GuardTel Draft5 Overleaf.zip'):
        shutil.copyfile(PAPER/name,archive/name)
    for folder,pattern in [('results','draft5*'),('figures','*_v5.*')]:
        destination=archive/folder;destination.mkdir(exist_ok=True)
        for source in (PAPER/folder).glob(pattern):shutil.copyfile(source,destination/source.name)
    for name in ('main.tex','supplement.tex','draft6_template.tex','draft6_generation.json'):
        shutil.copyfile(stage/name,PAPER/name)
    for file in (stage/'results').glob('draft6*'):shutil.copyfile(file,PAPER/'results'/file.name)
    for stem in ('architecture_v5','coverage_v6','residual_v6','retention_v6'):
        for suffix in ('pdf','svg','png'):shutil.copyfile(stage/'figures'/(stem+'.'+suffix),PAPER/'figures'/(stem+'.'+suffix))
    shutil.copyfile(stage/'main.pdf',PAPER/'GuardTel Draft6.pdf')
    shutil.copyfile(stage/'supplement.pdf',PAPER/'GuardTel Draft6 Supplement.pdf')
    shutil.copyfile(stage/'GuardTel Draft6 Overleaf.zip',PAPER/'GuardTel Draft6 Overleaf.zip')
    readme=ROOT/'README.md';text=readme.read_text()
    heading='## Current manuscript — Draft6, December 8, 2026\n\n'
    note=heading+'[Draft6 PDF](paper/GuardTel%20Draft6.pdf), [supplement](paper/GuardTel%20Draft6%20Supplement.pdf), and [Overleaf ZIP](paper/GuardTel%20Draft6%20Overleaf.zip) include the completed five-seed CIC extension, strong-synopsis residual comparisons on all three corpora, 45 fresh-process resource measurements and the disjoint sampling diagnostic. [Validation](paper/results/draft6_validation.json) checks source hashes, numeric pointers, compact figure geometry, author layout and an isolated source rebuild. Draft5 is preserved in `paper/archive/draft5_before_draft6_2026-12-08/`. These are exploratory, non-private eight-field experiments, not a full official PrvTel or DP numerical reproduction.\n\n'
    if heading not in text:
        anchor='## Completed third-source experiments — December 8, 2026\n'
        if anchor in text:text=text.replace(anchor,note+anchor,1)
        else:text=text.replace('# GuardTel\n\n','# GuardTel\n\n'+note,1)
        readme.write_text(text)
    runbook=ROOT/'docs/reports/12_AGENT_RUNBOOK.md';text=runbook.read_text();anchor='## 3. 현재 상태와 다음 작업 (갱신 대상)\n\n'
    entry='최신 Draft6 및5seed 확장 완료(2026-12-08): 사용자 요청 CPU1·2·3과 TITAN PrvTel/TVAE seed48·49 네 학습을 별도 `paper_cic_five_seed_2026-12-08_v2`에서 실행했다. 기존 Main 전역 제한은 변경하지 않고 승인된 GuardTel4개·소유자전체6개·GPU여유2GiB 범위를 공용레지스트리에 예약했다. 모든 기존 동결소스와193보호파일을 보존했다. 세 corpus의 큰histogram 이후 모델추가기여·개별residual보정·기존5seed/CIC추가5seed를 평가하고,864질의×3반복×5경로×3자료의45개 독립GNU-time 자식에서 답변fingerprint/실제RSS/지연시간을 확인했다. 기존3seed로 측정한 seed42 경로는 최종5seed의점·상태동일성을확인한경우에만재사용한다.\n\n새 `paper/GuardTel Draft6.pdf`, `GuardTel Draft6 Supplement.pdf`, `GuardTel Draft6 Overleaf.zip` 및수치/그림/소스재생성검산을 만들었다. 공통소속·이메일·저자순서·공동제1저자를유지하고Draft5는 `paper/archive/draft5_before_draft6_2026-12-08`에보존했다. 최신빌더는 `scripts/paper_write_draft6.py`,검산기는 `scripts/verify_paper_draft6.py`다. 새5seed가새질문/독립네트워크검증이되는것은아니며,강한요약뒤의모델기여와한계를모두보고한다. 현재요청에는새commit/push가없다. 아래는이전이력이다.\n\n'
    if '최신 Draft6 및5seed 확장 완료' not in text:runbook.write_text(text.replace(anchor,anchor+entry,1))


def run(phase,preview):
    stage=OUT/('paper_preview' if preview else 'paper_build')
    if (stage/'draft6_generation.json').exists():raise RuntimeError('Preserve previous build directory')
    e=collect(phase);render(e,stage);compile_pdfs(stage);package(stage)
    from scripts.verify_paper_draft6 import validate
    validate(stage,replay=True)
    package(stage)
    if not preview:publish(stage)
    write(stage/'delivered_artifacts.json',dict(status='preview' if preview else 'published',phase=phase,
        files={name:sha(stage/name) for name in ('main.pdf','supplement.pdf','GuardTel Draft6 Overleaf.zip')},utc=now(),**FLAGS),exclusive=True)
    print(dict(status='preview_ready' if preview else 'published',directory=str(stage),phase=phase))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--preview',action='store_true');parser.add_argument('--phase',choices=['previous3seed','final5seed'],default='final5seed');a=parser.parse_args()
    if not a.preview and a.phase!='final5seed':raise ValueError('Official Draft6 requires completed5seed phase')
    run(a.phase,a.preview)
