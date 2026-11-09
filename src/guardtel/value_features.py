"""Additional features from supplied synthetic rows only; no file or oracle access."""
import math

from .query_spec import OPS, answer, validate_query, validate_rows

SEEDS = ('43', '44')
VALUE_KEYS = {'query_id', 'auxiliary_estimates_by_training_seed', 'primary_concentration'}
CONCENTRATION_KEYS = {'applicable', 'positive_total', 'effective_contributors', 'maximum_share'}


def validate_value_feature(feature):
    if not isinstance(feature, dict) or set(feature) != VALUE_KEYS:
        raise ValueError('Unexpected value feature fields; labels and raw support are forbidden')
    if not isinstance(feature['query_id'], str) or not feature['query_id'].strip():
        raise ValueError('Missing value-feature query identity')
    estimates = feature['auxiliary_estimates_by_training_seed']
    if not isinstance(estimates, dict) or set(estimates) != set(SEEDS):
        raise ValueError('Exactly two saved-output estimates required')
    if any(value is not None and (type(value) not in (int, float)
                                  or not math.isfinite(value) or value < 0)
           for value in estimates.values()):
        raise ValueError('Nonnegative finite auxiliary estimate or explicit None required')
    concentration = feature['primary_concentration']
    if not isinstance(concentration, dict) or set(concentration) != CONCENTRATION_KEYS:
        raise ValueError('Unexpected concentration fields')
    if type(concentration['applicable']) is not bool or type(concentration['positive_total']) is not bool:
        raise ValueError('Explicit concentration applicability/positive flags required')
    ess = concentration['effective_contributors']; share = concentration['maximum_share']
    if concentration['positive_total']:
        if not concentration['applicable']:
            raise ValueError('Positive concentration must be applicable')
        if (type(ess) not in (int, float) or not math.isfinite(ess) or ess < 1
                or type(share) not in (int, float) or not math.isfinite(share) or not 0 < share <= 1):
            raise ValueError('Positive finite concentration statistics required')
    elif ess is not None or share is not None:
        raise ValueError('Empty/all-zero/inapplicable contributions must use explicit None')
    return feature


def index_value_features(features, query_ids):
    indexed = {row['query_id']: validate_value_feature(row) for row in features}
    if len(indexed) != len(features) or set(indexed) != set(query_ids):
        raise ValueError('Missing, duplicate or unknown value-feature identity')
    return indexed


def collect_value_features(batches, queries, auxiliary_rows_by_seed, reference_rows=20000):
    """Use pooled primary values and full supplied auxiliary outputs, without resampling.

    Equal nonnegative contributions have effective count equal to their number;
    one positive contributor has effective count1 and maximum share1. These are
    descriptive synthetic-value statistics, not an iid effective sample size or
    an accuracy bound. Empty and all-zero totals are explicitly undefined here.
    """
    if (type(reference_rows) is not int or reference_rows <= 0 or len(batches) < 2
            or len({len(batch) for batch in batches}) != 1):
        raise ValueError('Positive reference N and equal nonempty repeated batches required')
    for batch in batches:
        validate_rows(batch)
    if not isinstance(auxiliary_rows_by_seed, dict) or set(auxiliary_rows_by_seed) != set(SEEDS):
        raise ValueError('Two explicit saved synthetic outputs required')
    for rows in auxiliary_rows_by_seed.values():
        validate_rows(rows)
    for query in queries:
        validate_query(query)
    if len({query['id'] for query in queries}) != len(queries):
        raise ValueError('Duplicate value-feature query identities')
    pooled = [row for batch in batches for row in batch]
    result = []
    for query in queries:
        function = query['aggregate']['function']
        estimates = {seed: answer(rows, query, reference_rows)['estimate']
                     for seed, rows in auxiliary_rows_by_seed.items()}
        concentration = dict(applicable=function != 'count', positive_total=False,
                             effective_contributors=None, maximum_share=None)
        if concentration['applicable']:
            column = query['aggregate']['column']
            values = [row[column] for row in pooled if all(
                OPS[predicate['operator']](row[predicate['column']], predicate['value'])
                for predicate in query['predicates'])]
            total = sum(values)
            if total:
                square_total = sum(value * value for value in values)
                # Integer sums avoid cancellation. Clamp harmless floating rounding
                # at the mathematical boundaries1 and number of matched rows.
                ess = min(float(len(values)), max(1.0, total * total / square_total))
                concentration.update(positive_total=True, effective_contributors=ess,
                                     maximum_share=max(values) / total)
        result.append(validate_value_feature(dict(query_id=query['id'],
                      auxiliary_estimates_by_training_seed=estimates, primary_concentration=concentration)))
    return result
