"""Public-only fresh MEAN catalogue for the defined-answer calibration redesign."""
import itertools
import json
from pathlib import Path
import random

from .calibration_workload import digest,write_new
from .query_spec import FIELDS,canonical
from .value_workload import atoms as original_atoms,CATALOGUES as PRIOR

ROOT=Path(__file__).resolve().parents[2]
DIRECTORY=ROOT/'configs/evaluation/mean_design_v1'
CATALOGUES=(*PRIOR,'configs/evaluation/value_reliability_v1/queries.json')
STUDY=dict(version=1,role='mean_design_development',construction_seed=2026110912,
           reference_rows=20000,reference_sha256='f88246d65cc48dbb704a37c7aacebcb7a73c06e0bc5209b4aad875d6ec067d30',
           rows_per_seed=4096,inference_seeds=[5104729,5130363,5155921,5181081,5206369],
           defined_answer_fraction=.5,cv_folds=5,l2_penalty=.1,gradient_steps=2000,learning_rate=.2,
           candidate_order=['baseline','disagreement','concentration','combined'],
           selection_role='calibration',final_queries_evaluated=False,privacy_guarantee_claimed=False,
           count_sum_unchanged=True,api_promoted=False)


def exclusions(root=ROOT):
    queries=[];hashes={};root=Path(root)
    for name in CATALOGUES:
        path=root/name;m=json.loads((path.parent/'manifest.json').read_text())
        if digest(path)!=m['sha256'][path.name]:raise ValueError('Prior public catalogue drift')
        queries.extend(json.loads(path.read_text())['queries']);hashes[name]=digest(path)
    return queries,hashes


def build(reserved):
    used={canonical(q) for q in reserved};rng=random.Random(2026110912);result=[]
    atoms={c:original_atoms(c) for c in FIELDS}
    # Public categorical complements enlarge the exhausted single-field pool.
    for c in ('PROTOCOL','L4_SRC_PORT','L4_DST_PORT'):
        atoms[c]+=[dict(p,operator='ne') for p in atoms[c] if p['operator']=='eq']
    for arity in (1,2,3):
        families=list(itertools.combinations(sorted(FIELDS),arity));count=0
        for _ in range(100000):
            fields=rng.choice(families)
            q=dict(id=f'mean_design_c{arity}_{count+1:02}',
                   aggregate=dict(function='mean',column='FLOW_DURATION_MILLISECONDS'),
                   predicates=[dict(rng.choice(atoms[c])) for c in fields])
            key=canonical(q)
            if key in used:continue
            used.add(key);result.append(q);count+=1
            if count==60:break
        if count!=60:raise ValueError('Insufficient unreserved public MEAN definitions')
    return result


def prepare(directory=DIRECTORY,root=ROOT):
    directory=Path(directory)
    if directory.exists():raise FileExistsError('Preserve reserved MEAN design inputs')
    reserved,hashes=exclusions(root);queries=build(reserved);directory.mkdir(parents=True)
    write_new(directory/'study.json',STUDY)
    write_new(directory/'queries.json',dict(role=STUDY['role'],queries=queries))
    write_new(directory/'manifest.json',dict(version=1,scope='mean_design_development_only',
              sha256={n:digest(directory/n) for n in ('study.json','queries.json')},
              exclusion_catalogues_sha256=hashes,excluded_unique_identities=len({canonical(q) for q in reserved}),
              reserved_before_selection=True,final_outcome_values_used=False))
    return load(directory)


def load(directory=DIRECTORY,*,enforce_exclusions=False,root=ROOT):
    directory=Path(directory);manifest=json.loads((directory/'manifest.json').read_text())
    if (manifest['version']!=1 or manifest['scope']!='mean_design_development_only'
            or set(manifest['sha256'])!={'study.json','queries.json'} or not manifest['reserved_before_selection']
            or manifest['final_outcome_values_used']):raise ValueError('Wrong MEAN redesign scope')
    for name,sha in manifest['sha256'].items():
        if digest(directory/name)!=sha:raise ValueError('MEAN redesign input drift')
    study=json.loads((directory/'study.json').read_text());payload=json.loads((directory/'queries.json').read_text())
    if study!=STUDY or payload['role']!=STUDY['role']:raise ValueError('Wrong fixed MEAN design')
    queries=payload['queries']
    if len(queries)!=180 or len({q['id'] for q in queries})!=180 or len({canonical(q) for q in queries})!=180:
        raise ValueError('180 distinct MEAN questions required')
    if any(q['aggregate']!=dict(function='mean',column='FLOW_DURATION_MILLISECONDS') for q in queries):
        raise ValueError('MEAN-only development test required')
    if any(sum(len(q['predicates'])==a for q in queries)!=60 for a in (1,2,3)):
        raise ValueError('Balanced MEAN arities required')
    if enforce_exclusions:
        reserved,hashes=exclusions(root)
        if hashes!=manifest['exclusion_catalogues_sha256'] or queries!=build(reserved):
            raise ValueError('Fresh MEAN reservation construction drift')
    return study,queries,manifest
