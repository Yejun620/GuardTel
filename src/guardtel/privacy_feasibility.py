"""Analytical public-scenario planning, not a DP implementation or real-data runner.

No random mechanism, model fitting, archive reads or privacy certification is
provided. Sensitivities use fixed-size replace-one adjacency and public caps.
"""
from fractions import Fraction
import math


def _positive(value, name):
    if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
        raise ValueError('Positive finite '+name+' required')
    return value


def validate_ledger(total_epsilon, allocations):
    _positive(total_epsilon, 'total epsilon')
    if not isinstance(allocations, dict) or not allocations:
        raise ValueError('Explicit nonempty privacy allocations required')
    for value in allocations.values():
        _positive(value, 'component epsilon')
    if not math.isclose(sum(allocations.values()), total_epsilon, rel_tol=0, abs_tol=1e-12):
        raise ValueError('Allocations must sum to the single total budget')
    return dict(total_epsilon=total_epsilon, allocations=dict(allocations),
                adjacency='fixed_size_replace_one_selected_flow',
                ideal_mechanism_delta=0, implementation_certified=False)


def laplace_envelope(sensitivity, epsilon, coordinates, beta):
    _positive(sensitivity, 'sensitivity'); _positive(epsilon, 'epsilon')
    if type(coordinates) is not int or coordinates <= 0 or not 0 < beta < 1:
        raise ValueError('Positive coordinate count and beta in (0,1) required')
    scale = sensitivity / epsilon
    return dict(scale=scale, simultaneous_radius=scale*math.log(coordinates/beta),
                coordinates=coordinates, confidence_failure_probability=beta)


def evidence_envelopes(cells, allocations, beta):
    if set(allocations) != {'counts', 'normalized_byte_sums', 'normalized_duration_sums'}:
        raise ValueError('Count and two normalized-sum allocations required')
    # Three per-vector union bounds combine to failure probability at most beta.
    return {name: laplace_envelope(2, epsilon, cells, beta/3)
            for name, epsilon in allocations.items()}


def mean_ratio_bound(support, normalized_mean, count_radius, sum_radius):
    """Planning bound for a noisy sum/count ratio under bounded noise.

    The true support/mean arguments are public hypothetical scenarios here,
    never available serving features or a method of filtering private queries.
    """
    if type(support) is not int or support <= 0 or not 0 <= normalized_mean <= 1:
        raise ValueError('Positive support and normalized mean in [0,1] required')
    if any(type(v) not in (int,float) or not math.isfinite(v) or v < 0
           for v in (normalized_mean,count_radius,sum_radius)):
        raise ValueError('Finite nonnegative planning values required')
    if support <= count_radius:
        return dict(normalized_absolute_bound=None, relative_bound=None, denominator_certified_positive=False)
    absolute = (sum_radius + normalized_mean*count_radius)/(support-count_radius)
    return dict(normalized_absolute_bound=absolute,
                relative_bound=absolute/normalized_mean if normalized_mean else None,
                denominator_certified_positive=True)


def support_requirement(normalized_mean, count_radius, sum_radius, relative_target=.5):
    if not 0 < normalized_mean <= 1 or not 0 < relative_target < 1:
        raise ValueError('Positive normalized mean and relative target below one required')
    for v in (count_radius,sum_radius):
        if type(v) not in (int,float) or not math.isfinite(v) or v < 0:
            raise ValueError('Finite nonnegative noise radius required')
    boundary = count_radius + (sum_radius + normalized_mean*count_radius)/(relative_target*normalized_mean)
    return max(math.floor(count_radius)+1, math.ceil(boundary))


def interval_certifies(estimate, lower, upper, *, truth_defined_guaranteed, tolerance=.5):
    """Require correctness for EVERY feasible truth, not just one feasible truth."""
    if type(truth_defined_guaranteed) is not bool or not 0 < tolerance < 1:
        raise ValueError('Explicit definedness and tolerance in (0,1) required')
    if (type(lower) not in (int,float) or type(upper) not in (int,float)
            or not math.isfinite(lower) or not math.isfinite(upper) or not 0 <= lower <= upper):
        raise ValueError('Finite ordered nonnegative interval required')
    if estimate is None or not truth_defined_guaranteed:
        return False
    if type(estimate) not in (int,float) or not math.isfinite(estimate) or estimate < 0:
        raise ValueError('Finite nonnegative estimate required')
    accept_lower = upper-tolerance*max(upper,1)
    accept_upper = lower+tolerance*max(lower,1)
    return accept_lower <= estimate <= accept_upper


