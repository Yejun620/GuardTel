"""Remaining CPU comparisons; supplemental analyses preserve all frozen results."""
import argparse
import copy
import fcntl
import itertools
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import zipfile
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'src')]
from scripts.paper_common import PYTHON,CPU_ENV,FLAGS,read,write,sha,now,verify,protected_snapshot
OUT=ROOT/'runs/paper_cpu_finish_2026-12-04'
DEFS=ROOT/'configs/paper_cpu_finish_2026-12-04'
R=ROOT/'runs/paper_reliability_2026-12-03'
RD=ROOT/'configs/paper_reliability_2026-12-03'
F=ROOT/'runs/paper_five_seed_2026-12-03/reliability_5seeds'
FD=ROOT/'configs/paper_five_seed_2026-12-03/reliability_5seeds'
SEEDS=[42,43,44,48,49]
ABLATIONS=['hybrid','summary_only','summary_first','tvae_veto','copula_veto','both_veto','schema_summary']
RANKS=['native_gate','native_variation','tvae_disagreement','copula_disagreement','both_disagreement']


def freeze():
    target=DEFS/'protocol.json'
    if target.exists():p=read(target);verify(p['files']);verify(p['protected_files']);return p
    sources={};files=[Path(__file__).resolve(),ROOT/'app/paper_schema_summary.py',ROOT/'tests/test_app_paper_cpu_finish.py']
    for label,root,defs in [('original',R,RD),('new100k',F,FD)]:
        source=read(defs/'protocol.json');verify(source['files']);verify(source['protected_files'])
        seal=read(root/'serving/features_seal.json')
        if sha(root/'serving/features.json')!=seal['sha256']:raise ValueError('Frozen feature seal differs')
        sources[label]=dict(root=str(root.relative_to(ROOT)),defs=str(defs.relative_to(ROOT)),archive=source['archive'])
        files += [defs/'protocol.json',defs/'queries.json',root/'serving/features.json',root/'serving/features_seal.json',
                  root/'offline_labels/evaluation_truth.json',root/'serving/decisions.json']
    banks={}
    for seed in SEEDS:
        root=ROOT/('runs/paper_extra_2026-12-03' if seed in (42,43,44) else 'runs/paper_followup_2026-12-03')/f'correlation/seed{seed}'
        c=read(root/'completed.json')
        if c['generation_status']!='passed' or sha(root/'bank.npz')!=c['bank_sha256']:raise ValueError('Ablation bank invalid')
        banks[str(seed)]=str((root/'bank.npz').relative_to(ROOT));files += [root/'bank.npz',root/'completed.json']
    protected,missing=protected_snapshot()
    p=dict(version='cpu-completion-supplement-v1',registered_utc=now(),sources=sources,corr_banks=banks,seeds=SEEDS,
        studies=['Paired correlation coefficient0 vs10: query errors and identical-bank OFF/ON',
                 'TVAE-only vs Copula-only vs both vetoes, unchanged disagreement tolerance1',
                 'Common certified-summary floor plus exact matched per-seed/per-family residual counts and storage',
                 'Schema-wide marginal histograms, public-bin pair counts, global pair distinct counts plus public fine grid',
                 'Code/protocol/aggregate-result reproducibility support archive; no raw rows, weights or per-query truth export'],
        methods=ABLATIONS,ranks=RANKS,
        selection='All methods fixed before generating supplement decisions; no evaluation labels used in decision/ranking computation',
        summary_builder='All8 marginal histograms, all28 unordered field-pair public-bin histograms and distinct counts, public fine grid. Builder takes archive/schema only, never workload or labels.',
        matched_coverage='Diagnostic: use target both-veto residual count per seed/family; rank only sealed unlabeled features; retain same summary answers in all comparisons',
        scope='Post-hoc follow-up on already evaluated archives and workloads, not a new blind final or independent-dataset study. All negative findings retained.',
        files={str(p.relative_to(ROOT)):sha(p) for p in files},protected_files=protected,previously_missing_files=missing,**FLAGS)
    write(target,p,exclusive=True);return p


def veto_decision(q,item,summary,kind):
    from app.paper_stats import hybrid,tolerance
    sy=None if summary['interval'] is None else dict(interval=summary['interval'],estimate=summary['point'])
    others=item['other_points'];point=item['point'];scale=tolerance(q,point)
    allowed=item['base_accepted'] and all(abs(point-others[k])/scale<=1 for k in kind)
    return hybrid(point,allowed,sy,q)


