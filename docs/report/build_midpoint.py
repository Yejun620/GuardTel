"""Build a five-slide HTML checkup from closed, committed public results.

Only stored aggregate JSON and documentation are read. No experiment, oracle,
model, raw record or noise mechanism is invoked. Python standard library only.
"""
from fractions import Fraction
from pathlib import Path
import hashlib
import html
import json
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
COMMIT = '2efdbd681717e1a4417780bef1baeea20c1c60d8'
SOURCES = []


def read(path):
    raw = subprocess.check_output(['git', 'show', f'{COMMIT}:{path}'], cwd=ROOT)
    SOURCES.append({'path': path, 'commit': COMMIT,
                    'sha256': hashlib.sha256(raw).hexdigest()})
    return raw


def load(path):
    return json.loads(read(path))


def link(path, label):
    read(path)
    return (f'<a href="https://github.com/Yejun620/GuardTel/blob/{COMMIT}/{path}" '
            f'target="_blank" rel="noopener">{html.escape(label)} ↗</a>')


def rational(d):
    return Fraction(d['numerator'], d['denominator'])


cutoff = load('docs/results/mean_cutoff_v1/summary.json')
points = cutoff['roles']['cutoff_test']['operating_points']
old, new = points['old_cutoff'], points['new_cutoff']
assert old['total_queries'] == new['total_queries'] == 180
assert (old['answered'], new['answered']) == (17, 54)
assert old['serious_answered'] == new['serious_answered'] == 0
simple_result = load('docs/results/simple_evidence_v1/summary.json')
simple = simple_result['metrics']['simple_summary_fallback']
learned = simple_result['metrics']['learned_summary_fallback']
small = simple_result['storage']['simple_summary_fallback']['retained_bytes']
large = simple_result['storage']['learned_summary_fallback']['retained_bytes']
saving = 100 * (1 - small / large)
assert round(saving, 1) == 83.9
integer = load('docs/studies/25_integer_noise_utility/results/summary.json')
checks = integer['matched_exact_checks']
targets = {}
for key, title, unit, scale in [('sum_bytes', 'Totals', 'million bytes', 1_000_000),
                                ('mean_duration', 'Averages', 'minutes', 60_000)]:
    rows = [v for k, v in checks.items() if k.startswith('full_') and k.endswith(key)]
    assert len(rows) == 5
    assert all(r['matched_answer_count'] == 28 and r['all_adaptive_answers'] == 28
               and r['adaptive_serious'] == r['projected_serious'] == 0
               and r['integer_practical_criterion_passed'] for r in rows)
    before = [float(rational(r['adaptive_sum_absolute_error']) / 28 / scale) for r in rows]
    after = [float(rational(r['projected_sum_absolute_error']) / 28 / scale) for r in rows]
    reduction = [100 * float(rational(r['mae_reduction_fraction'])) for r in rows]
    targets[key] = {'title': title, 'unit': unit, 'before': before, 'after': after,
                    'reduction': reduction, 'remaining': [100 - x for x in reduction]}


def svg_begin(label, height):
    return (f'<svg viewBox="0 0 1000 {height}" role="img" '
            f'aria-label="{html.escape(label, quote=True)}" '
            'xmlns="http://www.w3.org/2000/svg">')


def text(x, y, content, **attrs):
    attributes = ' '.join(f'{k.replace("_", "-")}="{v}"' for k, v in attrs.items())
    return f'<text x="{x}" y="{y}" {attributes}>{html.escape(str(content))}</text>'


def coverage_chart():
    out = [svg_begin('Answered questions out of 180: original cutoff 17, separately calibrated cutoff 54. Both have zero observed serious errors.', 310)]
    for tick in (0, 45, 90, 135, 180):
        x = 230 + tick / 180 * 680
        out += [f'<line x1="{x}" y1="50" x2="{x}" y2="235" class="gridline"/>',
                text(x, 270, tick, text_anchor='middle', **{'class': 'axis'})]
    for y, label, row, color in [(80, 'Original rule', old, '#8b9ca3'),
                                  (170, 'Calibrated rule', new, '#167a67')]:
        width = row['answered'] / 180 * 680
        out += [text(205, y + 29, label, text_anchor='end', **{'class': 'plot-label'}),
                f'<rect x="230" y="{y}" width="680" height="43" fill="#e6ebe9"/>',
                f'<rect x="230" y="{y}" width="{width}" height="43" fill="{color}"/>',
                text(240 + width, y + 29, row['answered'], **{'class': 'plot-value'})]
    out += [text(570, 306, 'Questions · same 180-question test · zero-based scale', text_anchor='middle', **{'class': 'axis'}), '</svg>']
    return ''.join(out)


