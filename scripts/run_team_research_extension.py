#!/usr/bin/env python3
"""CPU stronger controls, storage curves, general-query summaries, fresh tests.

No original freeze is modified. New final suites are consumed once, only after
development selection and a new freeze. No GPU training or automatic promotion.
"""
import argparse
from collections import defaultdict
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import zipfile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT/'src')]
OUT = ROOT/'runs/team_research_2026-11-26'
SUITES = ROOT/'configs/integration/team_research_2026-11-26'
CONTRACT = ROOT/'configs/integration/team_scale_v2_2026-11-21/contract.json'
SIZES = (500, 2000, 5000, 20000)
LEVELS = ('coarse', 'medium', 'fine')
SEEDS = (42, 43, 44)
POLICIES = ('answer_all', 'g2', 'old_summary_only', 'hybrid', 'summary_first_all',
            'summary_first_g2', 'variation', 'summary_first_variation')
FLAGS = dict(privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value, exclusive=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, indent=2, allow_nan=False)+'\n'
    if exclusive:
        with path.open('x') as stream:
            stream.write(text)
    else:
        temporary = path.with_suffix(path.suffix+'.tmp'); temporary.write_text(text); temporary.replace(path)


def verify(files):
    for name, expected in files.items():
        if sha(ROOT/name) != expected:
            raise ValueError('Research input changed: '+name)


def serving(queries, runtime, kind='generated', describe=False, contract=None):
    payload = dict(queries=queries, runtime=str(Path(runtime).relative_to(ROOT)), kind=kind,
                   describe=describe, contract=contract)
    process = subprocess.run([sys.executable, '-B', 'scripts/research_retained_worker.py'],
        cwd=ROOT, input=json.dumps(payload), capture_output=True, text=True)
    if process.returncode:
        raise RuntimeError('Retained worker failed: '+process.stderr[-2500:])
    result = json.loads(process.stdout)
    if result['forbidden_attempts'] or result['offline_modules_imported']:
        raise AssertionError('Serving boundary failed')
    return result['rows']


def suite(spec):
    path = ROOT/spec['path']
    if sha(path) != spec['sha256']:
        raise ValueError('Query identity changed')
    return json.loads(path.read_text())['queries']


