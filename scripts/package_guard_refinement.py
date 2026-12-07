#!/usr/bin/env python3
"""Package sealed results and the preselected service without final inference."""
import hashlib
import html
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
OUT=ROOT/'runs/guard_refinement_2026-11-27'
REPORT=ROOT/'docs/results/guard_refinement_2026-11-27'
EXPORT=ROOT/'artifacts/research/guard_refinement_v1'


def read(path):return json.loads(Path(path).read_text())
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,value):path.write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')


def export(m,selection):
    if EXPORT.exists() or EXPORT.with_suffix('.zip').exists():raise FileExistsError('Preserve existing export')
    primary=selection['primary_service']
    if primary is None or primary['kind']!='summary':raise ValueError('No preselected standalone summary')
    spec=m['synopses'][primary['synopsis']]
    EXPORT.mkdir(parents=True)
    shutil.copytree(ROOT/spec['path'],EXPORT/'synopsis')
    names=['app/refinement_service.py','app/refined_guard.py','app/adaptive_synopsis.py',
           'app/grid_synopsis.py','app/backend_api.py','app/query_dsl.py','app/__init__.py',
           'src/guardtel/__init__.py','src/guardtel/query.py']
    for name in names:
        destination=EXPORT/name;destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/name,destination)
    contract={k:m['contract'][k] for k in ('archive_rows','archive_sha256','serious_error')}
    config=dict(version='guard-refinement-service-v1',method='summary',selected_synopsis=primary['synopsis'],
                synopsis=dict(kind=spec['kind'],path='synopsis'),contract=contract,cutoffs={},
                runtime=None,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
    write(EXPORT/'service.json',config)
    dev=read(ROOT/m['definitions']['suites']['development']['path'])['queries'][:6]
    existing=read(OUT/'development/features/native_seed42.json')
    expected={r['query']['id']:r['summaries'][primary['synopsis']]['estimate'] for r in existing}
    write(EXPORT/'public_replay.json',[dict(query=q,expected_estimate=expected[q['id']]) for q in dev])
    import numpy as np
    (EXPORT/'requirements.txt').write_text('numpy=='+np.__version__+'\n')
    (EXPORT/'RUN.txt').write_text('Use Python 3.10+ and the pinned NumPy. Run: python -B run.py --self-check\n'
        'For queries: python -B run.py --text "count where PROTOCOL = 6"\n'
        'Without --text, send one {"text":"..."} JSON object per line.\n'
        'No raw records, model weights or GPU are needed. Public replay expectations are serving outputs, not oracle labels.\n'
        'Non-private fixed-archive summaries; not a PrvTel paper numerical reproduction.\n')
    (EXPORT/'run.py').write_text('''import argparse,json,os,sys
from pathlib import Path
root=Path(__file__).resolve().parent
sys.path[:0]=[str(root),str(root/'src')]
def audit(event,args):
    if event=='import' and args[0] in ('guardtel.oracle','guardtel.offline'):raise PermissionError('Offline imports denied')
    if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
        path=Path(os.fsdecode(args[0])).resolve()
        if (root/'data') in path.parents or any(w in path.name.lower() for w in ('truth','graded','reserved_','final_queries')):raise PermissionError('Offline reads denied')
sys.addaudithook(audit)
from app.refinement_service import RefinementService
from app.query_dsl import parse
p=argparse.ArgumentParser();p.add_argument('--self-check',action='store_true');p.add_argument('--text');args=p.parse_args()
service=RefinementService(root)
if args.self_check:
    cases=json.loads((root/'public_replay.json').read_text())
    for case in cases:assert service.ask(case['query'])['estimate']==case['expected_estimate']
    print(json.dumps(dict(passed=True,public_cases=len(cases))));sys.exit(0)
def handle(value):
    try:
        if not isinstance(value,dict) or set(value) not in ({'text'},{'query'}):raise ValueError('Provide one text or query field')
        if 'text' in value:
            if not isinstance(value['text'],str) or len(value['text'])>2000:raise ValueError('Invalid query text')
            query=parse(value['text'])
        else:query=value['query']
        if not isinstance(query,dict):raise ValueError('Query must be an object')
        return dict(ok=True,record=service.ask(query),scored=False)
    except (ValueError,KeyError,TypeError) as error:return dict(ok=False,error=str(error))
if args.text is not None:print(json.dumps(handle(dict(text=args.text)),allow_nan=False))
else:
    for line in sys.stdin:
        try:result=handle(json.loads(line))
        except ValueError as error:result=dict(ok=False,error=str(error))
        print(json.dumps(result,allow_nan=False),flush=True)
''')
    files={str(p.relative_to(EXPORT)):sha(p) for p in EXPORT.rglob('*') if p.is_file()}
    write(EXPORT/'manifest.json',dict(version='guard-refinement-export-v1',files=files,
          privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False))
    archive_path=EXPORT.with_suffix('.zip')
    with zipfile.ZipFile(archive_path,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        for path in sorted(EXPORT.rglob('*')):
            if path.is_file():
                entry=zipfile.ZipInfo(str(path.relative_to(EXPORT)),date_time=(1980,1,1,0,0,0))
                archive.writestr(entry,path.read_bytes(),compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    with tempfile.TemporaryDirectory(prefix='guard-refinement-export-',dir='/tmp') as directory:
        with zipfile.ZipFile(archive_path) as archive:archive.extractall(directory)
        result=subprocess.run([sys.executable,'-I','-B','run.py','--self-check'],cwd=directory,
                              capture_output=True,text=True,check=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
        replay=json.loads(result.stdout);assert replay['passed']
        result=subprocess.run([sys.executable,'-I','-B','run.py','--text','count where PROTOCOL = 6'],cwd=directory,
                              capture_output=True,text=True,check=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
        assert json.loads(result.stdout)['ok']
    return dict(path=str(archive_path.relative_to(ROOT)),bytes=archive_path.stat().st_size,sha256=sha(archive_path),
                clean_tree_public_replay=replay,raw_records_included=False,model_weights_included=False,
                environment='Existing Python/NumPy, isolated source tree; fresh dependency installation not tested')


def pooled(cases,arm,policy):
    rows=[cases[f'{arm}_seed{s}'][policy] for s in (42,43,44)]
    n=sum(v['queries'] for v in rows);answered=sum(v['answered'] for v in rows);bad=sum(v['serious_errors'] for v in rows)
    return dict(query_executions=n,answered=answered,serious_errors=bad,acceptable_answers=answered-bad,
                coverage=answered/n,risk=bad/answered if answered else None)


def main():
    verification=read(OUT/'independent_verification.json');assert verification['passed']
    m=read(OUT/'manifest.json');selection=read(OUT/'selection.json');final=read(OUT/'final/report.json')
    package=export(m,selection)
    REPORT.mkdir(parents=True,exist_ok=False)
    summaries,controls={},{}
    for synopsis in m['synopses']:
        summaries[synopsis]={suite:v['cases']['native_seed42'][synopsis+'/summary'] for suite,v in final['suites'].items()}
    for arm in ('native','context_backoff'):
        controls[arm]={}
        for synopsis in m['synopses']:
            controls[arm][synopsis]={method:{suite:pooled(v['cases'],arm,synopsis+'/'+method) for suite,v in final['suites'].items()}
                                      for method in m['comparison_methods']}
    active=verification['active_model_cutoffs']
    calibration=read(OUT/'calibration_analysis.json');zero_n=math.ceil(math.log(.05/720)/math.log(.9))
    diagnostics=dict(active_cutoffs=active,parameter_groups=72,zero_error_groups_required_for_screen=zero_n,
                     public_fine_max_calibration_fallback_groups={fn:max((max([r['accepted'] for r in calibration[case]['public_fine'][fn]['candidates']],default=0)) for case in calibration) for fn in ('count','sum')},
                     qualification=m['calibration']['limitation'])
    evidence=dict(selection=selection,summary_costs={name:spec['cost'] for name,spec in m['synopses'].items()},
                  summaries=summaries,controls=controls,calibration=diagnostics,package=package,
                  final_unique_queries=576,development_queries=576,calibration_queries=2048,
                  model_query_executions=19200,independent_verification=verification,
                  final_report=final,privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
    # Count exact and approximate answers using stored results only.
    primary=selection['primary_service']['synopsis'];evidence['primary_answer_details']={}
    rows=read(OUT/'final/predictions/native_seed42.json');labels=read(OUT/'final/offline_truth.json')
    for suite in final['suites']:
        qs=read(ROOT/m['definitions']['suites'][suite]['path'])['queries'];ids={q['id'] for q in qs}
        values=[r for r in rows if r['query']['id'] in ids];detail={}
        for fn in ('count','sum'):
            errors=[abs(r['summaries'][primary]['estimate']-labels[r['query']['id']]) for r in values
                    if r['query']['aggregate']['function']==fn and r['summaries'][primary]['estimate'] is not None]
            detail[fn+'_answered_MAE']=sum(errors)/len(errors) if errors else None
        detail['answered_exact']=sum(r['summaries'][primary]['estimate'] is not None and r['summaries'][primary]['exact'] for r in values)
        evidence['primary_answer_details'][suite]=detail
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    methods=('summary','g2_fallback','projected_g2','veto_g2');totals={}
    for synopsis in ('public_medium','public_fine'):
        totals[synopsis]={}
        for method in methods:
            group=list(controls['context_backoff'][synopsis][method].values())
            n=sum(v['query_executions'] for v in group);a=sum(v['answered'] for v in group);b=sum(v['serious_errors'] for v in group)
            totals[synopsis][method]=dict(coverage=a/n,risk=b/a,answered=a,serious_errors=b,acceptable_answers=a-b)
    evidence['combined_final_backoff_controls']=totals
    fig,axes=plt.subplots(1,2,figsize=(10,3.8),layout='constrained')
    for synopsis,color,label in (('public_medium','#2365d5','Medium public synopsis'),('public_fine','#008b79','Fine public synopsis')):
        axes[0].plot(range(4),[100*totals[synopsis][v]['coverage'] for v in methods],'o-',label=label,color=color)
        axes[1].plot(range(4),[100*totals[synopsis][v]['risk'] for v in methods],'o-',label=label,color=color)
    for ax in axes:ax.set_xticks(range(4),['Summary only','G2 fallback','Project','Veto']);ax.grid(alpha=.2)
    axes[0].set_ylabel('Answered query executions (%)');axes[1].set_ylabel('Serious errors among answers (%)')
    axes[0].legend(fontsize=8);fig.suptitle('Fresh final: 576 queries, three fixed backoff models (pooled)')
    fig.savefig(REPORT/'interval_refinement.png',dpi=180);plt.close(fig)
    table=''
    for name,suites in summaries.items():
        table+='<tr><td>'+name+'</td><td>'+f'{m["synopses"][name]["cost"]["common_deflate6_bytes"]:,}'+'</td>'
        for suite in final['suites']:
            v=suites[suite];table+=f'<td>{v["answered"]}/288 ({100*v["coverage"]:.1f}%)</td><td>{v["serious_errors"]}</td>'
        table+='</tr>'
    tests=(OUT/'tests.log').read_text();assert 'Ran 178 tests' in tests and 'OK (skipped=7)' in tests
    evidence['unit_tests']=dict(total=178,passed=171,skipped=7,failed=0)
    write(REPORT/'evidence.json',evidence);write(OUT/'packaging.json',dict(package=package,report=str((REPORT/'overview.html').relative_to(ROOT))))
    body=f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>GuardTel · interval refinement</title>
<style>body{{font:15px/1.65 system-ui,sans-serif;color:#15334b;background:#f4f7fb;max-width:1100px;margin:auto;padding:30px}}section{{background:white;border:1px solid #dbe5ee;border-radius:12px;padding:22px;margin:20px 0}}table{{border-collapse:collapse;width:100%;font-size:12px}}td,th{{text-align:left;padding:8px;border-bottom:1px solid #dae3ed}}img{{max-width:100%}}.cols{{display:grid;grid-template-columns:1fr 1fr;gap:24px}}.note{{color:#596e80;font-size:13px}}@media(max-width:700px){{.cols{{grid-template-columns:1fr}}body{{padding:14px}}}}</style>
<h1>GuardTel · Interval refinement / 구간 보정 검증</h1><p>2026-11-27 · Four completed CPU experiments / CPU 후속 실험 네 가지 완료</p>
<section class="cols"><div><h2>What improved?</h2><p>Projecting generated estimates into valid synopsis bounds reduced some errors while preserving coverage. A conservative veto removed only seriously wrong answers on the checked records.</p><p>The strict calibrated gate accepted no additional model cutoffs. Adaptive boxes fitted the storage budget but lost query coverage. The fine public synopsis was selected on development before the fresh tests.</p></div><div><h2>무엇을 알았나?</h2><p>모델 값을 요약 구간 안으로 보정해 일부 오류를 줄였다. 보류 필터는 확인한 결과에서 허용 오차 안의 답을 제거하지 않았다.</p><p>엄격한 Gate 보정 기준은 통과한 모델 임계값이 없었다. 적응형 요약은 저장량을 맞췄지만 응답률이 낮았다. 새 최종 결과를 보기 전에 기존 정밀 요약이 선택됐다.</p></div></section>
<section><h2>Interval repair / 구간 보정</h2><img src="interval_refinement.png" alt="Coverage and serious-error rate for the preregistered interval controls"><p class="note">These are predeclared controls, not a policy promoted after testing. Three models share the same archive and workload; pooled executions are not independent datasets. / 사전 지정 비교군이며 최종 결과를 보고 승격한 방법이 아니다.</p></section>
<section><h2>Storage-matched summaries / 저장 예산 내 요약 비교</h2><table><tr><th>Synopsis</th><th>DEFLATE6 B</th><th>Public answered</th><th>Serious</th><th>Midpoint answered</th><th>Serious</th></tr>{table}</table><p class="note">Component bytes include cells and metadata; common runtime excluded. The two adaptive budgets yielded the same 484-cell artifact. Midpoints are outside the old public grid; they are a structured query family, not arbitrary deployment traffic.</p></section>
<section class="cols"><div><h2>Gate calibration</h2><p>0 of 72 model/summary/aggregate cutoff groups passed. Screening required empirical serious-error rate ≤5% and a multiplicity-adjusted binomial diagnostic upper bound ≤10%. Even a zero-error sample needed {zero_n} accepted groups; the fine-summary fallback region was smaller.</p><p>This is a conservative screening result, not proof that every model answer is bad. The diagnostic assumptions do not establish deployment guarantees.</p></div><div><h2>Gate 해석</h2><p>모델·요약·집계별 임계값 72개 중 통과한 것은0개였다. 경험적 심각 오류율5% 이하와 보수적 통계 상한10% 이하를 함께 요구했다. 무오류라도 {zero_n}개 이상의 표본이 필요해, 정밀 요약의 작은 보류 영역은 근거가 부족했다.</p><p>모델의 모든 답이 틀렸다는 뜻은 아니다. 새 Gate는 모델 추가 답변을 보류하고 요약 경로를 유지했다.</p></div></section>
<section><h2>Frozen final and reproducibility / 최종 검증과 재현</h2><p>The selected <strong>public_fine</strong> summary answered <strong>288/288 public</strong> and <strong>257/288 midpoint</strong> questions, with zero serious errors. Selection preceded the new576-query test; all earlier final sets were preserved. No automatic demo promotion or new GPU training.</p><p>선택된 정밀 요약은 새 최종576개 중545개에 답했고 심각 오류0건이었다. 이는 모든 추정값이 실제 정답과 일치한다는 뜻이 아니다. 상대50%와 COUNT10·SUM49,368.737B 하한의 기존 기준을 유지했다. 비사설 요약이며 DP·PrvTel 논문 수치 재현을 주장하지 않는다.</p><p>178 tests:171 passed,7 skipped. The source/data ZIP ({package['bytes']:,}B) passed six public replays in an isolated source tree with existing Python/NumPy. Fresh dependency installation was not tested.</p><p><a href="evidence.json">All results / 전체 근거</a> · <a href="../../../{package['path']}">Selected service ZIP / 선택 서비스 ZIP</a></p></section></html>'''
    (REPORT/'overview.html').write_text(body)
    # Register source-backed numerical claims without changing historical scopes.
    claims_path=ROOT/'docs/reports/claims.json';claims=read(claims_path);existing={v['id'] for v in claims['claims']}
    paths=[]
    for name,suites in summaries.items():
        for suite in suites:
            for key in ('coverage','risk'):paths.append(['summaries',name,suite,key])
    for arm in controls:
        for name in ('public_medium','public_fine'):
            for method in ('g2_fallback','projected_g2','veto_g2','calibrated_projection'):
                for suite in final['suites']:
                    for key in ('coverage','risk'):paths.append(['controls',arm,name,method,suite,key])
    paths += [['selection','primary_service','cost'],['calibration','active_cutoffs'],['final_unique_queries'],['package','bytes']]
    for path in paths:
        value=evidence
        for key in path:value=value[key]
        identity='refine2026.'+'.'.join(path)
        assert identity not in existing
        claims['claims'].append(dict(id=identity,text='Frozen GuardTel refinement evidence: '+'.'.join(path),
            file=str((REPORT/'evidence.json').relative_to(ROOT)),path=path,value=value))
    claims_path.write_text(json.dumps(claims,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    print(json.dumps(dict(package=package,report=str(REPORT.relative_to(ROOT)),claims_added=len(paths))))


if __name__=='__main__':main()
