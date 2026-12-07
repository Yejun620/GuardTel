#!/usr/bin/env bash
# V3-5: reproduce P1-P3 and the calibration dry run from a clean git worktree of HEAD.
# Only the archive CSV and the model bundle are copied in; pools, truths, the gate
# and the dry-run report are regenerated and compared with the main checkout.
# Usage: bash scripts/v3_clean_clone.sh [WORKDIR]
set -euo pipefail
MAIN="$(cd "$(dirname "$0")/.." && pwd)"
PY="$MAIN/.conda-inference/bin/python"
WORK="${1:-$(mktemp -d)}"
CLONE="$WORK/clone"
LOG="$MAIN/runs/v3/clean_clone.log"
mkdir -p "$MAIN/runs/v3"
: > "$LOG"
step() { echo "== $*" | tee -a "$LOG"; }

cleanup() { git -C "$MAIN" worktree remove --force "$CLONE" >/dev/null 2>&1 || true; }
trap cleanup EXIT

step "worktree at $(git -C "$MAIN" rev-parse --short HEAD) -> $CLONE"
git -C "$MAIN" worktree add --detach "$CLONE" HEAD >>"$LOG" 2>&1
mkdir -p "$CLONE/data/processed/nf_unsw_nb15_v2" "$CLONE/runs/artifacts"
cp "$MAIN/data/processed/nf_unsw_nb15_v2/pilot_selected.csv" "$CLONE/data/processed/nf_unsw_nb15_v2/"
cp -r "$MAIN/runs/artifacts/native_nonprivate_seed42_v1" "$CLONE/runs/artifacts/"
# Worktrees do not initialise submodules. Copy the PrvTel checkout only if it is exactly
# the commit pinned by this HEAD and has no local modifications.
PINNED="$(git -C "$MAIN" ls-tree HEAD external/PrvTel | awk '{print $3}')"
ACTUAL="$(git -C "$MAIN/external/PrvTel" rev-parse HEAD)"
if [ "$PINNED" != "$ACTUAL" ] || [ -n "$(git -C "$MAIN/external/PrvTel" status --porcelain --untracked-files=no)" ]; then
  echo "PrvTel checkout ($ACTUAL) differs from pinned submodule ($PINNED)" | tee -a "$LOG"; exit 1
fi
step "PrvTel submodule $PINNED copied (pinned commit verified)"
rm -rf "$CLONE/external/PrvTel"
rsync -a --exclude .git "$MAIN/external/PrvTel/" "$CLONE/external/PrvTel/"
cd "$CLONE"

step "P1 calibration regeneration (byte compare)"
python3 -B -S scripts/p1_make_calibration.py --out "$WORK/cal" --fixed-timestamp T >>"$LOG"
cmp "$WORK/cal/queries.json" configs/evaluation/calibration_v1/queries.json
step "P1 leak audit"
python3 -B -S scripts/p1_leak_audit.py | tee -a "$LOG"
step "P1 oracle + executor parity"
"$PY" -B scripts/p1_oracle.py >>"$LOG"
step "P2 pools (rebuilt from the model bundle)"
"$PY" -B scripts/p2_build_pools.py >>"$LOG"
step "P2 signal study"
"$PY" -B scripts/p2_signal_study.py >>"$LOG"
step "P3 gate selection"
"$PY" -B scripts/p3_select_gate.py >>"$LOG"
step "P5 dry run on calibration"
"$PY" -B scripts/p5_final_eval.py --suite calibration >>"$LOG"
step "tests in clone"
"$PY" -B -m unittest discover -s tests >>"$LOG" 2>&1

step "compare with main checkout"
"$PY" -B - "$MAIN" "$CLONE" <<'EOF' | tee -a "$LOG"
import hashlib, json, sys
from pathlib import Path
main, clone = Path(sys.argv[1]), Path(sys.argv[2])
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
contract = json.loads((main / 'configs/evaluation/contract_v1.json').read_text())
pool = 'runs/pools/native_nonprivate_seed42_v1_k20_n20000.npz'
checks = {
    'truth_sha_matches_contract': sha(clone / 'runs/oracle/calibration_v1_truth.json') == contract['suites']['calibration']['truth_sha256'],
    'pool_sha_identical': sha(clone / pool) == sha(main / pool),
    'gate_v1_identical': sha(clone / 'configs/release/gate_v1.json') == sha(main / 'configs/release/gate_v1.json'),
    'signal_study_identical': json.loads((clone / 'runs/p2/signal_study.json').read_text()) == json.loads((main / 'runs/p2/signal_study.json').read_text()),
}
a = json.loads((main / 'runs/p5/calibration/report.json').read_text())
b = json.loads((clone / 'runs/p5/calibration/report.json').read_text())
for r in (a, b):
    for k in ('created_at', 'H3'):
        r.pop(k, None)
checks['dry_run_report_identical_except_time'] = a == b
checks['dry_run_per_query_identical'] = (json.loads((clone / 'runs/p5/calibration/per_query.json').read_text())
                                          == json.loads((main / 'runs/p5/calibration/per_query.json').read_text()))
print(json.dumps({'checks': checks, 'passed': all(checks.values())}, indent=1))
(main / 'runs/v3/clean_clone.json').write_text(json.dumps({'checks': checks, 'passed': all(checks.values())}, indent=2) + '\n')
sys.exit(0 if all(checks.values()) else 1)
EOF
step "done"