def matched_decisions(queries,items,summaries):
    """No truth parameters: identical summary floor and per-family model counts."""
    from app.paper_reliability import certified
    from app.paper_stats import hybrid,tolerance
    outputs={rank:{} for rank in RANKS};base={};candidates={}
    for q,item,summary in zip(queries,items,summaries):
        if q['split']!='evaluation':continue
        if certified(q,summary['point'],summary['interval']):
            base[q['id']]=(summary['point'],'SUMMARY');continue
        point=item['point'];sy=None if summary['interval'] is None else dict(interval=summary['interval'],estimate=summary['point'])
        forced,source=hybrid(point,True,sy,q)
        if item['evidence']['support']>0 and source=='MODEL':
            scale=tolerance(q,point);tv=abs(point-item['other_points']['tvae'])/scale;gc=abs(point-item['other_points']['copula'])/scale
            entry=dict(id=q['id'],point=forced,scores=dict(native_gate=item['evidence']['gate_score'],
                native_variation=item['evidence']['variation'],tvae_disagreement=tv,copula_disagreement=gc,both_disagreement=max(tv,gc)),
                target=item['base_accepted'] and max(tv,gc)<=1)
            candidates.setdefault(q['family'],[]).append(entry)
    targets={family:sum(r['target'] for r in rows) for family,rows in candidates.items()}
    for rank in RANKS:
        outputs[rank].update(base)
        for family,rows in candidates.items():
            selected=sorted(rows,key=lambda r:(r['scores'][rank],r['id']))[:targets[family]]
            outputs[rank].update({r['id']:(r['point'],'MODEL') for r in selected})
    outputs['target_both_veto']=dict(base)
    for family,rows in candidates.items():
        outputs['target_both_veto'].update({r['id']:(r['point'],'MODEL') for r in rows if r['target']})
    return outputs,targets


def build_summaries():
    import numpy as np
    from app.paper_stats import COLUMNS,BIN_STARTS
    from scripts.paper_baselines import source
    from scripts.build_grid_synopsis import build,public_cuts
    p=read(DEFS/'protocol.json')
    for label,spec in p['sources'].items():
        directory=OUT/'schema_summaries'/label
        if (directory/'metadata.json').exists():continue
        raw=source({'archive':spec['archive']});values=raw[list(COLUMNS)].to_numpy(dtype='int64');N=len(raw)
        data={}
        for i in range(8):data[f'c{i}_values'],data[f'c{i}_counts']=np.unique(values[:,i],return_counts=True)
        codes=np.column_stack([np.searchsorted(BIN_STARTS[c],values[:,i],side='right')-1 for i,c in enumerate(COLUMNS)])
        pairs=list(itertools.combinations(range(8),2))
        data['joint_bins']=np.asarray([np.bincount(codes[:,i]*9+codes[:,j],minlength=81) for i,j in pairs],dtype='int64')
        data['distinct_counts']=np.asarray([len(np.unique(values[:,[i,j]],axis=0)) for i,j in pairs],dtype='int64')
        directory.mkdir(parents=True,exist_ok=True);np.savez_compressed(directory/'arrays.npz',**data)
        build(raw,public_cuts('fine'),directory/'fine_grid',spec['archive']['sha256'])
        write(directory/'metadata.json',dict(rows=N,columns=list(COLUMNS),pairs=pairs,arrays_sha256=sha(directory/'arrays.npz'),
            archive_sha256=spec['archive']['sha256'],constructor='Schema-wide counts; no query IDs, predicates, splits or reference-answer inputs',**FLAGS),exclusive=True)


