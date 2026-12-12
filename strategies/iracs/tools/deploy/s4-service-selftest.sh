#!/usr/bin/env bash
# IR011-S4 service-account self-test (run AS the dedicated service account:  sudo -u iracs-s4 bash s4-service-selftest.sh).
# Closure audit FC-A2 and FC-A5. Outcome-free: measures the registered deployment, then checks that the service account can use runs/work and
# cannot write the code or the sealed inputs. No value file is opened.
set -euo pipefail

ROOT=/srv/iracs-s4
ACCOUNT=iracs-s4
[ "$(id -un)" = "$ACCOUNT" ] || { echo "refuses to run unless it is the service account $ACCOUNT (use sudo -u $ACCOUNT)"; exit 2; }
cd "$ROOT/code/strategies/iracs"

python3 - <<'PY'
import json, os, sys
sys.path.insert(0, "src/python")
from iracs import s4_deploy, s4_launcher as L
spec = L.production_spec()
measured = s4_deploy.measure_deployment(spec)
print(json.dumps({"deployment_measured": True, "identity_sha256": s4_deploy._sha(json.dumps(measured, sort_keys=True).encode()),
                  "layout": sorted(measured["layout"]), "inputs": {k: v.get("files") for k, v in measured["inputs"].items()}}, sort_keys=True))
PY

probe() {  # name expected command...
  local name="$1" expected="$2"; shift 2
  if "$@" >/dev/null 2>&1; then actual=ALLOWED; else actual=DENIED; fi
  [ "$actual" = "$expected" ] && echo "PASS $name ($actual)" || { echo "FAIL $name expected $expected got $actual"; exit 1; }
}
probe "service writes runs"      ALLOWED touch "$ROOT/runs/.selftest"
rm -f "$ROOT/runs/.selftest"
probe "service writes work"      ALLOWED touch "$ROOT/work/.selftest"
rm -f "$ROOT/work/.selftest"
probe "service cannot write code"   DENIED touch "$ROOT/code/.selftest"
probe "service cannot write inputs" DENIED touch "$ROOT/inputs/.selftest"
probe "service cannot write run006" DENIED touch "$ROOT/inputs/run006/.selftest"
probe "service cannot write values" DENIED touch "$ROOT/inputs/values/.selftest"
probe "service cannot write the deployment root" DENIED touch "$ROOT/.selftest"
echo "SELFTEST PASS"
