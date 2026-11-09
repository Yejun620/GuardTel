"""Public-only construction and frozen inputs for a new development-family test."""
import itertools
import json
import math
from pathlib import Path
import random

from .calibration_workload import digest, write_new
from .query_spec import FIELDS, canonical, validate_query
from .reliability_score import FUNCTIONS, validate_model

ROOT = Path(__file__).resolve().parents[2]
DIRECTORY = ROOT/'configs/evaluation/reliability_unseen_v1'
CATALOGUES = ('configs/evaluation/calibration_v1/calibration.json',
              'configs/evaluation/calibration_v1/validation.json',
              'configs/evaluation/query_split_v1/development.json',
              'configs/evaluation/query_split_v1/final_queries.json')
PAYLOADS = ('study.json', 'operating_rule.json', 'queries.json')
FAMILIES = (('IN_PKTS', 'PROTOCOL'), ('IN_BYTES', 'L4_DST_PORT', 'L4_SRC_PORT'),
            ('L4_DST_PORT', 'L4_SRC_PORT', 'PROTOCOL'))


def family(query):
    return tuple(sorted(p['column'] for p in query['predicates']))


def excluded_catalogues(root=ROOT):
    """Read public query identities only; never an evaluation result or truth."""
    root = Path(root); queries = []; hashes = {}
    for name in CATALOGUES:
        path = root/name
        manifest = json.loads((path.parent/'manifest.json').read_text())
        if digest(path) != manifest['sha256'][path.name]:
            raise ValueError('Public exclusion catalogue drift')
        payload = json.loads(path.read_text())
        for query in payload['queries']:
            validate_query(query)
        queries.extend(payload['queries']); hashes[name] = digest(path)
    return queries, hashes


def atoms(column, broad):
    if column in ('L4_SRC_PORT', 'L4_DST_PORT'):
        values = ([('ge', n) for n in (0, 1, 1024, 32768, 49152)] +
                  [('lt', n) for n in (1024, 32768, 49152, 65536)] if broad else
                  [('eq', n) for n in (0, 20, 21, 22, 25, 53, 80, 110, 123, 443, 445, 1024, 3389, 8080, 49152, 65535)])
    elif column == 'PROTOCOL':
        values = [('ge', 0), ('lt', 128)] if broad else [('eq', n) for n in (0, 1, 2, 6, 17, 47, 50, 58, 89, 132)]
    else:
        thresholds = (0, 1, 64, 512, 1024, 4096, 65536, 1048576) if column == 'IN_BYTES' else (0, 1, 2, 4, 8, 16, 32, 128)
        values = [(op, n) for op in ('lt', 'ge') for n in thresholds]
    return [dict(column=column, operator=op, value=value) for op, value in values]


def build(used_queries):
    seen_families = {family(q) for q in used_queries}
    remaining = {f for n in (2, 3) for f in itertools.combinations(sorted(FIELDS), n)} - seen_families
    if remaining != set(FAMILIES):
        raise ValueError('Unused families differ from the declared three-family scope')
    reserved = {canonical(q) for q in used_queries}
    randomizer = random.Random(2026110910); queries = []
    for index, fields in enumerate(FAMILIES):
        for broad in (False, True):
            candidates = list(itertools.product(*(atoms(c, broad) for c in fields)))
            randomizer.shuffle(candidates)
            # Ten public conjunctions in each regime, shared across aggregates.
            for order, predicates in enumerate(candidates[:10]):
                for fn, column in (('count', None), ('sum', 'IN_BYTES'), ('mean', 'FLOW_DURATION_MILLISECONDS')):
                    query = dict(id=f'unseen_dev_f{index+1}_{"range" if broad else "selective"}_{order+1:02}_{fn}',
                                 aggregate=dict(function=fn, column=column), predicates=list(predicates))
                    key = canonical(query)
                    if key in reserved:
                        raise ValueError('Unseen query overlaps a prior public identity')
                    reserved.add(key); queries.append(query)
    return queries


