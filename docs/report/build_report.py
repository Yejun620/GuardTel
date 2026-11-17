"""Build the standalone results report from committed public evidence only.

This is report generation, not experiment reproduction. No source records,
private runs, oracles, models, samplers or study controllers are opened.
Requires Matplotlib in the existing research environment.
"""
from pathlib import Path
import hashlib
import html
import io
import json
import os
import re
import subprocess

os.environ.setdefault('MPLCONFIGDIR', '/tmp/guardtel-results-report/mpl')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MAIN = '2efdbd681717e1a4417780bef1baeea20c1c60d8'
RETENTION = 'ef8f4fbfec48096edc250f5edc163f6aed2afc7e'
DATE = '18 November 2026'
EVIDENCE = {}
SVG_INDEX = 0
COLORS = dict(good='#197a68', bad='#b95145', abstain='#dfe4e8', blue='#335c89', gold='#bd8738', ink='#22323f')
plt.rcParams.update({'font.family':'DejaVu Sans', 'font.size':10, 'svg.fonttype':'none', 'svg.hashsalt':'guardtel-report-v1', 'axes.spines.top':False, 'axes.spines.right':False, 'axes.spines.left':False, 'axes.edgecolor':'#aab4bc', 'text.color':COLORS['ink'], 'axes.labelcolor':COLORS['ink'], 'xtick.color':'#546574', 'ytick.color':COLORS['ink'], 'figure.facecolor':'white', 'axes.facecolor':'white'})


def source(path, ref=MAIN):
    key = ref+':'+path
    if key not in EVIDENCE:
        raw = subprocess.check_output(['git','show',key],cwd=ROOT)
        EVIDENCE[key] = dict(path=path, commit=ref, sha256=hashlib.sha256(raw).hexdigest(),
            url=f'https://github.com/Yejun620/GuardTel/blob/{ref}/{path}', raw=raw)
    return EVIDENCE[key]


def load(path, ref=MAIN):
    return json.loads(source(path,ref)['raw'])


def evidence_url(path, ref=MAIN):
    return source(path,ref)['url']


def svg(fig, label):
    global SVG_INDEX
    SVG_INDEX += 1
    out=io.StringIO();fig.savefig(out,format='svg',bbox_inches='tight',metadata={'Date':None});plt.close(fig)
    text=out.getvalue();text=text[text.index('<svg '):]
    # Each inline SVG needs its own ID namespace for clip paths and markers.
    prefix=f'chart{SVG_INDEX}-'
    text=re.sub(r'id="([^"]+)"',lambda m:f'id="{prefix}{m[1]}"',text)
    text=re.sub(r'url\(#([^)]+)\)',lambda m:f'url(#{prefix}{m[1]})',text)
    text=re.sub(r'((?:xlink:)?href=")#([^"]+)"',lambda m:f'{m[1]}#{prefix}{m[2]}"',text)
    text='\n'.join(line.rstrip() for line in text.splitlines())+'\n'
    return text.replace('<svg ',f'<svg role="img" aria-label="{html.escape(label,quote=True)}" ',1)


def norm(name, d, cost=None):
    total=d.get('total_queries',d.get('total'))
    answers=d['answered'];bad=d.get('serious_answered',d.get('serious'))
    assert type(total) is int and 0<=bad<=answers<=total
    return dict(name=name,n=total,answers=answers,bad=bad,good=answers-bad,
        coverage=answers/total, risk=bad/answers if answers else None,
        bytes=cost,mae=d.get('mae_by_aggregate',{}),strata=d.get('strata',{}))


def counts(name,n,answers,bad,cost=None):
    return norm(name,dict(total=n,answered=answers,serious=bad),cost)


def coverage_figure(rows):
    assert len({r['n'] for r in rows})==1
    fig,ax=plt.subplots(figsize=(10.3,max(2.8,.51*len(rows)+1.25)))
    for i,r in enumerate(rows):
        left=0
        for value,color in [(r['good'],COLORS['good']),(r['bad'],COLORS['bad']),(r['n']-r['answers'],COLORS['abstain'])]:
            width=100*value/r['n'];ax.barh(i,width,left=left,color=color,height=.62)
            if width>=4.4:ax.text(left+width/2,i,str(value),ha='center',va='center',color='white' if color!=COLORS['abstain'] else COLORS['ink'],fontsize=10)
            left+=width
    ax.set_yticks(range(len(rows)),[r['name'] for r in rows]);ax.invert_yaxis();ax.set_xlim(0,100)
    ax.xaxis.set_major_formatter(PercentFormatter(100));ax.set_xlabel('Share of all queries in this comparison')
    ax.set_axisbelow(True);ax.grid(axis='x',alpha=.15);ax.tick_params(axis='y',length=0,pad=10)
    fig.subplots_adjust(left=.32,right=.98,bottom=.23,top=.97)
    return svg(fig,'Answered within tolerance, serious errors and abstentions within one fixed workload; exact counts also appear in the table.')


