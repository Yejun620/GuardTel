"""Add verified ToN generator and calibration-size results, preserving earlier drafts."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import zipfile
from scripts.paper_common import ROOT,FLAGS,read,write,sha,now
PAPER=ROOT/'paper'
TON=ROOT/'runs/paper_ton_models_2026-12-04/conditional_recovered_v1'
CAL=ROOT/'runs/paper_calibration_expand_2026-12-05'


def pct(x):return '--' if x is None else f'{100*x:.2f}'


def run():
    if not (TON/'completed.json').exists() or not (CAL/'completed.json').exists():raise RuntimeError('Complete both audited CPU evaluations first')
    marker=PAPER/'draft3_generation.json'
    if marker.exists():
        if sha(PAPER/'main.tex')!=read(marker)['main_tex_sha256']:raise ValueError('Human manuscript edits preserved')
        source=(PAPER/'archive/draft2_2026-12-04/main.tex').read_text()
    else:
        if sha(PAPER/'main.tex')!=read(PAPER/'draft2_generation.json')['main_tex_sha256']:raise ValueError('Human Draft2 edits preserved')
        archive=PAPER/'archive/draft2_2026-12-04';archive.mkdir(parents=True,exist_ok=True)
        for name in ('main.tex','GuardTel Draft2.pdf','GuardTel Draft2 Overleaf.zip','draft2_generation.json','figures/conditional_frontier.pdf'):
            dest=archive/name;dest.parent.mkdir(parents=True,exist_ok=True)
            if not dest.exists():shutil.copyfile(PAPER/name,dest)
        source=(PAPER/'main.tex').read_text()
    ton=read(TON/'evaluation/summary.json');cal=read(CAL/'evaluation/summary.json')
    lines=[];residual=[];cal_lines=[]
    for key,label in [('new100k','UNSW'),('ton100k','ToN-IoT')]:
        cohort=ton['cohorts'][key];methods={r['method']:r for r in cohort['source_breakdown']}
        for name,short in [('grid_certified','Synopsis'),('grid_then_native_veto','+ PrvTel'),('grid_then_tvae_veto','+ TVAE')]:
            a=methods[name]['nonempty'];b=methods[name]['model_added']
            extra='--' if not b['numeric_answers'] else f"{b['unsafe_answers']}/{b['numeric_answers']}"
            lines.append(f"{label}, {short} & {pct(a['defined_numeric_coverage'])} & {pct(a['numeric_risk'])} & {extra}"+r' \\')
        rules=read(CAL/'calibration/rules.json')['cohorts'][key]
        available=[r['quantile']['residual_calibration_cases'] for r in rules.values()]
        cohort=cal['cohorts'][key];methods={r['method']:r for r in cohort['source_breakdown']}
        baseline=methods['grid_certified']['nonempty']
        cal_lines.append(f"{label}, synopsis & 0 & 0 & {pct(baseline['defined_numeric_coverage'])}"+r' \\')
        for method,budget in [('grid_then_calibrated_20','20'),('grid_then_calibrated_50','50'),('grid_then_calibrated','100')]:
            a=methods[method]['model_added'];n=methods[method]['nonempty']
            cal_lines.append(f"{label}, {budget}\\% & {a['numeric_answers']} & {a['unsafe_answers']} & {pct(n['defined_numeric_coverage'])}"+r' \\')
        residual.append(f"{label}: {min(available)}--{max(available)} residual quantile calibration candidates per seed at the full budget")
    abstract=r'''\begin{abstract}
When original network-flow records are unavailable to a query service, synthetic
records and compact statistical synopses can supply estimates. GuardTel separates
deterministic interval certificates, empirically screened model estimates,
certified-empty results, and abstention for conditional counts, sums, quantiles,
and joint-bin frequencies. We compare five PrvTel and five TVAE training seeds
with Gaussian Copula and synopsis baselines on two network datasets. On a new
fixed workload with 576 evaluation questions per dataset, synopsis certificates
answer 58.93\% of nonempty-subset requests on UNSW and 44.44\% on ToN-IoT,
with no observed serious errors at the configured tolerance. TVAE-primary
fallbacks increase coverage to 70.36\% and 54.13\%, but their model-only
additional answers have 12.24\% and 9.84\% serious-error risk. A separate
registered calibration-size experiment distinguishes additional calibration
evidence from changes to model weights or gate rules. These results support
evidence-aware answering and strong synopsis baselines, rather than universal
model necessity or guaranteed reliability from model agreement. All serving
answers are sealed before offline scoring. Our eight-field implementation is
non-private and is not a numerical reproduction of PrvTel's privacy benchmark.
\end{abstract}'''
    content=re.sub(r'\\begin\{abstract\}.*?\\end\{abstract\}',lambda m:abstract,source,flags=re.S)
    content=content.replace('Project Report---Draft 2','Project Report---Draft 3')
    content=content.replace('The\nindependent ToN-IoT experiment checks synopsis construction and certificates,\nnot cross-dataset generator generalization.',
        'The first ToN-IoT experiment checks certificates only. A subsequent\nregistered extension compares generators on both datasets using new questions.')
    content=content.replace('No ToN generator is trained in this CPU study.',
        'The first ToN study is synopsis-only. The subsequent extension trains\nfive ToN PrvTel and five ToN TVAE models with the same 200/300-epoch recipes.\nUNSW and ToN results in that extension use the same new public-literal query\nworkload, frozen before ToN training and scoring.')
    content=content.replace('On the disjoint archive this policy supplies 0 residual numbers, with 0 unsafe outputs; infeasible calibration cuts remain explicit.',
        'On the first conditional workload this policy supplies no residual numbers;\ninfeasible calibration cuts remain explicit. Later studies examine new queries\nand a larger calibration budget without altering that original result.')
    content=content.replace('network datasets for certificates, and one dataset for generator comparisons.',
        'network datasets for certificates and generator comparisons.')
    content=content.replace('our tolerance.','our tolerance.')
    insert=r'''\subsection{Two-dataset generator validation on new questions}
The ToN generator extension uses a different preregistered 1,728-question
workload, with 576 evaluation questions per archive. Its predicate signatures
do not repeat the first conditional suite. Both archives were previously
explored; new questions do not make them blind datasets. All models retain
the same row budget and each method retains its original policy recipe.
Table~\ref{tab:tonextension} reports nonempty-subset numerical coverage/risk;
additional outputs are pooled across five seeds, not independent questions.
\begin{table}[t]\centering\scriptsize
\caption{New two-dataset study. Cov./risk are percentages on nonempty requests. Added wrong/total refers only to model outputs beyond certificates.}\label{tab:tonextension}
\begin{tabular}{lrrr}\toprule Dataset/method & Cov. & Risk & Added wrong/total\\\midrule
@@TON@@
\bottomrule\end{tabular}\end{table}

The TVAE fallback's residual risk is 12/98 on UNSW and 12/122 on ToN;
the PrvTel fallback has 13/78 and 7/91. The earlier UNSW result of 2/74
therefore does not generalize as a 2.70\% reliability claim. Different query
sets must not be interpreted as a model degradation caused by training.
At matched residual PrvTel answer counts, cross-seed ranking has 9 errors
versus 13 for the multi-generator veto on UNSW, and 4 versus 7 on ToN.
Complex agreement checks are not uniformly better than simpler signals.

Post-hoc synopsis re-certification at relative budget 0.10, with original
absolute floors unchanged, answers 39.88\% of nonempty UNSW requests and
36.90\% on ToN without an observed serious error at that setting. These
are re-certified decisions, not a claim that the original answers meet all
stricter budgets. The analysis is explicitly labeled post-hoc.

\subsection{Calibration-size diagnostic}
We separately freeze 7,776 new questions, grouping related packet thresholds
and duration variants under 52 parent contexts. Entire parent contexts stay
together: 6,120 calibration questions in 41 contexts and 1,656 evaluation
questions in 11 contexts. Nested 20\%, 50\%, and 100\% calibration budgets
are compared on the same held-out questions. All arm predictions are sealed
before evaluation labels are constructed. The empirical 5\% target, minimum 20
answers, minimum 5 contexts, model banks, synopsis, and cut-selection algorithm
are unchanged. This is a diagnostic, not test-set selection of a final gate.
\begin{table}[t]\centering\scriptsize
\caption{Calibration-size study: model-only additional answers/errors and overall nonempty-query coverage.}\label{tab:calexpand}
\begin{tabular}{lrrr}\toprule Dataset/calibration & Added & Unsafe & Cov.(\%)\\\midrule
@@CAL@@
\bottomrule\end{tabular}\end{table}
@@CANDIDATES@@. A larger candidate count alone is not a correctness guarantee.
At the full calibration budget, UNSW has 34 additional outputs, including one
invalid numerical answer to an undefined empty-subset request. ToN has 18
additional outputs and two serious numerical errors (11.11\%), despite the
5\% calibration target. More calibration can enable a gate without establishing
that its target risk transfers to held-out requests. The full-calibration
nonempty coverage gains over synopsis alone are 1.86 and 0.65 percentage points.
Only 11 parent contexts are held out; uncertainty conditional on these archives
does not establish deployment reliability or an independent-network guarantee.

'''
    insert=insert.replace('@@TON@@','\n'.join(lines)).replace('@@CAL@@','\n'.join(cal_lines)).replace('@@CANDIDATES@@','; '.join(residual))
    content=content.replace(r'\section{Limitations and Reproducibility}',insert+r'\section{Limitations and Reproducibility}')
    (PAPER/'main.tex').write_text(content)
    write(PAPER/'draft3_generation.json',dict(main_tex_sha256=sha(PAPER/'main.tex'),ton_results_sha256=sha(TON/'evaluation/summary.json'),
        calibration_results_sha256=sha(CAL/'evaluation/summary.json'),earlier_draft_preserved='paper/archive/draft2_2026-12-04',utc=now(),**FLAGS))
    env=dict(os.environ,XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')
    with (CAL/'draft3_compile.log').open('w') as log:
        subprocess.run(['/tmp/guard-paper-tex-20261203/tectonic','--keep-logs','main.tex'],cwd=PAPER,env=env,stdout=log,stderr=log,check=True)
    shutil.copyfile(PAPER/'main.pdf',PAPER/'GuardTel Draft3.pdf')
    write(PAPER/'results/ton_models_summary.json',ton);write(PAPER/'results/calibration_expansion_summary.json',cal)
    with zipfile.ZipFile(PAPER/'GuardTel Draft3 Overleaf.zip','w',compression=zipfile.ZIP_DEFLATED) as z:
        for name in ('main.tex','figures/conditional_frontier.pdf','draft3_generation.json','results/ton_models_summary.json','results/calibration_expansion_summary.json'):
            z.write(PAPER/name,name)
    print('Draft3 PDF and editable Overleaf ZIP generated')


if __name__=='__main__':run()
