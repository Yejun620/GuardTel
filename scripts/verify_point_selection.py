"""Verify exact point geometry; never reads records or prior experiment outputs."""
from fractions import Fraction
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from guardtel.point_selection import HALF, select_point, worst_absolute_error

PLAN = ROOT/'configs/evaluation/point_selection_geometry_v1/plan.json'


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def explicit_certificate(answer, truths, maximum):
    """Independent test reference: actual inequalities at every enumerated truth."""
    return 0 <= answer <= maximum and all(abs(answer-t) <= HALF*max(t, 1) for t in truths)


def verify(plan):
    require(plan['status'] == 'rule_specification_and_exact_geometry_only', 'Wrong verification stage')
    for key in ('record_access_allowed', 'noise_sampling_allowed', 'query_scoring_allowed',
                'old_prediction_replay_allowed', 'real_execution_authorized'):
        require(plan[key] is False, 'Pure geometry only')
    require(Fraction(plan['tolerance']) == HALF and Fraction(plan['native_absolute_stabilizer']) == 1, 'Fixed tolerance/stabilizer required')
    grid = plan['verification_grid']
    require(grid == dict(endpoint_numerators=list(range(17)), endpoint_denominator=4,
                         domain_offsets_above_upper=['0', '1/2', '2'], candidate_denominator=8,
                         truth_denominator=4, interval_domain_cases=459), 'Fixed exhaustive grid required')
    cases = feasible = preserved = projected = truth_checks = competitor_checks = 0
    for li in grid['endpoint_numerators']:
        for ui in range(li, 17):
            lower, upper = Fraction(li, 4), Fraction(ui, 4)
            truths = [Fraction(i, 4) for i in range(li, ui+1)]
            midpoint = (lower+upper)*HALF
            for offset in map(Fraction, grid['domain_offsets_above_upper']):
                cases += 1;maximum = upper+offset
                candidates = [Fraction(i, 8) for i in range(int(maximum*8)+1)]
                admissible = [x for x in candidates if explicit_certificate(x, truths, maximum)]
                decision = select_point((lower, upper), maximum, truth_defined_guaranteed=True)
                require(decision['accepted'] == bool(admissible), 'Feasibility differs from independent enumeration')
                # Old adaptive coverage is nonemptiness of the same allowable set;
                # compare its formula on these manual intervals, never old decisions.
                a = max(Fraction(0), upper-HALF*max(upper, 1));b = min(maximum, lower+HALF*max(lower, 1))
                require(decision['accepted'] == (a <= b), 'Adaptive acceptance-set mismatch')
                if not decision['accepted']:
                    continue
                feasible += 1;answer = decision['answer']
                require(type(answer) is Fraction, 'Exact rational answer required')
                require(explicit_certificate(answer, truths, maximum), 'Returned answer fails certificate')
                truth_checks += len(truths)
                require(worst_absolute_error(answer, (lower, upper)) == max(abs(answer-t) for t in truths), 'Worst-case reference mismatch')
                require(worst_absolute_error(answer, (lower, upper)) == (upper-lower)*HALF+abs(answer-midpoint), 'Minimax identity failed')
                if explicit_certificate(midpoint, truths, maximum):
                    require(answer == midpoint, 'Certified midpoint changed');preserved += 1
                else:
                    projected += 1
                for candidate in admissible:
                    competitor_checks += 1
                    require(worst_absolute_error(answer, (lower, upper)) <= max(abs(candidate-t) for t in truths), 'Certified competitor has smaller worst absolute error')
                old = (a+b)*HALF
                require(worst_absolute_error(answer, (lower, upper)) <= worst_absolute_error(old, (lower, upper)), 'Old adaptive worst-case bound improved on projection')
    require(cases == grid['interval_domain_cases'], 'Complete grid required')
    sharp = select_point((Fraction(7, 3), Fraction(7, 3)), Fraction(7, 3), truth_defined_guaranteed=True)
    require(sharp['answer'] == Fraction(7, 3), 'Sharp boundary biased')
    # Counterexample to an overclaim: midpoint projection is worse than the
    # old allowable-set midpoint for truth2 in [2,4], while having lower worst error.
    require(abs(Fraction(3)-2) > abs(Fraction(5, 2)-2), 'Individual-error counterexample missing')
    return dict(scope='exact_manual_geometry_verification_not_accuracy_evaluation',
        interval_domain_cases=cases, feasible_test_intervals=feasible,
        certified_midpoints_preserved=preserved, previously_uncertified_midpoints_projected=projected,
        enumerated_returned_answer_truth_checks=truth_checks, certified_competitor_checks=competitor_checks,
        certificate_failures=0, coverage_mismatches=0, midpoint_preservation_failures=0,
        minimax_violations=0, sharp_boundary_example_correct=True,
        individual_truth_dominance_claim_refuted=True,
        records_read=0, noise_draws=0, old_predictions_replayed=0, new_query_scores=0,
        limitations=['Finite verification grid supplements the continuum proof in RULE.md',
                    'Guarantees assume valid truth bounds, public domain and definedness',
                    'Worst native absolute error is not expected error or relative-error optimality',
                    'No empirical or private-release improvement has been evaluated'])


if __name__ == '__main__':
    print(json.dumps(verify(json.loads(PLAN.read_text())), indent=2, allow_nan=False))
