"""Metadata-only new suites: stress development plus two sealed final sets."""
import copy
import json
from pathlib import Path
import random

from scripts.audit_team_query_history import ROOT, PRIVATE, queries, identity
from scripts.build_grid_synopsis import public_cuts
from studio.ports import KNOWN_PORTS
from guardtel.query import COLUMNS, validate


def complement_groups(query):
    for i, atom in enumerate(query['predicates']):
        other = copy.deepcopy(query)
        other['predicates'][i]['operator'] = {'eq': 'ne', 'ne': 'eq', 'lt': 'ge', 'ge': 'lt'}[atom['operator']]
        yield identity(other, True)


def prepare(directory):
    directory = Path(directory)
    if directory.exists():
        raise FileExistsError('Preserve previously generated suites')
    roots = [ROOT/'configs', ROOT/'app', ROOT/'sunghyun_lab/guard3',
             ROOT/'team_workspaces/bilol-calibration/configs', ROOT/'team_workspaces/bilol-retention/configs',
             PRIVATE/'configs']
    excluded, sources = set(), []
    for path in sorted({p for base in roots if base.exists() for p in base.rglob('*.json')}):
        found = list(queries(json.loads(path.read_text())))
        if found:
            excluded.update(identity(q, True) for q in found)
            sources.append(str(path))
    grids = json.loads((ROOT/'configs/evaluation/contract_v1.json').read_text())['calibration']['grids']
    cuts = public_cuts('fine')
    midpoint = {c: sorted({(a+b)//2 for a, b in zip(grids[c][:-1], grids[c][1:])
                           if b-a > 2 and (a+b)//2 not in cuts[c]})
                for c in COLUMNS if c not in ('PROTOCOL', 'L4_SRC_PORT', 'L4_DST_PORT')}
    ports = sorted({p.port for p in KNOWN_PORTS})
    rng = random.Random(2026112601)
    directory.mkdir(parents=True)
    specifications = {}
    for name, off_grid in [('stress_development', True), ('new_final_in_grid', False), ('new_final_off_grid', True)]:
        result = []
        for stratum in ('operator', 'general'):
            for arity in (2, 3):
                accepted = 0
                for _ in range(200000):
                    if accepted == 18:
                        break
                    columns = sorted(rng.sample(['PROTOCOL', 'L4_DST_PORT', 'IN_BYTES'] if stratum == 'operator' else list(COLUMNS), arity))
                    if stratum == 'general' and set(columns) <= {'PROTOCOL', 'L4_DST_PORT', 'IN_BYTES'}:
                        continue
                    numeric = [c for c in columns if c in midpoint and midpoint[c]]
                    if off_grid and not numeric:
                        continue
                    changed = rng.choice(numeric) if off_grid else None
                    atoms = []
                    for c in columns:
                        if c == 'PROTOCOL':
                            value, op = rng.choice([1, 6, 17]), rng.choice(['eq', 'ne'])
                        elif c.endswith('_PORT'):
                            value, op = rng.choice(ports if stratum == 'operator' else grids[c]), rng.choice(['eq', 'ne'])
                        else:
                            values = midpoint[c] if c == changed else ([128, 1024, 8192, 65536] if stratum == 'operator' else grids[c])
                            value, op = rng.choice(values), rng.choice(['lt', 'ge'])
                        atoms.append(dict(column=c, operator=op, value=value))
                    q = dict(aggregate=dict(function='count', column=None), predicates=atoms)
                    validate(q); group = identity(q, True)
                    if group in excluded or any(g in excluded for g in complement_groups(q)):
                        continue
                    excluded.add(group); accepted += 1
                    for fn, col in [('count', None), ('sum', 'IN_BYTES')]:
                        result.append(dict(q, aggregate=dict(function=fn, column=col), group=group,
                                           id=f'{name}_{group[:16]}_{fn}', partition=name, stratum=stratum))
                if accepted != 18:
                    raise RuntimeError('Insufficient unused metadata query groups')
        path = directory/(name+'.json')
        path.write_text(json.dumps(dict(queries=result, oracle_answers_computed=False), indent=2)+'\n')
        specifications[name] = dict(path=str(path.relative_to(ROOT)), queries=len(result),
                                    literal_family='off_grid_numeric_midpoints' if off_grid else 'public_grid',
                                    definition_only=True)
    return dict(suites=specifications, historical_definition_sources=len(sources),
                exact_and_complement_groups_excluded=True,
                limitations=['Identity disjointness does not imply statistical or semantic independence.',
                             'Both final sets use one retained archive and a declared 50/50 operator/general mix.',
                             'Off-grid numeric midpoints are a structured stress family, not measured deployment prevalence.'])