def serve_ablations():
    from scripts.paper_serving_worker import boundary
    denied=boundary()
    from app.paper_reliability import decide
    from app.paper_schema_summary import SchemaSummary
    p=read(DEFS/'protocol.json');output={};matched={};costs={}
    for label,spec in p['sources'].items():
        root=ROOT/spec['root'];defs=ROOT/spec['defs'];source=read(defs/'protocol.json')
        path=root/'serving/features.json'
        if sha(path)!=read(root/'serving/features_seal.json')['sha256']:raise ValueError('Feature seal differs')
        features=read(path);queries=read(defs/'queries.json');strong=SchemaSummary(OUT/'schema_summaries'/label)
        strong_points={q['id']:strong.evaluate(q) for q in queries};rows=[];matched_rows=[]
        for seed,items in features['native'].items():
            for q,item,summary in zip(queries,items,features['summary']):
                if q['id']!=item['id'] or q['id']!=summary['id']:raise ValueError('Query order differs')
                for method in p['methods']:
                    if method=='schema_summary':point,origin=strong_points[q['id']],'SCHEMA_SUMMARY'
                    elif method in ('hybrid','summary_only','summary_first'):point,origin=decide(method,q,item,summary,{})
                    else:point,origin=veto_decision(q,item,summary,dict(tvae_veto=['tvae'],copula_veto=['copula'],both_veto=['tvae','copula'])[method])
                    rows.append(dict(method=method,seed=int(seed),id=q['id'],family=q['family'],group=q['group'],split=q['split'],estimate=point,source=origin if point is not None else 'ABSTAIN'))
            choices,counts=matched_decisions(queries,items,features['summary'])
            for rank,answers in choices.items():
                for q in queries:
                    if q['split']!='evaluation':continue
                    point,origin=answers.get(q['id'],(None,'ABSTAIN'))
                    matched_rows.append(dict(method=rank,seed=int(seed),id=q['id'],family=q['family'],group=q['group'],split=q['split'],estimate=point,source=origin))
        output[label]=rows;matched[label]=matched_rows
        native=sum((ROOT/b['native']).stat().st_size for b in source['banks'].values())
        summary=sum((ROOT/source['summary']/n).stat().st_size for n in ('metadata.json','cells.npz'))
        strong_bytes=sum(f.stat().st_size for f in (OUT/'schema_summaries'/label).rglob('*') if f.is_file())
        tv=[(ROOT/b['tvae']).stat().st_size for b in source['banks'].values()];gc=[(ROOT/b['copula']).stat().st_size for b in source['banks'].values()]
        costs[label]=dict(native_peer_banks_bytes=native,medium_summary_bytes=summary,schema_summary_bytes=strong_bytes,
            tvae_extra_bytes_by_seed=tv,copula_extra_bytes_by_seed=gc,
            deployment_bytes=dict(hybrid=[native+summary]*5,summary_only=[summary]*5,
                tvae_veto=[native+summary+x for x in tv],copula_veto=[native+summary+x for x in gc],
                both_veto=[native+summary+x+y for x,y in zip(tv,gc)],schema_summary=[strong_bytes]*5),
            note='Per deployment: all5 PrvTel peer banks, plus one corresponding TVAE/Copula bank; generator model files excluded as optional fixed-bank serving artifacts')
    if denied:raise PermissionError(str(denied))
    write(OUT/'serving/ablations.json',dict(cohorts=output,matched=matched,costs=costs,boundary=dict(raw_reads=0,label_reads=0),**FLAGS),exclusive=True)
    write(OUT/'serving/ablations_seal.json',dict(sha256=sha(OUT/'serving/ablations.json'),protocol_sha256=sha(DEFS/'protocol.json'),utc=now(),**FLAGS),exclusive=True)


def cpu_child(module_call,logname):
    with (OUT/(logname+'.log')).open('a') as log:
        subprocess.run([PYTHON,'-B','-c',module_call],cwd=ROOT,env=CPU_ENV,stdout=log,stderr=log,check=True)


def correlation_study():
    p=read(DEFS/'protocol.json');out=OUT/'correlation_off';defs=DEFS/'correlation_off'
    if (out/'completed.json').exists():return
    original=read(RD/'protocol.json');config=copy.deepcopy(original)
    config.update(scope='Supplemental matched correlation coefficient0 vs10 component study on the previously explored original archive; no new blind test',
        methods=['off','guard_quantile','hybrid','summary_only','summary_first','interval_certificate','heterogeneous_veto'])
    for seed,bank in p['corr_banks'].items():config['banks'][seed]['native']=bank;config['files'][bank]=sha(ROOT/bank)
    # No label/truth files are included in files checked by the serving worker.
    for f in [Path(__file__).resolve(),ROOT/'app/paper_schema_summary.py',ROOT/'tests/test_app_paper_cpu_finish.py']:
        config['files'][str(f.relative_to(ROOT))]=sha(f)
    write(defs/'queries.json',read(RD/'queries.json'),exclusive=True);write(defs/'protocol.json',config,exclusive=True)
    bind=('from pathlib import Path;import scripts.paper_reliability_common as c;'
        f'c.OUT=Path({str(out)!r});c.DEFS=Path({str(defs)!r});c.SEEDS={SEEDS!r};')
    cpu_child(bind+'from scripts.paper_reliability_serve import features_stage;features_stage()','corr_features')
    rules=copy.deepcopy(read(R/'calibration/thresholds.json'))
    rules.update(calibration_features_sha256=rules['features_sha256'],features_sha256=sha(out/'serving/features.json'),refit=False)
    write(out/'calibration/thresholds.json',rules,exclusive=True)
    cpu_child(bind+'from scripts.paper_reliability_serve import decisions_stage;decisions_stage()','corr_decisions')
    cpu_child(bind+'from scripts.paper_reliability_analysis import analyze;analyze()','corr_evaluation')
    write(out/'completed.json',dict(status='completed',utc=now(),**FLAGS),exclusive=True)


