#!/usr/bin/env python3
"""Generate new development/calibration/reserved-final identities from metadata.

No archive, predictions or oracle imports. Historical/reserved definitions are
parsed only to exclude identities, predicate groups and complement siblings.
"""
import copy
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / 'src'))
from scripts.audit_team_query_history import audit, identity, queries
from guardtel.query import COLUMNS, validate
from studio.ports import KNOWN_PORTS


def siblings(query):
    for i, atom in enumerate(query['predicates']):
        complement = {'eq': 'ne', 'ne': 'eq', 'lt': 'ge', 'ge': 'lt'}.get(atom['operator'])
        if complement:
            other = copy.deepcopy(query)
            other['predicates'][i]['operator'] = complement
            yield identity(other, True)


def main():
    out = ROOT / 'configs/integration/team_scale_v2_2026-11-21'
    if out.exists():
        raise FileExistsError(out)
    history = audit()
    excluded = set()
    sources = [s['path'] for s in history['sources']] + [history['reserved_path']]
    for path in sources:
        excluded.update(identity(q, True) for q in queries(json.loads(Path(path).read_text())))
    historical_groups = len(excluded)
    old = json.loads((ROOT / 'configs/evaluation/contract_v1.json').read_text())
    grids = old['calibration']['grids']
    port_values = sorted({p.port for p in KNOWN_PORTS})
    rng = random.Random(20261121)
    artifacts = {}
    result = {}
    for partition in ('development', 'calibration', 'reserved_final'):
        group_queries = []
        # 36 operator groups + 36 general groups; COUNT/SUM paired within each.
        for stratum, sizes in [('operator', [(2,18),(3,18)]),
                               ('general', [(2,18),(3,18)])]:
            for complexity, wanted in sizes:
                accepted = 0
                for _ in range(200000):
                    if accepted == wanted:
                        break
                    columns = (rng.sample(['PROTOCOL','L4_DST_PORT','IN_BYTES'], complexity)
                        if stratum == 'operator' else rng.sample(list(COLUMNS), complexity))
                    if stratum == 'general' and set(columns) <= {'PROTOCOL','L4_DST_PORT','IN_BYTES'}:
                        continue
                    predicates = []
                    for column in sorted(columns):
                        if column == 'PROTOCOL':
                            value, operator = rng.choice([1,6,17]), rng.choice(['eq','ne'])
                        elif column.endswith('_PORT'):
                            values = port_values if stratum == 'operator' else grids[column]
                            value, operator = rng.choice(values), rng.choice(['eq','ne'])
                        else:
                            values = [128,1024,8192,65536] if stratum == 'operator' else grids[column]
                            value, operator = rng.choice(values), rng.choice(['lt','ge'])
                        predicates.append(dict(column=column, operator=operator, value=value))
                    query = dict(aggregate=dict(function='count', column=None), predicates=predicates)
                    validate(query)
                    group = identity(query, True)
                    if group in excluded or any(s in excluded for s in siblings(query)):
                        continue
                    excluded.add(group)
                    accepted += 1
                    for function, column in [('count',None),('sum','IN_BYTES')]:
                        group_queries.append(dict(query, aggregate=dict(function=function,column=column),
                            id=f'{partition}_{stratum}_{group[:16]}_{function}', group=group,
                            stratum=stratum, partition=partition))
                if accepted != wanted:
                    raise RuntimeError(f'Insufficient fresh groups: {partition}/{stratum}/c{complexity}: {accepted}/{wanted}')
        assert len(group_queries) == 144
        result[partition] = group_queries
    out.mkdir(parents=True)
    for name, qs in result.items():
        path = out / (name + '.json')
        path.write_text(json.dumps(dict(partition=name, oracle_answers_computed=False,queries=qs),indent=2)+'\n')
        artifacts[name] = dict(path=str(path.relative_to(ROOT)),sha256=hashlib.sha256(path.read_bytes()).hexdigest(),queries=len(qs))
    contract = dict(version='team-scale-development-v2',archive_rows=100000,
        archive_sha256='106f854f9a3630b311f8151322ce20c0a12b9da4665e38d4567c5ac0c7e6611d',
        archive_path='data/processed/nf_unsw_nb15_v2/overnight_100k/selected.csv',
        suites=artifacts, generation_seed=20261121, historical_predicate_groups_excluded=historical_groups,
        generation_inputs='Fixed public schema, public literal grids and historical identities only. No data, predictions or labels.',
        serious_error=old['serious_error'], g2_lambda=4, disagreement_cap=1000,
        threshold_rule='70th percentile of finite calibration G2 scores, inverted-CDF; inclusive ties; no labels used',
        summary_rule='Exact non-private tail correction, R1 disagreement and 2*summary_SD <= online tolerance',
        selected_candidate='precision; fixed before these development/calibration outcomes',
        per_pool_rows=20000, pool_seeds=list(range(1000,1020)),training_seeds=[42,43,44],epochs=200,
        privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False,
        automatic_evaluation_suites=['development','calibration'],reserved_final_scoring_enabled=False,
        limitations=['Query-group disjointness does not imply semantic/statistical independence.',
                      'Uses two/three-predicate conjunctions; historical single-predicate grid identities are largely exhausted. Not a complete deployment distribution.',
                      '50/50 operator/general mixture is an explicit benchmark distribution, not measured deployment prevalence.',
                      'Non-private tail totals use more retained information; no private-summary improvement claim.'])
    (out/'contract.json').write_text(json.dumps(contract,indent=2)+'\n')
    print(json.dumps(dict(path=str(out),queries_per_partition=144,reserved_final_scored=False,
        historical_groups_excluded=historical_groups)))


if __name__ == '__main__':
    main()