def invented_vectors(rows, cells, byte_cap, duration_cap):
    """Exact-rational vectors for fabricated-record sensitivity checks only."""
    if any(type(v) is not int or v <= 0 for v in (cells,byte_cap,duration_cap)):
        raise ValueError('Positive public integer dimensions/caps required')
    result = [[Fraction(0) for _ in range(cells)] for _ in range(3)]
    for row in rows:
        if set(row) != {'cell','bytes','duration'} or any(type(v) is not int for v in row.values()):
            raise ValueError('Invented integer record schema required')
        if not 0 <= row['cell'] < cells:
            raise ValueError('Cell outside public schema')
        cell = row['cell']
        result[0][cell] += 1
        result[1][cell] += Fraction(min(max(row['bytes'],0),byte_cap),byte_cap)
        result[2][cell] += Fraction(min(max(row['duration'],0),duration_cap),duration_cap)
    return result


def analyze(plan):
    if plan['status'] != 'draft_analytic_only' or plan['real_data_access_allowed'] is not False:
        raise ValueError('Only public analytical planning is implemented')
    n, cells, beta = plan['public_rows'], plan['evidence_cells'], plan['measurement_confidence_beta']
    if type(n) is not int or n <= 0:
        raise ValueError('Fixed positive public N required')
    outputs = {}
    for name, specification in plan['axes'].items():
        ledger = validate_ledger(plan['epsilon_total'], specification['ledger'])
        axis = dict(privacy_ledger=ledger)
        if 'evidence_allocations' in specification:
            for component,epsilon in specification['evidence_allocations'].items():
                key = 'shared_protocol_dstport_counts' if component=='counts' and component not in specification['ledger'] else component
                if specification['ledger'].get(key) != epsilon:
                    raise ValueError('Evidence allocation does not match its one-time ledger charge')
            envelopes = evidence_envelopes(cells,specification['evidence_allocations'],beta)
            axis['evidence_noise'] = envelopes
            count = envelopes['counts']['simultaneous_radius']
            total = envelopes['normalized_duration_sums']['simultaneous_radius']
            axis['single_cell_mean_scenarios'] = [dict(normalized_mean=mean,
                required_support_for_half_relative_error=(required:=support_requirement(mean,count,total)),
                fits_public_N=required<=n,
                bounds=[dict(support=support,**mean_ratio_bound(support,mean,count,total))
                        for support in plan['hypothetical_supports']])
                for mean in plan['hypothetical_normalized_means']]
        if 'generator_epsilon' in specification:
            if specification['ledger'].get('generator_star_joint_counts') != specification['generator_epsilon']:
                raise ValueError('Generator allocation differs from ledger')
            axis['fixed_public_star_joint_count_laplace_scale'] = 2*plan['generator_pair_tables']/specification['generator_epsilon']
        if 'other_six_generator_joint_tables' in specification['ledger']:
            axis['other_six_joint_count_laplace_scale'] = 12/specification['ledger']['other_six_generator_joint_tables']
        outputs[name] = axis
    return dict(scope='public_analytic_feasibility_not_real_accuracy_or_dp_implementation',
        public_rows=n,evidence_cells=cells,beta=beta,axes=outputs,
        actual_record_values_read=False,new_oracle_batches=0,models_trained=0,
        new_private_measurements=0,dp_implementation_certified=False,
        limitations=['Conservative cellwise simultaneous bounds are not impossibility lower bounds',
                     'True means/supports in scenarios are public hypothetical values, not serving inputs',
                     'Bounds for unions of cells widen; single-cell results are favorable cases',
                     'Measurement confidence beta is distinct from DP delta and answered-error target'])