def analyze_ablations():
    from scripts.paper_reliability_analysis import metric,paired_bootstrap
    from app.paper_stats import serious,absolute_floor
    from app.paper_schema_summary import SchemaSummary
    from scripts.paper_baselines import source
    from scripts.paper_completion_audit import independent_answers
    import numpy as np
    p=read(DEFS/'protocol.json');path=OUT/'serving/ablations.json'
    if sha(path)!=read(OUT/'serving/ablations_seal.json')['sha256']:raise ValueError('Ablation decisions seal differs')
    predictions=read(path);reports={}
    for label,spec in p['sources'].items():
        queries=read(ROOT/spec['defs']/'queries.json');byid={q['id']:q for q in queries}
        truths=read(ROOT/spec['root']/'offline_labels/evaluation_truth.json')['truths']
        graded=[]
        for kind in ('cohorts','matched'):
            for row in predictions[kind][label]:
                point=row['estimate'];truth=truths[row['id']];shown=point is not None
                wrong=shown and serious(byid[row['id']],point,truth)
                expected=shown and abs(point-truth)>max(.5*abs(truth),absolute_floor(byid[row['id']]))
                if wrong!=expected:raise ValueError('Independent error arithmetic differs')
                graded.append(dict(row,truth=truth,shown=shown,serious=bool(wrong),study=kind))
        write(OUT/f'evaluation/{label}_graded.json',dict(rows=graded,**FLAGS),exclusive=True)
        pooled=[];family=[]
        for study in ('cohorts','matched'):
            for method in sorted({r['method'] for r in graded if r['study']==study}):
                part=[r for r in graded if r['study']==study and r['method']==method and r['split']=='evaluation']
                pooled.append(dict(study=study,method=method,**metric(part)))
                for f in sorted({r['family'] for r in part}):family.append(dict(study=study,method=method,family=f,**metric([r for r in part if r['family']==f])))
        # Unchanged baseline and both-veto decisions must reproduce the sealed prior study.
        prior=read(ROOT/spec['root']/'serving/decisions.json')['rows']
        references={(r['method'],r['seed'],r['id']):(r['estimate'],r['source']) for r in prior
                    if r['method'] in ('hybrid','summary_only','summary_first','heterogeneous_veto')}
        for row in predictions['cohorts'][label]:
            method='heterogeneous_veto' if row['method']=='both_veto' else row['method']
            key=(method,row['seed'],row['id'])
            if key in references and (row['estimate'],row['source'])!=references[key]:raise ValueError('Frozen baseline replay differs')
        # Rich-summary general statistics independently checked against SQLite/stdlib.
        raw=source({'archive':spec['archive']});general=[q for q in queries if q['family'] not in ('count','sum')]
        answers=independent_answers(raw.to_numpy(),general);strong=SchemaSummary(OUT/'schema_summaries'/label)
        for q in general:
            if not math.isclose(strong.evaluate(q),answers[q['id']],rel_tol=1e-12,abs_tol=1e-8):raise ValueError('Schema summary differs from independent answer')
        strict=[];sources=[]
        evaluation=[r for r in graded if r['study']=='cohorts' and r['split']=='evaluation']
        for method in ABLATIONS:
            part=[r for r in evaluation if r['method']==method]
            for tau in (.1,.25,.5,1.):
                for stratum in ('ALL','zero','nonzero'):
                    selected=[dict(r,serious=(abs(r['estimate']-r['truth'])>max(tau*abs(r['truth']),absolute_floor(byid[r['id']])) if r['shown'] else False))
                              for r in part if stratum=='ALL' or (r['truth']==0)==(stratum=='zero')]
                    strict.append(dict(method=method,tau=tau,stratum=stratum,**metric(selected)))
            model=[r for r in part if r['source']=='MODEL']
            sources.append(dict(method=method,model_answer_metrics=metric(model),nonzero_truth_metrics=metric([r for r in part if r['truth']!=0])))
        write(OUT/f'evaluation/{label}_paired.json',dict(rows=paired_bootstrap(evaluation,reference='hybrid'),**FLAGS),exclusive=True)
        write(OUT/f'evaluation/{label}_sensitivity.json',dict(rows=strict,source_breakdown=sources,**FLAGS),exclusive=True)
        reports[label]=dict(pooled=pooled,by_family=family,costs=predictions['costs'][label],
            schema_general_answers_independently_checked=len(general),all_baseline_decisions_reproduced=True)
    write(OUT/'evaluation/ablations_summary.json',dict(cohorts=reports,**FLAGS),exclusive=True)
    return reports


