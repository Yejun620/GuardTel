# Rule verification and preservation

November 17, 2026. [Machine audit](results/verification.json).

This step specifies and verifies pure interval geometry. It does not run a
record experiment, sample noise, compute query truths, replay old predictions,
change a threshold or integrate a new serving/API policy.

## Checks completed

- **Eight focused tests passed in 0.100 seconds.** The independent finite
  reference checks actual error inequalities at each enumerated truth, rather
  than only comparing the selector to another implementation of its clamp.
- The public checker covers **459 interval/domain cases**, with 336 feasible
  cases, 273 preserved certified midpoints and 63 projected uncertified
  midpoints. It checks 1,491 returned-answer/truth pairs and 3,415 certified
  competitor comparisons with zero failures. These are manual mathematical
  cases, not a sample of record/query accuracy.
- The [continuum proof](RULE.md) establishes the certificate interval,
  acceptance-set equality, midpoint preservation and constrained minimax
  **native absolute** error. The finite grid supplements that reasoning; it
  does not prove all real-valued inputs by enumeration.
- Separate checks cover a sharp public upper boundary, defined zero versus
  undefined truth, rational values below one, the inclusive 50% boundary,
  arbitrary-size integers, missing/inconsistent/out-of-domain intervals and
  rejected float/boolean/negative inputs.
- An explicit counterexample verifies that improved worst-case interval error
  does not imply lower individual-truth error. No relative-error optimality,
  average-error gain, new private mechanism or real-data improvement is claimed.
- [geometry.json](results/geometry.json) reproduces byte for byte with the
  standalone checker. The checker reads only the new public plan and new pure
  module; it has no record path, RNG, old-run reader or output-file writer.

Repeatable commands:

```bash
python3 -B -S scripts/verify_point_selection.py
python3 -B -S -m unittest discover -s tests -p test_point_selection.py -v
```

CI runs the focused suite. Existing evaluations need no rerun to validate the
new rule. The existing immutable interval builder is not modified or replaced.

## Preservation and scope

Preservation hashes cover **6,124 pre-existing files**, including the completed
SUM/MEAN prototype's local inputs, predictions, reference labels, seals and
permanent marker. Only CI and four editable navigation/index files changed.
No baseline file disappeared. The completed COUNT and SUM/MEAN freeze maps and
their sources/definitions still match their hashes and committed bytes. Other
local branch refs remain unchanged before the rule commit.

Integrity checks hash stored bytes without parsing real records or using scored
outcomes to set parameters. Private input identities are not published. The
new files are confined to the new topic/config, pure module, checker and tests.
No existing scientific code, catalogue, source cohort, noise vector, model,
criterion, result, original API or submission was edited.

Step1 is complete. A fresh invented-data comparison remains step2: it needs its
own public cases/seeds, prospective code/criteria freeze and honest evaluation
of additional-answer and matched-query errors. This verification does not
start that comparison, repair the failed split-SUM hurdle or approve a real
weighted-sum mechanism.
