# Why the chat hybrid withheld 151 of 200 questions

December 2, 2026. This is an explanation of the completed backtest's saved
predictions and outcomes. No inference, oracle computation, grading, tuning,
or default-policy change was performed. The original scored files remain intact.

## The decision funnel

| Stage | Returned answers | Withheld |
|---|---:|---:|
| Frozen hybrid | 145 | 55 |
| Chat adds its zero-support override | 49 | 151 |

The chat adds **96 abstentions**. All 96 were accepted zero estimates from the
original hybrid. Its rule says: when the generator produced no matching rows,
use a precise supported legacy summary if possible; otherwise withhold.
It is a deterministic chat rule, not a Gemini refusal or a runtime failure.

The intention is reasonable: an empty synthetic group does not establish that
the real group is empty. But the rule cannot distinguish a genuinely empty
group from a group the generator failed to learn.

## Which answers did the extra rule remove?

| Saved outcome before the chat rule | Additional answers withheld |
|---|---:|
| Exactly correct zero | 52 |
| True value nonzero, but zero was within the declared tolerance | 31 |
| Zero was a serious error | 13 |
| **Total** | **96** |

Thus the rule prevents 13 incorrect answers while losing 83 acceptable answers.
COUNT contributes 40 acceptable answers lost and 8 errors prevented; SUM
contributes 43 and 5. The SUM absolute floor makes many small nonzero totals
acceptable zero estimates under this particular contract. They are not exact.

The remaining predictions did not become numerically worse. Their composition
changed: acceptable answers dropped from 100 to 17, while incorrect answers
dropped from 45 to 32. This raises error among returned answers from **31.0% to
65.3%**. Wrong answers per incoming query still fall from 22.5% to 16.0%, but
acceptable answers per incoming query collapse from 50.0% to 8.5%.

## Why did summary fallback fail?

The chat uses the original tail-corrected box summary, not the newer fine
joint-grid synopsis. Its query-shape checker supports protocol, a whitelist
of destination ports, and incoming-byte comparisons at four fixed edges.
Source-port, packet, outgoing-byte and duration conditions are outside that
summary's scope, as are other incoming-byte cutpoints.

A static check of query shapes, with no table execution or predictions, finds:

- Only **2/200 queries** are expressible by the legacy summary.
- **None of the 96 extra rejections** is expressible.
- None of the original 55 abstentions is expressible either.

Consequently, for these 96 cases the chat's "summary or abstain" branch has
no summary answer to fall back to. The blockage is query coverage, not a failed
noise-precision check on an otherwise available summary.

The stricter rule does not apply when matching generated rows exist, even if
their nonzero estimates are badly wrong. That explains why 32 serious errors
remain, including 18 of the 20 SUM answers it still returns.

## Why did the original hybrid accept these zeros?

The saved gate threshold is 0. Its score is

`-log10(1 + generated_support) + 4 * log1p(seed_disagreement)`.

With zero support and zero disagreement, the score is 0; the inclusive
`score <= threshold` check accepts it. This is a mechanism explanation from
the frozen code, not a new execution of the model. Agreement can reflect
shared synthetic absence rather than evidence of real absence.

## What the stronger control tells us

The independently tested fine summary already returned acceptable answers for
**141/151 questions the chat withheld**, including **95/96 additional chat
rejections**. This is overlap between saved control outcomes, not an evaluation
of a newly combined policy. It identifies a clear integration gap: the chat's
fallback is much less capable than the summary already present in the repo.

The next candidate worth testing is a fixed fine-summary-backed serving policy,
with explicit unsupported cases and the zero-support ambiguity preserved when
the summary cannot help. It should be frozen and tested on fresh questions;
the completed 200 must remain a diagnostic set rather than a tuning target.

The high abstention fraction is also workload-specific. The backtest uses fresh
two/three-condition questions, excludes historical conditions and includes
midpoint literals. Those choices exercise areas the old summary cannot express.
This is not evidence that 75.5% of real user traffic would be withheld.

Machine-readable counts and input hashes:
[chat_withhold_analysis.json](results/chat_withhold_analysis.json).
The original [results](RESULTS.md) and local HTML/CSV remain unchanged.
