# Topic organization and pre-push verification

November10,2026, Asia/Seoul. The user requested folder organization followed by
a push to their personal branch. Target: `codex/bilol-guardtel-calibration` in
`Yejun620/GuardTel`. This task does not merge into main, open a PR, force-push,
create a release, or change the separate retention-study branch.

## Organization performed

The [study index](../studies/README.md) groups research into nine topics. Seven
editable completion guides moved from result folders to these study folders;
old guide paths contain small regular Markdown pointers. Their prose is retained
with rebased links, historical-status notes and code/config/test maps. New guides
cover the original calibration, consensus, closed final and reliability sequence.
The [file map](../FILE_STRUCTURE.md) lists every move and stable-path exception.

All frozen protocols, reports, source/config modules and result payloads retain
their original paths and bytes. Their133 metadata-bound paths were checked against
the starting snapshot. Runtime root calculations, source hashes, result seals,
CLI/import paths and guard behavior remain unchanged. No symlink overlay or
duplicate canonical scientific record was introduced.

The only nine existing files whose content changed are the root README, CI YAML
and seven old completion-guide paths now containing pointers. The other5,659
starting files retain their hashes, including private/local artifacts, both
serving bundles, the closed final and original submission archive. Newly added
topic guides/map/index files are documentation navigation, not new evidence.

## Clean-source validation

Export committed source `f0d587cf549f37317ad703d299a3e658ab5c6ce8` with `git archive`
to a new temporary directory, with no private runs or submodule checkout. All20
workflow commands pass there:175 dependency-free tests and the example demo,
using Python with site packages disabled. These are software checks with invented
records/fixtures, not new real-data final evaluations.194 local Markdown links
across22 navigation/guide files resolve. The original serving, opt-in and
submission inventories verify in the unchanged workspace artifacts.

CI now includes the later reliability/value/MEAN/cutoff software suites and runs
on pushes to the personal calibration branch, in addition to its existing events.
The CI commit is separate from the layout commit for reviewability.

## Push preparation

The existing Git remote is `https://github.com/Yejun620/GuardTel.git`. A remote-ref
check showed the target calibration branch absent, while main and the earlier
retention branch match the expected references. The push creates the personal
branch and preserves all existing local commit history; it does not squash it.
Normal non-force push semantics protect against overwriting a divergent ref.

The scan of all paths appearing in the outgoing commit range finds no new raw,
private-run, newly computed oracle-truth or credential paths. Added diff text has
no private-key or GitHub-token pattern. Existing public model/synthetic fixtures
inherited from main remain separate from ignored private experiment files.
No ignored artifacts are force-added. Local main and retention refs are unchanged.

This is the pre-push audit, intentionally committed before transmission. It does
not claim a remote push or remote CI succeeded. The actual push and remote head
are verified afterward. [Machine-readable audit](organization_2026-11-10.json).