def package_results():
    """Support archive overlays the repository; large data/model artifacts separate."""
    destination=ROOT/'artifacts/research/paper_cpu_supplement_2026-12-04.zip'
    if destination.exists():raise FileExistsError('Prior package preserved')
    files=list((ROOT/'scripts').glob('paper_*.py'))+list((ROOT/'tests').glob('test_app_paper*.py'))
    files += [ROOT/'app'/n for n in ('paper_stats.py','paper_reliability.py','paper_schema_summary.py','grid_synopsis.py')]
    for prefix in ('paper_benchmark_2026-12-02','paper_tvae_2026-12-03','paper_extra_2026-12-03',
                   'paper_followup_2026-12-03','paper_reliability_2026-12-03','paper_five_seed_2026-12-03','paper_cpu_finish_2026-12-04'):
        root=ROOT/'configs'/prefix
        files += [p for p in root.rglob('*.json') if 'revisions' not in p.parts]
    files += [OUT/'evaluation/ablations_summary.json',OUT/'correlation_off/evaluation/summary.json']
    files=list(dict.fromkeys(f for f in files if f.exists()))
    destination.parent.mkdir(parents=True,exist_ok=True)
    manifest={str(f.relative_to(ROOT)):sha(f) for f in files}
    instructions=('GuardTel 실험 재현 지원 패키지\n\n'
        '기준 저장소 커밋: 9ed3184. 이 ZIP은 전체 저장소를 대체하지 않으며 저장소에 겹쳐 읽는 코드·설정·집계결과 묶음입니다.\n'
        '원본 행, 학습 가중치, 생성 은행, 질문별 정답은 포함하지 않습니다. manifest.json은 포함 파일의 SHA256입니다.\n'
        '집계결과의 오류율은 serious_errors/answered, 응답률은 answered/queries로 검산할 수 있습니다.\n'
        '질의 정확도 전체 재현에는 protocol.json에 기록한 원본 아카이브 및 모델/생성 은행을 별도로 준비해야 합니다.\n'
        '환경·패키지 버전과 원본/생성 입력 체크섬은 각 실험 protocol 및 완료 기록을 확인합니다. 절대 경로는 실행 환경에 맞게 별도 버전에서 조정합니다.\n'
        '기존 최종96/144/576 질의를 재실행하지 않습니다. 본 결과는 추가 분석이며 새 blind test나 DP 보장이 아닙니다.\n')
    with zipfile.ZipFile(destination,'x',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr('README_KO.txt',instructions);z.writestr('manifest.json',json.dumps(manifest,indent=2))
        for f in files:z.write(f,str(f.relative_to(ROOT)))
    with zipfile.ZipFile(destination) as z:
        import hashlib
        for name,expected in manifest.items():
            if hashlib.sha256(z.read(name)).hexdigest()!=expected:raise ValueError('Package checksum mismatch')
    write(OUT/'package_completed.json',dict(path=str(destination.relative_to(ROOT)),bytes=destination.stat().st_size,
        files=len(files),sha256=sha(destination),large_inputs_included=False,**FLAGS),exclusive=True)


def run():
    OUT.mkdir(parents=True,exist_ok=True)
    lock=(OUT/'run.lock').open('a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    p=freeze();started=time.monotonic()
    try:
        if (OUT/'completed.json').exists():return
        write(OUT/'state.json',dict(status='running',step='correlation_query_evaluation',pid=os.getpid(),utc=now(),**FLAGS))
        correlation_study()
        write(OUT/'state.json',dict(status='running',step='build_schema_only_strong_baselines',utc=now(),**FLAGS));build_summaries()
        write(OUT/'state.json',dict(status='running',step='seal_component_and_matched_coverage_decisions',utc=now(),**FLAGS))
        cpu_child('from scripts.paper_cpu_finish import serve_ablations;serve_ablations()','ablations_serving')
        write(OUT/'state.json',dict(status='running',step='independent_scoring_and_cost_analysis',utc=now(),**FLAGS))
        analyze_ablations();package_results();verify(p['files']);verify(p['protected_files'])
        write(OUT/'completed.json',dict(status='completed',elapsed_seconds=time.monotonic()-started,utc=now(),**FLAGS),exclusive=True)
        write(OUT/'state.json',dict(status='completed',elapsed_seconds=time.monotonic()-started,utc=now(),**FLAGS))
    except BaseException as exc:
        write(OUT/'state.json',dict(status='failed',error=repr(exc),utc=now(),**FLAGS));raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--freeze',action='store_true');args=parser.parse_args()
    if args.freeze:print(freeze()['studies'])
    else:run()
