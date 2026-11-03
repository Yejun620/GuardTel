# Learned inference validation — November 3, 2026

## Result

The fixed non-private seed42 checkpoint can generate fresh eight-field rows on CPU
without the original archive, training parquet or saved synthetic outputs. No new
GPU training was performed. The trained-model archive is now included in Git so that setup needs no separate
release download. PR merge into main remains pending GitHub API access or owner action.

## Tested procedure

- Created a separate local Git clone and cloned the pinned upstream submodule.
  Copied the new, intentionally uncommitted implementation into that checkout.
  This is not a claim that the unpublished code is already in a fresh GitHub clone.
- Created a new isolated conda prefix under `/tmp`, installed Python3.12, prebuilt
  gensim4.3.2/Annoy1.17.3, CPU torch2.5.1 and repository requirements. `pip check`
  reported no broken requirements. No existing cse310 packages were inherited.
- An initial pip-only venv installation failed because gensim/Annoy needed C/C++
  compilers. The delivered setup uses prebuilt conda packages to resolve this.
- Installed the archive using both the local-file path and the HTTP download path
  through a temporary localhost server. Verified archive, manifest and file hashes.
- Loaded the VAE and generated a new 2,000-row CSV with all eight expected columns
  from a working directory outside the checkout.
- Learned-generator integration test passed: same-seed reproducibility across
  multiple batches, different-seed output, row/schema checks, nonnegative integer
  values, empty/invalid row-count behavior and restoration of Python/NumPy/Torch RNG.
- During that integration test, a Python audit hook rejected accesses to the
  original school-server project path and raw/training/saved-output filenames.
  This checks Python-level dependencies, not an OS sandbox or a DP proof.
- Three installer tests passed (including the final offline bundled-model path): verified installation, no overwrite, corrupt checksum
  rejection and traversal rejection. Existing five replay tests and three saved
  evaluation tests also passed (12 tests total including the learned test).
- Shell syntax and Git whitespace checks passed. All native queue frozen-file
  hashes still match the plan. Existing training/configurations were not changed.

## Artifact

Version: `native_nonprivate_seed42_v1`

Tracked archive: `artifacts/models/native_nonprivate_seed42_v1.tar.gz`

Original local copy: `runs/team_release/native_nonprivate_seed42_v1.tar.gz`

Size: 33,322,229 bytes (about 33.3 MB)

SHA256: `3566677624acbd7fd769c4aa6c61061efafc6f6a7d5c27bc2093ed51a41de0ff`

The serving bundle excludes raw and saved generated tables. It remains non-private:
training on private data and retaining learned state is not itself a DP guarantee.

## Publication and limits

The earlier release-only plan was replaced with an in-repository model archive.
Default model installation now reads the bundled archive offline; the CPU setup
script installs it after dependencies. A checkout from the sharing branch contains
all retained files. GitHub Release publication is not required. PR merge into main
is a separate repository action; until then use `yejun/prvtel-pilot`.
Only Linux CPU inference was exercised in the new environment. CUDA, native Windows
and macOS were not validated. Serving/gate integration and final query performance
are separate work; these checks do not establish query accuracy.
