#!/usr/bin/env python3
"""Postprocess sealed decisions; export figures and a clean-tree CPU replay.

No policy fitting, final reexecution, raw-record reads or model promotion.
"""
from collections import defaultdict
import hashlib
import html
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]
OUT = ROOT/'runs/team_research_2026-11-26'
REPORT = ROOT/'docs/results/team_research_2026-11-26'


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')


def package_candidate(selected, manifest):
    if selected['kind'] != 'grid':
        raise ValueError('This minimal exporter is for a synopsis-only candidate; do not silently substitute another method')
    level = selected['level']
    target = ROOT/'artifacts/research/general_summary_v1'
    if target.exists():
        raise FileExistsError('Preserve existing exported candidate')
    (target/'retained').mkdir(parents=True)
    for name in ('cells.npz', 'metadata.json'):
        shutil.copyfile(ROOT/manifest['grids'][level]['path']/name, target/'retained'/name)
    for name in ('app/__init__.py', 'app/grid_synopsis.py', 'app/query_dsl.py',
                 'src/guardtel/__init__.py', 'src/guardtel/query.py'):
        destination = target/name; destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/name, destination)
    save(target/'contract.json', dict(serious_error=manifest['contract']['serious_error'],
                                      archive_rows=100000, privacy_guarantee_claimed=False))
    qs = json.loads((ROOT/manifest['definitions']['suites']['development']['path']).read_text())['queries'][:6]
    rows = json.loads((OUT/'development'/('grid_'+level+'.json')).read_text())[:6]
    save(target/'public_replay.json', [dict(query=q, estimate=r['estimate'], interval=r['interval']) for q, r in zip(qs, rows)])
    script = '''"""Retained-only CPU replay. No raw records, weights or network required."""
import argparse, json, sys
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path[:0]=[str(root),str(root/'src')]
from app.grid_synopsis import GridSynopsis
from app.query_dsl import parse
service=GridSynopsis(root/'retained')
contract=json.loads((root/'contract.json').read_text())
parser=argparse.ArgumentParser()
parser.add_argument('--query',default='count where L4_SRC_PORT = 80 and OUT_PKTS >= 8')
parser.add_argument('--self-check',action='store_true')
args=parser.parse_args()
if args.self_check:
    cases=json.loads((root/'public_replay.json').read_text())
    for case in cases:
        row=service.ask(case['query'],contract)
        assert row['estimate']==case['estimate'] and row['interval']==case['interval']
    print(json.dumps(dict(passed=True,public_cases=len(cases),raw_archive_present=(root/'data').exists())))
else:
    print(json.dumps(service.ask(parse(args.query),contract),indent=2))
'''
    (target/'run.py').write_text(script)
    (target/'requirements.txt').write_text('numpy=='+importlib.metadata.version('numpy')+'\n')
    (target/'RUN.txt').write_text(
        'Validated with Python3.12 and the pinned NumPy dependency.\n'
        'Install requirements in your chosen environment, then:\n'
        'python -B run.py --self-check\n'
        'python -B run.py --query "count where L4_SRC_PORT = 80 and OUT_PKTS >= 8"\n'
        'The payload is exact NON-PRIVATE binned counts/sums, not a DP release.\n'
        'Conservative intervals can cause abstention. A zero serious-error count does not imply every estimate equals truth.\n'
        'The figures exclude the shared Python/NumPy installed environment.\n')
    files = {str(p.relative_to(target)): dict(sha256=sha(p), bytes=p.stat().st_size)
             for p in target.rglob('*') if p.is_file()}
    save(target/'manifest.json', dict(selected_level=level, files=files, selection_sha256=sha(OUT/'selection.json'),
                                     privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False,
                                     source='Original archive aggregated into public bins; no row IDs or model weights'))
    archive_path = target.with_suffix('.zip')
    with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(target.rglob('*')):
            if path.is_file():
                info=zipfile.ZipInfo(str(path.relative_to(target)),date_time=(1980,1,1,0,0,0))
                archive.writestr(info,path.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    # Unpack a minimal source/data inventory, with no project checkout or raw data.
    with tempfile.TemporaryDirectory(prefix='guardtel_clean_research_') as temporary:
        clean = Path(temporary)
        with zipfile.ZipFile(archive_path) as archive: archive.extractall(clean)
        result = subprocess.run([sys.executable, '-I', '-B', str(clean/'run.py'), '--self-check'],
                                 cwd=clean, capture_output=True, text=True, timeout=30)
        if result.returncode: raise RuntimeError('Clean-tree replay failed: '+result.stderr)
        status = json.loads(result.stdout)
        if not status['passed'] or status['raw_archive_present']: raise AssertionError('Clean replay boundary failed')
        query = subprocess.run([sys.executable, '-I', '-B', str(clean/'run.py')], cwd=clean,
                                capture_output=True, text=True, timeout=30)
        if query.returncode: raise RuntimeError(query.stderr)
        json.loads(query.stdout)
    return dict(path=str(archive_path.relative_to(ROOT)), bytes=archive_path.stat().st_size,
                source_and_data_bytes=sum(p.stat().st_size for p in target.rglob('*') if p.is_file()),
                sha256=sha(archive_path), clean_tree_replay=status,
                environment='Same installed Python/NumPy, isolated source tree; no fresh dependency installation tested')


def secondary_and_bootstrap(selected):
    from guardtel.metrics import serious
    from scripts.analyze_team_uncertainty import paired_bootstrap
    manifest = json.loads((OUT/'manifest.json').read_text())
    directory = OUT/'fresh_final'
    if not (directory/'report.json').exists(): return {}
    reports = json.loads((directory/'report.json').read_text())
    labels = json.loads((directory/'offline_truth.json').read_text())
    level = selected['level']
    grid = json.loads((directory/('grid_'+level+'.json')).read_text())
    models = {s: json.loads((directory/f'n20000_seed{s}.json').read_text()) for s in (42,43,44)}
    result = {}
    offset = 0
    for name, suite in reports['suites'].items():
        sl = slice(offset, offset+suite['queries']); offset += suite['queries']
        errors = defaultdict(list); groups=defaultdict(lambda:np.zeros(4,int)); strata={}
        for i in range(sl.start, sl.stop):
            q=grid[i]['query']; point=grid[i]['estimate']; truth=labels[q['id']]['truth']
            if point is not None:errors[q['aggregate']['function']].append(abs(point-truth))
            for seed, rows in models.items():
                baseline=rows[i]['estimates']['hybrid']
                a=baseline is not None; c=point is not None
                b=bool(serious(baseline,truth,q,manifest['contract'])) if a else False
                d=bool(serious(point,truth,q,manifest['contract'])) if c else False
                groups[q['group']]+=np.array([a,b,c,d],int);strata[q['group']]=q['stratum']
        bootstrap=paired_bootstrap(list(groups.values()),[strata[g] for g in groups],10000,seed=2026112602)
        result[name]=dict(answered_only_MAE={k:float(np.mean(v)) for k,v in errors.items()},
                          exact_bound_queries=sum(r['exact'] for r in grid[sl]),
                          bootstrap_selected_minus_original_hybrid=bootstrap,
                          bootstrap_scope='Paired predicate groups, fixed archive and three fixed models; repeated synopsis answers are not independent datasets')
    save(OUT/'secondary_metrics.json',result)
    return result


def figures(development):
    os.environ.setdefault('MPLCONFIGDIR',str(OUT/'matplotlib_cache'))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    REPORT.mkdir(parents=True,exist_ok=True)
    fig,axes=plt.subplots(1,2,figsize=(11,4.1),layout='constrained')
    arms=development['suites']['development']['arms']
    for policy,color in [('g2','#6b7c93'),('hybrid','#285ad7'),('summary_first_variation','#ce7c16')]:
        points=[]
        for n in (500,2000,5000,20000):
            rows=[v for v in arms.values() if v['kind']=='generated' and v['policy']==policy and v['n']==n]
            points.append((np.mean([r['cost']['common_deflate6_bytes'] for r in rows])/1024,
                           np.mean([r['metrics']['coverage'] for r in rows])*100,
                           np.mean([r['metrics']['risk'] for r in rows if r['metrics']['risk'] is not None])*100))
        for ax,index in zip(axes,(1,2)):
            ax.plot([p[0] for p in points],[p[index] for p in points],'o-',color=color,label=policy)
    for level in ('coarse','medium','fine'):
        r=arms['grid_'+level];x=r['cost']['common_deflate6_bytes']/1024
        for ax,key in zip(axes,('coverage','risk')):
            y=r['metrics'][key]*100
            ax.scatter(x,y,marker='D',s=42,color='#087e72');ax.annotate(level,(x,y),xytext=(5,6),textcoords='offset points',fontsize=8)
    for ax,label in zip(axes,('Answered queries (%)','Serious errors among answers (%)')):
        ax.set_xscale('log');ax.set_xlabel('Retained component KiB, common DEFLATE6');ax.set_ylabel(label);ax.grid(alpha=.2)
    axes[0].legend(fontsize=8);fig.suptitle('Development only: storage and fixed-policy quality',fontsize=12)
    fig.savefig(REPORT/'storage_quality.png',dpi=180);fig.savefig(REPORT/'storage_quality.svg');plt.close(fig)


def main():
    REPORT.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((OUT/'manifest.json').read_text())
    selection=json.loads((OUT/'selection.json').read_text())
    development=json.loads((OUT/'development/report.json').read_text())
    selected=selection['selected']
    final_path=OUT/'fresh_final/report.json'
    final=json.loads(final_path.read_text()) if final_path.exists() else None
    package=package_candidate(selected,manifest) if selected else None
    secondary=secondary_and_bootstrap(selected) if selected else {}
    figures(development)
    team=json.loads((OUT/'team_evidence.json').read_text())
    save(REPORT/'evidence.json',dict(selection=selection,development=development,final=final,
                                    secondary=secondary,package=package,team=team,
                                    privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False))
    rows=[]
    if final:
        for name,suite in final['suites'].items():
            arms=suite['arms']
            for key in ['grid_medium','grid_fine']:
                arm=arms[key];m=arm['metrics']
                rows.append(f'<tr><td>{html.escape(name)}</td><td>{key}</td><td>{m["coverage"]:.1%}</td><td>{m["serious_errors"]}/{m["answered"]}</td><td>{arm["cost"]["raw_bytes"]:,}</td><td>{arm["cost"]["common_deflate6_bytes"]:,}</td></tr>')
            values=[arms[f'n20000_seed{s}/hybrid'] for s in (42,43,44)]
            rows.append(f'<tr><td>{html.escape(name)}</td><td>Original hybrid, mean3seeds</td><td>{np.mean([v["metrics"]["coverage"] for v in values]):.1%}</td><td>{np.mean([v["metrics"]["risk"] for v in values]):.1%} risk</td><td>{np.mean([v["cost"]["raw_bytes"] for v in values]):,.0f}</td><td>{np.mean([v["cost"]["common_deflate6_bytes"] for v in values]):,.0f}</td></tr>')
    team_rows=''.join(f'<tr><td>{html.escape(v["group"])}</td><td>{html.escape(v["owner"])}</td><td>{html.escape(v["method"])}</td><td>{v["rows"]:,}</td><td>{v["questions"]}</td><td>{v["coverage"]:.1%}</td><td>{v["risk"]:.1%}</td></tr>' for v in team['entries'])
    body='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>GuardTel · stronger controls</title><style>body{font:15px/1.65 system-ui,sans-serif;color:#17314c;background:#f5f7fb;margin:auto;max-width:1120px;padding:34px}h1{font-size:30px}section{background:white;border:1px solid #dce4ec;border-radius:12px;padding:24px;margin:22px 0}table{border-collapse:collapse;width:100%;font-size:12px}td,th{text-align:left;padding:9px;border-bottom:1px solid #e3e9f0}img{max-width:100%}.note{color:#5c6c80;font-size:13px}.cols{display:grid;grid-template-columns:1fr 1fr;gap:25px}@media(max-width:750px){.cols{grid-template-columns:1fr}body{padding:16px}}</style>
<h1>GuardTel · Stronger controls & storage tradeoffs</h1><p>강한 비교군·저장량·일반 질의 검증 · 2026-11-26</p>
<section class="cols"><div><h2>What changed?</h2><p>We compared summary-priority rules, a simple variation gate, four generated-bank sizes, and three non-private joint-grid summaries. Public grids define the bins; no query answers are stored as a lookup table.</p></div><div><h2>무엇을 확인했나?</h2><p>출발지 포트와 다른 수치 조건까지 다루는 일반 요약을 추가했다. 단순 규칙·보관 표본 수·요약 해상도를 같은 질의에서 비교했다. 기존 최종144개는 다시 채점하지 않았다.</p></div></section>
<section><h2>Development storage curves · 개발 결과</h2><img src="storage_quality.png" alt="Storage versus coverage and serious-error rate"><p class="note">The same ZIP DEFLATE6 codec is applied to every retained-file inventory. Shared Python/runtime packages are excluded. These are declared component ledgers, not total installed-system disk use.</p></section>
<section><h2>Fresh one-shot tests · 새 최종 평가</h2><table><thead><tr><th>Suite</th><th>Method</th><th>Coverage</th><th>Serious / answered</th><th>Raw bytes</th><th>Common-codec bytes</th></tr></thead><tbody>'''+''.join(rows)+'''</tbody></table><p class="note">The candidate was selected only on development + stress-development under a fixed minimum-coverage and maximum-risk rule. The fine summary is a predeclared strong control, not a model selected after testing. Final sets contain144 in-grid +144 off-grid numeric-midpoint questions.</p></section>
<section class="cols"><div><h2>Interpretation</h2><p>The generator's benefit must be assessed against strong retained summaries, not only against answering every generated estimate. A small joint synopsis can be very effective on a public threshold family. This is standard synopsis/interval methodology, not a novel privacy mechanism.</p><p>Zero serious errors means within the declared tolerance; it does not mean exact equality to truth. See answered-only MAE and exact-bound counts in evidence.json.</p></div><div><h2>해석과 한계</h2><p>생성 모델의 필요성은 강한 요약 비교군과 함께 판단해야 한다. 공개 경계값 중심의 질의에서는 작은 일반 요약이 유리할 수 있다. 이 결과를 모든 질의나 데이터셋으로 일반화하지 않는다.</p><p>심각한 오류0건은 모든 답이 정확히 일치한다는 뜻이 아니다. 정확하지 않은 추정도 고정 오차 기준 안에 들어갈 수 있다. 원본 접근 없이 응답하지만 차등 프라이버시는 보장하지 않는다.</p></div></section>
<section><h2>Team evidence, separated by protocol · 팀원 결과의 비교 조건</h2><table><thead><tr><th>Group</th><th>Owner</th><th>Method</th><th>Records</th><th>Queries</th><th>Coverage</th><th>Risk</th></tr></thead><tbody>'''+team_rows+'''</tbody></table><p class="note">Compare within a group. Error floors, aggregates, query distribution, seed aggregation and storage accounting differ across groups; these numbers are not a global ranking. Source paths and hashes are in evidence.json.</p></section>
<section><h2>Reproducibility · 재현</h2><p>The selected candidate is exported as a small source/data ZIP and replayed after unpacking into an isolated clean tree. Original records and model weights are absent. The validation uses the existing Python/NumPy installation; a new dependency installation was not tested.</p><p class="note">Original final results and the live demo are unchanged. No automatic promotion, commits or pushes.</p></section></html>'''
    (REPORT/'overview.html').write_text(body)
    save(OUT/'packaging.json',dict(package=package,report=str((REPORT/'overview.html').relative_to(ROOT))))
    print(json.dumps(dict(report=str(REPORT/'overview.html'),package=package),indent=2))


if __name__ == '__main__':
    main()
