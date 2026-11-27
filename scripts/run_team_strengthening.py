#!/usr/bin/env python3
"""CPU-only, preregistered byte backoff and marginal-model-value study.

Development/calibration/stress-development only. All serving predictions are
sealed before this offline parent opens the raw archive. No final execution.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
OUT = ROOT / 'runs/team_strengthening_2026-11-27'
ARMS = ('native', 'context', 'unconditional', 'context_backoff', 'unconditional_all')
SEEDS = (42, 43, 44)
FLAGS = dict(privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False,
             final_queries_executed=0, automatic_promotion=False)
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', CUDA_VISIBLE_DEVICES='',
           OMP_NUM_THREADS='4', MKL_NUM_THREADS='4', OPENBLAS_NUM_THREADS='4')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n')
    temporary.replace(path)


def item(path):
    return dict(path=str(Path(path).relative_to(ROOT)), sha256=sha(path))


def verify(files):
    for path, expected in files.items():
        if sha(ROOT / path) != expected:
            raise ValueError('Frozen input changed: '+path)


def runtime(arm, seed):
    if arm == 'native':
        return ROOT / f'runs/team_seed_stability_2026-11-21/100k/seed{seed}'
    if arm in ('context', 'unconditional'):
        return ROOT / f'runs/team_byte_head_2026-11-21/{arm}/seed{seed}'
    return OUT / arm / f'seed{seed}'


def invoke(payload):
    result = subprocess.run([sys.executable, '-B', 'scripts/backend_worker.py', '--batch'],
                            cwd=ROOT, env=ENV, input=json.dumps(payload), capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr[-6000:])
    data = json.loads(result.stdout)
    if data['forbidden_attempts'] or data['offline_modules_imported']:
        raise AssertionError('Serving isolation failed')
    return data['rows']


def prepare():
    if OUT.exists():
        raise FileExistsError('Preserve existing strengthening run')
    from scripts.run_team_research_extension import load_manifest
    previous = load_manifest()
    from guardtel.contract import load_contract
    load_contract(require_frozen=True)
    contract_path = ROOT / 'configs/integration/team_scale_v2_2026-11-21/contract.json'
    contract = read(contract_path)
    suites = {name: contract['suites'][name] for name in ('development', 'calibration')}
    stress = ROOT / 'configs/integration/team_research_2026-11-26/stress_development.json'
    suites['stress_development'] = dict(path=str(stress.relative_to(ROOT)), sha256=sha(stress))
    files = {str(contract_path.relative_to(ROOT)): sha(contract_path)}
    sources = ('app/backend_api.py', 'app/byte_backoff.py', 'scripts/backend_worker.py',
               'scripts/build_byte_backoff.py', 'scripts/run_team_strengthening.py',
               'app/context_byte_correction.py', 'app/context_byte_head.py', 'app/team_scale.py',
               'app/grid_synopsis.py', 'app/team_hybrid_v2.py', 'app/summary_tail.py',
               'studio/guard3.py', 'scripts/team_scale_postflight.py', 'scripts/evaluate_team_byte_head.py')
    files.update({p:sha(ROOT / p) for p in sources})
    for arm in ARMS[:3]:
        for seed in SEEDS:
            path = runtime(arm, seed) / 'serving_index.json'
            index = read(path)
            files[str(path.relative_to(ROOT))] = sha(path)
            for entry in [index['pools'], index['summary'], *index['references'].values()]:
                assert sha(ROOT / entry['path']) == entry['sha256']
                files[entry['path']] = entry['sha256']
            if arm != 'native':
                for name in ('reference.csv', 'predictions.json'):
                    p = runtime(arm, seed) / name
                    files[str(p.relative_to(ROOT))] = sha(p)
    for seed in SEEDS:
        for base, names in (
            (ROOT / f'runs/team_byte_head_2026-11-21/seed{seed}', ('manifest.json','head_config.json','head_weights.pt')),
            (ROOT / f'runs/team_seed_stability_2026-11-21/100k/models/seed{seed}', ('model.pth','preprocessors.pkl')),
            (ROOT / f'runs/team_scale100k_2026-11-21/native_seed{seed}', ('synthetic.csv',))):
            files.update({str((base / n).relative_to(ROOT)):sha(base / n) for n in names})
    for spec in suites.values():
        if sha(ROOT / spec['path']) != spec['sha256']:
            raise ValueError('Public suite changed')
        files[spec['path']] = spec['sha256']
    for level in ('coarse','medium','fine'):
        for name in ('cells.npz','metadata.json'):
            p = ROOT / f'runs/team_research_2026-11-26/grids/{level}/{name}'
            files[str(p.relative_to(ROOT))] = sha(p)
    OUT.mkdir(parents=True)
    manifest = dict(arms=list(ARMS), seeds=list(SEEDS), suites=suites, contract=contract,
                    files=files, protected_files=previous['protected_files'],
                    calibration='Unchanged 70th percentile inverted-CDF, inclusive ties; no labels',
                    intervention='Known-context bytes preserved; only unknown contexts use the existing unconditional head',
                    pairing='Same independent OOV draw stream in both new arms, offset 7000000',
                    hypotheses=['Does OOV backoff improve SUM error and hybrid risk?',
                                'How many acceptable and serious answers does G2 add when each grid abstains?'],
                    interpretation='Previously used public development families; no new final performance claim',
                    selection='Report every arm and seed; no post-hoc winner promotion',
                    new_gpu_training_runs=0, **FLAGS)
    write(OUT / 'manifest.json', manifest)
    write(OUT / 'manifest.sha256.json', dict(sha256=sha(OUT / 'manifest.json')))
    return manifest


def costs(index, name):
    files = [ROOT / e['path'] for e in [index['pools'], index['summary'], *index['references'].values()]]
    def measure(paths, suffix):
        paths = sorted(set(paths))
        target = OUT / 'costs' / (name+'_'+suffix+'.zip')
        target.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for i, path in enumerate(paths):
                entry = zipfile.ZipInfo(f'{i:02d}/{path.name}', date_time=(1980,1,1,0,0,0))
                archive.writestr(entry, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
        return dict(uncompressed_bytes=sum(p.stat().st_size for p in paths), common_deflate6_bytes=target.stat().st_size,
                    files=[str(p.relative_to(ROOT)) for p in paths])
    result = dict(hybrid=measure(files, 'hybrid'))
    for level in ('coarse','medium','fine'):
        grid = ROOT / f'runs/team_research_2026-11-26/grids/{level}'
        result['grid_'+level+'_then_g2'] = measure(files+[grid / 'cells.npz',grid / 'metadata.json'], level)
    return result


def analyze(m, predictions, suites, inventory):
    # Every prediction and calibration cutoff was sealed before raw access here.
    import numpy as np
    from guardtel.executor import ColumnarTable
    from guardtel.metrics import serious
    c = m['contract']
    if sha(ROOT / c['archive_path']) != c['archive_sha256']:
        raise ValueError('Offline archive changed')
    raw = ColumnarTable.from_csv(ROOT / c['archive_path'])
    queries = [q for values in suites.values() for q in values]
    labels = {q['id']:raw.execute(q,raw.rows)['estimate'] for q in queries}
    write(OUT / 'offline_truth.json', labels)
    total_bytes = int(raw.arrays['IN_BYTES'].sum())
    def metric(points, subset):
        errors = [bool(serious(p,labels[q['id']],q,c)) for p,q in zip(points,subset) if p is not None]
        return dict(queries=len(subset), answered=len(errors), serious_errors=sum(errors),
                    acceptable_answers=len(errors)-sum(errors), coverage=len(errors)/len(subset) if subset else 0,
                    risk=sum(errors)/len(errors) if errors else None)
    cases = {}
    for key, rows in predictions.items():
        case = dict(cost=inventory[key], suites={})
        offset = 0
        for name, subset in suites.items():
            chosen = rows[offset:offset+len(subset)]; offset += len(subset)
            h = [r['hybrid'] for r in chosen]
            estimates = dict(answer_all=[r['model_estimate'] for r in h],
                             g2=[r['model_estimate'] if r['g2_decision']=='ANSWER' else None for r in h],
                             hybrid=[r['estimate'] for r in h])
            values = dict(metrics={p:metric(v,subset) for p,v in estimates.items()},
                          normalized_model_error={}, incremental_model={})
            for function in ('count','sum'):
                denominator = raw.rows if function=='count' else total_bytes
                errors = [abs(r['model_estimate']-labels[q['id']])/denominator
                          for r,q in zip(h,subset) if q['aggregate']['function']==function]
                values['normalized_model_error'][function] = float(np.mean(errors))
            for level in ('coarse','medium','fine'):
                grid = [r['summary'] if level=='medium' else r['summary_controls'][level] for r in chosen]
                base = [r['estimate'] for r in grid]
                combined = [g if g is not None else v for g,v in zip(base,estimates['g2'])]
                values['metrics']['grid_'+level] = metric(base,subset)
                values['metrics']['grid_'+level+'_then_g2'] = metric(combined,subset)
                gaps = [i for i,(g,v) in enumerate(zip(base,estimates['g2'])) if g is None and v is not None]
                detail = []
                for i in gaps:
                    q = subset[i]; p = estimates['g2'][i]
                    detail.append(dict(query=q, estimate=p, truth=labels[q['id']],
                                       serious=bool(serious(p,labels[q['id']],q,c)),
                                       g2_score=h[i]['g2_score'], g2_threshold=h[i]['g2_threshold']))
                values['incremental_model'][level] = dict(
                    summary_abstentions=sum(v is None for v in base), added_answers=len(gaps),
                    added_serious_errors=sum(d['serious'] for d in detail),
                    added_acceptable_answers=sum(not d['serious'] for d in detail),
                    added_risk=sum(d['serious'] for d in detail)/len(detail) if detail else None,
                    coverage_gain_pp=100*len(gaps)/len(subset), details=detail)
            case['suites'][name] = values
        cases[key] = case
    means = {}
    for arm in ARMS:
        means[arm] = {}
        for name in suites:
            entries = [cases[f'{arm}_seed{s}']['suites'][name] for s in SEEDS]
            mean = lambda values: float(np.mean(values))
            means[arm][name] = dict(
                hybrid_coverage=mean([v['metrics']['hybrid']['coverage'] for v in entries]),
                hybrid_risk=mean([v['metrics']['hybrid']['risk'] for v in entries]),
                normalized_model_sum_error=mean([v['normalized_model_error']['sum'] for v in entries]),
                incremental={level:dict(
                    mean_added_answers=mean([v['incremental_model'][level]['added_answers'] for v in entries]),
                    mean_added_serious_errors=mean([v['incremental_model'][level]['added_serious_errors'] for v in entries]),
                    mean_added_acceptable_answers=mean([v['incremental_model'][level]['added_acceptable_answers'] for v in entries]),
                    pooled_added_risk=(sum(v['incremental_model'][level]['added_serious_errors'] for v in entries)/
                                      sum(v['incremental_model'][level]['added_answers'] for v in entries)
                                      if sum(v['incremental_model'][level]['added_answers'] for v in entries) else None))
                    for level in ('coarse','medium','fine')})
    return dict(scope=m['interpretation'], cases=cases, mean_per_seed=means,
                cost_scope='Retained evidence, same DEFLATE6; common runtime and offline head weights excluded',
                independence='Repeated models on the same archive and public query families, not independent datasets',
                new_gpu_training_runs=0, **FLAGS)


def main():
    started = time.perf_counter()
    m = prepare()
    def state(phase, **extra):
        write(OUT / 'state.json', dict(phase=phase, pid=os.getpid(), elapsed_seconds=time.perf_counter()-started,
                                      new_gpu_training_runs=0, **FLAGS, **extra))
        print(phase, extra, flush=True)
    try:
        state('backend_ready')
        for mode in ('summary','hybrid','summary_then_g2'):
            command = [sys.executable,'-B','scripts/backend_worker.py','--mode',mode,'--text','count where PROTOCOL = 6']
            result = subprocess.run(command, cwd=ROOT, env=ENV, capture_output=True, text=True, check=True)
            record = json.loads(result.stdout)
            assert record['ok'] and not record['scored']
            write(OUT / 'backend_examples' / (mode+'.json'), record)
        for seed in SEEDS:
            state('generating_backoff', seed=seed)
            with (OUT / f'build_seed{seed}.log').open('w') as log:
                result = subprocess.run([sys.executable,'-B','scripts/build_byte_backoff.py',
                                         '--seed',str(seed),'--out',str(OUT)], cwd=ROOT, env=ENV,
                                        stdout=log, stderr=subprocess.STDOUT)
            if result.returncode:
                raise RuntimeError(f'Backoff generation failed for seed{seed}; see build log')
        c = m['contract']
        for arm in ARMS[3:]:
            for seed in SEEDS:
                path = runtime(arm,seed)
                index = dict(contract=c, pools=item(path / 'pools.npz'),
                             references={f'seed{s}':item(runtime(arm,s) / 'reference.csv') for s in SEEDS if s!=seed},
                             summary=read(runtime('native',seed) / 'serving_index.json')['summary'],
                             threshold=None, privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False)
                write(path / 'serving_index.json', index)
        suites = {name:read(ROOT / spec['path'])['queries'] for name,spec in m['suites'].items()}
        queries = [q for values in suites.values() for q in values]
        assert len({q['id'] for q in queries}) == len(queries)
        predictions, inventory, commitments = {}, {}, {}
        for arm in ARMS:
            for seed in SEEDS:
                key = f'{arm}_seed{seed}'; path = runtime(arm,seed)
                state('calibrating_and_serving', case=key)
                payload = dict(runtime=str(path), queries=suites['calibration'], describe=True)
                rows = invoke(payload)
                import numpy as np
                threshold = float(np.quantile([r['g2_score'] for r in rows],.7,method='inverted_cdf'))
                index = read(path / 'serving_index.json')
                if arm in ARMS[3:]:
                    index['threshold'] = threshold
                    write(path / 'serving_index.json', index)
                elif threshold != index['threshold']:
                    raise AssertionError('Historical calibration did not reproduce: '+key)
                versions = dict(method='guardtel-backend-v1', archive_sha256=c['archive_sha256'],
                                artifacts=dict(serving_index_sha256=sha(path / 'serving_index.json'),
                                               synopsis_metadata_sha256=sha(ROOT / 'runs/team_research_2026-11-26/grids/medium/metadata.json')))
                payload.update(queries=queries, describe=False, versions=versions,
                               synopsis=str(ROOT / 'runs/team_research_2026-11-26/grids/medium'),
                               controls={v:str(ROOT / f'runs/team_research_2026-11-26/grids/{v}') for v in ('coarse','fine')})
                predictions[key] = invoke(payload)
                if arm in ('context','unconditional'):
                    previous = read(path / 'predictions.json')
                    for old,new in zip(previous,predictions[key]):
                        for field in ('model_estimate','g2_score','g2_decision','decision','estimate'):
                            assert old[field] == new['hybrid'][field], (key,field)
                target = OUT / 'predictions' / (key+'.json')
                write(target, predictions[key]); commitments[str(target.relative_to(ROOT))] = sha(target)
                index_path = path / 'serving_index.json'
                commitments[str(index_path.relative_to(ROOT))] = sha(index_path)
                inventory[key] = costs(index,key)
        verify(m['files']); verify(m['protected_files'])
        write(OUT / 'predictions_commitment.json', dict(files=commitments,
              manifest_sha256=sha(OUT / 'manifest.json'), retained_decisions_complete_before_truth=True, **FLAGS))
        state('offline_development_analysis')
        report = analyze(m,predictions,suites,inventory)
        verify(m['files']); verify(m['protected_files'])
        verify(commitments)
        write(OUT / 'report.json', report)
        write(ROOT / 'docs/results/team_strengthening_2026-11-27.json', dict(
            scope=report['scope'], mean_per_seed=report['mean_per_seed'],
            report='runs/team_strengthening_2026-11-27/report.json', **FLAGS))
        state('completed', report='runs/team_strengthening_2026-11-27/report.json',
              unique_public_queries=len(queries), case_query_executions=len(queries)*len(predictions))
    except BaseException as error:
        state('failed', error=f'{type(error).__name__}: {error}')
        raise


if __name__ == '__main__':
    main()
