"""Exact public algebra checks; no OpenDP, sampling, records or evaluation inputs.

Finite checks supplement the general argument in RECONCILIATION.md. They do not
prove that a native library or its randomness faithfully implements that argument.
Run with: python3 -B -S docs/studies/26_mechanism_reconciliation/verify_math.py
"""

from fractions import Fraction as F
import json


def main():
    qs = (F(1, 1000), F(1, 3), F(1, 2), F(2, 3), F(999, 1000))
    normalization_checks = rejection_checks = tail_checks = ratio_checks = 0
    saturation_checks = 0
    for q in qs:
        constant = (1 - q) / (1 + q)
        wrong_constant = (q - 1) / (q + 1)
        geometric_series = 1 + 2 * q / (1 - q)
        assert constant > 0 and wrong_constant < 0
        assert constant * geometric_series == 1
        assert wrong_constant * geometric_series == -1
        assert constant == (1 / q - 1) / (1 / q + 1)
        normalization_checks += 1

        # One signed geometric proposal; exactly one of the two zero signs
        # is rejected. No actual random proposal or native invocation occurs.
        accept = 1 - (1 - q) / 2
        assert accept == (1 + q) / 2
        pmf = lambda z: constant * q ** abs(z)
        for z in range(-8, 9):
            proposal_mass = (1 - q) * q ** abs(z) / 2
            assert proposal_mass / accept == pmf(z)
            rejection_checks += 1

        for radius in (0, 1, 2, 7, 31):
            partial = sum((pmf(z) for z in range(-radius, radius + 1)), F(0))
            tail = 2 * q ** (radius + 1) / (1 + q)
            assert partial + tail == 1
            tail_checks += 1

        for x in range(-4, 5):
            for other in range(-4, 5):
                for out in range(-4, 5):
                    # q=exp(-1/s): q**(-distance) = exp(distance/s).
                    assert pmf(out - x) <= q ** (-abs(x - other)) * pmf(out - other)
                    ratio_checks += 1

        # Sum the infinite endpoint tails exactly after saturation to [-2,2].
        # This deliberately uses tail mass, rather than dropping overflow mass.
        def saturated_mass(x, out):
            if out == -2:
                return q ** (x + 2) / (1 + q)
            if out == 2:
                return q ** (2 - x) / (1 + q)
            return pmf(out - x)

        for x in range(-2, 3):
            assert sum((saturated_mass(x, y) for y in range(-2, 3)), F(0)) == 1
            for other in range(-2, 3):
                for out in range(-2, 3):
                    assert saturated_mass(x, out) <= q ** (-abs(x - other)) * saturated_mass(other, out)
                    saturation_checks += 1

    byte_cap, duration_cap = 2**20 - 1, 2**24 - 1
    sensitivities = (2, 2 * byte_cap, 2 * duration_cap)
    allocations = {"full": (F(1), F(1, 2), F(1, 2)), "split": (F(1, 2), F(1, 4), F(1, 4))}
    maps = {}
    for axis, epsilons in allocations.items():
        rows = []
        for sensitivity, epsilon in zip(sensitivities, epsilons):
            scale = F(sensitivity) / epsilon
            assert scale.denominator == 1 and 0 < scale < 2**53
            assert F(float(scale)) == scale
            assert F(sensitivity) / scale == epsilon
            rows.append({"sensitivity": sensitivity, "scale": int(scale), "epsilon": str(epsilon)})
        maps[axis] = rows
    print(json.dumps({
        "scope": "Exact rational public spot checks supplementing a general mathematical argument; not native implementation or security validation",
        "normalization_and_wrong_sign_checks": normalization_checks,
        "signed_geometric_rejection_checks": rejection_checks,
        "partial_mass_plus_exact_tail_checks": tail_checks,
        "scalar_privacy_ratio_checks": ratio_checks,
        "saturated_privacy_ratio_checks": saturation_checks,
        "exact_parameter_maps": maps,
        "all_checks_passed": True,
        "actual_mechanism_invocations": 0,
        "query_scores_computed": 0,
        "real_records_read": 0,
        "component_vetting_completed": False,
        "private_release_approved": False,
    }, indent=2))


if __name__ == "__main__":
    main()
