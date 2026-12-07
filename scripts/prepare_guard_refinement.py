"""New group-disjoint workloads generated from metadata only."""
import json
from pathlib import Path
import random

from scripts.audit_team_query_history import ROOT, PRIVATE, queries, identity
from scripts.prepare_research_suites import complement_groups
from scripts.build_grid_synopsis import public_cuts
from studio.ports import KNOWN_PORTS
from guardtel.query import COLUMNS, validate


def prepare(directory):
    directory = Path(directory)
    if directory.exists():
        raise FileExistsError('Preserve existing refinement definitions')
    excluded, sources = set(), []
    roots = [ROOT/'configs',ROOT/'app',ROOT/'sunghyun_lab/guard3',PRIVATE/'configs',
             ROOT/'team_workspaces/bilol-calibration/configs',ROOT/'team_workspaces/bilol-retention/configs']
    for path in sorted({p for root in roots if root.exists() for p in root.rglob('*.json')}):
        found = list(queries(json.loads(path.read_text())))
        if found:
            excluded.update(identity(q,True) for q in found)
            sources.append(str(path))
    grids = json.loads((ROOT/'configs/evaluation/contract_v1.json').read_text())['calibration']['grids']
    fine = public_cuts('fine')
    midpoint = {c:sorted({(a+b)//2 for a,b in zip(grids[c][:-1],grids[c][1:])
                          if b-a>2 and (a+b)//2 not in fine[c]})
                for c in COLUMNS if c not in ('PROTOCOL','L4_SRC_PORT','L4_DST_PORT')}
    ports = sorted({v.port for v in KNOWN_PORTS})
    rng = random.Random(2026112702)
    design = [('development',36,('public','midpoint')),
              ('calibration',128,('public','midpoint')),
              ('reserved_public',36,('public',)),('reserved_midpoint',36,('midpoint',))]
    directory.mkdir(parents=True)
    result, all_groups = {}, set()
    for name,quota,families in design:
        rows = []
        for family in families:
            for stratum in ('operator','general'):
                for arity in (2,3):
                    accepted = 0
                    for _ in range(500000):
                        if accepted==quota:
                            break
                        columns = sorted(rng.sample(['PROTOCOL','L4_DST_PORT','IN_BYTES'] if stratum=='operator' else list(COLUMNS),arity))
                        if stratum=='general' and set(columns)<={'PROTOCOL','L4_DST_PORT','IN_BYTES'}:
                            continue
                        numeric = [c for c in columns if c in midpoint and midpoint[c]]
                        if family=='midpoint' and not numeric:
                            continue
                        changed = rng.choice(numeric) if family=='midpoint' else None
                        atoms = []
                        for c in columns:
                            if c=='PROTOCOL':
                                value,op = rng.choice([1,6,17]),rng.choice(['eq','ne'])
                            elif c.endswith('_PORT'):
                                value,op = rng.choice(ports if stratum=='operator' else grids[c]),rng.choice(['eq','ne'])
                            else:
                                values = midpoint[c] if c==changed else ([128,1024,8192,65536] if stratum=='operator' else grids[c])
                                value,op = rng.choice(values),rng.choice(['lt','ge'])
                            atoms.append(dict(column=c,operator=op,value=value))
                        q = dict(aggregate=dict(function='count',column=None),predicates=atoms)
                        validate(q);group = identity(q,True)
                        if group in excluded or any(v in excluded for v in complement_groups(q)):
                            continue
                        excluded.add(group);all_groups.add(group);accepted += 1
                        for fn,col in (('count',None),('sum','IN_BYTES')):
                            rows.append(dict(q,aggregate=dict(function=fn,column=col),id=f'refine_{name}_{group[:16]}_{fn}',
                                             group=group,stratum=stratum,family=family,partition=name))
                    if accepted!=quota:
                        raise RuntimeError('Not enough unused predicate groups')
        path = directory/(name+'.json')
        path.write_text(json.dumps(dict(queries=rows,oracle_answers_computed=False),indent=2)+'\n')
        result[name] = dict(path=str(path.relative_to(ROOT)),queries=len(rows),groups=len(rows)//2)
    return dict(suites=result,historical_definition_sources=len(sources),groups=len(all_groups),
                exact_and_one_atom_complement_groups_excluded=True,
                limitations=['One archive and structured public/midpoint query families.',
                             'Group disjointness does not establish semantic or deployment independence.',
                             'COUNT and SUM for the same conditions are kept in the same partition.'])
