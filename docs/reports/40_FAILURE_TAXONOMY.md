# 40 — Failure taxonomy (fixed before P5)

- Date: 2026-11-09, fixed **before** the final suite is evaluated (plan §5.6). Implemented in
  `scripts/p6_make_report.py` (`classify`). Changing these rules after P5 is not allowed; any extra view
  must be labeled post hoc.

## 한국어 요약

최종 평가 후 "어떤 종류의 오류를 게이트가 놓쳤고 어떤 것을 걸렀는지" 설명하기 위한 분류 규칙이에요. P5 결과를 보기 전에 고정했어요. 심각한 오류 각각에 아래 규칙을 **위에서부터 순서대로** 적용해서, 처음 맞는 하나의 범주로 분류해요.

## Rules (first match wins), applied to every serious query

| # | Category | Rule | Plain meaning |
|---|---|---|---|
| 1 | `phantom` | truth = 0 for COUNT/SUM, or the true support is 0 for MEAN, and an estimate exists | the archive has no such traffic, but the system reports some |
| 2 | `missed` | true support ≥ 10 and estimate = 0 (COUNT/SUM) | real traffic exists, but the model never generates it |
| 3 | `stable_bias` | d_seed ≤ 0.25 and s_var ≤ 0.25 | models agree and sampling is stable, yet the answer is wrong (shared bias) |
| 4 | `small_group` | true support 1–99 | rare group, wrong by more than the tolerance |
| 5 | `value_magnitude` | aggregate is SUM or MEAN | byte sum or mean duration misestimated on a large group |
| 6 | `large_group_count` | everything else | COUNT on a large group misestimated |

## Reported counts

For each category, the report shows how many serious queries GuardTel **answered** (missed by the gate)
and how many it **abstained** on (caught), at the deployed threshold. It does the same for the primary
comparator.