def storage_chart():
    out = [svg_begin('Declared retained component storage: learned fallback 1,458,909 bytes; simple fallback 234,613 bytes. Shared runtime excluded.', 305)]
    for tick in (0, .5, 1, 1.5):
        x = 230 + tick / 1.5 * 680
        out += [f'<line x1="{x}" y1="40" x2="{x}" y2="225" class="gridline"/>',
                text(x, 262, f'{tick:g}', text_anchor='middle', **{'class': 'axis'})]
    for y, label, value, color in [(65, 'Learned + summary', large, '#8b9ca3'),
                                   (158, 'Simple + summary', small, '#167a67')]:
        width = value / 1_500_000 * 680
        out += [text(205, y + 29, label, text_anchor='end', **{'class': 'plot-label'}),
                f'<rect x="230" y="{y}" width="{width}" height="43" fill="{color}"/>',
                text(230 + min(width / 2, 330), y + 29, f'{value / 1_000_000:.3f}', text_anchor='middle', fill='white', **{'class': 'plot-value'})]
    out += [text(570, 301, 'Declared component storage · MB (1 MB = 1,000,000 bytes)', text_anchor='middle', **{'class': 'axis'}), '</svg>']
    return ''.join(out)


def precision_chart():
    out = [svg_begin('Matched average error with the original rule indexed to 100 in each trial. Projected totals retain 1.4 to 1.7 percent of original error; averages retain 16.4 to 18.6 percent. Ranges span five full-summary invented-data replicates.', 310)]
    for tick in (0, 25, 50, 75, 100):
        x = 230 + tick / 100 * 650
        out += [f'<line x1="{x}" y1="40" x2="{x}" y2="233" class="gridline"/>',
                text(x, 267, tick, text_anchor='middle', **{'class': 'axis'})]
    for y, name, key in [(60, 'Totals', 'sum_bytes'), (158, 'Averages', 'mean_duration')]:
        values = targets[key]['remaining']; lo, hi = min(values), max(values)
        mid = (lo + hi) / 2
        out += [text(205, y + 31, name, text_anchor='end', **{'class': 'plot-label'}),
                f'<rect x="230" y="{y}" width="650" height="14" fill="#b9c4c8"/>',
                f'<rect x="230" y="{y+23}" width="{mid / 100 * 650}" height="27" fill="#167a67"/>',
                f'<line x1="{230+lo/100*650}" y1="{y+36}" x2="{230+hi/100*650}" y2="{y+36}" stroke="#153d35" stroke-width="3"/>',
                text(245 + hi / 100 * 650, y + 45, f'{lo:.1f}–{hi:.1f}', **{'class': 'plot-value'})]
    out += [text(555, 305, 'Error index · earlier adaptive calculation = 100 · lower is better', text_anchor='middle', **{'class': 'axis'}), '</svg>']
    return ''.join(out)


links = {
    '07': link('docs/studies/07_mean_cutoff_transfer/README.md', 'Study 07'),
    '12': link('docs/studies/12_simple_gate_and_evidence/README.md', 'Study 12'),
    '25': link('docs/studies/25_integer_noise_utility/README.md', 'Study 25'),
    '19': link('docs/studies/19_ton_count_evaluation/README.md', 'Second-source result'),
    '28': link('docs/studies/28_ton_sum_mean_design/README.md', 'Next comparison design'),
}
quality_rows = ''.join(
    f'<tr><th scope="row">{name}</th><td>{r["answered"]}/360</td>'
    f'<td>{r["within_tolerance"]}</td><td>{r["serious_answered"]}</td></tr>'
    for name, r in [('Simple + summary', simple), ('Learned + summary', learned)])
precision_rows = ''.join(
    f'<tr><th scope="row">{r["title"]}<small>{r["unit"]}</small></th>'
    f'<td>{min(r["before"]):.2f}–{max(r["before"]):.2f}</td>'
    f'<td>{min(r["after"]):.2f}–{max(r["after"]):.2f}</td>'
    f'<td>{min(r["reduction"]):.1f}–{max(r["reduction"]):.1f}%</td></tr>'
    for r in targets.values())