COMPARISONS=[]
def comparison(id,title,scope,rows,path,note,takeaway,kind='real'):
    aggregates={'all':rows}
    for aggregate in ('count','sum','mean'):
        if all(aggregate in r['strata'] for r in rows):
            aggregates[aggregate]=[norm(r['name'],r['strata'][aggregate],r['bytes']) for r in rows]
    charts={key:coverage_figure(rs) for key,rs in aggregates.items()}
    COMPARISONS.append(dict(id=id,title=title,scope=scope,rows=aggregates,charts=charts,source=evidence_url(path),note=note,takeaway=takeaway,kind=kind))


# Read stored aggregate counters. Derived display arithmetic never queries records.
final=load('docs/results/guardtel_final_v1/summary.json')
comparison('s03','03 · Original frozen final','Real archive · 96 final queries',[
    norm('Answer all defined',final['answer_all']),norm('Frozen v1 gate',final['v1']),norm('Reject primary zeros',final['zero_support_v2']),norm('Saved-output consensus',final['candidate'])],
    'docs/studies/03_frozen_final/README.md','This final ran once. Later studies do not replace or improve its frozen scores.','Consensus removes three serious errors from v1 while preserving its 31 within-tolerance answers. Residual risk is 20/51, or 39.2%.')
validation=load('docs/results/saved_consensus_validation_v1/summary.json')
comparison('s02','02 · Consensus validation','Inspected development workload · 180 queries',[
    norm('Frozen v1',validation['baseline']),norm('Consensus',validation['candidate'])],
    'docs/studies/02_zero_support_consensus/README.md','Saved auxiliary outputs share model family and training data; agreement is not proof of a true zero.','Errors fall from 34 to 28, while within-tolerance answers fall from 73 to 71. Filtering has a coverage cost.')
learned=load('docs/results/reliability_score_v1/summary.json')['roles']['validation']['primary']['metrics']
comparison('s04matched','04 · Learned score at matched coverage','Previously inspected validation · 99 answers each',[
    norm('Exact consensus',learned['exact_consensus']),norm('Learned per aggregate',learned['per_aggregate']),norm('Pooled score',learned['pooled'])],
    'docs/RELIABILITY_SCORE_RESULTS.md','Matched answer counts and aggregate composition; selected queries can differ. MEAN native error did not improve.','The learned ranking makes 25 serious errors versus 28 at the same 99-answer quota. This is development evidence.')
family=load('docs/results/reliability_unseen_v1/summary.json')['fixed_operating_points']
comparison('s04family','04 · Frozen rule on new field families','Same archive/model · 180 new query definitions',[
    norm('Consensus',family['consensus']),norm('Frozen reliability score',family['candidate'])],
    'docs/studies/04_reliability_scores/family_transfer.md','New predicate families, not independent records. Candidate MEAN still has 7 serious errors among 18 answers.','The frozen score supplies 12 more within-tolerance answers, with the same 22 serious errors.')
value=load('docs/results/value_reliability_v1/summary.json')['fixed_operating_points']
comparison('s05','05 · Added value features','Same training/reference archive · 180 fresh queries',[
    norm('Frozen learned baseline',value['baseline']),norm('Selected value features',value['candidate']),norm('Unchanged consensus',value['consensus'])],
    'docs/studies/05_value_features/README.md','Feature selection had no MEAN rejection headroom: 30 defined estimates and a quota of 30.','Added features did not change the 91 answers or 20 errors. Consensus performs better overall on this workload.')
mean=load('docs/results/mean_design_v1/summary.json')['matched_comparison']['metrics']
comparison('s06','06 · Repaired MEAN ranking','180 fresh MEAN questions · matched 53-answer quota',[
    norm('Original-feature control',mean['coverage_control']),norm('Selected combined features',mean['candidate'])],
    'docs/studies/06_mean_calibration/README.md','There are 105 defined synthetic estimates. Fixed per-query cutoffs still answer only 17/180 with one error each.','An informative calibration quota yields a small matched gain: two serious errors versus three, without solving excessive abstention.')
cutoff=load('docs/results/mean_cutoff_v1/summary.json')['roles']['cutoff_test']['operating_points']
comparison('s07','07 · Separate cutoff calibration','Same archive/model · 180 reserved test queries',[
    norm('Answer all defined',cutoff['answer_all']),norm('Original cutoff',cutoff['old_cutoff']),norm('Separately calibrated cutoff',cutoff['new_cutoff']),norm('Consensus context',cutoff['consensus'])],
    'docs/studies/07_mean_cutoff_transfer/README.md','79/180 synthetic estimates are defined. Model, rankings and point estimates are unchanged; the cutoff changes which questions are answered.','The new cutoff keeps all 17 old answers and adds 37 within-tolerance answers, with zero observed serious errors.')
transfer=load('docs/results/mean_record_transfer_v1/summary.json')['operating_points']
comparison('s10','10 · Fixed decisions on nontraining source rows','Different 20k source sample · same 180 cached decisions',[
    norm('Answer all defined',transfer['answer_all']),norm('Original cutoff',transfer['old_cutoff']),norm('Latest cutoff',transfer['new_cutoff']),norm('Consensus context',transfer['consensus'])],
    'docs/studies/10_record_transfer/README.md','No new inference or cutoff fit. Source positions are disjoint, but 363 rows share modeled eight-field tuples with training.','The fixed 54-answer policy has zero observed serious errors on the new reference sample. This is same-source transfer, not a new network.')
