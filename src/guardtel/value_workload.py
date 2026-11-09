"""Reserve new public query identities before value-feature development scoring."""
import itertools
import json
from pathlib import Path
import random

from .calibration_workload import digest, write_new
from .query_spec import FIELDS, canonical

ROOT = Path(__file__).resolve().parents[2]
DIRECTORY = ROOT/'configs/evaluation/value_reliability_v1'
ROLE = 'fresh_development'
SEED = 2026110911
INFERENCE_SEEDS = (4104729, 4130363, 4155921, 4181081, 4206369)
MODES = ('disagreement', 'concentration', 'combined')
CATALOGUES = (
    'configs/evaluation/calibration_v1/calibration.json',
    'configs/evaluation/calibration_v1/validation.json',
    'configs/evaluation/reliability_unseen_v1/queries.json',
    'configs/evaluation/query_split_v1/development.json',
    'configs/evaluation/query_split_v1/final_queries.json',
)
COUNTS = (180, 180, 180, 8, 96)
STUDY = dict(
    version=1, role=ROLE, construction_seed=SEED,
    reference_rows=20000,
    reference_sha256='f88246d65cc48dbb704a37c7aacebcb7a73c06e0bc5209b4aad875d6ec067d30',
    rows_per_seed=4096, inference_seeds=list(INFERENCE_SEEDS),
    primary_training_seed=42, auxiliary_training_seeds=[43, 44],
    queries_per_aggregate=60, queries_per_arity=60, queries_per_aggregate_arity=20,
    feature_modes=list(MODES), cv_folds=5,
    cv_assignment='sorted_family_round_robin',
    selection_criterion='oof_serious_count_at_frozen_score_aggregate_quotas',
    l2_penalty=0.1, gradient_steps=2000, learning_rate=0.2,
    calibration_threshold_target=0.5,
    resource_gate='strictly_fewer_matched_serious_errors_and_no_worse_matched_sum_mean_mae_when_both_defined',
    calibration_only_selection=True, unseen_field_families_claimed=False,
    independent_reference_records_claimed=False, final_queries_evaluated=False,
    privacy_guarantee_claimed=False, api_promoted=False,
)


def excluded_catalogues(root=ROOT):
    """Only public definitions are read, including final identities for exclusion."""
    root = Path(root); queries = []; hashes = {}
    for name, expected in zip(CATALOGUES, COUNTS):
        path = root/name
        manifest = json.loads((path.parent/'manifest.json').read_text())
        if digest(path) != manifest['sha256'][path.name]:
            raise ValueError('Public exclusion catalogue drift: '+name)
        payload = json.loads(path.read_text())
        if len(payload['queries']) != expected:
            raise ValueError('Wrong prior public catalogue size: '+name)
        for query in payload['queries']:
            canonical(query)
        queries.extend(payload['queries']); hashes[name] = digest(path)
    return queries, hashes


def atoms(column):
    if column == 'PROTOCOL':
        choices = [('eq', n) for n in (0, 1, 2, 6, 17, 47, 50, 58, 89, 132)]
    elif column in ('L4_SRC_PORT', 'L4_DST_PORT'):
        choices = [('eq', n) for n in (0, 20, 21, 22, 25, 53, 80, 110, 123, 443, 445, 1024, 3389, 8080, 49152, 65535)]
    else:
        values = ((0, 1, 64, 512, 1024, 4096, 65536, 1048576)
                  if column in ('IN_BYTES', 'OUT_BYTES') else
                  (0, 1, 2, 4, 8, 16, 32, 128)
                  if column in ('IN_PKTS', 'OUT_PKTS') else
                  (0, 1, 10, 100, 1000, 10000, 60000, 3600000))
        choices = [(op, n) for op in ('lt', 'ge') for n in values]
    return [dict(column=column, operator=op, value=value) for op, value in choices]


