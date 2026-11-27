#!/usr/bin/env python3
"""Independently recount stored development results; never rerun inference."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runs/team_strengthening_2026-11-27'


def read(path):
    return json.loads(Path(path).read_text())


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    import numpy as np
    manifest = read(OUT / 'manifest.json')
    assert digest(OUT / 'manifest.json') == read(OUT / 'manifest.sha256.json')['sha256']
    commitment = read(OUT / 'predictions_commitment.json')
    assert commitment['manifest_sha256'] == digest(OUT / 'manifest.json')
    for inventory in (manifest['files'], manifest['protected_files'], commitment['files']):
        for path, expected in inventory.items():
            assert digest(ROOT / path) == expected, path
    report = read(OUT / 'report.json')
    labels = read(OUT / 'offline_truth.json')
    c = manifest['contract']['serious_error']
    def is_bad(point, query):
        key = 'count' if query['aggregate']['function']=='count' else 'sum:IN_BYTES'
        truth = labels[query['id']]
        return abs(point-truth) > max(c['tau_rel']*abs(truth), c['tau_abs'][key])
    metrics_checked = api_checked = bounds_checked = 0
    for case, specification in report['cases'].items():
        rows = read(OUT / 'predictions' / (case+'.json'))
        offset = 0
        for suite, spec in manifest['suites'].items():
            queries = read(ROOT / spec['path'])['queries']
            subset = rows[offset:offset+len(queries)]; offset += len(queries)
            assert [r['hybrid']['query']['id'] for r in subset] == [q['id'] for q in queries]
            for row,q in zip(subset,queries):
                h, s = row['hybrid'], row['summary']
                assert row['api']['hybrid']['estimate'] == h['estimate']
                assert row['api']['summary']['estimate'] == s['estimate']
                expected = s['estimate'] if s['estimate'] is not None else (h['model_estimate'] if h['g2_decision']=='ANSWER' else None)
                assert row['api']['summary_then_g2']['estimate'] == expected
                for value in row['api'].values():
                    assert 'truth' not in value['query']
                    if value['source'] != 'joint_grid_summary':
                        assert value['uncertainty']['interval'] is None
                        assert not value['uncertainty']['within_tolerance_for_all_interval_values']
                    else:
                        assert value['uncertainty']['within_tolerance_for_all_interval_values']
                        if value['uncertainty']['exact']:
                            assert value['estimate'] == labels[q['id']]
                    api_checked += 1
                for value in (s,*row['summary_controls'].values()):
                    lo,hi = value['interval']
                    assert lo <= labels[q['id']] <= hi
                    bounds_checked += 1
            for policy, expected in specification['suites'][suite]['metrics'].items():
                points = []
                for row in subset:
                    h = row['hybrid']
                    gate = h['model_estimate'] if h['g2_decision']=='ANSWER' else None
                    if policy=='answer_all': point=h['model_estimate']
                    elif policy=='g2': point=gate
                    elif policy=='hybrid': point=h['estimate']
                    else:
                        level = policy.split('_')[1]
                        s = row['summary'] if level=='medium' else row['summary_controls'][level]
                        point = s['estimate']
                        if policy.endswith('_then_g2') and point is None: point=gate
                    points.append(point)
                answered = sum(p is not None for p in points)
                bad = sum(is_bad(p,q) for p,q in zip(points,queries) if p is not None)
                assert expected['answered']==answered and expected['serious_errors']==bad, (case,suite,policy)
                assert expected['risk']==(bad/answered if answered else None)
                metrics_checked += 1
            for level, expected in specification['suites'][suite]['incremental_model'].items():
                added = []
                for row,q in zip(subset,queries):
                    s = row['summary'] if level=='medium' else row['summary_controls'][level]
                    h = row['hybrid']
                    if s['estimate'] is None and h['g2_decision']=='ANSWER':
                        added.append(is_bad(h['model_estimate'],q))
                assert expected['added_answers']==len(added)
                assert expected['added_serious_errors']==sum(added)
                assert expected['added_risk']==(sum(added)/len(added) if added else None)
    byte_checks = {}
    for seed in (42,43,44):
        native_index = read(ROOT / f'runs/team_seed_stability_2026-11-21/100k/seed{seed}/serving_index.json')
        with np.load(ROOT / native_index['pools']['path']) as pool:
            source = {c:pool[c] for c in pool.files}
        cfg = read(ROOT / f'runs/team_byte_head_2026-11-21/seed{seed}/head_config.json')
        known = np.isin(source['L4_DST_PORT'],cfg['destination_vocab']) & np.isin(source['PROTOCOL'],cfg['protocol_vocab'])
        new_values = []
        for old,new in (('context','context_backoff'),('unconditional','unconditional_all')):
            prior_index = read(ROOT / f'runs/team_byte_head_2026-11-21/{old}/seed{seed}/serving_index.json')
            with np.load(ROOT / prior_index['pools']['path']) as prior, np.load(OUT / new / f'seed{seed}/pools.npz') as generated:
                assert np.array_equal(prior['IN_BYTES'][known], generated['IN_BYTES'][known])
                for column in source:
                    if column!='IN_BYTES': assert np.array_equal(source[column],generated[column])
                assert np.all(generated['IN_BYTES'] >= 0)
                new_values.append(generated['IN_BYTES'][~known])
        assert np.array_equal(*new_values)
        byte_checks[str(seed)] = dict(rows=len(known), oov_rows=int((~known).sum()),
                                     known_bytes_preserved=True, paired_oov_draws_identical=True,
                                     non_byte_fields_preserved=True)
    old = ROOT / 'runs/team_research_2026-11-26/fresh_final'
    for path, expected in read(old / 'commitment.json')['files'].items():
        assert digest(ROOT / path)==expected
    assert digest(old / 'freeze.json')==read(old / 'consumed.json')['freeze_sha256']
    release = read(ROOT / 'configs/release/release_v1.json')
    missing = []
    for path, expected in release['files'].items():
        if not (ROOT / path).exists(): missing.append(path)
        else: assert digest(ROOT / path)==expected
    assert len(missing)==3
    result = dict(passed=True, independent_metrics_checked=metrics_checked,
                  api_records_checked=api_checked, stored_summary_bounds_checked=bounds_checked,
                  byte_invariants=byte_checks, original_frozen_files_changed=[],
                  original_release_preexisting_missing=missing, final_queries_reexecuted=0,
                  old_final_predictions_preserved=True, new_gpu_training_runs=0,
                  privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False)
    (OUT / 'independent_verification.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__ == '__main__':
    main()
