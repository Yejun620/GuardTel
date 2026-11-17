"""Exact public bookkeeping/negative checks, with no runtime or sampler import.

This checks an audit specification, not a deployable privacy accountant or
security boundary. A self-reported gate flag is never independent certification.
"""

from fractions import Fraction as F
import json
from pathlib import Path


def compose_references(measurements, references):
    """Repeated consumers share one immutable release; unknown references fail."""
    registry = {}
    for release_id, digest, epsilon in measurements:
        value = (digest, F(epsilon))
        if value[1] < 0:
            raise ValueError("Negative expenditure")
        if release_id in registry:
            raise ValueError("Duplicate measurement identity, including a claimed reroll")
        registry[release_id] = value
    if set(references) - set(registry):
        raise ValueError("Unfunded retained dependency")
    # Count all measurements, including spent calls whose outputs are withheld.
    return sum((value[1] for value in registry.values()), F(0))


def main():
    here = Path(__file__).resolve().parent
    contract = json.loads((here / "data/deployment_contract.json").read_text())
    costs = json.loads((here / "results/cost_inventory.json").read_text())
    full = sum(map(F, contract["full_component_epsilon"]), F(0))
    split = sum(map(F, contract["split_component_epsilon"]), F(0))
    assert full == 2 and split == 1
    assert 5 * (full + split) == 15
    assert 41 * 5 * (full + split) == 615
    # Shared state across any number of policies/queries charges once.
    measurements = [("full-r1", "public-fixture-digest-A", "2")]
    assert compose_references(measurements, ["full-r1"] * 100) == 2
    assert compose_references(measurements + [("fresh-r2", "public-fixture-digest-B", "2")], ["full-r1", "fresh-r2"]) == 4
    assert compose_references(measurements, []) == 2  # Withholding never refunds.
    rejected = []
    for name, ms, refs in [
        ("unfunded_dependency", measurements, ["missing"]),
        ("reroll_with_reused_identity", measurements * 2, ["full-r1"]),
        ("negative_expenditure", [("bad", "fixture", "-1")], ["bad"]),
    ]:
        try:
            compose_references(ms, refs)
        except ValueError:
            rejected.append(name)
        else:
            raise AssertionError("Unsafe fixture accepted: " + name)

    unknown = [
        costs["disk"]["complete_image_bytes"],
        costs["memory"]["constructor_peak_bytes"],
        costs["memory"]["controller_peak_bytes"],
        costs["memory"]["complete_worker_lifetime_peak_bytes"],
        costs["memory"]["whole_pipeline_concurrent_peak_bytes"],
    ]
    assert all(value is None for value in unknown)
    assert not costs["disk"]["complete_image_cap_established"]
    assert not costs["memory"]["whole_pipeline_memory_cap_established"]
    assert not contract["private_release_approved"] and not contract["real_data_comparison_admitted"]
    assert contract["joint_summary_confidence_beta"] == "1/20"
    assert contract["conditional_component_DP_delta"] == "0"
    assert not contract["confidence_beta_is_privacy_delta"]
    assert any(not contract["observed_current_gates"][key] for key in contract["admission_requirements"])
    disk = costs["disk"]
    assert disk["expanded_known_candidate_plus_runtime_bytes"] == disk["previous_known_staged_bytes"] + disk["additional_non_OS_native_dependency_bytes"]
    assert sum(c["bytes"] for c in disk["experimental_file_categories"].values()) == disk["all_experimental_bytes"]
    assert sum(c["files"] for c in disk["experimental_file_categories"].values()) == disk["all_experimental_files"]
    assert costs["candidate"]["three_vector_raw_i64_payload_bytes_only"] == 3 * 4352 * 8
    print(json.dumps({
        "scope": "Exact public composition and accounting assertions, not actual measurements or deployment enforcement",
        "all_checks_passed": True,
        "full_summary_epsilon": str(full), "split_summary_epsilon": str(split),
        "five_pairs_same_archive_epsilon": str(5 * (full + split)),
        "forty_one_fully_overlapping_states_upper_bound": str(41 * 5 * (full + split)),
        "shared_release_charged_once": True, "fresh_noise_and_withheld_measurements_charged": True,
        "rejected_negative_fixtures": rejected,
        "unknown_resource_costs_treated_as_zero": False,
        "incomplete_current_deployment_admitted": False,
        "actual_mechanism_invocations": 0, "query_scores_computed": 0,
        "real_records_parsed": 0, "private_release_approved": False,
    }, indent=2))


if __name__ == "__main__":
    main()