def prepare(directory=DIRECTORY, root=ROOT):
    directory = Path(directory); root = Path(root)
    if directory.exists():
        raise FileExistsError('Preserve frozen unseen-development inputs')
    excluded, hashes = excluded_catalogues(root)
    queries = build(excluded)
    old_path = root/'docs/results/reliability_score_v1/summary.json'
    old = json.loads(old_path.read_text())
    model = validate_model(old['models']['per_aggregate'])
    if model['mode'] != 'per_aggregate' or old['primary_candidate'] != 'per_aggregate':
        raise ValueError('Use the previously declared primary score only')
    rule = dict(version=1, model=model, thresholds=old['thresholds']['per_aggregate'],
                source_summary_sha256=digest(old_path), source_revision=old['source_revision'],
                fitting_performed=False, threshold_refitting=False)
    study = dict(version=1, role='unseen_development', reference_rows=20000,
                 reference_sha256='f88246d65cc48dbb704a37c7aacebcb7a73c06e0bc5209b4aad875d6ec067d30',
                 rows_per_seed=4096, inference_seeds=[3104729, 3130363, 3155921, 3181081, 3206369],
                 families=[list(f) for f in FAMILIES], queries_per_aggregate=60,
                 source_primary_training_seed=42, auxiliary_training_seeds=[43, 44],
                 construction_seed=2026110910, final_queries_evaluated=False,
                 privacy_guarantee_claimed=False, api_promoted=False)
    directory.mkdir(parents=True)
    write_new(directory/'study.json', study)
    write_new(directory/'operating_rule.json', rule)
    write_new(directory/'queries.json', dict(role='unseen_development', queries=queries))
    write_new(directory/'manifest.json', dict(version=1, scope='new_family_development_only',
              sha256={name:digest(directory/name) for name in PAYLOADS}, exclusion_catalogues_sha256=hashes,
              prior_families_excluded=True, final_outcome_values_used=False,
              note='Same reference records and model; unused public families, not a new final or record-level holdout.'))
    return load(directory)


def load(directory=DIRECTORY):
    directory = Path(directory); manifest = json.loads((directory/'manifest.json').read_text())
    if (manifest['version'] != 1 or manifest['scope'] != 'new_family_development_only'
            or set(manifest['sha256']) != set(PAYLOADS)):
        raise ValueError('Wrong unseen-development manifest')
    for name, sha in manifest['sha256'].items():
        if digest(directory/name) != sha:
            raise ValueError('Frozen unseen-development input drift: '+name)
    study = json.loads((directory/'study.json').read_text())
    payload = json.loads((directory/'queries.json').read_text())
    rule = json.loads((directory/'operating_rule.json').read_text())
    if (study['version'] != 1 or rule['version'] != 1
            or study['role'] != 'unseen_development' or payload['role'] != 'unseen_development'
            or study['final_queries_evaluated'] or study['privacy_guarantee_claimed']
            or study['api_promoted'] or study['queries_per_aggregate'] != 60
            or study['reference_rows'] != 20000 or study['rows_per_seed'] != 4096
            or study['inference_seeds'] != [3104729,3130363,3155921,3181081,3206369]
            or study['families'] != [list(f) for f in FAMILIES]
            or rule['fitting_performed'] or rule['threshold_refitting']):
        raise ValueError('Wrong frozen development scope or sampling budget')
    validate_model(rule['model'])
    if (rule['model']['mode'] != 'per_aggregate' or set(rule['thresholds']) != set(FUNCTIONS)
            or any(type(t) not in (int,float) or not math.isfinite(t) or not 0<=t<=1 for t in rule['thresholds'].values())):
        raise ValueError('Wrong frozen per-query operating rule')
    queries = payload['queries']
    keys = {canonical(q) for q in queries}; ids = {q['id'] for q in queries}
    if len(queries) != 180 or len(keys) != 180 or len(ids) != 180:
        raise ValueError('Complete unique180-query catalogue required')
    if any(not q['id'].startswith('unseen_dev_') or family(q) not in FAMILIES for q in queries):
        raise ValueError('Unapproved unseen-development query')
    if any(sum(q['aggregate'] == dict(function=fn,column=column) for q in queries) != 60
           for fn,column in (('count',None),('sum','IN_BYTES'),('mean','FLOW_DURATION_MILLISECONDS'))):
        raise ValueError('Balanced fixed COUNT/SUM/MEAN workload required')
    if any(sum(family(q) == f for q in queries) != 60 for f in FAMILIES):
        raise ValueError('Balanced fixed family workload required')
    return study, rule, queries, manifest
