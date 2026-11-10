"""Reserve matched public query mixes for separate cutoff calibration and test."""
import itertools
import json
from pathlib import Path
import random

from .calibration_workload import digest,write_new
from .query_spec import FIELDS,canonical
from .mean_workload import CATALOGUES as OLD

ROOT=Path(__file__).resolve().parents[2]
DIRECTORY=ROOT/'configs/evaluation/mean_cutoff_v1'
CATALOGUES=(*OLD,'configs/evaluation/mean_design_v1/queries.json')
ROLES=('cutoff_calibration','cutoff_test')
SEEDS={role:[offset+s for s in (104729,130363,155921,181081,206369)]
       for role,offset in zip(ROLES,(6000000,7000000))}
STUDY=dict(version=1,scope='separate_mean_cutoff_development',construction_seed=2026111001,
           counts=dict(cutoff_calibration=360,cutoff_test=180),rows_per_seed=4096,
           inference_seeds=SEEDS,reference_rows=20000,
           reference_sha256='f88246d65cc48dbb704a37c7aacebcb7a73c06e0bc5209b4aad875d6ec067d30',
           defined_fraction=.5,score_model_fixed=True,cutoff_uses_labels=False,
           final_queries_evaluated=False,api_promoted=False,privacy_guarantee_claimed=False)


def exclusions(root=ROOT):
    root=Path(root);queries=[];hashes={}
    for name in CATALOGUES:
        p=root/name;m=json.loads((p.parent/'manifest.json').read_text())
        if digest(p)!=m['sha256'][p.name]:raise ValueError('Old public catalogue drift')
        queries.extend(json.loads(p.read_text())['queries']);hashes[name]=digest(p)
    return queries,hashes


def atom(column,regime,rng):
    if column=='PROTOCOL':return dict(column=column,operator='eq' if regime=='equality' else 'ne',value=rng.randrange(256))
    if column in ('L4_SRC_PORT','L4_DST_PORT'):
        public=sorted(set((0,20,21,22,25,53,80,110,123,443,445,1024,3389,8080,49152,65535))|set(range(0,65536,1024)))
        return dict(column=column,operator='eq' if regime=='equality' else 'ne',value=rng.choice(public))
    maximum=30 if column in ('IN_BYTES','OUT_BYTES') else 16 if column in ('IN_PKTS','OUT_PKTS') else 32
    return dict(column=column,operator=rng.choice(('lt','ge')),value=rng.choice([0]+[2**i for i in range(maximum+1)]))


def build(reserved):
    used={canonical(q) for q in reserved};rng=random.Random(2026111001);result={r:[] for r in ROLES}
    # Each role has equal proportions in all six arity/category-regime cells.
    for arity in (1,2,3):
        families=list(itertools.combinations(sorted(FIELDS),arity))
        for regime in ('equality','complement'):
            pool=[]
            for _ in range(200000):
                fields=rng.choice(families)
                q=dict(id='pool',aggregate=dict(function='mean',column='FLOW_DURATION_MILLISECONDS'),
                       predicates=[atom(c,regime,rng) for c in fields])
                key=canonical(q)
                if key in used:continue
                used.add(key);pool.append(q)
                if len(pool)==90:break
            if len(pool)!=90:raise ValueError('Insufficient public cutoff/test definitions')
            rng.shuffle(pool)
            for role,group in zip(ROLES,(pool[:60],pool[60:])):
                for index,q in enumerate(group):result[role].append(dict(q,id=f'{role}_c{arity}_{regime}_{index+1:03}'))
    return result


def prepare(directory=DIRECTORY,root=ROOT):
    directory=Path(directory);root=Path(root)
    if directory.exists():raise FileExistsError('Preserve separate cutoff/test reservation')
    old,hashes=exclusions(root);queries=build(old)
    params_path=root/'docs/results/mean_design_v1/summary.json';params=json.loads(params_path.read_text())['parameters']['candidate']
    if params['basis']!='combined':raise ValueError('Keep the already selected combined model fixed')
    directory.mkdir(parents=True)
    write_new(directory/'study.json',STUDY);write_new(directory/'fixed_rule.json',params)
    for role in ROLES:write_new(directory/(role+'.json'),dict(role=role,queries=queries[role]))
    names=('study.json','fixed_rule.json',*(r+'.json' for r in ROLES))
    write_new(directory/'manifest.json',dict(version=1,scope=STUDY['scope'],sha256={n:digest(directory/n) for n in names},
              exclusion_catalogues_sha256=hashes,excluded_prior_identities=len({canonical(q) for q in old}),
              source_candidate_summary_sha256=digest(params_path),reserved_before_new_features=True,final_outcomes_used=False))
    return load(directory)


def load(directory=DIRECTORY,*,enforce_exclusions=False,root=ROOT):
    directory=Path(directory);m=json.loads((directory/'manifest.json').read_text())
    names={'study.json','fixed_rule.json',*(r+'.json' for r in ROLES)}
    if (m['version']!=1 or m['scope']!=STUDY['scope'] or set(m['sha256'])!=names
            or not m['reserved_before_new_features'] or m['final_outcomes_used']):raise ValueError('Wrong separate-cutoff scope')
    for n,sha in m['sha256'].items():
        if digest(directory/n)!=sha:raise ValueError('Reserved cutoff study drift')
    study=json.loads((directory/'study.json').read_text());rule=json.loads((directory/'fixed_rule.json').read_text())
    if study!=STUDY or rule['basis']!='combined':raise ValueError('Fixed model and choices required')
    from .value_score import validate_model
    validate_model(rule['model'])
    queries={};used=set()
    for role in ROLES:
        p=json.loads((directory/(role+'.json')).read_text());qs=p['queries'];count=STUDY['counts'][role]
        keys={canonical(q) for q in qs}
        if p['role']!=role or len(qs)!=count or len(keys)!=count or keys&used or len({q['id'] for q in qs})!=count:
            raise ValueError('Duplicate/missing separate cutoff/test identity')
        if any(q['aggregate']!=dict(function='mean',column='FLOW_DURATION_MILLISECONDS') for q in qs):raise ValueError('MEAN-only study')
        for arity in (1,2,3):
            for regime in ('equality','complement'):
                if sum(len(q['predicates'])==arity and f'_{regime}_' in q['id'] for q in qs)!=count//6:
                    raise ValueError('Cutoff/test query mixes differ')
        used|=keys;queries[role]=qs
    if enforce_exclusions:
        old,hashes=exclusions(root)
        if hashes!=m['exclusion_catalogues_sha256'] or queries!=build(old):raise ValueError('Public cutoff/test construction drift')
    return study,rule,queries,m