challenge=load('docs/results/generator_challenge_v1/summary.json')['generators']
cg=challenge['chow_liu']['metrics'];pg=challenge['prvtel']['metrics']
comparison('s11','11 · Alternative generator and retained evidence','Same inspected archive · 360 fresh queries',[
    norm('PrvTel, all defined',pg['answer_all'],43056702),norm('PrvTel + learned gate',pg['frozen_guardtel'],44236505),
    norm('Tree, all defined',cg['answer_all'],237205),norm('Tree + simple gate',cg['simple_variance'],237205),
    norm('Tree + learned gate',cg['frozen_guardtel'],1417008),norm('Tree + learned + evidence',cg['summary_fallback'],1556417),norm('Summary alone',cg['summary_only'],337747)],
    'docs/studies/11_generator_and_evidence/README.md','One third of the workload aligns with the fixed summary; tree thresholds align with its bins. The simple-gate/evidence combination was not tested until study 12.','A simple tree gate beats the frozen learned gate here. Retained evidence adds useful coverage, but a hybrid is not a universal winner.')
simple=load('docs/results/simple_evidence_v1/summary.json')['metrics']
comparison('s12','12 · Simple versus learned fallback','Same inspected archive · 360 new queries',[
    norm('Tree, all defined',simple['answer_all']),norm('Tree + simple gate',simple['simple_variance'],95204),norm('Tree + learned gate',simple['learned_guardtel'],1319500),
    norm('Summary alone',simple['summary_only'],195746),norm('Simple + summary fallback',simple['simple_summary_fallback'],234613),norm('Learned + summary fallback',simple['learned_summary_fallback'],1458909)],
    'docs/studies/12_simple_gate_and_evidence/README.md','Component bytes exclude shared Python/runtime costs. Same 48 MiB ceiling is not equal bytes. Exact-summary answers partly dilute overall error rates.','Simple fallback uses 83.9% less declared component state: 215 within-tolerance answers and four errors, versus 217 and three for learned fallback.')
ton=load('docs/studies/19_ton_count_evaluation/results/summary.json')['metrics']
comparison('s19','19 · Second-source COUNT final','NF-ToN-IoT-v2 · 20k archive · 180 queries',[
    norm('Generator alone',ton['generator_only']),norm('Fixed-point summary',ton['summary_only']),norm('Simple + summary',ton['simple_summary']),norm('Learned + summary',ton['learned_summary']),norm('Adaptive summary, epsilon 2',ton['summary_full_adaptive'])],
    'docs/studies/19_ton_count_evaluation/README.md','One noisy snapshot. Adaptive summary has more answers but higher answered-set MAE. No certified method answers the 60 source-port questions.','Neither hybrid passes the improvement criterion: 39 answers versus the stronger summary’s 47, all with zero observed serious errors. Learned gating adds no answers.')


# Topic-level evidence ledger: an audit/specification is never labeled a scored win.
STUDIES=[]
def study(num,title,kind,result,detail,limit):
    path=next(p for p in subprocess.check_output(['git','ls-tree','-r','--name-only',MAIN,'docs/studies'],cwd=ROOT,text=True).splitlines() if re.match(fr'docs/studies/{num:02}_.*?/README.md$',p))
    STUDIES.append(dict(id=f'{num:02}',group='GuardTel',title=title,kind=kind,result=result,detail=detail,limit=limit,source=evidence_url(path)))

