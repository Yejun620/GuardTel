#!/usr/bin/env python3
"""Identity-only audit. Parses reserved queries; never imports any executor/oracle.

Reports aggregate overlap counts without printing reserved query definitions.
All query definitions found in other checked sources are conservatively exposed.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = Path('/home/yjlee/CSE310-yejun')


def queries(value):
    if isinstance(value, dict):
        if isinstance(value.get('aggregate'), dict) and isinstance(value.get('predicates'), list):
            yield value
        else:
            for child in value.values():
                yield from queries(child)
    elif isinstance(value, list):
        for child in value:
            yield from queries(child)


def identity(query, predicates_only=False):
    atoms = []
    for predicate in query.get('predicates', []):
        column, operator, value = predicate['column'], predicate['operator'], predicate['value']
        if isinstance(value, float) and value.is_integer():
            value = int(value)
        if operator == 'le' and isinstance(value, int):
            operator, value = 'lt', value + 1
        elif operator == 'gt' and isinstance(value, int):
            operator, value = 'ge', value + 1
        if operator in ('in', 'not_in'):
            value = sorted(set(value))
        atoms.append((column, operator, value))
    atoms.sort(key=lambda a: json.dumps(a, sort_keys=True))
    aggregate = query['aggregate']
    key = dict(predicates=atoms)
    if not predicates_only:
        key['aggregate'] = dict(function=aggregate['function'], column=aggregate.get('column'))
    return hashlib.sha256(json.dumps(key, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def audit():
    sys.path.insert(0, str(ROOT / 'src'))
    from guardtel.query import validate
    reserved = PRIVATE / 'configs/evaluation/retention_final_2026-11-16/final_queries.json'
    held = list(queries(json.loads(reserved.read_text())))
    exact = {identity(q) for q in held}
    groups = {identity(q, True) for q in held}
    compatible = 0
    for query in held:
        try:
            validate(query)
            compatible += 1
        except ValueError:
            pass
    roots = [ROOT / 'configs/evaluation', ROOT / 'app', ROOT / 'sunghyun_lab/guard3',
             ROOT / 'team_workspaces/bilol-calibration/configs/evaluation',
             ROOT / 'team_workspaces/bilol-retention/configs/evaluation', PRIVATE / 'configs/evaluation']
    paths = {p.resolve() for base in roots if base.exists() for p in base.rglob('*.json')}
    paths.add(PRIVATE / 'runs/yejun_retention_v2_2026-11-13/workload_plan.json')
    paths.discard(reserved.resolve())
    seen, seen_groups, sources = set(), set(), []
    for path in sorted(paths):
        if not path.exists():
            continue
        found = list(queries(json.loads(path.read_text())))
        if not found:
            continue
        keys = {identity(q) for q in found}
        predicates = {identity(q, True) for q in found}
        seen.update(keys)
        seen_groups.update(predicates)
        sources.append(dict(path=str(path), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            query_definitions=len(found), exact_reserved_overlap=len(keys & exact),
            predicate_group_overlap=len(predicates & groups)))
    return dict(reserved_path=str(reserved), reserved_sha256=hashlib.sha256(reserved.read_bytes()).hexdigest(),
        reserved_queries=len(held), reserved_predicate_groups=len(groups),
        checked_sources=len(sources), unique_exposed_queries=len(seen),
        exact_query_overlap=len(exact & seen), predicate_group_overlap=len(groups & seen_groups),
        overlapping_reserved_queries=sum(identity(q) in seen for q in held),
        current_frozen_api_compatible_queries=compatible,
        final_queries_executed=0, oracle_answers_computed=False,
        final144_eligible_under_exact_identity_audit=not (exact & seen or groups & seen_groups),
        limitation='Checked available query-definition files only; cannot prove absence of unrecorded exposure, semantic range overlap or statistical dependence. Eligibility is not authorization to score final.',
        sources=sources)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    report = audit()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: v for k, v in report.items() if k != 'sources'}, indent=2))


if __name__ == '__main__':
    main()
