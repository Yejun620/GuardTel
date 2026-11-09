"""Post hoc calibration diagnostics. Never select thresholds or collect samples."""
import math

from .calibration import index_inputs, metrics
from .gating import decide


def support_bin(value):
    return '0' if value == 0 else '1-9' if value < 10 else '10-99' if value < 100 else '100+'


def uncertainty_bin(value):
    if value is None:
        return 'unavailable'
    if value == 0:
        return '0'
    for boundary, name in ((.02, '(0,0.02]'), (.1, '(0.02,0.1]'), (.5, '(0.1,0.5]')):
        if value <= boundary:
            return name
    return '>0.5'


def ideal_miss_probability(support, reference_rows, sample_rows):
    """Hypothetical iid draws from the empirical reference, NOT a model bound."""
    if (any(type(v) is not int for v in (support, reference_rows, sample_rows))
            or reference_rows <= 0 or not 0 <= support <= reference_rows or sample_rows <= 0):
        raise ValueError('Invalid empirical sampling counts')
    if support == 0:
        return 1.0
    if support == reference_rows:
        return 0.0
    return math.exp(sample_rows * math.log1p(-support / reference_rows))


def diagnose(queries, features, labels, policy, reference_rows):
    """Describe the already selected policy; return aggregate and private detail."""
    f, t = index_inputs(queries, features, labels)
    if type(reference_rows) is not int or reference_rows <= 0:
        raise ValueError('Positive reference size required')
    details = []
    for query in queries:
        i = query['id']; feature = f[i]; truth = t[i]
        if truth['truth_support'] > reference_rows:
            raise ValueError('Support exceeds reference size')
        decision = decide(feature, policy)
        error = None
        serious = False
        if not feature['defined']:
            mechanism = ('undefined_estimate_nonempty_reference' if truth['truth_defined']
                         else 'undefined_estimate_empty_reference')
        elif not truth['truth_defined']:
            mechanism = 'defined_estimate_undefined_truth'
            serious = True
        else:
            estimate = feature['estimate']; value = truth['truth']
            error = abs(estimate - value) / max(abs(value), 1)
            serious = error > .5
            if value == 0:
                mechanism = 'zero_truth_positive_estimate' if estimate > 0 else 'correct_zero'
            elif feature['support_total'] == 0:
                mechanism = 'missed_nonzero_group'
            elif estimate < value:
                mechanism = 'underprediction'
            elif estimate > value:
                mechanism = 'overprediction'
            else:
                mechanism = 'exact_nonzero'
        details.append(dict(
            query_id=i, aggregate=query['aggregate']['function'], arity=str(len(query['predicates'])),
            family='+'.join(sorted(p['column'] for p in query['predicates'])) or '(none)',
            truth=truth['truth'], truth_support=truth['truth_support'],
            support_bin=support_bin(truth['truth_support']), estimate=feature['estimate'],
            defined=feature['defined'], relative_se=feature['relative_se'],
            uncertainty_bin=uncertainty_bin(feature['relative_se']),
            synthetic_support_total=feature['support_total'],
            accepted=decision['answer'], reason=decision['reason'], serious=serious,
            stabilized_relative_error=error, mechanism=mechanism,
            ideal_reference_miss_probability=(ideal_miss_probability(
                truth['truth_support'], reference_rows, feature['sample_rows'])
                if feature['support_total'] == 0 and truth['truth_support'] > 0 else None)))

    def counts(rows):
        defined = sum(r['defined'] for r in rows)
        accepted = sum(r['accepted'] for r in rows)
        serious_defined = sum(r['serious'] for r in rows)
        serious_accepted = sum(r['serious'] and r['accepted'] for r in rows)
        return dict(total=len(rows), defined=defined, accepted=accepted,
                    serious_defined=serious_defined, serious_accepted=serious_accepted,
                    serious_rate_defined=serious_defined / defined if defined else None,
                    serious_rate_accepted=serious_accepted / accepted if accepted else None)

    groups = {}
    for dimension in ('aggregate', 'arity', 'support_bin', 'uncertainty_bin', 'family', 'mechanism'):
        groups[dimension] = {key: counts([r for r in details if r[dimension] == key])
                             for key in sorted({r[dimension] for r in details})}
    missed = [r for r in details if r['ideal_reference_miss_probability'] is not None]
    probabilities = [r['ideal_reference_miss_probability'] for r in missed]
    summary = dict(
        role='calibration', post_hoc=True, thresholds_changed=False,
        new_sampling=False, final_queries_evaluated=False, policy=policy,
        serious_error_threshold=.5, stabilized_error_floor=1,
        overall=counts(details), groups=groups,
        zero_synthetic_support=counts([r for r in details if r['synthetic_support_total'] == 0]),
        missed_nonempty_reference=dict(
            **counts(missed),
            by_support_bin={key: counts([r for r in missed if r['support_bin'] == key])
                            for key in sorted({r['support_bin'] for r in missed})},
            ideal_miss_probability_min=min(probabilities) if probabilities else None,
            ideal_miss_probability_max=max(probabilities) if probabilities else None),
        fixed_policy_metrics=metrics(queries, features, labels,
                                    [r['query_id'] for r in details if r['accepted']], reference_rows))
    return summary, details