study(1,'Synthetic-only gate calibration','real','Variance filtering reduced errors, with less coverage.','Validation: answer-all 141/180 with 60 serious errors; variance/combined gate 107 with 34. At a 90-answer batch quota, variance has 25 errors versus support-only’s 49.','Calibration/validation development on one nonprivate checkpoint; support and low dispersion cannot certify absence or low bias.')
study(2,'Zero-support rejection and consensus','real','Consensus retained more useful answers than rejecting every synthetic zero.','Calibration: v1 104/28 answers/errors; reject-zero 34/6; consensus 94/20. Validation: v1 107/34, consensus 99/28. Fourteen serious zero answers survived agreement across saved outputs.','Agreement can share the same omission. Saved seed43/44 outputs are not independent fresh training/inference replications.')
study(3,'Original frozen final','real','Consensus removed three serious COUNT errors; residual risk remained high.','Final: v1 54/96 answers with 23 errors; consensus 51 with 20. Both have 31 within-tolerance answers.','This is the completed 96-query final. It stays closed; later development does not revise its result.')
study(4,'Learned reliability and family transfer','real','Some ranking and coverage gains, with mixed aggregate behavior.','Matched validation: 99 answers, 25 errors versus 28. New families: learned 116/22 versus consensus 104/22; 94 versus 82 within tolerance.','Same source/model and correlated queries. Family-transfer MEAN still has 7/18 serious answers; gains are not uniform.')
study(5,'Value-aware features','real','Negative result: no improvement from the selected added features.','Selected candidate and baseline both answer 91/180 with 20 serious errors. Consensus answers 97 with 12. Calibration MEAN had 30 defined cases and a 30-answer quota.','No rejection-ranking headroom; this does not prove the feature families are generally useless. The scored test was not retuned.')
study(6,'MEAN calibration repair','real','Fixed the objective; found a modest matched ranking gain.','At 15/30 defined calibration answers, OOF serious counts: baseline 3, disagreement 1, concentration 2, combined 0. Fresh matched test: 2/53 errors versus 3/53.','Fixed per-query cutoffs still answer only 17/180 with one error each. Calibration success is not a future guarantee.')
study(7,'Separate MEAN cutoff calibration','real','Reduced excessive abstention without changing model weights.','Calibration has 194 defined estimates instead of 30. Test: new cutoff 54/180 with zero serious errors versus old 17/180 with zero; 37 additional within-tolerance answers.','Cutoff changes answer selection, not the points. Different answered-set MAEs are not a matched estimator improvement.')
study(8,'Serving API and resources','engineering','Built a preserved consensus API and explicit reliability opt-in.','Opt-in bundle: 44,510,787 bytes. Paired warm medians: 94.35 ms consensus and 94.48 ms reliability; 135 requests per mode over three processes.','Local development interface, no new accuracy evidence or production SLO. Sampled RSS is not unique memory; Python guards are not OS isolation.')
study(9,'Reproducibility and submission','engineering','Verified a deterministic local submission archive.','320 files; 73,497,402-byte archive. Clean extraction passed 121 software checks with one skip, 99 dependency-free CI checks, a demo and localhost API verification.','Historical package snapshot excludes later research/opt-in changes. Dependencies remain external; no final was rerun.')
study(10,'Fixed-policy record transfer','real','The 54-answer cutoff result held on a different source sample.','20,000 source positions disjoint from training; frozen policy answers 54/180 with zero errors, old cutoff 17/0. Answer-all has 79/17.','Same source, cached decisions, previously profiled data; 363 rows share modeled tuples. Not independent-network or temporal transfer.')
study(11,'Generator replacement and evidence','real','A simpler generator/gate challenged learned GuardTel; evidence added information.','Tree/simple 141/5 beats tree/learned 137/7. Learned evidence fallback reaches 202/2; summary alone 132/0. PrvTel answer-all has 304/134.','Structured query mix and nonprivate models/evidence. No state-of-the-art generator ranking or proof that learned gating is necessary.')
study(12,'Simple versus learned evidence fallback','real','A measured storage/quality tradeoff, not one universal winner.','Simple fallback 219 answers/4 errors versus learned 220/3. Component bytes 234,613 versus 1,458,909 (83.9% less). Summary alone 133/0.','Learned adds nine MEAN answers; simple adds seven SUM answers. Shared runtime excluded from that storage percentage.')
study(13,'Privacy and second-source feasibility','engineering','Exposed unfunded dependencies and low-mean feasibility risk.','Identified a compatible eight-field ToN V2 schema using only 82,970 ranged archive bytes. Private summary noise does not privatize a raw-trained generator, decoder or calibration.','Analytical/header audit only. Conservative support bounds are not measured utility or impossibility theorems; full source admission follows in study 16.')
study(14,'Invented COUNT certificate prototype','invented','All-truth certification filtered errors while sacrificing coverage.','Excluding public-domain controls: epsilon-1 COUNT simulation certifies 488/1,760 instances with zero errors versus 523 serious ungated errors; epsilon-0.5 certifies 480/0.','320 correlated simulated synopses; seeded float research noise, not certified DP. No unretained source-port query is certified.')
study(15,'COUNT mechanism review','engineering','Established exact encoding/bounds and a provisional integer API path.','OpenDP 0.16.0 integer-vector smoke: 4,352 signed coordinates; map epsilon 1 and 0.5 at sensitivity 2. Conservative integer radii 38 and 76.','API/proof-source identity checks do not complete component vetting, entropy/build assurance or deployment privacy.')
study(16,'Full ToN V2 source admission','engineering','Acquired and validated the second source; prepared the original cohort.','168,120,179-byte ZIP; 2,676,491,000-byte member; 16,940,496 records; exact 45-column width and eight selected numeric fields validated.','Acquisition/encoding evidence, not query accuracy or private release. Source positions are not independent flows/users/timestamps.')
study(17,'COUNT comparison infrastructure','engineering','Implemented matched arms and a stronger summary control.','Generator, summary, simple/learned hybrids, retained-only workers and caps tested on invented records. Adaptive-summary certificate containment exposed a weak-baseline risk.','A Python read guard is not OS isolation. No real accuracy was measured at this infrastructure stage.')
study(18,'ToN COUNT candidate construction','engineering','Constructed the archive’s own four noisy measurement artifacts once.','Full/split fixed-star generators: 34,560 cells, 276,583 bytes each. Summaries: 4,352 cells, 34,922 bytes each. Conditional collection allocation totals epsilon 6.','Construction-only stage; actual accuracy is reported in study 19. Same hybrid pair is shared, not independently charged per gate.')
study(19,'Second-source COUNT evaluation','real','Negative primary result: hybrids did not beat stronger summaries.','Both hybrids answer 39/180 with zero errors; adaptive full summary 47/0. Generator-alone 180/86. Required nine-answer hybrid gain and learned-value criterion both fail.','One structured catalogue and one noisy snapshot. No certified method answers source-port questions; zero observed errors does not guarantee future risk.')
study(20,'SUM/MEAN feasibility specification','engineering','Made clipping, denominator and support constraints explicit.','At mean/cap 0.01, a conservative sufficient support is 15,314 full versus 30,628 split; at 0.001 it is 152,114 versus 304,228, exceeding N=20,000.','Public hypothetical arithmetic, not measured acceptance or necessary support. No noise, records or predictions were used at this stage.')
study(21,'Invented SUM/MEAN prototype','invented','Full budget passed; split-budget SUM failed and remains failed.','Full adaptive answers 18/84 SUM and 18/72 defined MEAN in every replicate, with zero serious errors. Split answers 16 for each; SUM misses its 17-answer hurdle in all five.','Adaptive has much larger matched native errors than midpoint. Rare, low-mean, partial-OTHER and source-port cases remain difficult.')
study(22,'Certified point-selection geometry','engineering','Proved coverage preservation and constrained minimax absolute error.','459 manual interval/domain cases; 336 feasible, 273 midpoint-preserved, 63 projected; 3,415 competitor checks. Individual-truth dominance has an explicit counterexample.','Standard one-dimensional constrained postprocessing, not a new mechanism. This proof is not a real-record MAE result.')
study(23,'Fresh floating-noise point comparison','invented','Large matched native-error gains against the old adaptive rule.','Same 26 answers per target/replicate. SUM MAE reduction 97.9–98.3%; MEAN 75.0–77.6%; criteria pass 5/5, zero observed serious errors.','Structured invented cases and seeded float noise. Paired sufficient statistics are correlated; no optimized-external-estimator or real-traffic claim.')
study(24,'Weighted integer implementation review','engineering','All six pinned native weighted API checks passed.','Verified grouped sensitivities 2, 2B, 2D; exact full/split scales/maps and i64 output. Flagged proof normalization and vetting/build/host questions.','Six library checks are not utility validation or independent security proof. Follow-up reconciliation is in study 26.')
study(25,'Actual integer-noise utility','invented','The precision gain survived actual pinned integer noise on invented data.','1,230 stored vector calls; five full-budget replicates pass for both targets. Same 28 answers: SUM MAE down 98.3–98.6%, MEAN down 81.4–83.6%; zero serious errors.','Different cases from study 23: 26→28 is not a coverage gain across studies. Still no real SUM/MEAN accuracy, new generator or private deployment claim.')
study(26,'Mechanism proof reconciliation','engineering','Reconciled the sign error locally and verified source-fix inclusion.','Correct positive normalizer matches the signed-geometric rejection argument. Three documentation locations identified. Pin is 18 commits after the identified rounding fix.','Component still requires contrib. Source ancestry is not wheel build attestation or completed independent vetting.')
study(27,'Deployment and full cost accounting','engineering','Expanded the cost inventory and defined the trusted boundary.','16 additional non-OS libraries add 13,083,488 bytes. Known candidate/runtime subtotal 281,199,569 bytes; whole review environment scope 292,332,081 bytes.','OS image and full process-tree memory remain unmeasured. The 62,128,128-byte worker snapshot preceded output serialization; deployment is incomplete.')
study(28,'Prospective real SUM/MEAN comparison','planned','Design frozen; no real trial, measurements or scores yet.','Reserved 20,000 source positions disjoint from the old COUNT cohort. 360 fresh queries, four controls including exact constrained WLS, five future full/split pairs and fixed criteria.','Image/wheel, adapter, isolation, full resource supervision and execution freeze remain pending. New rows have not been extracted. Source was already globally profiled.')


