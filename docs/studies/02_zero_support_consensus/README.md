# Zero support and saved-output consensus

This study tests rejecting all primary-zero answers, then the narrower rule
that retains an accepted primary zero only if both saved seed43/44 outputs also
have no synthetic matches. Shared omissions remain possible.

Read [zero-support protocol](../../ZERO_SUPPORT_GATE_V2_PROTOCOL.md) and
[results](../../ZERO_SUPPORT_GATE_V2_RESULTS.md), then
[consensus protocol](../../SAVED_ZERO_CONSENSUS_PROTOCOL.md) and
[results](../../SAVED_ZERO_CONSENSUS_RESULTS.md), followed by
[fixed validation protocol](../../SAVED_CONSENSUS_VALIDATION_PROTOCOL.md) and
[validation results](../../SAVED_CONSENSUS_VALIDATION_RESULTS.md).

| Purpose | Stable files |
| --- | --- |
| Rule/source contract | [saved_zero_consensus.py](../../../src/guardtel/saved_zero_consensus.py), [source config](../../../configs/evaluation/saved_zero_consensus_v1.json) |
| Validation boundary | [consensus_validation.py](../../../src/guardtel/consensus_validation.py) |
| Recorded runners | [calibration probe](../../../scripts/evaluate_saved_zero_consensus.py), [validation](../../../scripts/validate_saved_zero_consensus.py) |
| Public evidence | [zero support](../../results/zero_support_gate_v2/summary.json), [consensus](../../results/saved_zero_consensus_v1/summary.json), [validation](../../results/saved_consensus_validation_v1/summary.json) |
| Checks | [consensus tests](../../../tests/test_saved_zero_consensus.py), [validation tests](../../../tests/test_consensus_validation.py) |

The auxiliary CSVs are saved synthetic outputs, not fresh checkpoint inference
or independent replications. The dated [handoff](../../CONSENSUS_HANDOFF.md)
predates final completion; [study03](../03_frozen_final/README.md) is authoritative
for final status.