def cost(files, name):
    files = sorted(set(Path(p) for p in files))
    target = OUT/'costs'/(name+'.zip'); target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            for i, path in enumerate(files):
                entry = zipfile.ZipInfo(f'{i:02d}/{path.name}', date_time=(1980, 1, 1, 0, 0, 0))
                archive.writestr(entry, path.read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    return dict(raw_bytes=sum(p.stat().st_size for p in files), common_deflate6_bytes=target.stat().st_size,
                files=[str(p.relative_to(ROOT)) for p in files], codec='ZIP DEFLATE level6 for every arm')


def prepare():
    if OUT.exists():
        raise FileExistsError('Preserve existing research run')
    from guardtel.contract import load_contract
    load_contract(require_frozen=True)
    from scripts.prepare_research_suites import prepare as prepare_suites
    from scripts.build_grid_synopsis import build, public_cuts
    contract = json.loads(CONTRACT.read_text())
    archive = ROOT/contract['archive_path']
    if sha(archive) != contract['archive_sha256']:
        raise ValueError('Archive changed')
    OUT.mkdir(parents=True)
    definitions = prepare_suites(SUITES)
    for spec in definitions['suites'].values():
        spec['sha256'] = sha(ROOT/spec['path'])
    definitions['suites'].update({k: contract['suites'][k] for k in ('development', 'calibration')})
    names = ['app/grid_synopsis.py', 'app/research_replay.py', 'scripts/build_grid_synopsis.py',
             'scripts/prepare_research_suites.py', 'scripts/research_retained_worker.py',
             'scripts/run_team_research_extension.py', 'app/team_scale.py', 'app/team_hybrid_v2.py',
             'app/summary_tail.py', 'scripts/audit_team_query_history.py', 'configs/evaluation/contract_v1.json']
    protected = json.loads((ROOT/'runs/team_experiment_sequence_2026-11-24/execution_manifest.json').read_text())['protected_files']
    verify(protected)
    original_indices = {str(ROOT/f'runs/team_seed_stability_2026-11-21/100k/seed{s}/serving_index.json'): s for s in SEEDS}
    initial = dict(sizes=list(SIZES), levels=list(LEVELS), seeds=list(SEEDS), policies=list(POLICIES),
                   selection_rule=dict(max_risk_each_seed=.05, min_development_coverage=.75,
                                       min_stress_coverage=.50, min_general_development_coverage=.50,
                                       objective='Smallest common-codec retained bytes; then stable arm ID',
                                       upper_budget='Original full-size hybrid component closure'),
                   summaries='Non-private full joint binned counts and byte sums; public bins, not saved query answers',
                   calibration='70th percentile, inverted_cdf, of unlabeled calibration signals for each bank size',
                   cost_scope='Declared algorithmic retained files; common runtime excluded; original and identical-codec sizes both reported',
                   source_files={n: sha(ROOT/n) for n in names}, protected_files=protected,
                   original_indices={p: sha(p) for p in original_indices}, definitions=definitions,
                   contract=contract, final_queries_executed=0, automatic_promotion=False, **FLAGS)
    write(OUT/'design.json', initial, exclusive=True)
    frame = pd.read_csv(archive)
    grids = {}
    for level in LEVELS:
        directory = OUT/'grids'/level
        build(frame, public_cuts(level), directory, contract['archive_sha256'])
        grids[level] = dict(path=str(directory.relative_to(ROOT)),
                            cost=cost(list(directory.iterdir()), 'grid_'+level))
    cal = suite(definitions['suites']['calibration'])
    cases = []
    from guardtel.query import COLUMNS
    for seed in SEEDS:
        source_dir = ROOT/f'runs/team_seed_stability_2026-11-21/100k/seed{seed}'
        original = json.loads((source_dir/'serving_index.json').read_text())
        for n in SIZES:
            target = OUT/f'generated/n{n}/seed{seed}'; target.mkdir(parents=True)
            index = copy.deepcopy(original)
            if n < 20000:
                with np.load(ROOT/original['pools']['path']) as bank:
                    arrays = {c: bank[c].reshape(20, 20000)[:, :n].reshape(-1) for c in COLUMNS}
                np.savez(target/'pools.npz', **arrays)
                index['pools'] = dict(path=str((target/'pools.npz').relative_to(ROOT)), sha256=sha(target/'pools.npz'))
                for name, spec in original['references'].items():
                    raw = pd.read_csv(ROOT/spec['path']).iloc[:n]
                    path = target/(name+'.csv'); raw.to_csv(path, index=False)
                    index['references'][name] = dict(path=str(path.relative_to(ROOT)), sha256=sha(path))
                index['contract']['per_pool_rows'] = n
            index.update(threshold=None, variation_threshold=None)
            write(target/'serving_index.json', index)
            signals = serving(cal, target, describe=True)
            index['threshold'] = float(np.quantile([r['g2_score'] for r in signals], .7, method='inverted_cdf'))
            index['variation_threshold'] = float(np.quantile([r['variation_score'] for r in signals], .7, method='inverted_cdf'))
            if n == 20000 and index['threshold'] != original['threshold']:
                raise AssertionError('Full-bank original cutoff no longer reproduces')
            write(target/'serving_index.json', index)
            evidence = [ROOT/index['pools']['path'], ROOT/index['summary']['path'], target/'serving_index.json']
            evidence += [ROOT/v['path'] for v in index['references'].values()]
            cases.append(dict(id=f'n{n}_seed{seed}', n=n, seed=seed, path=str(target.relative_to(ROOT)),
                              cost=cost(evidence, f'generated_n{n}_seed{seed}')))
            write(OUT/'state.json', dict(state='preparing', last_case=cases[-1]['id'], final_queries_executed=0))
    inputs = dict(initial['source_files'])
    for spec in definitions['suites'].values():
        inputs[spec['path']] = spec['sha256']
    for p in (OUT/'grids').rglob('*'):
        if p.is_file(): inputs[str(p.relative_to(ROOT))] = sha(p)
    for p in (OUT/'generated').rglob('*'):
        if p.is_file(): inputs[str(p.relative_to(ROOT))] = sha(p)
    for case in cases:
        for name in case['cost']['files']:
            inputs[name] = sha(ROOT/name)
    for p in (OUT/'costs').glob('*.zip'):
        inputs[str(p.relative_to(ROOT))] = sha(p)
    for path in (archive, ROOT/'runs/team_followup_2026-11-21/summary_tail_100k.json'):
        inputs[str(path.relative_to(ROOT))] = sha(path)
    manifest = dict(initial, cases=cases, grids=grids, files=inputs)
    write(OUT/'manifest.json', manifest, exclusive=True)
    write(OUT/'manifest.sha256.json', dict(sha256=sha(OUT/'manifest.json')), exclusive=True)
    write(OUT/'state.json', dict(state='prepared', final_queries_executed=0))
    print('Prepared fixed CPU controls, storage budgets and metadata-only reserved suites.', flush=True)


def load_manifest():
    if sha(OUT/'manifest.json') != json.loads((OUT/'manifest.sha256.json').read_text())['sha256']:
        raise ValueError('Manifest changed')
    m = json.loads((OUT/'manifest.json').read_text()); verify(m['files']); verify(m['protected_files'])
    for p, expected in m['original_indices'].items():
        if sha(p) != expected: raise ValueError('Original runtime changed')
    return m


def measures(values, queries, labels, contract):
    from guardtel.metrics import serious
    answered = [(q, v) for q, v in zip(queries, values) if v is not None]
    bad = sum(bool(serious(v, labels[q['id']]['truth'], q, contract)) for q, v in answered)
    result = dict(queries=len(queries), answered=len(answered), serious_errors=bad,
                  coverage=len(answered)/len(queries), risk=bad/len(answered) if answered else None,
                  acceptable_answer_rate=(len(answered)-bad)/len(queries))
    result['strata'] = {}
    for key in ('operator', 'general', 'count', 'sum', 'zero', 'small_support'):
        ids = [i for i, q in enumerate(queries) if q['stratum'] == key or q['aggregate']['function'] == key
               or key == 'zero' and labels[q['id']]['truth'] == 0
               or key == 'small_support' and 0 < labels[q['id']]['support'] < 10]
        ans = [i for i in ids if values[i] is not None]
        errors = sum(bool(serious(values[i], labels[queries[i]['id']]['truth'], queries[i], contract)) for i in ans)
        result['strata'][key] = dict(queries=len(ids), answered=len(ans), serious_errors=errors,
                                     coverage=len(ans)/len(ids) if ids else None,
                                     risk=errors/len(ans) if ans else None)
    return result


def run_predictions(m, names, directory):
    definitions = {name: suite(m['definitions']['suites'][name]) for name in names}
    queries = [q for subset in definitions.values() for q in subset]
    generated, grids, commitments = {}, {}, {}
    selected_size = None
    if names[0].startswith('new_final'):
        selected_size = json.loads((OUT/'selection.json').read_text())['selected'].get('n')
    for case in m['cases']:
        if names[0].startswith('new_final') and case['n'] not in (20000, selected_size):
            continue
        rows = serving(queries, ROOT/case['path'])
        if [r['query'] for r in rows] != queries: raise AssertionError('Query identity mismatch')
        if names[0] == 'development' and case['n'] == 20000:
            original = json.loads((ROOT/f'runs/team_seed_stability_2026-11-21/100k/seed{case["seed"]}/predictions.json').read_text())
            for prior, current in zip(original, rows):
                for key in ('query', 'model_estimate', 'g2_decision', 'g2_score', 'estimate', 'g2_threshold'):
                    if prior[key] != current[key]:
                        raise AssertionError('Original full-bank decisions changed: '+key)
        path = directory/(case['id']+'.json'); write(path, rows, exclusive=True)
        commitments[str(path.relative_to(ROOT))] = sha(path); generated[case['id']] = rows
        print('Retained predictions', names, case['id'], flush=True)
    for level in LEVELS:
        rows = serving(queries, ROOT/m['grids'][level]['path'], kind='grid', contract=m['contract'])
        path = directory/('grid_'+level+'.json'); write(path, rows, exclusive=True)
        commitments[str(path.relative_to(ROOT))] = sha(path); grids[level] = rows
    write(directory/'commitment.json', dict(files=commitments, all_decisions_fixed_before_truth=True), exclusive=True)
    return definitions, queries, generated, grids


def analyze(m, definitions, queries, generated, grids, directory):
    # This offline parent alone computes truth, after all serving files are sealed.
    from guardtel.executor import ColumnarTable
    raw = ColumnarTable.from_csv(ROOT/m['contract']['archive_path'])
    labels = {q['id']: dict(truth=(r := raw.execute(q, raw.rows))['estimate'], support=r['synthetic_support']) for q in queries}
    write(directory/'offline_truth.json', labels)
    report = dict(suites={}, final_queries_executed=len(queries) if next(iter(definitions)).startswith('new_final') else 0,
                  cost_scope=m['cost_scope'], original_final_reused=False, automatic_promotion=False, **FLAGS)
    offset = 0
    for name, subset in definitions.items():
        sl = slice(offset, offset+len(subset)); offset += len(subset)
        arms = {}
        for level, rows in grids.items():
            vals = [r['estimate'] for r in rows[sl]]
            arms['grid_'+level] = dict(kind='grid', level=level, cost=m['grids'][level]['cost'],
                                       metrics=measures(vals, subset, labels, m['contract']),
                                       exact_queries=sum(r['exact'] for r in rows[sl]))
        for case in m['cases']:
            if case['id'] not in generated: continue
            rows = generated[case['id']][sl]
            for policy in POLICIES:
                key=f'{case["id"]}/{policy}'
                arms[key] = dict(kind='generated', policy=policy, case=case['id'], n=case['n'], seed=case['seed'],
                                 cost=case['cost'], metrics=measures([r['estimates'][policy] for r in rows], subset, labels, m['contract']))
            for level in LEVELS:
                vals = [g['estimate'] if g['estimate'] is not None else r['estimates']['g2']
                        for g, r in zip(grids[level][sl], rows)]
                joint_cost = dict(raw_bytes=case['cost']['raw_bytes']+m['grids'][level]['cost']['raw_bytes'],
                                  common_deflate6_bytes=case['cost']['common_deflate6_bytes']+m['grids'][level]['cost']['common_deflate6_bytes'])
                arms[f'{case["id"]}/grid_{level}_then_g2'] = dict(kind='grid_then_g2', level=level,
                    case=case['id'], n=case['n'], seed=case['seed'], cost=joint_cost,
                    metrics=measures(vals, subset, labels, m['contract']))
        report['suites'][name] = dict(queries=len(subset), arms=arms)
    write(directory/'report.json', report)
    return report


def select_candidate(report, m):
    rule = m['selection_rule']; eligible = []
    budget = min(c['cost']['common_deflate6_bytes'] for c in m['cases'] if c['n'] == 20000)
    for key, arm in report['suites']['development']['arms'].items():
        if arm['kind'] not in ('grid', 'grid_then_g2'): continue
        a, b = arm['metrics'], report['suites']['stress_development']['arms'][key]['metrics']
        if (a['risk'] is not None and b['risk'] is not None and max(a['risk'], b['risk']) <= rule['max_risk_each_seed']
                and a['coverage'] >= rule['min_development_coverage'] and b['coverage'] >= rule['min_stress_coverage']
                and a['strata']['general']['coverage'] >= rule['min_general_development_coverage']
                and arm['cost']['common_deflate6_bytes'] <= budget):
            # A mixed arm must meet criteria for all three fixed seeds, not a best seed.
            if arm['kind'] == 'grid_then_g2':
                valid = True
                for suite_name, minimum in [('development', rule['min_development_coverage']),
                                            ('stress_development', rule['min_stress_coverage'])]:
                    family = [v for v in report['suites'][suite_name]['arms'].values()
                              if v['kind']=='grid_then_g2' and v['n']==arm['n'] and v['level']==arm['level']]
                    if len(family)!=3 or any(v['metrics']['risk'] is None or v['metrics']['risk'] > rule['max_risk_each_seed']
                                             or v['metrics']['coverage'] < minimum
                                             or suite_name == 'development' and v['metrics']['strata']['general']['coverage'] < rule['min_general_development_coverage'] for v in family):
                        valid = False
                if not valid: continue
            eligible.append((arm['cost']['common_deflate6_bytes'], key, arm))
    eligible.sort(key=lambda x: (x[0], x[1]))
    return dict(eligible_arms=len(eligible), selected_id=eligible[0][1] if eligible else None,
                selected=eligible[0][2] if eligible else None, selection_rule=rule,
                uses_only_development_and_stress_development=True)


def develop():
    m = load_manifest(); directory = OUT/'development'
    if directory.exists(): raise FileExistsError('Preserve existing development run')
    directory.mkdir()
    write(OUT/'state.json', dict(state='development_serving', final_queries_executed=0))
    definitions, qs, generated, grids = run_predictions(m, ['development', 'calibration', 'stress_development'], directory)
    report = analyze(m, definitions, qs, generated, grids, directory)
    selected = select_candidate(report, m)
    write(OUT/'selection.json', selected, exclusive=True)
    verify(m['files']); verify(m['protected_files'])
    write(OUT/'state.json', dict(state='development_completed', selected_id=selected['selected_id'], final_queries_executed=0))
    print(json.dumps(selected, indent=2), flush=True)


def final():
    m = load_manifest(); selected = json.loads((OUT/'selection.json').read_text())
    if selected['selected'] is None:
        print('No eligible development candidate; final suites remain unused.'); return
    directory = OUT/'fresh_final'; directory.mkdir(exist_ok=True)
    freeze = dict(design_sha256=sha(OUT/'manifest.json'), selection_sha256=sha(OUT/'selection.json'),
                  selected=selected, comparisons=['all full-size generated arms', 'all three grid resolutions'],
                  new_final_suites={k: v for k, v in m['definitions']['suites'].items() if k.startswith('new_final')},
                  authorization='User authorized task5 when scientifically justified; preregistered development criteria met',
                  old_final_reexecution_allowed=False, **FLAGS)
    write(directory/'freeze.json', freeze, exclusive=True)
    write(directory/'consumed.json', dict(freeze_sha256=sha(directory/'freeze.json')), exclusive=True)
    write(OUT/'state.json', dict(state='fresh_final_serving', final_queries_executed=0))
    definitions, qs, generated, grids = run_predictions(m, ['new_final_in_grid', 'new_final_off_grid'], directory)
    report = analyze(m, definitions, qs, generated, grids, directory)
    verify(m['files']); verify(m['protected_files'])
    write(OUT/'state.json', dict(state='fresh_final_completed', final_queries_executed=len(qs), old_final_reexecuted=False))
    print('Fresh final completed once:', len(qs), 'questions.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['prepare', 'develop', 'final'])
    args = parser.parse_args()
    try:
        dict(prepare=prepare, develop=develop, final=final)[args.phase]()
    except BaseException as error:
        if OUT.exists(): write(OUT/'failure.json', dict(phase=args.phase, error=f'{type(error).__name__}: {error}'))
        raise


if __name__ == '__main__':
    main()
