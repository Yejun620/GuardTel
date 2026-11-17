# Accounting verification and preservation

November 17, 2026. [Machine preservation audit](results/verification.json).

The existing pinned macOS review interpreter ran the metadata/file inventory
with `-B -S`. It did not import OpenDP or project runtime modules. `otool` read
load commands for 96 native files without invoking those libraries. Binary,
executable, stdlib and package-record sizes match the earlier frozen receipts;
16 additional linked files add 13,083,488 bytes. System shared-cache/framework
sizes, dynamically chosen loads, build provenance and a complete image remain
outside this static inventory, explicitly marked incomplete.

Stored completion data was hash-verified and read only for existing aggregate
resource counters. Public frozen invocation metadata and file sizes partition
the 410 release groups and the 2,507-file experiment. No raw/noisy vector value,
query prediction or oracle truth was recomputed for the accounting audit. No
old accuracy criterion, source file, protocol, receipt or score was changed.

The public accounting checker passed exact composition, resource-subtotal and
category-sum assertions. Negative fixtures reject an unfunded dependency,
reused measurement identity and negative expenditure. Shared consumers charge
once, while fresh/withheld measurements remain charged. Unknown resource fields
stay null and incomplete deployment remains unadmitted. These checks verify
bookkeeping logic on public fixtures, not an implemented security boundary or
production release controller. They do not complete component vetting.

Safe repeatable bookkeeping check:

```bash
python3 -B -S docs/studies/27_deployment_accounting/check_accounting.py
```

The separate read-only runtime inventory requires the existing reviewed macOS
environment; a clean checkout alone has no installed wheel or OS-image closure.
It can inspect that environment again, but must not invoke a spent experiment.
The exact command/interpreter identity and inventory source hash are retained
in the machine audit. No packages or binaries were installed or changed here.

The preservation baseline contains 8,746 files: the previous complete baseline
plus all current tracked/nonignored files. Only four editable navigation/index
files changed. Every other baseline file, including all earlier studies and
their private/local scored artifacts, is byte-identical. No baseline file is
missing; older frozen maps and nonpersonal local branch refs are unchanged.
Preservation reads files only as opaque bytes and parses no source records.

This step made zero mechanism invocations, predictions, query scores or
source-record parses. No real-ingest controller, production bundle, OS isolation
or resource cap was retroactively invented. Full process-tree memory and image
admission remain prospective evidence requirements, with no private-release or
new real-data evaluation approval.
