#!/usr/bin/env bash
# P4-5: start the GuardTel serving dashboard (or CLI) in a private mount namespace where the
# raw archive (data/), the oracle outputs (runs/oracle/) and the demo truths are hidden.
# Usage: bash scripts/p4_demo_boundary.sh [dashboard|cli "<query>"|check]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.conda-inference/bin/python"
MODE="${1:-dashboard}"; shift || true
export GT_ROOT="$ROOT" GT_PY="$PY" GT_MODE="$MODE" GT_ARG="${1:-}"
exec unshare --user --map-root-user --mount bash -c '
  set -e
  mount -t tmpfs tmpfs "$GT_ROOT/data"
  mount -t tmpfs tmpfs "$GT_ROOT/runs/oracle"
  [ -d "$GT_ROOT/runs/p4" ] && mount -t tmpfs tmpfs "$GT_ROOT/runs/p4"
  cd "$GT_ROOT"
  case "$GT_MODE" in
    dashboard) exec "$GT_PY" -m streamlit run app/dashboard.py --server.headless true ;;
    cli)       exec "$GT_PY" -B -m app.cli ask "$GT_ARG" ;;
    check)     exec "$GT_PY" -B -c "
import json, os, sys
sys.path.insert(0, os.getcwd())
from app.service import GuardTelService
from app.decision_log import DecisionLog
visible = sorted(os.listdir(\"data\"))
try:
    open(\"data/processed/nf_unsw_nb15_v2/pilot_selected.csv\"); readable = True
except OSError:
    readable = False
svc = GuardTelService(log=None, source=\"test\")
demo = json.load(open(\"app/demo_queries.json\"))[\"queries\"]
got = {d[\"key\"]: svc.ask(d[\"query\"], log=False)[\"decision\"] for d in demo}
ok = (not visible and not readable and got == {d[\"key\"]: d[\"expected_decision\"] for d in demo})
print(json.dumps({\"data_visible\": visible, \"raw_readable\": readable, \"demo_decisions\": got, \"passed\": ok}))
sys.exit(0 if ok else 1)" ;;
    *) echo "unknown mode $GT_MODE" >&2; exit 2 ;;
  esac
'
