# Synthetic-only gate calibration

This study creates the180 calibration/180 validation development workloads,
extracts synthetic support and sampling-variation features, and compares fixed
support/variance/combined gates. It also diagnoses accepted incorrect zeros.

Read [runbook](../../GATE_CALIBRATION.md),
[protocol](../../GATE_CALIBRATION_PROTOCOL.md),
[results](../../GATE_CALIBRATION_RESULTS.md), and
[failure analysis](../../GATE_FAILURE_ANALYSIS.md).

| Purpose | Stable files |
| --- | --- |
| Public definitions | [calibration_v1](../../../configs/evaluation/calibration_v1/manifest.json) |
| Synthetic features | [gate_features.py](../../../src/guardtel/gate_features.py) |
| Gate and offline fit | [gating.py](../../../src/guardtel/gating.py), [calibration.py](../../../src/guardtel/calibration.py) |
| Run command | [run_gate_calibration.py](../../../scripts/run_gate_calibration.py) |
| Public evidence | [summary](../../results/gate_calibration_v1/summary.json), [failure aggregates](../../results/gate_failure_analysis_v1/summary.json) |
| Boundary checks | [tests](../../../tests/test_gate_calibration.py) |

These are completed development findings from a nonprivate model. Low sampling
dispersion does not prove low model bias; labels remain offline inputs. Preserve
the recorded runs. Continue reading [study02](../02_zero_support_consensus/README.md).
