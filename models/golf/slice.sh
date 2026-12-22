#!/usr/bin/env bash
# Time and grams for a plate, and a Bambu Studio project to open and print. Build first (build.py).
#   ./slice.sh                  # the coupons: the head with its mark at three sizes, the case's hinges and click, and
#                               # one tee of each length to try on the range
#   PLATE=tees ./slice.sh       # EACH tees of every length (default 10: a full plate, 3.4 h)
#   PLATE=case ./slice.sh       # the case's base and lid
#   PLATE=set ./slice.sh        # the case and EACH tees of every length on one plate (default 5: the plate's fill;
#                               # EACH=3 is just the set the case holds)
# MARK=<file> slices the parts built with that mark (out/<its id>/), as build.py does.
# ABS by default, on the auxiliary nozzle, which the X2D's AMS HT feeds: tough, and it gives a little on a mishit
# where PLA would snap. MATERIAL=PETG puts it on the main nozzle. COLOUR picks the AMS slot: the project's colour
# nearest the loaded spool's (black by default). 0.16 mm layers for the tees' rounded fronts (LAYER=0.12 finer).
# The parts lie where plate.py puts them (--arrange 0), all at x >= 20.5 mm on the auxiliary nozzle, which can't
# reach nearer the plate's left edge. A 3 mm brim holds the long thin tees' ends down: ABS lifts at its corners.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOLS="$HERE/../../plugins/workshop/scripts" # the plugin's preset flattener and project fixer
BS=/Applications/BambuStudio.app/Contents/MacOS/BambuStudio
PLATE="${PLATE:-coupons}"
EACH="${EACH:-}"
MATERIAL="${MATERIAL:-ABS}"
COLOUR="${COLOUR:-#000000}"
LAYER="${LAYER:-0.16}"
MACHINE="Bambu Lab X2D 0.4 nozzle"
PROCESS="${LAYER}mm Standard @BBL X2D"
case "$MATERIAL" in
  ABS) FILAMENT="Bambu ABS @BBL X2D 0.4 nozzle" EXTRUDER=2 X_MIN=20.5 ;;
  PETG) FILAMENT="Bambu PETG Basic @BBL X2D 0.4 nozzle" EXTRUDER=1 X_MIN=0 ;;
  *)
    echo "MATERIAL is ABS or PETG" >&2
    exit 1
    ;;
esac
OUT="$HERE/out"
if [ -n "${MARK:-}" ]; then
  OUT="$HERE/out/$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["id"])' "$MARK")"
fi
case "$PLATE" in
  coupons) PARTS=(coupon-head-8 coupon-head-8.5 coupon-head-9 coupon-case-base coupon-case-lid tee-54 tee-70 tee-83) ;;
  tees) PARTS=("tee-54:${EACH:-10}" "tee-70:${EACH:-10}" "tee-83:${EACH:-10}") ;;
  case) PARTS=(case-base case-lid) ;;
  set) PARTS=(case-base case-lid "tee-54:${EACH:-5}" "tee-70:${EACH:-5}" "tee-83:${EACH:-5}") ;;
  *)
    echo "PLATE is coupons, tees, case or set" >&2
    exit 1
    ;;
esac
NAME="golf-$PLATE"
# tees and coupons nearly solid (they take a club's hit); the case on its own as it comes. A plate has one process,
# so the set's case prints like its tees: its walls are mostly perimeters anyway
WALLS=4 INFILL=40%
[ "$PLATE" = case ] && WALLS=3 INFILL=15%

P="$OUT/presets"
flatten() { # flatten <dir> [--set ...]
  python3 -I "$TOOLS/bambu_presets.py" --machine "$MACHINE" --process "$PROCESS" --filament "$FILAMENT" \
    --out "$P/$1" "${@:2}" >/dev/null
}
flatten stock
flatten tuned \
  --set process.curr_bed_type="Textured PEI Plate" \
  --set process.brim_type=outer_only \
  --set process.brim_width=3 \
  --set process.wall_loops="$WALLS" \
  --set process.sparse_infill_density="$INFILL" \
  --set process.filament_map_mode=Manual \
  --set "process.filament_map=[$EXTRUDER]" \
  --set filament.filament_colour="$COLOUR"

LAY="$OUT/slice/$NAME/parts"
DIR="$OUT/slice/$NAME"
rm -rf "$DIR"
specs=()
for p in "${PARTS[@]}"; do
  f="${p%%:*}"
  n=1
  [ "$f" != "$p" ] && n="${p##*:}"
  [ -f "$OUT/$f.stl" ] || {
    echo "no $OUT/$f.stl: run build.py first" >&2
    exit 1
  }
  specs+=("$OUT/$f.stl:$n")
done
python3 -I "$HERE/plate.py" "$LAY" --x-min "$X_MIN" --edge 6 --gap 6 "${specs[@]}" >/dev/null
stls=()
for f in "$LAY"/*.stl; do stls+=("$f"); done
pre="$P/tuned"
(cd "$DIR" && "$BS" --debug 1 --slice 0 --arrange 0 --orient 0 \
  --load-settings "$pre/machine.json;$pre/process.json" --load-filaments "$pre/filament.json" \
  --outputdir "$DIR" --export-3mf "$NAME.3mf" "${stls[@]}" >log.txt 2>&1) || true
python3 -I - "$DIR/result.json" "$NAME" "${#stls[@]}" <<'PY'
import json, os, sys
path, name, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
if not os.path.exists(path):
    sys.exit("%s: no result.json; see %s" % (name, os.path.join(os.path.dirname(path), "log.txt")))
r = json.load(open(path))
if r["return_code"] != 0:
    sys.exit("%s: %s" % (name, r["error_string"]))
plates = r["sliced_plates"]
if len(plates) != 1:
    sys.exit("%s: %d plates, not one" % (name, len(plates)))
p = plates[0]
g = sum(f["total_used_g"] for f in p["filaments"])
print("%-14s %2d parts  %5.2f h  %6.1f g  %s" % (name, n, p["total_predication"] / 3600, g,
                                                p.get("warning_message", "")))
PY
T="$DIR/$NAME.3mf"
[ -f "$T" ] || {
  echo "$NAME: no 3MF written" >&2
  exit 1
}
# Keep the tuned settings when Bambu Studio opens the project (keep-project-settings).
python3 -I "$TOOLS/project_presets.py" "$T" \
  --print "$P/stock/process.json" "$P/tuned/process.json" \
  --filament "$P/stock/filament.json" "$P/tuned/filament.json" \
  --print-name "Golf ${LAYER}mm (Textured PEI)" \
  --filament-name "Golf $MATERIAL" >/dev/null
cp "$T" "$OUT/$NAME.3mf"
echo "project: ${OUT#"$HERE"/}/$NAME.3mf"
