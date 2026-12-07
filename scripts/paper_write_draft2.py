"""Generate the revised IEEE report from audited results; archive Draft1 first."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import zipfile
from scripts.paper_common import ROOT,FLAGS,read,write,sha,now
from scripts.paper_conditional_common import OUT,DEFS
PAPER=ROOT/'paper'
NAMES=dict(native_off='PrvTel',tvae_off='TVAE',copula_off='Copula',native_simple='Simple gate',native_g2='G2-shaped gate',
    native_veto='PrvTel veto',tvae_veto='TVAE veto',grid_midpoint='Grid midpoint',grid_certified='Grid certificate',
    grid_then_native_veto='Grid + PrvTel veto',grid_then_tvae_veto='Grid + TVAE veto',grid_then_calibrated='Grid + calibrated',grid_model_certificate='Model point certificate')


def pct(value):return '--' if value is None else f'{value*100:.2f}'


def diagnostics(p,results):
    from scripts.paper_conditional_run import metrics
    report={}
    for label,spec in p['sources'].items():
        rows=read(OUT/f'evaluation/{label}_graded.json')['rows']
        selected=[r for r in rows if r['study']=='cohorts' and r['split']=='evaluation']
        report[label]=[]
        for method in sorted({r['method'] for r in selected}):
            part=[r for r in selected if r['method']==method]
            report[label].append(dict(method=method,
                nonzero_defined=metrics([r for r in part if r['reference_defined'] and r['reference']!=0]),
                zero_defined=metrics([r for r in part if r['reference_defined'] and r['reference']==0]),
                undefined=metrics([r for r in part if not r['reference_defined']])))
    write(OUT/'evaluation/report_subgroups.json',dict(cohorts=report,scope='Descriptive subgroups; no method changes or selection',**FLAGS))


def plots(results):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(7.0,2.25),sharex=True,sharey=True)
    shown=['native_off','tvae_off','native_g2','grid_midpoint','grid_certified','grid_then_native_veto','grid_then_tvae_veto']
    for axis,label in zip(axes,['original','new100k']):
        records={r['method']:r for r in results['cohorts'][label]['source_breakdown']}
        for method in shown:
            r=records[method]['nonempty'];x=r['defined_numeric_coverage'];y=r['numeric_risk']
            if x is None or y is None:continue
            axis.scatter(100*x,100*y,s=23,label=NAMES[method])
        axis.set_title('Original archive' if label=='original' else 'Disjoint archive')
        axis.grid(alpha=.2);axis.set_xlabel('Nonempty-query numeric coverage (%)');axis.set_xlim(-2,102);axis.set_ylim(-2,60);axis.set_yticks([0,20,40,60])
    axes[0].set_ylabel('Serious errors / numeric answers (%)')
    handles,labels=axes[0].get_legend_handles_labels();fig.legend(handles,labels,ncol=4,loc='upper center',bbox_to_anchor=(.5,1.15),fontsize=7)
    fig.tight_layout();destination=PAPER/'figures/conditional_frontier.pdf';destination.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(destination,bbox_inches='tight');plt.close(fig)


def run():
    if not (OUT/'completed.json').exists():raise RuntimeError('Conditional experiment must complete and verify before writing results')
    p=read(DEFS/'protocol.json');results=read(OUT/'evaluation/summary.json');diagnostics(p,results)
    record=PAPER/'draft2_generation.json'
    if record.exists():
        if sha(PAPER/'main.tex')!=read(record)['main_tex_sha256']:raise RuntimeError('Human edits in main.tex preserved; merge before regeneration')
    else:
        if subprocess.run(['git','diff','--quiet','--','paper/main.tex'],cwd=ROOT).returncode:raise RuntimeError('Uncommitted human paper edits preserved')
        archive=PAPER/'archive/draft1_2026-12-03';archive.mkdir(parents=True,exist_ok=True)
        for rel in ['main.tex','GuardTel Draft1.pdf','GuardTel Draft1 Overleaf.zip','provenance.json','figures/risk_coverage.pdf','results/main_metrics.csv']:
            source=PAPER/rel
            if source.exists():
                target=archive/rel;target.parent.mkdir(parents=True,exist_ok=True)
                if not target.exists():shutil.copyfile(source,target)
    plots(results)
    primary_methods=['native_off','tvae_off','copula_off','native_simple','native_g2','grid_midpoint','grid_certified','grid_then_native_veto','grid_then_tvae_veto','grid_then_calibrated']
    tables={}
    for label in ['original','new100k']:
        cohort=results['cohorts'][label];records={r['method']:r for r in cohort['source_breakdown']};lines=[]
        for method in primary_methods:
            r=records[method]['nonempty'];cost=sum(cohort['retained_bytes_by_method'][method])/len(cohort['retained_bytes_by_method'][method])/2**20
            lines.append(f"{NAMES[method]} & {pct(r['defined_numeric_coverage'])} & {pct(r['numeric_risk'])} & {cost:.3f}"+r' \\')
        tables[label]='\n'.join(lines)
    cross=[]
    for label,display in [('original','UNSW orig.'),('new100k','UNSW disj.'),('ton100k','ToN-IoT')]:
        cohort=results['cohorts'][label]
        for method in ['grid_midpoint','grid_certified']:
            row=next(r for r in cohort['evaluation'] if r['study']=='cohorts' and r['method']==method)
            rep=len(cohort['model_seeds'])
            cross.append(f"{display}, {'OFF' if method=='grid_midpoint' else 'ON'} & {pct(row['defined_numeric_coverage'])} & {pct(row['service_risk'])} & {row['invalid_numeric_on_undefined']//rep} & {row['certified_empty_answers']//rep}"+r' \\')
    added=[]
    for label,display in [('original','Original'),('new100k','Disjoint')]:
        for row in results['cohorts'][label]['source_breakdown']:
            if row['method'] in ['grid_then_native_veto','grid_then_tvae_veto','grid_then_calibrated']:
                r=row['model_added'];short=NAMES[row['method']].replace('Grid + ','')
                added.append(f"{display}: {short} & {r['numeric_answers']} & {r['unsafe_answers']} & {pct(r['service_risk'])}"+r' \\')
    global_test=read(ROOT/'runs/paper_cpu_finish_2026-12-04/interval_guard_ablation/results.json')['cohorts']['new100k']
    global_off=next(r for r in global_test if r['family']=='ALL' and r['method']=='midpoint_off')
    global_on=next(r for r in global_test if r['family']=='ALL' and r['method']=='same_midpoint_guard_on')
    global_schema=read(ROOT/'runs/paper_cpu_finish_2026-12-04/evaluation/ablations_summary.json')['cohorts']['new100k']
    global_sigma=next(r for r in global_schema['pooled'] if r['method']=='schema_summary' and r['study']=='cohorts')
    query_count=p['query_count'];eval_count=results['cohorts']['new100k']['unique_evaluation_queries']
    calibrated=next(r for r in results['cohorts']['new100k']['source_breakdown'] if r['method']=='grid_then_calibrated')['model_added']
    def nonempty(label,method):
        return next(r for r in results['cohorts'][label]['source_breakdown'] if r['method']==method)['nonempty']
    fresh_cert=nonempty('new100k','grid_certified');fresh_tv=nonempty('new100k','grid_then_tvae_veto')
    fresh_added=next(r for r in results['cohorts']['new100k']['source_breakdown'] if r['method']=='grid_then_tvae_veto')['model_added']
    abstract_result=(f"We freeze {query_count} conditional queries per archive, with {eval_count} evaluation queries. "
        f"On two UNSW archives, synopsis certificates answer {pct(nonempty('original','grid_certified')['defined_numeric_coverage'])}\\% and {pct(fresh_cert['defined_numeric_coverage'])}\\% of nonempty-subset queries, with no observed serious errors under the configured tolerance. "
        f"The same certificate path answers {pct(nonempty('ton100k','grid_certified')['defined_numeric_coverage'])}\\% on independent ToN-IoT data. "
        f"A TVAE-primary fallback raises disjoint-UNSW nonempty coverage to {pct(fresh_tv['defined_numeric_coverage'])}\\%, but its {fresh_added['numeric_answers']} additional outputs across five seeds include {fresh_added['unsafe_answers']} unsafe answers.")
    match_lines=[]
    for method,label in [('matched_g2','Cross-seed G2'),('matched_simple','Within-model variation'),('matched_tvae','PrvTel--TVAE distance'),('matched_veto','Multi-generator veto')]:
        cells=[]
        for cohort in ('original','new100k'):
            c=results['cohorts'][cohort]
            r=next(v for v in c['evaluation'] if v['study']=='matched' and v['method']==method)
            base=next(v for v in c['evaluation'] if v['study']=='cohorts' and v['method']=='grid_certified')
            cells.append(f"{r['unsafe_answers']}/{r['service_answers']-base['service_answers']}")
        match_lines.append(label+' & '+' & '.join(cells)+r' \\')
    sensitivity=[]
    for label,display in [('original','UNSW original'),('new100k','UNSW disjoint'),('ton100k','ToN-IoT')]:
        records=read(OUT/f'evaluation/{label}_metrics.json')['sensitivity']
        cells=[pct(next(r for r in records if r['method']=='grid_certified' and r['tau']==tau)['service_risk']) for tau in (.5,.25,.1)]
        sensitivity.append(display+' & '+' & '.join(cells)+r' \\')
    content=r'''\documentclass[conference]{IEEEtran}
\usepackage[T1]{fontenc}
\usepackage{amsmath,amssymb,booktabs,graphicx,url}
\usepackage[hidelinks]{hyperref}
\title{GuardTel: Evidence-Aware Conditional Queries over Retained Network Statistics}
\author{\IEEEauthorblockN{Team BYteS}
\IEEEauthorblockA{CSE 310 Project Report---Draft 2\\Author names and affiliations to be finalized}}
\begin{document}
\maketitle
\begin{abstract}
When original network-flow records are unavailable to a query service, both
synthetic records and compact statistical synopses can supply estimates.
The central question is which estimates have enough retained evidence to be
shown. GuardTel separates deterministic interval certificates, empirically
screened model estimates, certified-empty results, and abstention. We implement
conditional counts, byte sums, quantiles, and joint-bin frequencies, including
explicit empty-condition semantics. Our evaluation distinguishes generator
quality, answer selection, and additional retained information. @@ABSTRACT@@
The evidence supports a conditional assessment of retained representations;
it does not establish that a generative model is always necessary. Our
implementation is non-private and does not reproduce PrvTel's DP guarantees.
\end{abstract}
\begin{IEEEkeywords}
network telemetry, data retention, conditional queries, synopses, selective prediction
\end{IEEEkeywords}

\section{Introduction}
Network operators ask retrospective questions about traffic conditions: for
example, the 95th percentile of incoming bytes among UDP flows to destination
port 53 with duration above a threshold. A query service may have permission
to read retained artifacts but no access to original flow rows. PrvTel learns
a telemetry generator for long-term retention~\cite{prvtel}. A generator,
however, can produce plausible rows whose query answers are inaccurate.
Compact synopses are another option, and must be strong baselines rather than
incidental fallback mechanisms.

We study evidence-aware answering over \emph{fixed retained artifacts}. GuardTel
first checks whether retained intervals support a numerical answer or prove
that no rows match. Model-based estimates can be returned by separately named
empirical policies when a certificate is unavailable. They remain estimates;
agreement does not turn them into certificates. Unsupported or insufficiently
supported requests are withheld.

Our contributions are (1) an auditable conditional-query serving contract with
explicit empty-set semantics; (2) operator-specific conservative certificates
over a compact joint grid, compared with empirical model signals; and (3) a
controlled evaluation separating model quality, protection, task support, and
retention cost. We preserve unsuccessful policies and strong synopsis baselines
alongside positive findings.

\section{Scope and Related Work}
PrvTel combines telemetry encodings, a correlation-aware VAE, and a privacy
mechanism~\cite{prvtel}. We reuse its public model implementation at commit
\texttt{8775033}, using eight nonnegative fields without its DP stage. The
results are an adaptation, not a full numerical reproduction.
TVAE~\cite{tvae} uses SDV~\cite{sdv} with RDT UniformEncoder for ports instead
of infeasible high-cardinality one-hot ports; Gaussian Copula is a non-neural comparator.
Their training budgets differ, so we do not claim compute-matched training.
The upstream fidelity routines, original/repaired CountSketch implementations,
and the earlier mixed-statistic benchmark are preserved with Draft~1. The
conditional workload here extends that eight-field adaptation; it is not the
complete official benchmark or the frozen live-demo policy. CountSketch's
earlier supported tasks do not implement these conditional predicates.

Approximate query processing already studies accuracy and cost trade-offs,
including error annotations~\cite{blinkdb}. Selective prediction studies
abstention and risk--coverage trade-offs~\cite{selective}. GuardTel applies
these ideas to retained-only telemetry answering, explicitly separating
deterministic synopsis evidence from empirical model disagreement. The
independent ToN-IoT experiment checks synopsis construction and certificates,
not cross-dataset generator generalization.

\section{Query and Serving Contract}
The fields are source/destination ports, protocol, incoming/outgoing bytes and
packets, and flow duration. Predicates are conjunctions of equality, lower
bounds, and strict upper bounds. COUNT and SUM(IN\_BYTES) return zero for an
empty subset. Conditional quantiles and frequencies are undefined for an
empty subset; a numerical answer to such a request is a semantic error.
Quantiles use linear interpolation. Conditional frequency divides a joint-bin
count by the matching-record count, not by the full archive size.

The API distinguishes a certified numerical answer, an empirical numerical
estimate, a certified-empty response, and abstention. Empty generated samples
alone do not prove that the original archive had no matching rows.
The reference evaluator is separate from serving. Predictions and input hashes
are sealed before evaluation labels are constructed. Only calibration labels
are available to calibration code. Python audit hooks deny raw and label reads
in serving; this is an engineering audit, not an OS isolation or privacy proof.

\section{Retained Evidence and Certificates}
\subsection{Compact conditional synopsis}
The synopsis stores counts and nonnegative IN\_BYTES sums for occupied cells
of a public joint grid, plus eight global minima and maxima. These artifacts
are constructed from the archive and schema without query IDs, workload
answers, or evaluation labels. We do not retain complete marginal histograms
when only extrema are needed for conditional bounds.

For a predicate, a cell is certain if every value in its ranges satisfies the
predicate, and possible if its ranges overlap every atom. Summing certain and
possible masses yields count or byte-sum outer bounds $[L,U]$. The bounds can
be conservative, since overlapping atoms need not all be jointly attainable.

\subsection{Conditional frequency and quantile bounds}
Let $[N_L,N_U]$ bound the matching-row count and $[H_L,H_U]$ the matching
joint-bin count. If $N_L>0$, a conditional probability lies in
\begin{equation}
 [H_L/N_U,\;\min(1,H_U/N_L)].
\end{equation}
If $N_U=0$, the condition is certified empty. If $N_L=0<N_U$, nonemptiness is
unproven, so no conditional probability or quantile receives a numerical
certificate.

For a quantile $q$, we use the possible cells' lower-value weighted order
statistic at rank $\lfloor(N_L-1)q\rfloor$ as a lower bound. For the upper
bound we use the certain cells' upper-value statistic at rank
$\lceil(N_U-1)q\rceil$ when that rank exists, otherwise the possible maximum.
Global extrema cap unbounded terminal bins. These conservative bounds also
cover the adjacent ranks used by interpolation.

\subsection{Configured-error certificate}
For nonnegative truth $t\in[L,U]$, the configured acceptance rule is
$|a-t|\leq\max(\rho t,b)$, where $b$ is an operator-specific floor. For
$0\leq\rho<1$, a sufficient and exact feasibility test at this interval
abstraction is
\begin{equation}
 U-\max(\rho U,b)\leq a\leq L+\max(\rho L,b).
\end{equation}
We choose a nonnegative point satisfying these inequalities, or abstain. A
model point can be checked against the same condition. Failure certifies only
that this interval abstraction is insufficient, not that every possible
estimator or richer representation must fail. Counts and sums require no
nonempty-subset assumption. All certificates assume exact, non-private,
nonnegative retained aggregates; noisy summaries would require different bounds.

\section{Empirical Model Policies}
We compare native model answers, within-model variability, a G2-shaped
cross-seed score, and cross-generator vetoes. The G2-shaped rule combines
matching support with disagreement among PrvTel seeds; per-family cutoffs use
the calibration-score 75th percentile without labels. A veto checks whether
the primary estimate is within the configured estimate-relative scale of the
other generators. A TVAE-primary veto is reported separately from PrvTel.
Writing $u$ for mean matching support per 20k-row batch and $d$ for maximum
cross-seed disagreement divided by $\max(0.5|a|,b)$, the G2-shaped score is
\begin{equation}
 -\log_{10}(1+u)+4\log(1+\min(d,10^6)).
\end{equation}
The simple gate replaces the second term with log-transformed within-model
standard deviation on the same scale. Both require positive support; G2
requires three defined peer answers and the simple gate three defined batches.

Hierarchical policies return synopsis certificates first and use model
estimates only on residual questions. A calibration-only policy selects
per-family disagreement cuts targeting at most 5\% \emph{observed} unsafe
calibration answers, with at least 20 answers and five context blocks. If no
cut is feasible, it abstains. This target is not a distribution-free guarantee.
@@CALIBRATION@@

\section{Experimental Setup}
We use original and source-row-disjoint 100k NF-UNSW-NB15-v2 archives. Five
PrvTel and five TVAE training seeds (42, 43, 44, 48, 49) supply fixed 100k-row
banks, using 200 and 300 training epochs respectively. Copula has one deterministic fit per archive and five sampling repeats,
not five independent training runs. A separate paired PrvTel ablation removes
two correlation-penalty coefficients from the unchanged architecture and exact
encoded training inputs. It uses the original archive and is not another dataset.

NF-ToN-IoT-v2~\cite{netflow} is a separate IoT-network dataset. We uniformly
select 100k of its 16,940,496 rows with a preregistered random seed and retain
the same eight fields. No ToN generator is trained in this CPU study.

The new workload contains @@QCOUNT@@ public-literal queries: conditional
COUNT/SUM, IN\_BYTES median and 95th percentile, duration 95th percentile,
and conditional joint-bin frequency. Broad, service-port, and rare-port
contexts include public-cut and off-grid duration thresholds. Whole context
blocks, including all related predicate variants and operators, stay together
in development/calibration/evaluation splits. There are @@ECOUNT@@ evaluation
questions per archive. These are new queries over previously explored UNSW
archives; the public synthetic workload is not a measured user-query distribution.

The serious-error budget preserves $\rho=0.5$ and absolute floors COUNT10,
SUM49,368.737 bytes, quantile1 native unit, and frequency0.001. Zero observed
serious errors does not mean exact numerical equality. Sensitivity rescoring
at stricter relative budgets does not re-certify the old decisions.

We report defined-numeric coverage and numerical risk, invalid numbers on
undefined requests, and service coverage/risk including certified-empty
responses. Nonempty and nonzero strata expose easy-zero effects. Model-only
additional answers are reported separately. Context-block bootstraps use
2,000 draws, conditional on each archive; seeds are not independent datasets.
Diagnostic exact matched-count rankings use retained features only and are
not presented as online coverage guarantees. Storage tables count compressed
retained banks, grid aggregates, extrema, and their data metadata. They exclude
shared code, query definitions, and small score-cut/calibration configurations
(the combined calibrated-rules JSON is 11,013 bytes). Generator weights are optional for fixed-bank serving
and excluded from these retained-data costs.

\section{Results}
\subsection{Controlled same-estimate verification}
On the previously explored global-statistic workload, the same rich-synopsis
midpoint answers had @@GOFF@@\% serious-error risk at full coverage. Applying
only the interval check retained @@GONC@@\% coverage with zero observed serious
errors, without changing any accepted estimate. Projection plus certification
raised coverage to @@GPROJ@@\%. This component test supports verification's
utility, not the necessity of every generative-model component.

\subsection{Conditional numerical answers}
Tables~\ref{tab:original} and~\ref{tab:disjoint} focus on genuinely nonempty
subsets; Table~\ref{tab:cross} separately includes empty-condition semantics.
We preserve the complete family, seed, and sensitivity results in artifacts.
\begin{table}[t]\centering\scriptsize
\caption{Original UNSW archive: nonempty-query numeric coverage/risk (\%), and mean retained MiB per deployment.}\label{tab:original}
\begin{tabular}{lrrr}\toprule Method & Cov. & Risk & MiB\\\midrule
@@ORIGINAL@@
\bottomrule\end{tabular}\end{table}
\begin{table}[t]\centering\scriptsize
\caption{Disjoint UNSW archive: same metrics and frozen policies.}\label{tab:disjoint}
\begin{tabular}{lrrr}\toprule Method & Cov. & Risk & MiB\\\midrule
@@DISJOINT@@
\bottomrule\end{tabular}\end{table}
\begin{figure*}[t]\centering
\includegraphics[width=.96\textwidth]{figures/conditional_frontier.pdf}
\caption{Conditional numerical coverage and observed serious-error risk on nonempty subsets. Lower risk and higher coverage are desirable; retained artifacts and costs differ. No population-level reliability guarantee is inferred.}
\label{fig:frontier}\end{figure*}

\subsection{Certificates across two network datasets}
The synopsis midpoint and certificate policies use identical retained
statistics. A certified-empty response is useful evidence of no matching
records but is not a numerical quantile/frequency answer. The ToN experiment
checks this deterministic evidence path only.
\begin{table}[t]\centering\scriptsize
\caption{Synopsis OFF/ON: numerically defined coverage and unsafe service risk (\%); invalid numbers and certified-empty counts are unique questions. Unsafe includes serious numerical errors, invalid numbers, and false empty claims.}\label{tab:cross}
\begin{tabular}{lrrrr}\toprule Archive/policy & Cov. & Unsafe & Invalid & Empty\\\midrule
@@CROSS@@
\bottomrule\end{tabular}\end{table}

\subsection{What do models add beyond certificates?}
Table~\ref{tab:added} reports only numerical model outputs on residual
questions. A low pooled risk dominated by certified synopsis answers cannot
be substituted for low model-only risk. The richer schema-wide synopsis in
the earlier global workload answered @@GPROJ@@\% at roughly 0.24MB, versus
62.54\% and 0.48\% risk for a roughly 6.08MB multi-generator policy. That
result is evidence against universal model necessity within that workload.
\begin{table}[t]\centering\scriptsize
\caption{Residual model answers beyond synopsis certificates, pooled over five seeds. Unsafe includes numerical errors and numbers on undefined requests.}\label{tab:added}
\begin{tabular}{lrrr}\toprule Archive/fallback & Added & Unsafe & Risk(\%)\\\midrule
@@ADDED@@
\bottomrule\end{tabular}\end{table}

\subsection{Matched counts and tolerance sensitivity}
Table~\ref{tab:matched} fixes the primary PrvTel estimates and the per-seed,
per-family number of residual answers. Only their ranking changes. All methods
share the same certified-synopsis floor. Cross-generator disagreement is not
uniformly better than cross-seed ranking at these matched counts; the TVAE
distance row ranks PrvTel points and must not be confused with TVAE-primary
answers. This is an unlabeled diagnostic, not an evaluation-label-tuned
deployment policy.
\begin{table}[t]\centering\scriptsize
\caption{Matched residual PrvTel answers: unsafe / additional outputs, pooled over five seeds.}\label{tab:matched}
\begin{tabular}{lrr}\toprule Ranking signal & Original & Disjoint\\\midrule
@@MATCHED@@
\bottomrule\end{tabular}\end{table}

Table~\ref{tab:sensitivity} rescores the same certificate-selected outputs
under tighter relative budgets. These outputs were certified at $\rho=0.5$;
they are not promised to meet a new, stricter setting without re-certification.
Absolute floors are unchanged. No observed error at the configured threshold
is evidence of tolerance compliance, not exact answers.
\begin{table}[t]\centering\scriptsize
\caption{Unsafe service risk (\%) of fixed certificate-selected answers under different relative error budgets.}\label{tab:sensitivity}
\begin{tabular}{lrrr}\toprule Archive & $\rho=.5$ & $\rho=.25$ & $\rho=.1$\\\midrule
@@SENSITIVITY@@
\bottomrule\end{tabular}\end{table}

The disjoint archive's TVAE-primary residual contains 74 outputs across seeds,
but only 24 unique questions in nine context blocks. Its additional service
coverage is 2.57 percentage points, with a context-block bootstrap 95\% interval
of [1.04,4.34] points conditional on that archive. This limited evidence cannot
establish a population error guarantee. The paired regularizer-off ablation
and all failed calibrated gates remain in the aggregate artifacts; neither is
silently substituted for the prespecified primary PrvTel model.

\section{Limitations and Reproducibility}
The study is non-private, limited to eight fields, fixed retained banks, two
network datasets for certificates, and one dataset for generator comparisons.
Different UNSW samples and training seeds are not independent networks.
Original global-workload analyses were post-hoc; the conditional workload and
methods were frozen before their answer generation and scoring. All results,
including unsuccessful gates and regularizer trade-offs, are preserved.
The generous original relative-error budget and absolute floors must be
considered alongside stricter-threshold and nonzero-stratum diagnostics.

The synopsis grid and extrema are standard statistical information, and the
interval test is standard monotone reasoning. Our contribution is their
auditable conditional-serving implementation and controlled evaluation, not a
new privacy mechanism or a claim of uniquely optimal answer selection.
Manifests record code, data, query, and prediction hashes. A support archive
contains code/configuration/aggregate results; raw data and model artifacts are
separate, so the support ZIP alone is not a full from-scratch reproduction.

\section{Conclusion}
GuardTel treats retained evidence as a condition for answering. Deterministic
certificates, empirically screened model estimates, certified absence, and
abstention are distinct outcomes. The study measures when compact synopses
suffice and whether models provide useful additional coverage, rather than
assuming that realistic-looking synthetic records are trustworthy answers.

\begin{thebibliography}{6}
\bibitem{prvtel} Y. Zhou \emph{et al.}, ``PrvTel: Lightweight Models for Private and Accurate Telemetry Data Retention,'' \emph{USENIX NSDI}, 2026, pp.1827--1843.
\bibitem{tvae} L. Xu, M. Skoularidou, A. Cuesta-Infante, and K. Veeramachaneni, ``Modeling Tabular Data using Conditional GAN,'' \emph{NeurIPS}, 2019.
\bibitem{blinkdb} S. Agarwal \emph{et al.}, ``BlinkDB: Queries with Bounded Errors and Bounded Response Times on Very Large Data,'' \emph{EuroSys}, 2013, pp.29--42.
\bibitem{selective} Y. Geifman and R. El-Yaniv, ``Selective Classification for Deep Neural Networks,'' \emph{NeurIPS}, 2017.
\bibitem{netflow} M. Sarhan, S. Layeghy, and M. Portmann, ``Towards a Standard Feature Set for Network Intrusion Detection System Datasets,'' \emph{Mobile Networks and Applications}, 2022, doi:10.1007/s11036-021-01843-0.
\bibitem{sdv} DataCebo, ``SDV TVAESynthesizer and GaussianCopulaSynthesizer documentation,'' \url{https://docs.sdv.dev/}.
\end{thebibliography}
\end{document}
'''
    replacements=dict(ABSTRACT=abstract_result,CALIBRATION=(f"On the disjoint archive this policy supplies {calibrated['numeric_answers']} residual numbers, with {calibrated['unsafe_answers']} unsafe outputs; infeasible calibration cuts remain explicit."),
        QCOUNT=str(query_count),ECOUNT=str(eval_count),ORIGINAL=tables['original'],DISJOINT=tables['new100k'],CROSS='\n'.join(cross),ADDED='\n'.join(added),
        GOFF=pct(global_off['risk']),GONC=pct(global_on['coverage']),GPROJ=pct(global_sigma['coverage']),
        MATCHED='\n'.join(match_lines),SENSITIVITY='\n'.join(sensitivity))
    for key,value in replacements.items():content=content.replace('@@'+key+'@@',value)
    if '@@' in content:raise ValueError('Unfilled paper placeholder')
    (PAPER/'main.tex').write_text(content)
    write(PAPER/'draft2_generation.json',dict(utc=now(),main_tex_sha256=sha(PAPER/'main.tex'),
        conditional_results_sha256=sha(OUT/'evaluation/summary.json'),protocol_sha256=sha(DEFS/'protocol.json'),
        original_draft_preserved='paper/archive/draft1_2026-12-03',author_affiliations_pending=True,**FLAGS))
    compiler=Path('/tmp/guard-paper-tex-20261203/tectonic')
    env=dict(os.environ,XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')
    with (OUT/'draft2_compile.log').open('w') as log:
        subprocess.run([str(compiler),'--keep-logs','main.tex'],cwd=PAPER,env=env,stdout=log,stderr=log,check=True)
    shutil.copyfile(PAPER/'main.pdf',PAPER/'GuardTel Draft2.pdf')
    aggregates=PAPER/'results/conditional_summary.json';write(aggregates,results)
    bundle=PAPER/'GuardTel Draft2 Overleaf.zip'
    with zipfile.ZipFile(bundle,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for path in [PAPER/'main.tex',PAPER/'figures/conditional_frontier.pdf',aggregates,PAPER/'draft2_generation.json']:
            z.write(path,str(path.relative_to(PAPER)))
    write(OUT/'draft2_completed.json',dict(status='completed',pdf=str((PAPER/'GuardTel Draft2.pdf').relative_to(ROOT)),
        pdf_sha256=sha(PAPER/'GuardTel Draft2.pdf'),overleaf_zip=str(bundle.relative_to(ROOT)),utc=now(),**FLAGS))


if __name__=='__main__':run()