def build(reserved_queries):
    """Fixed public-family/atom sampling, with no raw values or output access."""
    used = {canonical(query) for query in reserved_queries}
    randomizer = random.Random(SEED); output = []
    by_column = {column: atoms(column) for column in FIELDS}
    for arity in (1, 2, 3):
        families = list(itertools.combinations(sorted(FIELDS), arity))
        for function, column in (('count', None), ('sum', 'IN_BYTES'), ('mean', 'FLOW_DURATION_MILLISECONDS')):
            accepted = 0
            for _ in range(100000):
                fields = randomizer.choice(families)
                predicates = [dict(randomizer.choice(by_column[field])) for field in fields]
                query = dict(id=f'value_dev_c{arity}_{function}_{accepted+1:02}',
                             aggregate=dict(function=function, column=column), predicates=predicates)
                key = canonical(query)
                if key in used:
                    continue
                used.add(key); output.append(query); accepted += 1
                if accepted == 20:
                    break
            if accepted != 20:
                raise ValueError('Insufficient unreserved public value-study definitions')
    return output


def prepare(directory=DIRECTORY, root=ROOT):
    directory = Path(directory)
    if directory.exists():
        raise FileExistsError('Preserve the reserved value-feature development catalogue')
    reserved, hashes = excluded_catalogues(root)
    queries = build(reserved)
    directory.mkdir(parents=True)
    write_new(directory/'study.json', STUDY)
    write_new(directory/'queries.json', dict(role=ROLE, queries=queries))
    write_new(directory/'manifest.json', dict(
        version=1, scope='fresh_query_development_only',
        sha256={name:digest(directory/name) for name in ('study.json', 'queries.json')},
        exclusion_catalogues_sha256=hashes,
        excluded_public_definitions=len(reserved),
        excluded_unique_identities=len({canonical(query) for query in reserved}),
        reserved_before_new_feature_or_truth_inspection=True,
        final_outcome_values_used=False, unseen_field_families_claimed=False,
        limitation='New query identities on previously inspected field families and the same retained data/model; not a new final or independent-record holdout.',
    ))
    return load(directory)


def load(directory=DIRECTORY, *, enforce_exclusions=False, root=ROOT):
    directory = Path(directory)
    manifest = json.loads((directory/'manifest.json').read_text())
    if (manifest['version'] != 1 or manifest['scope'] != 'fresh_query_development_only'
            or set(manifest['sha256']) != {'study.json', 'queries.json'}
            or manifest['final_outcome_values_used'] is not False
            or manifest['unseen_field_families_claimed'] is not False
            or manifest['reserved_before_new_feature_or_truth_inspection'] is not True):
        raise ValueError('Wrong fresh-query development manifest')
    for name, sha in manifest['sha256'].items():
        if digest(directory/name) != sha:
            raise ValueError('Reserved value-study input drift: '+name)
    study = json.loads((directory/'study.json').read_text())
    payload = json.loads((directory/'queries.json').read_text())
    if study != STUDY or set(payload) != {'role', 'queries'} or payload['role'] != ROLE:
        raise ValueError('Wrong frozen value-study scope, choices or sampling budget')
    queries = payload['queries']
    keys = {canonical(query) for query in queries}; ids = {query['id'] for query in queries}
    if len(queries) != 180 or len(keys) != 180 or len(ids) != 180:
        raise ValueError('Exactly180 unique fresh development identities required')
    if any(not query['id'].startswith('value_dev_') for query in queries):
        raise ValueError('Wrong fresh development identity namespace')
    for arity in (1, 2, 3):
        for function, column in (('count', None), ('sum', 'IN_BYTES'), ('mean', 'FLOW_DURATION_MILLISECONDS')):
            if sum(len(q['predicates']) == arity and q['aggregate'] == dict(function=function, column=column)
                   for q in queries) != 20:
                raise ValueError('Fixed aggregate/arity20-query balance required')
    if enforce_exclusions:
        reserved, hashes = excluded_catalogues(root)
        if (hashes != manifest['exclusion_catalogues_sha256']
                or manifest['excluded_public_definitions'] != len(reserved)
                or manifest['excluded_unique_identities'] != len({canonical(q) for q in reserved})
                or queries != build(reserved)):
            raise ValueError('Reserved catalogue differs from its public exclusion-only construction')
    return study, queries, manifest