RET=[]
def retained(id,title,result,detail,limit,path):
    RET.append(dict(id=id,group='Earlier retention',title=title,kind='real',result=result,detail=detail,limit=limit,source=evidence_url(path,RETENTION)))
retained('R1','Generator plus selected summaries','No demonstrated hybrid advantage.','Final generator: COUNT MAE 497.54, SUM 0.998 MB. Summary: 224.27 and 2.965 MB. At 32 KiB hybrid equals generator; at 64 KiB it equals summary.','Final ranking reversed validation. Fixed validation choices were retained; these values are not directly comparable with later source blocks.','research/studies/01_generator_summary_hybrid/results/FINAL_RESULTS.md')
retained('R2','Consistency postprocessing','Standard constraints sharply improved weak clamping.','On fresh week-4 first 50k: COUNT MAE 313.76→19.36 and SUM 84.877→0.627 MB using the same noisy release.','Joint WLS was worse than sequential on this query utility. No new algorithm or extra private measurement is established.','research/studies/02_consistency_postprocessing/results/CONSISTENCY_RESULTS.md')
retained('R3','Public-workload privacy allocation','Fixed allocation heuristics did not beat corrected full grid.','On week-4 second 50k: full-grid 19.40 COUNT MAE / 0.687 MB SUM, versus uniform triple marginals 24.17 / 2.923 MB.','Not AIM or an optimized matrix mechanism; failure does not refute workload-aware measurements generally.','research/studies/03_workload_privacy_allocation/results/PRIVACY_ALLOCATION_RESULTS.md')
retained('R4','Adapted hierarchical baseline','Flat was more accurate; hierarchy was smaller.','On week-4 third 50k: flat 18.11 COUNT / 0.483 MB SUM; hierarchy 76.09 / 1.270 MB. Hierarchy 5,469–6,093 bytes, flat 7,352–7,935. Exact table 86,787 bytes, zero error, NONPRIVATE.','Hay-inspired categorical/SUM adaptation, not a complete published-paper reproduction. Different source block from R2/R3.','research/studies/04_hierarchical_baseline/results/HIERARCHICAL_RESULTS.md')
retained('R5','Actual Private-PGM / ToN V1 final','A larger marginal PGM trades more storage for lower error; no generator/hybrid beats flat.','Selected flat final MAE 8.8901 / 4.7849 at epsilon 1 / 2 (16/32/64 KiB caps); selected marginal PGM 7.1845 / 3.8332 at 128 KiB. Shared-grid PGM 9.0727 / 4.9587.','Actual pinned MBI used; AIM unexecuted. Different measurement strategies do not isolate inference. Disclosed recovery reused 158 terminal jobs and ran only 62 missing jobs.','research/COUNT_RECOVERY_RESULTS.md')

