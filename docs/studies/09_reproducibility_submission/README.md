# Verified local submission

Historical study-completion record; its statements describe that study’s completion.
Use the [study index](../README.md) for the current topic layout.

The research write-up, resource audit and submission package are complete on
`codex/bilol-guardtel-calibration`. Nothing was pushed or sent to a team workflow.

- Main report: [GuardTel research report](../../GUARDTEL_RESEARCH_REPORT.md).
- Package instructions: [submission guide](../../SUBMISSION_GUIDE.md).
- Verification details: [summary.json](../../results/submission_v1/summary.json).
- Local archive: `runs/submission/GuardTel-submission-v1.tar.gz` (73,497,402 bytes).
- Source snapshot: `002b83046f3b97740538d85a80f1ce8c5ac8727d`.

Archive SHA256:

```text
1b4bef6ff3d47c77f2764291afe7ca8e5a12bf9d4c8834a471f2b50f6cce6e00
```

The archive contains 320 files and includes the unchanged ready-to-run serving
bundle. Dependencies remain external. The source retains five old public offline
development truths for regression checks; serving contains no oracle labels.
Raw records, private runs and new calibration/validation/final truths are excluded.

A clean extraction passed 121 software tests with one opt-in test skipped,
99 dependency-free CI tests, the example demo and a real CPU localhost API check.
The API check denied reads from the extracted source and offline fixtures,
verified Answer/Abstain and consensus abstention, and stopped its server afterward.
Rebuilding the archive from its payload produced identical bytes. Verification
after all checks confirmed the extracted payload was unchanged.

All 4,894 previously protected files retained their hashes. Final and resource
seals passed; the extracted final controller still refuses another attempt
without private run files. No final evaluation was rerun and no threshold changed.

The first build failed because the path guard treated three required upstream
Python modules in `prvtel/data` as raw data. The verifier now admits those three
specific files; raw-data paths and unexpected serving files remain rejected.
No partial package was published. The recorded archive was built after this fix.

This verification record was committed after packaging and is intentionally
outside the archive's own source snapshot. The adjacent ignored `.sha256` file
and this tracked record identify the delivered archive without a circular hash.

## Implementation map

- [Submission instructions](../../SUBMISSION_GUIDE.md).
- [Explicit source/artifact packager](../../../scripts/build_submission.py).
- [Standalone integrity verifier](../../../scripts/verify_submission.py).
- [Invented-file packaging checks](../../../tests/test_submission.py).

Choose an absent output path for any future package; the verified v1 artifact
is preserved and does not contain later research or the later opt-in overlay.