TEMPLATE = r'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="description" content="GuardTel mid-point presentation: three findings about answer coverage, storage tradeoffs and numerical precision.">
<title>GuardTel · Three findings for the mid-point checkup</title>
<style>
:root{color-scheme:light;--paper:#f6f4ef;--ink:#20343c;--muted:#52666d;--line:#d4deda;--green:#167a67;--orange:#a35d24;--sans:Arial,Helvetica,sans-serif}
*{box-sizing:border-box}body{margin:0;background:var(--paper);color:var(--ink);font-family:var(--sans);line-height:1.4}button,a{touch-action:manipulation}a{color:#246252;text-underline-offset:4px}button{font:inherit;cursor:pointer}button:disabled{cursor:default;opacity:.4}button:focus-visible,a:focus-visible{outline:3px solid #a87336;outline-offset:4px}
.topbar{max-width:1360px;margin:auto;padding:17px 32px;display:flex;justify-content:space-between;align-items:center;gap:20px;border-bottom:1px solid var(--line);font-size:14px}.topbar span{color:var(--muted)}.topbar a{text-decoration:none}.slides{max-width:1360px;margin:auto}.slide{padding:36px 52px 28px;min-height:calc(100svh - 126px);display:flex;flex-direction:column;gap:22px;border-bottom:1px solid var(--line)}.deck .slide[hidden]{display:none}.kicker{color:var(--green);font-size:14px;font-weight:700;letter-spacing:.08em;text-transform:uppercase}.kicker.lab{color:var(--orange)}h1,h2,h3,p,figure{margin:0}h1{font-size:clamp(40px,5.5vw,72px);line-height:1.06;letter-spacing:-.045em;max-width:1000px}h2{font-size:clamp(32px,3.6vw,49px);line-height:1.1;letter-spacing:-.035em;max-width:1120px}h3{font-size:23px;letter-spacing:-.015em}p{font-size:22px}.subtitle{font-size:22px;color:var(--muted);max-width:1080px}.hero-lead{font-size:26px;max-width:1060px}.opening{justify-content:center;gap:29px}.opening .intro{max-width:930px;color:var(--muted);font-size:23px}.agenda{display:flex;gap:36px;padding-top:23px;border-top:1px solid var(--line);margin-top:6px}.agenda a{flex:1;text-decoration:none;color:var(--ink);font-size:21px}.agenda strong{display:block;font-size:36px;line-height:1.2;color:var(--green);margin-bottom:7px}.agenda small{display:block;font-size:14px;color:var(--muted);margin-top:8px}.twocol{display:grid;grid-template-columns:minmax(0,1.65fr) minmax(250px,.8fr);gap:40px;align-items:center}.equal{grid-template-columns:1fr 1fr}.big{font-size:clamp(50px,5.2vw,74px);line-height:1.03;letter-spacing:-.06em;color:var(--green);font-weight:700}.stat-label{font-size:21px;margin-top:12px}.support{font-size:19px;color:var(--muted);margin-top:14px}.claim{border-left:3px solid var(--green);padding-left:20px;margin-top:auto;max-width:1110px;font-size:22px}.caveat{font-size:16px;color:var(--muted);max-width:1190px}.source{font-size:14px;color:var(--muted);display:flex;gap:14px;flex-wrap:wrap;align-items:baseline}.chart{overflow-x:auto}svg{width:100%;height:auto;display:block;min-width:490px;font-family:var(--sans)}.gridline{stroke:#dce3e0;stroke-width:1}.axis{font-size:19px;fill:#53686f}.plot-label{font-size:22px;fill:#20343c}.plot-value{font-size:22px;font-weight:700}.legend{font-size:16px;color:var(--muted);display:flex;gap:22px;align-items:center;margin-top:5px}.swatch{display:inline-block;width:16px;height:12px;background:#b9c4c8;margin-right:7px}.swatch.new{background:var(--green)}.table-wrap{overflow-x:auto}table{width:100%;border-collapse:collapse;font-size:19px;font-variant-numeric:tabular-nums}th,td{padding:11px 12px;border-bottom:1px solid var(--line);text-align:right}th:first-child{text-align:left}thead th{font-weight:400;color:var(--muted);font-size:16px}tbody th{font-weight:600}th small{display:block;font-size:14px;font-weight:400;color:var(--muted)}.compact{font-size:18px}.compact th,.compact td{padding:10px}.takeaways{display:grid;grid-template-columns:1fr 1fr;gap:46px}.takeaways h3{margin-bottom:12px}.takeaways p{font-size:21px}.takeaways p+p{margin-top:20px}.next{padding-top:22px;border-top:1px solid var(--line);font-size:23px}.next strong{color:var(--green)}.notes{display:none;font-size:17px;color:var(--muted);padding-top:15px;border-top:1px dashed var(--line)}.show-notes .notes{display:block}.notes p{font-size:17px}.notes p+p{margin-top:10px}.controls{position:sticky;bottom:0;background:#f6f4eff8;backdrop-filter:blur(8px);border-top:1px solid var(--line);display:flex;justify-content:space-between;align-items:center;gap:16px;padding:12px 25px;z-index:3;font-size:14px}.control-group{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.controls button{background:transparent;color:var(--ink);padding:8px 12px;border:1px solid #b9c8c0;border-radius:4px}.progress{min-width:58px;text-align:center;font-variant-numeric:tabular-nums}.deck:not(.overview) .controls .view-help{color:var(--muted)}.overview .slide{min-height:0;padding-block:42px}.overview .controls{position:sticky}.noscript{padding:15px 30px;background:#eee4cd}
@media(min-width:901px) and (max-height:800px){.slide{gap:12px;padding-top:28px;padding-bottom:22px}.opening{gap:23px}.compact th,.compact td{padding:8px 10px}.support{margin-top:10px}}
@media(min-width:1500px){.slide{justify-content:center;gap:27px}.claim{margin-top:7px}}
@media(max-width:900px){.slide{padding:28px;gap:21px}.twocol,.equal,.takeaways{grid-template-columns:1fr;gap:22px}.twocol .side{display:flex;gap:22px;align-items:center}.big{font-size:54px}.side .stat-label{margin:0}.side .support{font-size:17px;max-width:390px}p,.subtitle,.claim,.hero-lead{font-size:21px}.agenda{gap:20px}.agenda a{font-size:18px}.agenda strong{font-size:29px}.opening{min-height:calc(100svh - 140px)}.plot-label{font-size:23px}.controls .view-help{display:none}.claim{margin-top:5px}}
@media(max-width:560px){.topbar{padding:14px 18px;font-size:12px}.topbar span{max-width:145px;text-align:right}.slide{padding:26px 18px}.agenda{flex-direction:column;gap:20px}.agenda strong{display:inline;margin-right:10px}.agenda small{margin-top:3px}.twocol .side{display:block}.side .stat-label{margin-top:8px}.controls{padding:10px 12px;gap:8px}.controls button{padding:8px;font-size:12px}.controls [data-action="fullscreen"]{display:none}.controls .control-group{gap:5px}.claim{font-size:20px}.caveat{font-size:15px}table{font-size:17px}.takeaways p,.next{font-size:20px}}
@media print{body{background:white}.topbar,.controls,.noscript{display:none}.slide,.deck .slide[hidden]{display:flex!important;break-after:page;min-height:0;padding:20px 24px;gap:20px}.slide:last-child{break-after:auto}.notes{display:none!important}h1{font-size:45px}h2{font-size:33px}p,.subtitle,.claim{font-size:18px}.twocol{grid-template-columns:1.5fr 1fr}.equal,.takeaways{grid-template-columns:1fr 1fr}.big{font-size:48px}.side .stat-label{font-size:19px}.support{font-size:16px}table,.compact{font-size:15px}.caveat,.source{font-size:12px}svg{min-width:0}a{color:inherit;text-decoration:none}.opening{justify-content:center;min-height:165mm}.agenda{flex-direction:row}.agenda a{font-size:18px}.agenda strong{font-size:28px}.takeaways p,.next{font-size:18px}@page{size:A4 landscape;margin:12mm}}
</style>
</head><body>
<header class="topbar"><strong>GuardTel · Mid-point checkup</strong><span>Bilol · 18 November 2026</span><a href="results_overview.html" target="_blank" rel="noopener">Full evidence ↗</a></header>
<noscript><p class="noscript">All five slides are shown below. Enable JavaScript for slide navigation.</p></noscript>
<main class="slides" aria-label="Research checkup presentation">
<section class="slide opening" id="slide-1" aria-labelledby="title-1">
  <p class="kicker">Research question</p>
  <h1 id="title-1">Which answers can we trust after keeping less data?</h1>
  <p class="hero-lead">PrvTel keeps an AI model that generates artificial network records. GuardTel studies when to answer a question, when to decline, and whether saved counts and totals help.</p>
  <div class="agenda" aria-label="Jump to a finding">
    <a href="#slide-2"><strong>+37</strong>Useful average-value answers<small>Real records · calibration study</small></a>
    <a href="#slide-3"><strong>83.9%</strong>Less retained component storage<small>Real records · a cost/quality tradeoff</small></a>
    <a href="#slide-4"><strong>98.3–98.6%</strong>Lower matched error in totals<small>Invented records · controlled experiment</small></a>
  </div>
  <p class="caveat">Each finding comes from a separate study. These figures are not one combined performance score.</p>
  <aside class="notes"><p>Opening: Network records describe connections, bytes and duration. The goal is to keep less information while still answering useful questions. An artificial copy can miss real groups, so an answer can sound plausible and still be wrong.</p><p>Suggested flow: explain the problem, spend about one minute on each finding, then describe the next decisive test.</p></aside>
</section>
<section class="slide" id="slide-2" aria-labelledby="title-2">
  <p class="kicker">Finding 1 · Real records · Study 07</p>
  <h2 id="title-2">Better calibration kept 37 more useful answers</h2>
  <p class="subtitle">Same model and numerical estimates. Only the rule for deciding when to answer changed.</p>
  <div class="twocol">
    <figure class="chart">@@COVERAGE@@<figcaption class="legend"><span><i class="swatch new"></i>Answered within tolerance</span><span>Pale remainder: declined or undefined estimate</span></figcaption></figure>
    <div class="side"><div><p class="big">17 → 54</p><p class="stat-label">answers out of 180</p></div><p class="support">Coverage rose from 9.4% to 30.0%.<br><strong>0 observed serious errors</strong> under both rules.</p></div>
  </div>
  <p class="claim">A separate calibration stage reduced unnecessary refusals on this test.</p>
  <p class="caveat">“Within tolerance” permits up to 50% stabilized relative error; it does not mean exact. This was a new query mix on an already inspected archive, not an independent network. Zero observed errors does not guarantee future accuracy.</p>
  <p class="source">@@LINK07@@<span>180 test questions; 79 had defined synthetic estimates. Coverage above uses all 180.</span></p>
  <aside class="notes"><p>Explain: The old rule was overly cautious. The new rule kept all 17 previous answers and added 37 acceptable answers, without changing any point estimate. A larger, separate calibration pool had 194 defined examples rather than 30.</p><p>Do not call this an AI accuracy improvement: it changes which questions get answered. At the same answer quota, the rankings are unchanged.</p></aside>
</section>
<section class="slide" id="slide-3" aria-labelledby="title-3">
  <p class="kicker">Finding 2 · Real records · Study 12</p>
  <h2 id="title-3">A simple method used 83.9% less storage</h2>
  <p class="subtitle">Same generator and saved statistics; simple versus learned decision rules.</p>
  <div class="twocol equal">
    <figure class="chart">@@STORAGE@@<figcaption class="caveat">Exact bytes: simple @@SMALL@@; learned @@LARGE@@. Shared Python/runtime excluded.</figcaption></figure>
    <div class="table-wrap"><table><caption class="support" style="text-align:left;margin:0 0 12px">Same 360-question workload</caption><thead><tr><th>Method</th><th>Answers</th><th>Within<br>tolerance</th><th>Serious<br>errors</th></tr></thead><tbody>@@QUALITY_ROWS@@</tbody></table><p class="support">The simple option kept two fewer within-tolerance answers and made one more serious error.</p></div>
  </div>
  <p class="claim">The smaller option was competitive. The learned method retained a small quality advantage on this workload.</p>
  <p class="caveat">Cost/quality tradeoff, not statistical equivalence. This is a nonprivate, structured workload. Exact-summary answers partly lower the combined error rate.</p>
  <p class="source">@@LINK12@@<span>Same inspected archive; fresh structured queries. Storage covers declared retained components, not a full installed system.</span></p>
  <aside class="notes"><p>Explain: We tested whether a more complicated learned gate earns its extra storage. Simple fallback stored 234,613 bytes versus 1,458,909 bytes. It produced 215 within-tolerance answers and four serious errors, versus 217 and three.</p><p>The workload intentionally includes questions supported by the retained summary. The result does not establish a universal winner, a production speedup or a privacy guarantee.</p></aside>
</section>
<section class="slide" id="slide-4" aria-labelledby="title-4">
  <p class="kicker lab">Finding 3 · Invented records · Study 25 · Full summary budget</p>
  <h2 id="title-4">Projected midpoint reduced matched numerical error</h2>
  <p class="subtitle">Same noisy summary, same 28 answered cases per target; five trials.</p>
  <div class="twocol equal">
    <figure class="chart">@@PRECISION@@<figcaption class="legend"><span><i class="swatch"></i>Earlier calculation</span><span><i class="swatch new"></i>Projected midpoint</span></figcaption></figure>
    <div class="table-wrap"><table class="compact"><caption class="support" style="text-align:left;margin:0 0 12px">Average absolute error · range across five trials</caption><thead><tr><th>Target / unit</th><th>Earlier</th><th>Projected</th><th>Reduction</th></tr></thead><tbody>@@PRECISION_ROWS@@</tbody></table><p class="support">28/84 total-value cases and 28/72 defined average-value cases answered in every trial; zero observed serious errors.</p></div>
  </div>
  <p class="claim">The precision gain survived actual integer noise on invented records. Both targets passed the preset criteria in all five trials.</p>
  <p class="caveat">Ranges are trial minima/maxima, not confidence intervals. Cases share statistics and noise. The earlier rule has a known weakness; this is not a comparison against the best estimator. Even the improved average-duration error was about 6–7 minutes. Real-data totals/averages remain untested.</p>
  <p class="source">@@LINK25@@<span>Matched average absolute error on the same questions; duration converted from milliseconds to minutes.</span></p>
  <aside class="notes"><p>Explain: The saved information and the answered questions stay the same; we choose a better numerical point inside the allowed interval. This separates a true matched point-error reduction from the answer-selection gain in finding 1.</p><p>The graph indexes each original trial’s error to 100. Green bars use the middle of the observed range; the short dark line spans all five trials. The table shows actual units. The low and high numbers in different columns need not come from the same trial.</p><p>Projected midpoint keeps the simpler midpoint’s 26 answers unchanged and adds two harder paired-shape cases. This does not establish a novel general algorithm, independent observations, guaranteed privacy or a real-traffic gain.</p></aside>
</section>
<section class="slide" id="slide-5" aria-labelledby="title-5">
  <p class="kicker">Mid-point conclusion</p>
  <h2 id="title-5">Useful progress, with a clear test still ahead</h2>
  <div class="takeaways">
    <div><h3>What the evidence supports</h3><p>Calibration can improve how much we answer on a fixed query mix.</p><p>Simple decision rules and retained statistics deserve strong baseline comparisons.</p><p>Numerical point selection can substantially improve errors in controlled examples.</p></div>
    <div><h3>What it does not establish</h3><p>A universal win: on another real source, a summary alone answered <strong>47/180</strong> counting questions versus <strong>39/180</strong> for either hybrid, all with zero observed serious errors.</p><p>The original final still had <strong>20 serious errors in 51 answers</strong>. Later studies do not erase that result.</p><p>Complete privacy, a new best generator, or a deployable system with all costs measured.</p></div>
  </div>
  <p class="next"><strong>Next:</strong> test totals and averages on real records against stronger summary controls. The questions and success criteria are fixed; execution setup remains unfinished. No real SUM/MEAN trial has run.</p>
  <p class="source">@@LINK19@@ @@LINK28@@<a href="executive_summary.html" target="_blank" rel="noopener">Plain-language summary ↗</a></p>
  <aside class="notes"><p>Close: We have evidence for specific improvements and for cases where a simpler approach is better. We should be willing to lose the next comparison. Its success criteria include at least 20% lower matched error than both adaptive and constrained consistency controls, with useful coverage and reliability conditions, in at least four of five replicates per target.</p><p>Trusted ingest, isolated serving, complete memory/image accounting and native binary review still need work. The new real-data design is not permission to reopen any completed final.</p></aside>
</section>
</main>
<nav class="controls" aria-label="Presentation controls">
  <div class="control-group"><button id="previous" type="button" aria-label="Previous slide">← Back</button><span id="counter" class="progress" aria-live="polite">1 / 5</span><button id="next" type="button" aria-label="Next slide">Next →</button><span class="view-help">Arrow keys to navigate</span></div>
  <div class="control-group"><button type="button" id="notes-toggle" aria-pressed="false">Speaker notes</button><button type="button" id="view-toggle" aria-pressed="false">Show all</button><button type="button" data-action="fullscreen" id="fullscreen">Fullscreen</button><button type="button" id="print">Print / PDF</button></div>
</nav>
<script type="application/json" id="evidence">@@EVIDENCE@@</script>
<script>
(()=>{
  'use strict';
  const slides=Array.from(document.querySelectorAll('.slide'));
  const prev=document.getElementById('previous'),next=document.getElementById('next');
  const counter=document.getElementById('counter'),view=document.getElementById('view-toggle');
  const notes=document.getElementById('notes-toggle');
  let current=0,all=false;
  document.body.classList.add('deck');
  function show(index,updateHash=true){
    current=Math.max(0,Math.min(slides.length-1,index));
    slides.forEach((slide,i)=>{slide.hidden=!all&&i!==current;});
    counter.textContent=`${current+1} / ${slides.length}`;
    prev.disabled=current===0;next.disabled=current===slides.length-1;
    if(updateHash){try{history.replaceState(null,'',`#slide-${current+1}`);}catch{}}
    if(all)slides[current].scrollIntoView({behavior:'instant'});
    else window.scrollTo({top:0,behavior:'instant'});
  }
  function fromHash(){const i=slides.findIndex(s=>`#${s.id}`===location.hash);show(i<0?0:i,false);}
  prev.addEventListener('click',()=>show(current-1));next.addEventListener('click',()=>show(current+1));
  document.addEventListener('keydown',event=>{
    if(event.altKey||event.ctrlKey||event.metaKey||event.target.closest('input,textarea,select,[contenteditable]'))return;
    if(['ArrowRight','PageDown','ArrowLeft','PageUp','Home','End'].includes(event.key)){
      event.preventDefault();show(event.key==='Home'?0:event.key==='End'?slides.length-1:current+(['ArrowRight','PageDown'].includes(event.key)?1:-1));
    }
  });
  document.querySelectorAll('a[href^="#slide-"]').forEach(a=>a.addEventListener('click',event=>{
    event.preventDefault();show(slides.findIndex(s=>`#${s.id}`===a.getAttribute('href')));
  }));
  notes.addEventListener('click',()=>{const open=document.body.classList.toggle('show-notes');notes.setAttribute('aria-pressed',String(open));});
  view.addEventListener('click',()=>{all=!all;document.body.classList.toggle('overview',all);view.setAttribute('aria-pressed',String(all));view.textContent=all?'Slide view':'Show all';show(current);});
  document.getElementById('fullscreen').addEventListener('click',async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await document.documentElement.requestFullscreen();}catch{}});
  document.getElementById('print').addEventListener('click',()=>window.print());
  window.addEventListener('hashchange',fromHash);fromHash();
})();
</script>
</body></html>
'''

evidence = {'source_commit': COMMIT, 'sources': SOURCES,
            'finding_1': {'old': 17, 'new': 54, 'queries': 180, 'serious': [0, 0]},
            'finding_2': {'simple_bytes': small, 'learned_bytes': large,
                          'saving_percent': saving}, 'finding_3': targets,
            'new_experiments_executed': 0}
replacements = {'@@COVERAGE@@': coverage_chart(), '@@STORAGE@@': storage_chart(),
                '@@PRECISION@@': precision_chart(), '@@QUALITY_ROWS@@': quality_rows,
                '@@PRECISION_ROWS@@': precision_rows,
                '@@SMALL@@': f'{small:,}', '@@LARGE@@': f'{large:,}',
                '@@EVIDENCE@@': json.dumps(evidence, ensure_ascii=False).replace('</', '<' + chr(92) + '/')}
replacements.update({f'@@LINK{k}@@': v for k, v in links.items()})
output = TEMPLATE
for key, value in replacements.items():
    output = output.replace(key, value)
assert not re.search(r'@@[A-Z0-9_]+@@', output)
(HERE / 'midpoint_checkup.html').write_text(output)
print(json.dumps({'slides': 5, 'findings': 3, 'source_blobs': len(SOURCES),
                  'new_experiments_executed': 0,
                  'output': str(HERE / 'midpoint_checkup.html')}))