FOUNDATIONS=[]
def foundation(id,title,result,detail,limit,path,ref=RETENTION):
    FOUNDATIONS.append(dict(id=id,group='Foundations',title=title,kind='real' if id!='F6' else 'engineering',result=result,detail=detail,limit=limit,source=evidence_url(path,ref)))
foundation('F1','First CIDDS CPU pilot','Direct synopsis outperformed the small VAE on the narrow COUNT workload.','50k flows, 20 epochs, 24 development queries. Median COUNT absolute error: histogram 3.87; sampled table 5.01; basic VAE 44.81. Retained sizes 2,674 / 45,601 / 17,953 bytes.','One seed, narrow public groups, partly emulated contiguous source; not full PrvTel or matched-byte comparison.','research/studies/01_generator_summary_hybrid/results/PILOT_RESULTS.md')
foundation('F2','Reduced PrivBayes + correlation-VAE reproduction','Made the reduced CPU path run; distortion predates the VAE.','50k flows, 20 epochs, 24 queries. COUNT median absolute errors: direct PrivBayes 5.0; intermediate table 5.5; correlation VAE 26.25.','Adapted inputs/network, not paper results. Privacy accounting/support dependence and original model limitations remain.','research/studies/01_generator_summary_hybrid/methods/REPRODUCTION.md')
foundation('F3','Exact error attribution','Uniform-bin reconstruction and noisy tables were substantial bottlenecks.','TCP/80 byte SUM: truth 414,520; bin expectation 19,917,701; noisy BN expectation 102,427,776; VAE estimate 16,146,689.','Signed control contrasts are not additive error shares. A closer VAE answer may be bias cancellation.','research/studies/01_generator_summary_hybrid/results/ATTRIBUTION.md')
foundation('F4','Public log bins and bounded sums','Log bins and compact group statistics improved supported-query fidelity.','Nonzero-group SUM MAE: uniform counts 44.95 MB; log counts 3.30 MB; bounded group-sum alternatives about 1.02–1.03 MB. Group-only about 1.4–1.5 KB.','Five seeds on one window. Compact group summary cannot answer arbitrary byte-range queries; comparisons are not fully optimized equal-used-size curves.','research/studies/01_generator_summary_hybrid/results/REPRESENTATION_RESULTS.md')
foundation('F5','Broader four-field representation','Log encoding helped SUM, but COUNT and full noisy moments remained difficult.','Six 20-epoch runs; 92 development queries. Log VAE SUM MAE 10.19 MB versus uniform 181.62 MB; COUNT MAE 2,047.9 versus 2,197.1.','Different cell counts/layouts and possible bias cancellation. This is development evidence; broad noisy sum cells were poor.','research/studies/01_generator_summary_hybrid/results/FOUR_FIELD_RESULTS.md')
foundation('F6','NF-UNSW V2 CPU preprocessing review','Selected a usable internal preprocessing profile, not a VAE accuracy win.','On five development queries, grouped_1m at 20k rows has mean relative error 2.32%, max common COUNT error 0.96%, SUM error 9.04%. Clipping alone removes 13.87% of original bytes.','One draw per profile/size; raw-oracle selection is optimistic. The dated report’s queued GPU jobs are not counted as completed results here.','docs/PRIVACY_V2_CPU_RESULTS_2026-10-31.md',MAIN)


