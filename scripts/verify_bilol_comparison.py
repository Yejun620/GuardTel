#!/usr/bin/env python3
"""Independent stdlib verification of sealed Bilol-integration predictions.

Does not import serving code, load raw records, or rerun any inference or final.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def verify(output):
    output = Path(output)
    manifest = read(output/'manifest.json')
    for name, expected in {**manifest['files'], **manifest['protected_files']}.items():
        if sha(ROOT/name) != expected:
            raise AssertionError('Protected input changed: '+name)
    labels = read(ROOT/'runs/guard_automation_2026-11-27/stage2/labels.json')
    report = read(output/'report.json')
    assert report['manifest_sha256'] == sha(output/'manifest.json')
    assert manifest['final_queries_executed'] == report['final_queries_executed'] == 0
    assert manifest['automatic_promotion'] is report['automatic_promotion'] is False
    assert manifest['model_weights_modified'] is report['model_weights_modified'] is False
    counts = dict(metric_records=0, policy_decisions=0, certified_answers=0,
                  outer_intervals=0, peer_role_checks=0, extension_checks=0)
    for case, sealed in read(output/'sealed.json').items():
        path = ROOT/sealed['path']; assert sha(path) == sealed['sha256']
        result = read(path)
        assert not result['forbidden_attempts'] and not result['offline_modules_imported']
        assert result['scored'] is False
        seed = case[-2:]
        assert set(result['versions']['actual_peer_roles'].values()) == {
            'seed'+s for s in ('42','43','44') if s != seed}
        counts['peer_role_checks'] += 1
        offset = 0
        for suite, size in manifest['suites'].items():
            rows = result['rows'][offset:offset+size]; offset += size
            assert len(rows) == size
            expected_ids = [q['id'] for q in read(ROOT/f'configs/integration/guard_automation_2026-11-27/{suite}.json')['queries']]
            assert [r['query']['id'] for r in rows] == expected_ids
            for policy in manifest['policies']:
                accepted = wrong = 0
                for row in rows:
                    q, record = row['query'], row['records'][policy]
                    truth = labels[q['id']]; point = record['estimate']
                    assert (record['decision']=='ABSTAIN') == (point is None)
                    floor = 10 if q['aggregate']['function']=='count' else 49368.737
                    if point is not None:
                        assert math.isfinite(point) and point >= 0
                        accepted += 1
                        error = abs(point-truth) > max(.5*abs(truth), floor)
                        wrong += error
                    if record['uncertainty']['within_tolerance_for_all_interval_values']:
                        lo, hi = record['uncertainty']['interval']
                        assert record['decision']=='SUMMARY' and point is not None
                        assert lo <= truth <= hi
                        # For 0<=relative<1 the endpoint constraints cover the interval.
                        assert all(abs(point-t) <= max(.5*t,floor) for t in (lo,hi))
                        assert not error
                        counts['certified_answers'] += 1
                    elif record['decision']=='ANSWER':
                        assert record['uncertainty']['interval'] is None
                    counts['policy_decisions'] += 1
                expected = report['cases'][case]['suites'][suite][policy]
                assert expected == dict(queries=size, answered=accepted, serious_errors=wrong,
                    acceptable_answers=accepted-wrong, coverage=accepted/size,
                    risk=wrong/accepted if accepted else None)
                counts['metric_records'] += 1
            added = added_wrong = changes = 0
            for row in rows:
                truth = labels[row['query']['id']]
                for key in ('coarse_interval','fine_interval'):
                    lo, hi = row['evidence'][key]
                    assert lo <= truth <= hi
                    counts['outer_intervals'] += 1
                records = row['records']
                if records['fine']['estimate'] is None and records['bilol_fine']['estimate'] is not None:
                    added += 1
                    floor = 10 if row['query']['aggregate']['function']=='count' else 49368.737
                    added_wrong += abs(records['bilol_fine']['estimate']-truth)>max(.5*truth,floor)
                changes += records['bilol_variance']['estimate'] != records['bilol_consensus']['estimate']
                # Summary-first composition must preserve the fine synopsis answers.
                if records['fine']['estimate'] is not None:
                    assert records['bilol_fine']['estimate'] == records['fine']['estimate']
            assert report['cases'][case]['suites'][suite]['fine_extension'] == dict(
                added_answers=added, added_serious_errors=added_wrong, consensus_changed_decisions=changes)
            counts['extension_checks'] += 1
        assert offset == len(result['rows'])
    return dict(status='passed', independent_stdlib=True, **counts,
                protected_files_verified=len(manifest['protected_files']),
                final_queries_executed=0, inference_rerun=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'runs/bilol_integration_2026-11-30')
    args = parser.parse_args()
    value = verify(args.output)
    with (args.output/'independent_verification.json').open('x') as stream:
        stream.write(json.dumps(value, indent=2)+'\n')
    print(json.dumps(value))
