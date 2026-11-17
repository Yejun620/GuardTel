"""Check a public SUM/MEAN specification and print deterministic arithmetic.

Reads only the fixed public plan. No imports of data/measurement libraries,
randomness, record readers, source/cohort access, evaluation or output writes.
This is a specification checker, not the next invented-data prototype.
"""
from fractions import Fraction
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLAN = ROOT / 'configs/evaluation/sum_mean_feasibility_v1/plan.json'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def ceil_fraction(value):
    return -(-value.numerator // value.denominator)


def analyze(plan):
    require(plan['status'] == 'specification_v1_public_arithmetic_only', 'Wrong stage')
    for flag in ('real_data_access_allowed', 'mechanism_invocation_allowed',
                 'synthetic_sampling_allowed', 'reference_scoring_allowed',
                 'real_execution_authorized_by_this_plan'):
        require(plan[flag] is False, 'Public arithmetic only')
    require(plan['prior_scored_studies_closed'] is True, 'Old studies stay closed')
    require(Fraction(plan['answer_tolerance']) == Fraction(1, 2), 'Fixed answer tolerance required')
    require(plan['public_rows'] == 20000, 'Fixed public N required')
    require(plan['adjacency'] == 'fixed_size_replace_one_selected_flow', 'Wrong adjacency')
    require(plan['representation'] == 'native_unit_signed_i64_measurements_exact_integer_aggregation_rational_answers', 'Integer sums required')
    grid = plan['grid']; k = grid['cells']
    require(grid['protocols'] == 256 and grid['other_buckets'] == 1
            and len(set(grid['singleton_ports'])) == 16 and k == 4352
            and k == grid['protocols'] * (len(grid['singleton_ports']) + 1), 'Fixed full grid required')
    require(plan['targets'] == {
        'sum_bytes': dict(function='sum', column='IN_BYTES', cap=1048575, unit='bytes'),
        'mean_duration': dict(function='mean', column='FLOW_DURATION_MILLISECONDS', cap=16777215, unit='milliseconds')}, 'Fixed native targets/caps required')
    require(plan['retained_vectors'] == ['counts', 'byte_sums', 'duration_sums'], 'Three charged vectors required')
    require(plan['shared_hybrid_measurements'] is True and plan['adaptive_controls_at_both_summary_budgets'] is True, 'Shared state and strong controls required')
    ledgers = {role: {name: Fraction(value) for name, value in ledger.items()}
               for role, ledger in plan['arms'].items()}
    expected = {
        'generator_only': {'generator': Fraction(2)},
        'summary_only': {'counts': Fraction(1), 'byte_sums': Fraction(1, 2), 'duration_sums': Fraction(1, 2)},
        'simple_summary': {'generator': Fraction(1), 'counts': Fraction(1, 2), 'byte_sums': Fraction(1, 4), 'duration_sums': Fraction(1, 4)}}
    expected['learned_summary'] = expected['simple_summary']
    require(ledgers == expected, 'Fixed equal-total allocations required')
    require(all(sum(ledger.values()) == Fraction(plan['epsilon_per_main_candidate']) == 2
                for ledger in ledgers.values()), 'Candidate budget mismatch')
    require(sum(sum(ledgers[r].values()) for r in ('generator_only', 'summary_only', 'simple_summary'))
            == Fraction(plan['epsilon_collection_of_new_independent_artifact_sets']) == 6, 'Collection accounting mismatch')
    beta = Fraction(plan['per_vector_confidence_beta'])
    require(beta == Fraction(1, 60) and 3*beta == Fraction(plan['per_summary_confidence_beta_ceiling']) == Fraction(1, 20), 'Confidence allocation mismatch')
    m = 0
    while Fraction(2*k, 2**m) > beta:
        m += 1
    sensitivity = dict(counts=2, byte_sums=2*plan['targets']['sum_bytes']['cap'],
                       duration_sums=2*plan['targets']['mean_duration']['cap'])
    axes = {}
    for role in ('summary_only', 'simple_summary'):
        ledger = ledgers[role]
        scales = {v: Fraction(d, ledger[v]) for v, d in sensitivity.items()}
        require(all(v.denominator == 1 and v < 2**53 for v in scales.values()), 'Exactly representable integer scales required')
        radii = {name: int(scale)*m for name, scale in scales.items()}
        scenarios = []
        for text in plan['hypothetical_normalized_means']:
            theta = Fraction(text)
            require(0 < theta <= 1, 'Positive public hypothetical mean required')
            # True hypothetical mean/support are planning inputs, never serving features.
            # This sufficient ratio-point error bound is NOT an all-truth certificate.
            mu = theta*plan['targets']['mean_duration']['cap']
            threshold = radii['counts'] + (radii['duration_sums'] + mu*radii['counts'])/(Fraction(1, 2)*max(mu, 1))
            support = max(radii['counts']+1, ceil_fraction(threshold))
            scenarios.append(dict(normalized_mean=text, sufficient_support_for_ratio_point_half_relative_error=support,
                                  fits_public_N=support <= plan['public_rows']))
        axes[role] = dict(sensitivity=sensitivity, scales={k: int(v) for k, v in scales.items()},
                          radii=radii, hypothetical_single_cell_ratio_point_scenarios=scenarios)
    design = plan['invented_stage_design']; criteria = plan['prototype_advancement_criteria']
    require(criteria['full_summary_must_pass_both_targets'] is True
            and criteria['hybrid_work_requires_split_summary_to_pass_both_targets'] is True
            and criteria['all_abstaining_is_success'] is False, 'Nonvacuous advancement conditions required')
    require(plan['cost_caps'] == dict(retained_bytes=2097152, known_staged_disk_bytes=314572800,
                                     worker_peak_rss_bytes=268435456), 'Fixed common resource caps required')
    require(len(design['supports'])*len(design['normalized_means'])*len(design['shapes']) == design['archives'] == 84, 'Core grid mismatch')
    require(design['supports'] == [0, 1, 10, 100, 1000, 10000, 20000] and design['normalized_means'] == ['0', '1/1000', '1/100', '1/10', '1/2', '1'], 'Fixed hypothetical grid required')
    require(design['defined_aligned_sum_cases'] == 84 and design['defined_aligned_mean_cases'] == 72, 'Definedness denominator mismatch')
    coverage = Fraction(criteria['minimum_nonpublic_aligned_defined_coverage'])
    require(coverage == Fraction(1, 5) and criteria['minimum_sum_answers_out_of_84'] == ceil_fraction(84*coverage) == 17
            and criteria['minimum_mean_answers_out_of_72'] == ceil_fraction(72*coverage) == 15, 'Coverage hurdle mismatch')
    require(len(set(design['simulation_seeds'])) == criteria['simulation_replicates'] == 5
            and criteria['minimum_simulation_replicates_passing_each_target'] == 4, 'Replicate hurdle mismatch')
    maxima = {key: plan['public_rows']*target['cap'] for key, target in plan['targets'].items()}
    require(all(v < 2**63 for v in maxima.values()), 'True aggregate outside signed i64')
    require(plan['generator_replace_one_l1_sensitivity'] == 2*plan['generator_pair_tables'] == 14, 'Generator ledger mismatch')
    return dict(scope='public_specification_arithmetic_not_a_utility_or_privacy_experiment',
                real_records_read=0, noisy_measurements_created=0, reference_batches=0, synthetic_samples=0,
                dyadic_tail_exponent=m, per_vector_failure_bound=str(Fraction(2*k, 2**m)),
                per_summary_failure_bound=str(3*Fraction(2*k, 2**m)),
                both_independent_summaries_failure_union_bound=str(6*Fraction(2*k, 2**m)),
                raw_summary_payload_bytes=3*k*8, maximum_true_sums=maxima, axes=axes,
                limits=['Hypothetical true means are public planning inputs, not serving inputs',
                        'Sufficient ratio-point supports are not necessary conditions or certificate-coverage predictions',
                        'Cell unions widen bounds; clipped targets differ from original statistics',
                        'No sampler was invoked or certified; new integer weighted-sum review remains required'])


if __name__ == '__main__':
    print(json.dumps(analyze(json.loads(PLAN.read_text())), indent=2, allow_nan=False))