def point_ranges():
    data=[]
    for num,label in [(23,'Float diagnostic · study 23'),(25,'Native integer · study 25')]:
        prefix=f'docs/studies/{num:02}_'+('point_comparison' if num==23 else 'integer_noise_utility')+'/results/summary.json'
        x=load(prefix)
        for target in ['sum_bytes','mean_duration']:
            vals=[]
            for key,value in x['matched_exact_checks'].items():
                if key.startswith('full_') and key.endswith(target):
                    f=value['mae_reduction_fraction'];vals.append(100*f['numerator']/f['denominator'])
            assert len(vals)==5
            data.append(dict(study=num,label=label,target=target,minimum=min(vals),maximum=max(vals)))
    fig,axes=plt.subplots(1,2,figsize=(10.6,3.1),sharex=True)
    for ax,target,title in zip(axes,['sum_bytes','mean_duration'],['SUM · incoming bytes','MEAN · flow duration']):
        subset=[r for r in data if r['target']==target]
        for i,r in enumerate(subset):
            ax.plot([r['minimum'],r['maximum']],[i,i],color=COLORS['good'],lw=7,solid_capstyle='round')
            ax.scatter([(r['minimum']+r['maximum'])/2],[i],color=COLORS['good'],s=40)
            ax.text(r['minimum']-3,i,f"{r['minimum']:.1f}–{r['maximum']:.1f}%",ha='right',va='center',fontsize=10)
        ax.set_yticks([0,1],[r['label'] for r in subset]);ax.invert_yaxis();ax.set_xlim(0,102);ax.set_ylim(1.5,-.5)
        ax.set_title(title,loc='left',pad=15,fontweight='medium');ax.set_xlabel('Matched MAE reduction versus old adaptive (%)');ax.tick_params(axis='y',length=0)
        ax.grid(axis='x',alpha=.15)
    fig.tight_layout(w_pad=2)
    return data,svg(fig,'Within each invented-data study, matched native MAE reduction ranges across five replicates, compared with the original adaptive point. Ranges are not confidence intervals.')


def cost_figure():
    source('docs/studies/27_deployment_accounting/results/cost_inventory.json')
    parts=[('Candidate\ncomponents',610133),('Python',6830048),('Standard\nlibrary',22880377),('Constructor\npackages',237795523),('Added native\nlibraries',13083488),('Extra whole-\nvenv files',11132512),('Optional wheel\narchive',43346119)]
    fig,ax=plt.subplots(figsize=(10.6,3.9));base=0
    for i,(name,n) in enumerate(parts):
        ax.bar(i,n/1e6,bottom=base,color=COLORS['blue'] if i<4 else COLORS['gold'] if i<6 else '#aeb7bf',width=.62)
        base+=n/1e6
        ax.text(i,base+5,f'{base:.1f}',ha='center',fontsize=9)
    ax.axhline(314.5728,color='#8d7470',ls='--',lw=1);ax.text(-.4,317,'Historical 300 MiB known-disk cap',fontsize=9,color='#78625f')
    ax.set_xticks(range(len(parts)),[p[0] for p in parts],fontsize=9);ax.set_ylim(0,365);ax.set_ylabel('Cumulative logical file bytes · decimal MB')
    ax.set_axisbelow(True);ax.grid(axis='y',alpha=.12);fig.tight_layout()
    return svg(fig,'Accounting waterfall: selected known runtime plus candidate 281.2 MB, entire review-venv scope 292.3 MB, optional retained wheel archive brings that scope to 335.7 MB. Complete OS image is unmeasured.')


def pgm_figure():
    fig,ax=plt.subplots(figsize=(8.4,3.5));x=[0,1];w=.23
    for offset,name,values,color in [(-w,'Corrected flat',[8.8901,4.7849],COLORS['good']),(0,'Marginal Private-PGM',[7.1845,3.8332],COLORS['blue']),(w,'Shared-grid PGM control',[9.0727,4.9587],'#9ca9b5')]:
        ax.bar([v+offset for v in x],values,width=w*.94,color=color,label=name)
        for i,v in enumerate(values):ax.text(i+offset,v+.14,f'{v:.4f}',ha='center',fontsize=9)
    ax.set_xticks(x,['Conditional epsilon 1','Conditional epsilon 2']);ax.set_ylim(0,11.8);ax.set_ylabel('Final COUNT MAE · flows, lower is better')
    ax.legend(frameon=False,loc='upper right',fontsize=8);ax.set_axisbelow(True);ax.grid(axis='y',alpha=.12);fig.tight_layout()
    return svg(fig,'Earlier NF-ToN-IoT V1 final: marginal Private-PGM has lower COUNT MAE at the larger 128 KiB cap; measurements and storage differ from the corrected flat strategy.')


def support_figure():
    source('docs/studies/20_sum_mean_feasibility/README.md')
    x=[.001,.01,.1,.5,1];full=[152114,15314,1634,418,266]
    fig,ax=plt.subplots(figsize=(8.4,3.6));ax.loglog(x,full,'o-',label='Full-summary sufficient support',color=COLORS['blue']);ax.loglog(x,[2*v for v in full],'^--',label='Split-summary sufficient support',color=COLORS['gold'])
    ax.axhline(20000,color=COLORS['bad'],lw=1);ax.text(.0012,23500,'Public archive N = 20,000',color=COLORS['bad'],fontsize=9)
    ax.set_xlabel('Hypothetical true mean / public cap · logarithmic');ax.set_ylabel('Sufficient support · logarithmic');ax.legend(frameon=False,fontsize=8,loc='lower left');ax.grid(alpha=.12);fig.tight_layout()
    return svg(fig,'Public sufficient-support planning bounds rise sharply for small mean-to-cap ratios. These are sufficient error bounds, not necessary supports or observed certificate acceptance.')


