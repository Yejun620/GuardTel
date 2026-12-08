# Cross-branch model-peer search

December 8, 2026. Working branch: `codex/bilol-evaluation-audit`.

**Searched all 11 live GitHub branch heads. No additional compatible CIC
native-model peer was found in their published files or packaged artifacts.**
There are usable five-seed comparison *results* for other archives; those have
been imported for independent verification. No checkpoint or generated bank
has been imported or relabeled as a CIC model.

## What was brought into this branch

* [Pinned branch inventory](branch_heads.json): all 11 names and exact commits
  returned by GitHub, avoiding stale/deleted local remote references.
* [Search and provenance registry](scan_v1/search_results.json): per-branch
  metadata matches, tracked payload/package identities, duplicate-blob
  information and CIC job compatibility. Seventeen distinct archive/package
  blobs were inspected; the registry records 24 distinct potential artifact
  blobs overall. These counts are file inventory, not model counts.
* `scan_v1/evidence/`: 13 byte-identical public metadata files from Yejun's
  pinned `34e1f7e` snapshot, covering CIC completion records, the CIC protocol,
  the UNSW serving/witness provenance and ToN five-seed registration/completion.
* [Five-seed verification](five_seed_evidence/verification.json): two existing
  five-seed UNSW/ToN result files plus their protocol and manifest were imported.
  All 752 scoped hash, metric and denominator checks passed. No evaluation was
  rerun and no new model outputs or labels were generated.

The explicit distinction matters: copied JSON completion records and protocol
files are **not checkpoint weights or retained generated banks**. The latter
are separate local dependencies in the published CIC/ToN registrations.

## Candidates and compatibility

The CIC target archive SHA256 is
`dfa9b060e9a645e4e63ea4c7c485f3c0d5202f03e8218edd16c0ca43e22660d4`.
The frozen rule requires three defined estimates from *other* native models,
so at least four distinct native training runs are needed.

| Candidate | Found | Can fill the missing CIC peer? |
|---|---|---|
| CIC native seeds 42, 43, 44 | Full 200-epoch completion metadata on Yejun's integration branch | Already the three existing models. Their banks/weights are not published in Git. |
| CIC native profile | Two-epoch profiling completion, no retained peer bank | No: not the registered full-training recipe, no usable bank. |
| CIC TVAE seeds 42, 43, 44 | Full completion metadata | No: different generator family. Already used as heterogeneous auxiliaries; adding them would change the homogeneous cross-seed policy. |
| ToN native seeds 42, 43, 44, 48, 49 | Five-seed registration and completed-job list; existing aggregate comparison | No: different archive SHA256 `497dd989...`. Useful for auditing a separate feasible five-model comparison. |
| UNSW fresh 100k seeds 42, 43, 44, 48, 49 | Five-seed registration and existing aggregate comparison | No: different archive SHA256 `ced6577b...`. |
| UNSW serving models / witness tables | Saved outputs on main, Jungu, Sunghyun and integration branches; 100k serving archive SHA256 `106f854f...` | No: different dataset/archive. Multiple branches contain identical Git blobs, which do not create additional models. |
| Original packaged neural checkpoint | Shared 33,322,229-byte archive, seed42, 200 epochs, **20,000 UNSW training rows** | No: wrong dataset/cohort. Its manifest was read without loading weights or unpickling preprocessors. |
| Multiple batches from one checkpoint | Retained generated pools and sampling repetitions | No: different draws are not independent trained peers. |

Search scope: current published branch heads and their tracked packages. This
does not prove that no additional CIC checkpoint exists on Yejun's machine,
an unpublished server, a deleted historical ref or another private location.

## Existing feasible five-model comparisons

Both records below use seeds 42/43/44/48/49 and the same minimum-three-other-peer
rule. Each has 684 nonempty questions, pooled over five seeds = 3,420
query-seed pairs. Counts are repeated measurements, not unique questions.

| Archive | Cross-seed gate answers | Coverage | Serious errors among shown answers |
|---|---:|---:|---:|
| UNSW fresh 100k (`cpu_new100k`) | 2,379 / 3,420 | 69.56% | 1,143 / 2,379 = 48.05% |
| ToN 100k (`cpu_ton100k`) | 1,398 / 3,420 | 40.88% | 678 / 1,398 = 48.50% |

These published exploratory comparisons are feasible and nonzero. They show
that the **CIC zero-coverage configuration issue is not universal across the
project**. They also show substantial observed errors under the registered
tolerance. Public aggregate checks do not independently verify every query's
truth, leakage boundaries or historical freeze timing.

## Consequence for the audit

Keep the completed CIC result unchanged and qualify its comparator. To run the
unchanged three-other-peer gate on CIC, obtain at least one additional distinct
full-training CIC checkpoint/bank with matching archive, schema, recipe and
verified provenance. Copying a model from UNSW or ToN cannot satisfy that
requirement. Training another model, or lowering the peer requirement, would
be a separately frozen follow-up, not a correction of the closed result.

The immediate audit can use the imported five-model evidence without training
or reopening anything. No inference, training, score generation, threshold
tuning, model promotion or branch merge occurred during this search.

## Reproduce the inventory

From the GuardTel repository root:

```bash
python3 -B scripts/search_model_peer_branches.py \
  --heads docs/studies/34_independent_evaluation_audit/peer_search/branch_heads.json \
  --out runs/evaluation_audit_2026-12-08/peer_search_recheck
```

The pinned commits must already exist locally. Use a fresh output directory.
The script reads Git/package metadata and explicitly selected public JSON;
it does not deserialize models or execute another branch's code.
