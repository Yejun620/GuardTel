# Independent evaluation audit protocol

Date: December 8, 2026. Owner: Bilol. Working branch:
`codex/bilol-evaluation-audit`, created from personal-branch commit
`86875a44cbb8fceb3fa900aa93d1c799ba412de5` without merging or changing
existing uncommitted work.

## Status and target

This is a **retrospective audit of published completed experiments**, not a
preregistration of those experiments and not a new evaluation. The reference
snapshot is Yejun's integration commit
`34e1f7eed5288f85a579a7f32fcf623724812696`. Moving branch names must not
silently change the target. The initial scope is the CIC GPU v2 publication and
the December 8 CPU closeout; the older two-source portfolio remains a later
audit stage. The separate fifty-question Gemini study is not part of this audit.

## Independent execution

`scripts/audit_team_evaluation.py` uses Python's standard library and reads
pinned Git blobs with `git show`. It imports no teammate evaluator, generator,
gate or numerical scoring function. It does not execute their scripts, read
raw records, generate samples, change a model, refit a threshold, or reopen a
closed final. Aggregate arithmetic can be checked without rerunning an
evaluation. The audit output records each check and the SHA256 of every input.

## Verification layers

1. **Published integrity:** match exported file hashes against manifests;
   match protocols against reported protocol hashes; check registered code
   and protected-file hashes where those files exist in the pinned Git tree.
   List unpublished dependencies explicitly. A matching hash demonstrates
   snapshot consistency, not when the protocol was frozen.
2. **Workload definitions:** check unique IDs, the 1,890 calibration / 864
   evaluation requests, disjoint parent blocks/groups and disjoint exact
   predicate signatures. Parent disjointness does not make overlapping traffic
   populations or related queries statistically independent.
3. **Aggregate arithmetic:** recompute coverage and risk from exposed counts.
   Numeric risk uses shown **defined** answers, excluding numbers on undefined
   queries from its denominator; unsafe service risk includes those invalid
   answers. No answers implies undefined risk, not zero risk. Check pooled
   seed denominators, service components and additional-model-answer risk.
4. **Cross-file consistency:** compare all published CIC CSV rows with their
   corresponding nonempty JSON rows. Recheck richer-synopsis and stricter
   tolerance aggregate tables.
5. **Fairness and claims:** distinguish paired fixed-input protection effects,
   cross-generator comparisons, synopsis storage tradeoffs, post-hoc analysis,
   sampling repeats and independent training. Record every limitation that
   changes what a headline comparison establishes.

## Required metric contract

Always report archive, query family/split, unique questions, query-seed pairs,
defined/nonempty scope, answered count, abstentions/empty answers, serious
numerical errors, unsafe service answers, and the numerator/denominator of
each risk. Exactness and tolerance-based correctness are different. The current
primary contract is 50% relative tolerance with the registered family-specific
absolute floors; strict 10% analyses must carry their own floor settings.

Report model additions beyond a summary separately. A low aggregate risk may
hide high risk on those few additions. Separate the costs of the generator,
auxiliary tables, summary, calibration state, preprocessing metadata and common
runtime. Different training recipes or added retained information prevent an
isolated generator-quality or gate-only causal claim.

## Limits and next verification level

Public aggregate files cannot independently establish original per-query
answers, nonempty/residual membership, interval containment against original
truth, historical prediction-before-label timing, or runtime data isolation.
Self-reported upstream verification is evidence to inspect, not independent
verification by this audit. Missing private dependencies are not themselves
evidence of an incorrect result.

If per-query verification is later authorized and inputs become available,
verify existing sealed predictions against matching saved labels with a new
independent implementation. Do not regenerate predictions, select a better
checkpoint, tune a cutoff or execute previously scored/reserved workloads.
Record what was independently verified and what remained unavailable.

## Protocol for any future comparison

Before new scoring, freeze the archive/hash, question definitions and parent
split, all methods and ablations, preprocessing, checkpoint selection, random
seeds, retained-information/storage budgets, compute accounting, tolerance
floors, success criteria, stopping/failure rules and planned uncertainty
analysis. Seal predictions before the offline oracle is opened. Report every
registered method and negative result. Existing explored archives/questions
must be labeled as development or exploratory evidence. This document does not
authorize a new scoring run or retroactively make old results prospective.