def component_figure():
    fig,ax=plt.subplots(figsize=(8.4,2.5));names=['Simple + evidence','Learned + evidence'];values=[234613,1458909]
    ax.barh(names,[v/1e6 for v in values],color=[COLORS['good'],COLORS['blue']],height=.48);ax.invert_yaxis()
    for i,v in enumerate(values):ax.text(v/1e6+.025,i,f'{v:,} bytes',va='center',fontsize=10)
    ax.set_xlim(0,1.95);ax.set_xlabel('Declared retained components · decimal MB (shared runtime excluded)');ax.tick_params(axis='y',length=0);fig.tight_layout()
    return svg(fig,'On study 12, simple fallback retains 234,613 component bytes versus 1,458,909 for learned fallback, 83.9 percent fewer. Full runtime is excluded from both.')


RANGES_DATA,RANGES_SVG=point_ranges()
CHARTS=dict(point=RANGES_SVG,cost=cost_figure(),pgm=pgm_figure(),support=support_figure(),components=component_figure())
RECORDS=[*STUDIES,*RET,*FOUNDATIONS]
assert len(STUDIES)==28 and len(RET)==5 and len(FOUNDATIONS)==6
for record in RECORDS:assert all(record[k] for k in ('id','title','kind','result','detail','limit','source'))


def table_rows(rows):
    return ''.join(f'<tr><th scope="row">{html.escape(r["name"])}</th><td>{r["answers"]}/{r["n"]}</td><td>{r["good"]}</td><td>{r["bad"]}</td><td>{100*r["coverage"]:.1f}%</td><td>{100*r["risk"]:.1f}%</td></tr>' if r['risk'] is not None else f'<tr><th>{html.escape(r["name"])}</th><td>0/{r["n"]}</td><td>0</td><td>0</td><td>0%</td><td>Undefined</td></tr>' for r in rows)


def ledger_rows():
    out=[]
    for r in RECORDS:
        kind={'real':'Scored benchmark','invented':'Invented diagnostic','engineering':'Engineering / analysis','planned':'Design only'}[r['kind']]
        out.append(f'''<tr data-kind="{r['kind']}" data-group="{r['group']}"><td class="record-id">{r['id']}</td><td><strong>{html.escape(r['title'])}</strong><span class="scope-note">{r['group']}</span><span class="tag tag-{r['kind']}">{kind}</span></td><td><strong>{html.escape(r['result'])}</strong><p>{html.escape(r['detail'])}</p><details><summary>Scope and evidence</summary><p>{html.escape(r['limit'])}</p><a href="{r['source']}" target="_blank" rel="noopener">Open pinned source ↗</a></details></td></tr>''')
    return '\n'.join(out)


default=next(c for c in COMPARISONS if c['id']=='s12')
payload=dict(date=DATE,source_commit=MAIN,retention_commit=RETENTION,comparisons=COMPARISONS,records=RECORDS,point_ranges=RANGES_DATA)
template=(HERE/'page_template.html.in').read_text()
replacements={
    '{{DATE}}':DATE,'{{DEFAULT_CHART}}':default['charts']['all'],'{{DEFAULT_ROWS}}':table_rows(default['rows']['all']),
    '{{LEDGER_ROWS}}':ledger_rows(),'{{EXPLORER_OPTIONS}}':''.join(f'<option value="{c["id"]}"'+(' selected' if c is default else '')+f'>{html.escape(c["title"])}</option>' for c in COMPARISONS),
    '{{DATA}}':json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('</','<' + chr(92) + '/'),
    '{{SOURCES}}':'\n'.join(f'<li><a href="{v["url"]}" target="_blank" rel="noopener">{html.escape(v["path"])}</a><span>{v["commit"][:7]} · SHA-256 {v["sha256"][:12]}…</span></li>' for v in EVIDENCE.values())}
for key,value in CHARTS.items():replacements['{{CHART_'+key.upper()+'}}']=value
for key,value in replacements.items():template=template.replace(key,value)
assert not re.search(r'\{\{[A-Z_]+\}\}',template)
(HERE/'results_overview.html').write_text(template)
public_payload={k:v for k,v in payload.items() if k!='comparisons'}
public_payload['comparisons']=[{k:v for k,v in c.items() if k!='charts'} for c in COMPARISONS]
(HERE/'results_catalogue.json').write_text(json.dumps(public_payload,indent=2,ensure_ascii=False)+'\n')
manifest=dict(as_of=DATE,source_snapshots=dict(guardtel=MAIN,retention=RETENTION),records=len(RECORDS),guardtel_topics=28,retention_studies=5,foundation_records=6,comparisons=len(COMPARISONS),sources=[{k:v for k,v in item.items() if k!='raw'} for item in EVIDENCE.values()],html_sha256=hashlib.sha256((HERE/'results_overview.html').read_bytes()).hexdigest(),new_experiments_executed=0)
(HERE/'source_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps({k:manifest[k] for k in ('records','guardtel_topics','retention_studies','foundation_records','comparisons','new_experiments_executed')}))
