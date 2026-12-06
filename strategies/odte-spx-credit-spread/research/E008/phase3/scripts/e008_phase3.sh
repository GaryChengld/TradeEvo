#!/usr/bin/env bash
# E008 Phase 3 driver. Usage: e008_phase3.sh run | score
#   run:   verify bindings, record the reach decision, reuse the verified Phase 2 records, execute the remaining
#          seeds (create-only, verified resume), full check.
#   score: the single formal scoring, only after a PASS check.
set -euo pipefail
SCR="C:/Users/Gary/AppData/Local/Temp/claude/d95134acef11d317/3725793c-cf47-4af4-bcaf-ed79a19697e2/scratchpad"
CLONE="$SCR/e008-clone"
E="C:/Workspaces/sharedData/ODTE-SPX/backtest-results/E008"
O2="$E/phase2"
O="$E/phase3"
DATA="C:/Workspaces/sharedData/ODTE-SPX"
JAVA="C:/Program Files/Java/jdk-25.0.4.1/bin/java.exe"
JAR="$CLONE/tradeevo-app/target/tradeevo.jar"
DRV="$CLONE/scripts/e008-add-information-value.py"
E008="$CLONE/strategies/odte-spx-credit-spread/experiments/E008"
FROM=2026-04-01
TO=2026-11-24
CELLS="a1.0-b1.0 a0.6-b0.6 a0.6-b1.0 a1.0-b0.6"
REUSE="A B C0000 C0001 C0002 C0003 C0004 D0000 D0001 D0002 D0003 D0004"
COMMIT=044701f119329e01e53ffa192a4980972b69247b
JAR_SHA=9706f7d2e422a8a0e042cb4504f8c408e17525bc3006a886586a9680f876e056
DESIGN_SHA=fefc25e4d0fa790b6e419eb129974f446437118499eb0bdfc8961ebdd4c6c1d5
MSHA=585206a66138d7181b7554e5993f473702b2460149fede068c1178971490d6a4
now() { date +%s%3N; }
log() { echo "[$(date -u +%H:%M:%S)] $*" | tee -a "$O/phase3.log"; }
py() { python -B "$DRV" "$@"; }
jrun() { (cd "$CLONE" && "$JAVA" -jar "$JAR" "$@"); }
sha() { sha256sum "$1" | cut -d' ' -f1; }
must() { [ "$2" = "$3" ] || { log "BINDING MISMATCH $1: $2 != $3"; exit 3; }; }

if [ "$1" = "run" ]; then
  mkdir -p "$O"
  [ -z "$(ls -A "$O")" ] || { echo "output directory not empty: $O"; exit 2; }
  log "phase 3 run: bindings"
  must commit "$(git -C "$CLONE" rev-parse HEAD)" "$COMMIT"
  must clean "$(git -C "$CLONE" status --porcelain | wc -l)" "0"
  must jar "$(sha "$JAR")" "$JAR_SHA"
  must design "$(sha "$CLONE/strategies/odte-spx-credit-spread/experiments/E008-add-information-value.md")" "$DESIGN_SHA"
  must provenance.json "$(sha "$O2/provenance.json")" d4c668999ddcc00aff5e4234742f5a39eb1add9f22033577092e19b0f5d7c331
  must manifest.json "$(sha "$O2/manifest.json")" "$MSHA"
  must coverage-full.json "$(sha "$O2/coverage-full.json")" 3dfa234dacdbd3f622e5852aeefb1222794d1c5165837c853fbd3da89b9f6e7d
  must coverage-summary.json "$(sha "$O2/coverage-summary.json")" 6529babd65dd8e60df6672ce8695a908a533a8585ef9f97c2cdc631c81e55fec
  must check.json "$(sha "$O2/check.json")" ff1d84511f288f7f317001ba2d0d975f0c231e9f2ad7eea0f489cc70d12cd270
  must storage-phase2.json "$(sha "$E/storage-phase2.json")" e178cb2c6915e0cf75d4b556d73c700b7d0f2b8c3f86b1f143f650fe9d3d1f8c
  py storage --verify "$E/storage-phase2.json" --root "$O2" | tee -a "$O/phase3.log"
  # raw data, pinned runs, configs and scripts verified again by SHA-256 before anything is parsed
  python -B "$SCR/e008_provenance.py" "$CLONE" "$O/provenance.json" | tee -a "$O/phase3.log"
  # the reach decision, fixed before any economic result is read
  python -B "$SCR/e008_reach.py" "$O/reach-decision.json" | tee -a "$O/phase3.log"
  for c in $CELLS; do
    mkdir -p "$O/batch/$c"
    for sid in $REUSE; do
      src="$O2/batch/$c/$sid.json.gz"; dst="$O/batch/$c/$sid.json.gz"
      [ ! -e "$dst" ] || { log "exists $dst"; exit 2; }
      cp "$src" "$dst"
      must "reuse $c $sid" "$(sha "$dst")" "$(sha "$src")"
    done
    log "reuse $c: 12 Phase 2 records copied byte-identical"
  done
  for c in $CELLS; do
    for sel in "A:A" "B:B" "C:all" "D:all"; do
      arm=${sel%%:*}; seeds=${sel#*:}
      log "batch $c arm $arm"
      t0=$(now)
      jrun e008-batch --config "$E008/research-$c.json" --manifest "$O2/manifest.json" --manifest-sha256 "$MSHA" \
           --arm $arm --seeds "$seeds" --from $FROM --to $TO --data-dir "$DATA" --out "$O/batch/$c" \
           > "$O/batch-$c-$arm.log" 2>&1
      t1=$(now)
      log "batch $c arm $arm ms $(( t1 - t0 ))ms: $(tail -1 "$O/batch-$c-$arm.log")"
    done
  done
  log "check (full)"
  args=(); for c in $CELLS; do args+=(--batch "$c=$O/batch/$c"); done
  t0=$(now)
  py check --coverage "$O2/coverage-full.json" --manifest "$O2/manifest.json" --manifest-sha256 "$MSHA" \
     --out "$O/check-full.json" "${args[@]}" | cut -c1-400 | tee -a "$O/phase3.log"
  t1=$(now)
  log "check ms $(( t1 - t0 ))ms"
  python -B -c "import json,sys; c=json.load(open(sys.argv[1])); print(c['status'], c['complete'], len(c['missing'])); sys.exit(0 if c['status']=='PASS' else 3)" "$O/check-full.json" | tee -a "$O/phase3.log"
  log "phase 3 run done"
  exit 0
fi

if [ "$1" = "score" ]; then
  python -B -c "import json,sys; c=json.load(open(sys.argv[1])); sys.exit(0 if c['status']=='PASS' and c['complete'] else 3)" "$O/check-full.json"
  [ ! -e "$O/score-full.json" ] || { log "score exists"; exit 2; }
  log "score (single formal scoring)"
  args=(); for c in $CELLS; do args+=(--batch "$c=$O/batch/$c" --config "$c=$E008/research-$c.json"); done
  t0=$(now)
  py score --coverage "$O2/coverage-full.json" --check "$O/check-full.json" --manifest "$O2/manifest.json" \
     --manifest-sha256 "$MSHA" --reach "$O/reach-decision.json" --out "$O/score-full.json" \
     --summary-out "$O/score-summary.json" "${args[@]}" | cut -c1-400 | tee -a "$O/phase3.log"
  t1=$(now)
  log "score ms $(( t1 - t0 ))ms"
  exit 0
fi
echo "usage: $0 run|score"; exit 2
