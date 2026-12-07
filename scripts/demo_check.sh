#!/usr/bin/env bash
# V7: run before every rehearsal and on demo day. Prints PASS/FAIL per check; exit 1 if any FAIL.
# Usage: bash scripts/demo_check.sh
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.conda-inference/bin/python"
cd "$ROOT"
FAIL=0
pass() { printf '  PASS  %s\n' "$1"; }
fail() { printf '  FAIL  %s\n' "$1"; FAIL=1; }
warn() { printf '  WARN  %s\n' "$1"; }
check() { local name="$1"; shift; if "$@" >/tmp/gt_check.$$ 2>&1; then pass "$name"; else fail "$name"; tail -5 /tmp/gt_check.$$ | sed 's/^/        /'; fi; }

echo "GuardTel demo check — $(date '+%Y-%m-%d %H:%M %Z') — commit $(git rev-parse --short HEAD)"
check "python env + pip check"            "$PY" -m pip check
check "streamlit importable"              "$PY" -c "import streamlit"
check "release hashes (47 pinned files)"  "$PY" -B -c "import sys; sys.path.insert(0,'src'); from guardtel.final_guard import verify_release; verify_release('configs/release/release_v1.json')"
check "full test suite"                   "$PY" -B -m unittest discover -s tests
check "raw-data boundary + demo decisions" bash scripts/p4_demo_boundary.sh check
check "claims match sources (V6)"         python3 -B -S scripts/v6_claims_check.py

PORT=8599
"$PY" -c "import socket,sys; s=socket.socket(); sys.exit(s.connect_ex(('127.0.0.1',$PORT))==0)" || warn "port $PORT busy"
GT_ROOT="$ROOT" unshare --user --map-root-user --mount bash -c \
  "mount -t tmpfs tmpfs '$ROOT/data' && mount -t tmpfs tmpfs '$ROOT/runs/oracle' && cd '$ROOT' && exec '$PY' -m streamlit run app/dashboard.py --server.headless true --server.port $PORT" \
  >/tmp/gt_dash.$$ 2>&1 &
DASH=$!
ok=0
for _ in $(seq 1 40); do
  if curl -fs "http://localhost:$PORT/_stcore/health" >/dev/null 2>&1; then ok=1; break; fi
  sleep 0.5
done
kill "$DASH" 2>/dev/null; wait "$DASH" 2>/dev/null
[ "$ok" = 1 ] && pass "dashboard starts with raw data hidden (port $PORT)" || { fail "dashboard start"; tail -5 /tmp/gt_dash.$$; }

if [ -f runs/p5/final/report.json ]; then
  pass "final results exist (runs/p5/final)"
  [ -f docs/reports/40_FINAL_RESULTS.md ] && pass "final results report" || fail "docs/reports/40_FINAL_RESULTS.md missing (run p6_make_report.py --suite final)"
else
  warn "final suite not evaluated yet (P5 on 2026-11-22); evaluator view shows the calibration dry run"
fi
[ -d docs/demo_fallback ] && pass "offline fallback assets (docs/demo_fallback)" || warn "docs/demo_fallback missing (create in P7: screen recording + static figures)"
rm -f /tmp/gt_check.$$ /tmp/gt_dash.$$
[ "$FAIL" = 0 ] && echo "RESULT: PASS" || echo "RESULT: FAIL"
exit "$FAIL"
