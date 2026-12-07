"""Create an IEEE Overleaf source draft only after all five checks pass."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_tvae_common import OUT,DEFS,BASE_OUT,FLAGS,read,write,sha

NAMES={'off':'PrvTel OFF','simple@0.75':'Simple Gate','guard@0.75':'GuardTel Gate',
       'hybrid':'GuardTel + summary','summary':'Summary only','sketch':'CountSketch (fixed)',
       'sketch_upstream':'CountSketch (upstream)','GaussianCopula':'Gaussian Copula',
       'TVAE-UniformPorts':'TVAE + port encoding'}


def pct(x):return '--' if x is None else f'{100*x:.2f}'


def escape(value):
    replacements={'\\':r'\textbackslash{}','&':r'\&','%':r'\%','$':r'\$','#':r'\#',
                  '_':r'\_','{':r'\{','}':r'\}','~':r'\textasciitilde{}','^':r'\textasciicircum{}'}
    return ''.join(replacements.get(c,c) for c in str(value))


def make_source(report):
    indexed={(r['method'],r['family']):r for r in report['metrics']}
    overall={m:r for (m,f),r in indexed.items() if f=='ALL'}
    costs={r['method']:r for r in report['costs']}
    main=[]
    for method,name in NAMES.items():
        r=overall[method];c=costs[method]
        main.append(f"{name} & {pct(r['coverage'])} & {pct(r['risk'])} & {c['retained_serving_bytes']/1024:.1f} & {c['optional_generator_artifact_bytes']/2**20:.1f}"+r' \\')
    family_rows=[]
    for method,name in NAMES.items():
        cells=[]
        for family in ('count','sum','quantile','entropy','cardinality','frequency'):
            r=indexed[(method,family)]
            cells.append('--' if family not in report['capabilities'][method] else pct(r['coverage'])+'/'+pct(r['risk']))
        family_rows.append(name+' & '+' & '.join(cells)+r' \\')
    fidelity_rows=[]
    for row in report['official_fidelity_summary']:
        name='PrvTel' if row['method']=='native' else NAMES[row['method']]
        keys=['ks','mean_cdf_distance','entropy_relative_error_common','cardinality_relative_error','upstream_flattened_frequency']
        fidelity_rows.append(name+' & '+' & '.join('--' if row[k] is None else f'{row[k]:.4f}' for k in keys)+r' \\')
    entropy_fields=escape(', '.join(report['official_fidelity_summary'][0]['entropy_common_fields']))
    off,gate,hybrid,summary=(overall[m] for m in ('off','guard@0.75','hybrid','summary'))
    gate_change='lower' if gate['risk']<off['risk'] else 'higher'
    failure=next((r for r in report['failures'] if r['method']=='guard@0.75'),None)
    failure_text='No serious-error example was observed for the primary Gate setting.'
    if failure:
        failure_text=(f"One retained Gate answer in the {escape(failure['family'])} family was "
            f"{failure['estimate']:.4g}, against a reference value of {failure['truth']:.4g}. "
            f"Its normalized error was {failure['normalized_error']:.2f}. "
            'This counterexample prevents treating accepted answers as certified correct.')
    template=r'''\documentclass[conference]{IEEEtran}
\usepackage[T1]{fontenc}
\usepackage{amsmath,amssymb,booktabs,graphicx,url}
\usepackage[hidelinks]{hyperref}
\title{GuardTel: Evaluating Selective Answers over Retained Synthetic Network Records}
\author{\IEEEauthorblockN{Team BYteS}
\IEEEauthorblockA{CSE 310 Final Project Report\\Draft for team review; author affiliations to be completed}}
\begin{document}
\maketitle
\begin{abstract}
When a query service cannot access original network-flow records, retained
synthetic records offer estimates without retaining the original rows.
However, plausible records do not ensure accurate answers.
We evaluate a selective-answer layer using sample support, cross-model
disagreement, and a separately retained synopsis. Our non-private, eight-field
adaptation of the PrvTel benchmark uses one 100,000-record archive, five PrvTel
training seeds, a Gaussian Copula baseline, two explicitly labeled CountSketch
implementations, and five TVAE models with compact port encodings.
On 498 evaluation queries, PrvTel without protection has @@OFFR@@\% serious-error
risk at full coverage. Our primary Gate has @@GATER@@\% risk at @@GATEC@@\%
coverage, while summary augmentation has @@HYBRIDR@@\% risk at @@HYBRIDC@@\%
coverage. These results distinguish useful retained summaries from the
limitations of the current learned-model trust signals. All answers are sealed
before offline scoring; separate implementations verify the stored results.
\end{abstract}
\begin{IEEEkeywords}
network telemetry, synthetic data, selective prediction, data retention
\end{IEEEkeywords}

\section{Introduction}
Network operators ask retrospective questions such as how many flows matched a
protocol and destination port, or how many bytes those flows transferred.
Keeping every original record may be undesirable. PrvTel proposes a specialized
generative retention framework~\cite{prvtel}. We study a narrower serving
question: after originals become unavailable to the query service, which
estimates should be shown?

Our contribution is an auditable comparison of protection policies over fixed
generated tables. The OFF and ON variants share the same model outputs; the
protection policy changes answer selection rather than byte values or samples.
We separately evaluate a summary fallback, so that additional retained
information is not mistaken for an improvement in the generator.
The empirical result is conditional: abstention and agreement are not
correctness certificates, and low observed risk must be reported with coverage,
task support, and storage cost.

\section{Scope and Related Work}
PrvTel combines telemetry-specific encodings and a specialized VAE~\cite{prvtel}.
Our prototype reuses its pinned public implementation but is non-private.
It does not reproduce the paper's DP guarantees, full multi-dataset benchmark,
or reported numerical results. The eight retained fields omit IP addresses and
labels, so IP-dependent tasks are excluded.
The public source is pinned at commit \texttt{8775033}.

We include a non-neural Gaussian Copula and the TVAE tabular model~\cite{tvae}.
TVAE uses the official SDV implementation~\cite{sdv}. Because the two port fields
contain over 72,000 categories in total, a dense one-hot encoding is impractical
under our budget. We explicitly adapt TVAE using RDT UniformEncoder for ports,
while retaining categorical protocol handling~\cite{rdt}. This adaptation is
named in every result and is not presented as vanilla TVAE.

The upstream CountSketch update uses pandas label alignment where positional
bucket updates are intended. A six-row fixture with true frequencies $(3,2,1)$
returns $(0,0,0)$. We preserve and report that implementation and a separately
labeled positional-update repair with the original hashes and query function.

\section{Method}
\subsection{Offline construction and retained-only serving}
Offline training reads the original archive. Each generator produces five
independent 20,000-record draws, concatenated into a 100,000-record retained
table. A serving worker reads only retained artifacts and query specifications.
Its answers and source hashes are sealed before a separate evaluator reads
reference answers. Python audit hooks deny raw and label access during serving;
these hooks are an engineering check, not an OS isolation or privacy proof.

\subsection{Protection rules}
For query $q$ and model $s$, let $u_q$ be mean matching-record support per draw.
Let $d_q$ be the worst disagreement with the four other model estimates,
normalized by the estimate-relative error scale. Our G2-shaped statistic adapter
uses
\begin{equation}
 s_G(q)=-\log_{10}(1+u_q)+4\log(1+\min(d_q,10^6)).
\end{equation}
The simple Gate replaces cross-model disagreement with within-model draw
variation. Both abstain at zero support. Per-family thresholds use the 75th
percentile of calibration scores without labels. This is a score-quantile rule;
it does not guarantee 75\% evaluation coverage. The adapter extends the
prototype's COUNT/SUM policy to statistic families and is not the frozen demo
policy.

The hybrid additionally reads a non-private public-grid synopsis containing
counts and IN\_BYTES sums. It can replace a rejected model estimate with a
certified interval point or abstain on unresolved conflict. The summary is
additional information, not a model-free check obtained at no retention cost.

\section{Experimental Setup}
We use one fixed 100,000-record NF-UNSW archive with eight nonnegative integer
fields: source/destination ports, protocol, incoming/outgoing bytes and packets,
and flow duration. The workload has 796 queries, grouped to keep closely
related predicates together: 149 calibration, 149 development, and 498 evaluation
queries. The original run was completed before the TVAE supplement was
registered; TVAE uses the same fixed workload and is not a new blind test.
No original method, threshold, or query was changed for this supplement.

PrvTel seeds are 42, 43, 44, 48, and 49; the last two are new 200-epoch runs.
TVAE uses the same five seed identifiers with the published 300-epoch defaults
and the disclosed port encoding. Training recipes are not compute matched.
Gaussian Copula has one deterministic parameter fit with five sampling repeats,
which are not five independently trained models. GPU runs use a TITAN RTX shared
with other work under the same account; timings are indicative.

The unchanged upstream fidelity routines report KS/mean CDF distances, auto-bin
entropy, pair cardinality, and the upstream flattened-pair frequency metric.
The latter is not joint-frequency distance. Selective-answer extensions use
native-unit quantiles, public-bin entropy, pair cardinality, joint-bin
probabilities, and conditional COUNT/SUM. Unsafe auto-histogram allocations are
explicitly unavailable rather than silently assigned new bins.

A shown estimate $\hat a$ is seriously wrong when
\begin{equation}
 |\hat a-a|>\max(0.5|a|,b_f),
\end{equation}
where $a$ is the reference and $b_f$ is the preregistered family floor. Floors
are 10 counts/cardinalities, 49,368.737 bytes for SUM, one native unit for
quantiles, 0.05 nats for entropy, and 0.001 for probabilities. Risk divides wrong
shown answers by all shown answers and is undefined at zero coverage. Sensitivity
uses relative thresholds 0.10, 0.25, 0.50, and 1.00 without changing decisions.
Group bootstrap intervals describe workload uncertainty on this archive;
training seeds are not independent datasets.

\section{Results}
\begin{table*}[t]
\caption{Unchanged official PrvTel fidelity metrics averaged across five runs
per generator. Lower is better. Entropy uses only the shared safely evaluable
fields: @@ENTROPYFIELDS@@. The last metric flattens paired columns in upstream
code and is not joint-frequency distance. No privacy-equivalent comparison is
claimed. Cross-dimensional values inherit upstream rounding.}
\label{tab:fidelity}\centering\small
\begin{tabular}{lrrrrr}\toprule
Generator & KS & Mean CDF & Entropy rel. & Cardinality rel. & Flattened freq.\\\midrule
@@FIDELITYROWS@@
\bottomrule\end{tabular}
\end{table*}

\begin{table*}[t]
\caption{Pooled evaluation results over fixed runs. Retained storage is the
serialized serving closure; optional generator artifacts are separate and
unnecessary for a fixed-table service. Unsupported tasks reduce overall coverage
and never count as correct. Values from distinct capability sets are not an
accuracy ranking.}
\label{tab:main}\centering\small
\begin{tabular}{lrrrr}\toprule
Method & Coverage (\%) & Serious-error risk (\%) & Retained (KiB) & Optional models (MiB)\\\midrule
@@MAINROWS@@
\bottomrule\end{tabular}
\end{table*}

\begin{table*}[t]
\caption{Per-family coverage/risk (\%). A dash denotes unsupported tasks, not
zero error. Entropy and frequency in this selective table use public bins.}
\label{tab:family}\centering\footnotesize
\begin{tabular}{lrrrrrr}\toprule
Method & COUNT & SUM & Quantile & Entropy & Cardinality & Frequency\\\midrule
@@FAMILYROWS@@
\bottomrule\end{tabular}
\end{table*}

\subsection{Protection is not automatically useful}
At the prespecified setting, the Gate's risk is @@GATER@@\% at @@GATEC@@\%
coverage, compared with @@OFFR@@\% at full coverage for OFF. The Gate's observed
risk is @@CHANGE@@ in this comparison. Different shown subsets prevent treating
the difference as a matched-coverage causal improvement. The retained results
also include diagnostic matched-coverage comparisons with the simple Gate.
Support-based rejection can discard correct zero answers, changing the
difficulty of the shown subset; the analysis therefore reports zero and
nonzero reference strata. @@FAILURE@@

\subsection{Summaries and independent baselines}
The hybrid reaches @@HYBRIDC@@\% coverage with @@HYBRIDR@@\% risk. Summary alone
reaches @@SUMMARYC@@\% overall coverage and @@SUMMARYR@@\% observed risk, within
its conditional COUNT/SUM support. This is not a guarantee for arbitrary unseen
queries or other statistic families. Table~\ref{tab:family} separates these
capabilities from the generative and sketch baselines.

\begin{figure}[t]\centering
\includegraphics[width=\columnwidth]{figures/risk_coverage.pdf}
\caption{Observed risk and coverage on the fixed mixed workload. Methods have
different supported families; see Table~\ref{tab:family}. No dominance claim is
made from this plot alone.}\label{fig:rc}
\end{figure}

\subsection{Costs and reproducibility}
Cross-model protection requires all five retained banks, whereas OFF and the
simple Gate require one. Sketch costs include candidate vocabularies. Generator
sizes include retained encoders, vocabularies, and indices, not just neural
weights. CPU/GPU time and measured memory are stored per run.
Independent SQLite and standard-library implementations verify every one of
the 796 reference answers and all 3,980 TVAE estimates; serious-error flags and
unchanged OFF/ON point values are checked separately. All data paths, hashes,
capabilities, sensitivity outputs, and representative failures are retained in
the experiment artifacts.

\section{Limitations and Threats to Validity}
One archive and repeated seeds cannot establish generalization to other network
traces. Empty and rare conditions influence aggregate risk, so per-family and
zero/nonzero results are necessary. Summary, sketch, and generative artifacts
retain different information and are not DP-equivalent. This implementation
does not provide a differential privacy guarantee.

The TVAE port encoding is an explicit practical adaptation and may lose
cross-field detail. Default training budgets differ across models. The added
TVAE comparison reuses a workload whose original results already existed.
Although its parameters were frozen before TVAE scoring, this is a supplemental
comparison, not an independent final dataset. Observed risks do not prove
deployment reliability. A stronger gate requires a new preregistered study,
rather than adjusting this study's thresholds after seeing these results.

\section{Conclusion}
We provide a reproducible evaluation of selective network-statistic answers
under raw-record unavailability. The study separates generator quality,
answer protection, and the value of additional retained summaries. The current
Gate does not justify a blanket trust claim. Practical conclusions must be
conditioned on supported queries, answer coverage, observed risk, and total
retention cost.

\begin{thebibliography}{5}
\bibitem{prvtel} Y. Zhou, F. Zhao, E. Wang, A. K. Coskun, D. Agrawal,
A. El Abbadi, and Z. Liu, ``PrvTel: Lightweight Models for Private and Accurate
Telemetry Data Retention,'' in \emph{Proc. USENIX NSDI}, 2026, pp. 1827--1843.
\bibitem{tvae} L. Xu, M. Skoularidou, A. Cuesta-Infante, and K. Veeramachaneni,
``Modeling Tabular Data using Conditional GAN,'' in \emph{NeurIPS}, 2019.
\bibitem{sdv} DataCebo, ``TVAESynthesizer,'' SDV documentation. [Online]. Available:
\url{https://docs.sdv.dev/sdv/modeling/single-table-synthesizers/tvaesynthesizer.md}
\bibitem{rdt} DataCebo, ``UniformEncoder,'' RDT documentation. [Online]. Available:
\url{https://docs.sdv.dev/rdt/transformers-glossary/categorical/uniformencoder}
\end{thebibliography}
\end{document}
'''
    values={'MAINROWS':'\n'.join(main),'FAMILYROWS':'\n'.join(family_rows),
        'FIDELITYROWS':'\n'.join(fidelity_rows),'ENTROPYFIELDS':entropy_fields,
        'OFFR':pct(off['risk']),'GATER':pct(gate['risk']),'GATEC':pct(gate['coverage']),
        'HYBRIDR':pct(hybrid['risk']),'HYBRIDC':pct(hybrid['coverage']),
        'SUMMARYC':pct(summary['coverage']),'SUMMARYR':pct(summary['risk']),
        'CHANGE':gate_change,'FAILURE':failure_text}
    for key,value in values.items():template=template.replace('@@'+key+'@@',value)
    if '@@' in template:raise ValueError('Unresolved draft placeholder')
    return template


def run():
    audit=read(OUT/'completion_audit.json')
    if not audit['ready_for_draft'] or not all(x['passed'] for x in audit['criteria']):
        raise RuntimeError('Do not write before all five experimental criteria pass')
    for name,expected in audit['result_files'].items():
        if sha(ROOT/name)!=expected:raise ValueError('Audited result changed before drafting')
    report=read(OUT/'analysis/combined_results.json');folder=OUT/'paper'
    if folder.exists():raise FileExistsError('Preserve existing draft for human edits')
    (folder/'figures').mkdir(parents=True)
    source=make_source(report);(folder/'main.tex').write_text(source)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,ax=plt.subplots(figsize=(4.2,3.2))
    for i,r in enumerate(x for x in report['metrics'] if x['family']=='ALL'):
        if r['risk'] is None:continue
        ax.scatter(100*r['coverage'],100*r['risk'],s=35)
        label=NAMES[r['method']]
        ax.annotate(label,(100*r['coverage'],100*r['risk']),fontsize=6,
                    xytext=(-5 if r['coverage']>.9 else 4,4+(i%2)*5),
                    textcoords='offset points',ha='right' if r['coverage']>.9 else 'left')
    ax.set(xlim=(-2,107),ylim=(-3,105),xlabel='Answered queries (%)',ylabel='Serious error among answers (%)')
    ax.grid(alpha=.2);fig.tight_layout();fig.savefig(folder/'figures/risk_coverage.pdf');plt.close(fig)
    (folder/'results').mkdir();shutil.copyfile(OUT/'analysis/main_metrics.csv',folder/'results/main_metrics.csv')
    write(folder/'provenance.json',dict(completion_audit_sha256=sha(OUT/'completion_audit.json'),
        combined_results_sha256=sha(OUT/'analysis/combined_results.json'),
        source='Audited experiment artifacts only; IEEE conference class; author affiliations pending human review',**FLAGS))
    compiler=shutil.which('pdflatex');compiled=False
    if compiler:
        for _ in range(2):
            subprocess.run([compiler,'-interaction=nonstopmode','-halt-on-error','main.tex'],cwd=folder,
                           check=True,stdout=subprocess.DEVNULL,timeout=120)
        compiled=True
    elif Path('/tmp/guard-paper-tex-20261203/tectonic').exists():
        env=dict(os.environ,XDG_CACHE_HOME='/tmp/guard-paper-tex-20261203/cache')
        with (folder/'compile.log').open('w') as log:
            subprocess.run(['/tmp/guard-paper-tex-20261203/tectonic','--keep-logs','main.tex'],
                           cwd=folder,env=env,check=True,stdout=log,stderr=log,timeout=300)
        compiled=True
    archive=OUT/'GuardTel_IEEE_Overleaf_Draft.zip'
    with zipfile.ZipFile(archive,'w',compression=zipfile.ZIP_DEFLATED) as stream:
        for path in sorted(folder.rglob('*')):
            if path.is_file() and path.suffix not in ('.aux','.log','.out'):
                stream.write(path,path.relative_to(folder))
    write(OUT/'draft_completed.json',dict(status='draft_created',ready_for_team_review=True,
        ieee_class='IEEEtran conference',latex_compiled_locally=compiled,
        compile_instruction='Upload ZIP as a new Overleaf project; main.tex uses the available IEEEtran class.',
        archive=str(archive.relative_to(ROOT)),archive_sha256=sha(archive),**FLAGS),exclusive=True)


if __name__=='__main__':run()
