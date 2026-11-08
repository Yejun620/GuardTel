#!/usr/bin/env bash
# P5 + V5 + P6 in one go, on 2026-11-22. The final suite is evaluated exactly ONCE.
# Usage: bash scripts/p5_run_once.sh --i-understand-this-runs-once
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.conda-inference/bin/python"
cd "$ROOT"
if [ "${1:-}" != "--i-understand-this-runs-once" ]; then
  echo "Refusing: P5 evaluates the final suite once. Re-run with --i-understand-this-runs-once." >&2; exit 2
fi
[ -e runs/p5/final ] && { echo "runs/p5/final already exists: P5 has run. Stop." >&2; exit 3; }
[ -z "$(git status --porcelain)" ] || { echo "Commit or stash changes first (clean tree required)." >&2; exit 4; }
mkdir -p runs/p5
LOG="runs/p5/final_run.log"
{
  echo "== P5 start $(date -Iseconds) commit $(git rev-parse HEAD)"
  bash scripts/demo_check.sh || { echo "demo_check failed; P5 not started"; exit 5; }
  "$PY" -B scripts/p5_final_eval.py --suite final --release configs/release/release_v1.json
  echo "== V5 independent recomputation"
  python3 -B -S scripts/v3_independent_check.py --suite final
  echo "== P6 report"
  "$PY" -B scripts/p6_make_report.py --suite final
  sha256sum runs/p5/final/report.json runs/p5/final/per_query.json
  echo "== done $(date -Iseconds)"
} 2>&1 | tee "$LOG"
