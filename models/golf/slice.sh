#!/usr/bin/env bash
# Time and grams for a plate, and a Bambu Studio project to open and print. Build first (build.py).
#   ./slice.sh                  # the coupons: the head with its mark at three sizes, the case's hinges and click, and
#                               # one tee of each length to try on the range
#   PLATE=tees ./slice.sh       # EACH tees of every length (default 7: a full plate, 2.5 h)
#   PLATE=case ./slice.sh       # the case's base and lid
#   PLATE=set ./slice.sh        # the case and EACH tees of every length on one plate (default 4: the plate's fill;
#                               # EACH=3 is just the set the case holds)
# MARK=<file> slices the parts built with that mark or set (out/<its id>/), as build.py does. A set's tees take its
# marks in turn: tee-54:5:1 is five 54 mm tees, the marks dealt from the second, so each plate mixes them evenly.
# ABS by default (MATERIAL=PETG): tough, and it gives a little on a mishit where PLA would snap. It prints from the
# nozzle your ABS feeds: the main one by default, NOZZLE=aux for the auxiliary one. COLOUR picks the AMS slot: the
# project's colour nearest the loaded spool's (black by default). 0.16 mm layers for the tees' rounded fronts.
# FINE=1 for sharper marks: Bambu's 0.12 mm High Quality process (LAYER=0.08 finer still), whose outer walls run at
# 60 mm/s, not 200; the top surface at 100 mm/s; and Arachne walls, which draw the narrow lands between a mark's
# strokes as walls of varying width, where the classic generator fills them with zigzag gap fill. The good-luck set's
# 福 and 順 came out muddled at 0.16 mm (2026-12-25). The X2D's 0.4 nozzle has no Standard process finer than 0.16 mm,
# so LAYER alone stays 0.16. The parts lie where plate.py puts them (--arrange 0); on the auxiliary nozzle all at
# x >= 20.5 mm, as it can't reach nearer the plate's left edge, and in the middle of the plate. A 5 mm brim holds the
# long thin tees' ends down, as ABS lifts at its corners, and each part keeps its own (12 mm apart, 7 mm from the
# edge): the coupons, packed 6 mm apart into the plate's front left corner with 3 mm brims, lifted (2026-12-23).
# HOTEND=0.2 slices for a 0.2 mm nozzle where the ABS feeds: lines 0.22 mm wide, not 0.42, so a mark's 0.5 mm grooves
# and the 0.54 mm lands between 福's and 順's strokes are two lines and more, not one. Bambu's 0.10 mm Standard process
# for it (FINE=1: its 0.08 mm High Quality), with FINE's Arachne walls and top surface. Twice the walls, so they stay
# as thick as the 0.4 nozzle's four: the tees take a club's hit.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOLS="$HERE/../../plugins/workshop/scripts" # the plugin's preset flattener and project fixer
BS=/Applications/BambuStudio.app/Contents/MacOS/BambuStudio
PLATE="${PLATE:-coupons}"
EACH="${EACH:-}"
MATERIAL="${MATERIAL:-ABS}"
NOZZLE="${NOZZLE:-main}"
COLOUR="${COLOUR:-#000000}"
FINE="${FINE:-}"
HOTEND="${HOTEND:-0.4}"
MACHINE="Bambu Lab X2D $HOTEND nozzle"
FINER=() # FINE's settings over the High Quality process's own
case "$HOTEND" in
  0.4)
    if [ -n "$FINE" ]; then
      LAYER="${LAYER:-0.12}"
      PROCESS="${LAYER}mm High Quality @BBL X2D"
      FINER=(--set process.wall_generator=arachne --set process.top_surface_speed=100 --set process.gap_infill_speed=50)
    else
      LAYER="${LAYER:-0.16}"
      PROCESS="${LAYER}mm Standard @BBL X2D"
    fi
    ;;
  0.2)
    if [ -n "$FINE" ]; then
      LAYER="${LAYER:-0.08}"
      PROCESS="${LAYER}mm High Quality @BBL X2D 0.2 nozzle"
    else
      LAYER="${LAYER:-0.10}"
      PROCESS="${LAYER}mm Standard @BBL X2D 0.2 nozzle"
    fi
    FINER=(--set process.wall_generator=arachne --set process.top_surface_speed=100)
    ;;
  *)
    echo "HOTEND is 0.4 or 0.2" >&2
    exit 1
    ;;
esac
case "$MATERIAL" in
  ABS) FILAMENT="Bambu ABS @BBL X2D $HOTEND nozzle" ;;
  PETG) FILAMENT="Bambu PETG Basic @BBL X2D $HOTEND nozzle" ;;
  *)
    echo "MATERIAL is ABS or PETG" >&2
    exit 1
    ;;
esac
case "$NOZZLE" in
  main) EXTRUDER=1 X_MIN=0 ;;
  aux) EXTRUDER=2 X_MIN=20.5 ;; # the X2D's auxiliary nozzle can't reach the plate's left 20.5 mm
  *)
    echo "NOZZLE is main or aux" >&2
    exit 1
    ;;
esac
OUT="$HERE/out"
if [ -n "${MARK:-}" ]; then
  OUT="$HERE/out/$(python3 -I -c 'import json, sys; print(json.load(open(sys.argv[1]))["id"])' "$MARK")"
fi
case "$PLATE" in
  coupons) PARTS=("coupon-head-*" coupon-case-base coupon-case-lid tee-54:1:0 tee-70:1:1 tee-83:1:2) ;;
  tees) PARTS=("tee-54:${EACH:-7}:0" "tee-70:${EACH:-7}:1" "tee-83:${EACH:-7}:2") ;;
  case) PARTS=(case-base case-lid) ;;
  set) PARTS=(case-base case-lid "tee-54:${EACH:-4}:0" "tee-70:${EACH:-4}:1" "tee-83:${EACH:-4}:2") ;;
  *)
    echo "PLATE is coupons, tees, case or set" >&2
    exit 1
    ;;
esac
NAME="golf-$PLATE${FINE:+-fine}"
NOZ_NAME=""
if [ "$HOTEND" != 0.4 ]; then
  NAME="$NAME-$HOTEND"
  NOZ_NAME=" $HOTEND nozzle"
fi
# tees and coupons nearly solid (they take a club's hit); the case on its own as it comes. A plate has one process,
# so the set's case prints like its tees: its walls are mostly perimeters anyway
WALLS=4 INFILL=40%
BRIM=5
[ "$PLATE" = case ] && WALLS=3 INFILL=15%
[ "$HOTEND" = 0.2 ] && WALLS=$((2 * WALLS)) # 0.22 mm lines: as thick as the 0.4 nozzle's walls

P="$OUT/presets"
flatten() { # flatten <dir> [--set ...]
  python3 -I "$TOOLS/bambu_presets.py" --machine "$MACHINE" --process "$PROCESS" --filament "$FILAMENT" \
    --out "$P/$1" "${@:2}" >/dev/null
}
flatten stock
flatten tuned \
  --set process.curr_bed_type="Textured PEI Plate" \
  --set process.brim_type=outer_only \
  --set process.brim_width="$BRIM" \
  --set process.wall_loops="$WALLS" \
  --set process.sparse_infill_density="$INFILL" \
  --set process.filament_map_mode=Manual \
  --set "process.filament_map=[$EXTRUDER]" \
  --set filament.filament_colour="$COLOUR" \
  ${FINER[@]+"${FINER[@]}"} # bash 3.2 (macOS) calls an empty array unbound under set -u

LAY="$OUT/slice/$NAME/parts"
DIR="$OUT/slice/$NAME"
rm -rf "$DIR"
# name[:count[:first]] -> path:count. A name the build made is itself; otherwise the build's parts named name-<mark>
# (a set's), in the build's order, dealt count times from the first-th; a pattern (coupon-head-*) is count of each.
resolved="$(
  python3 -I - "$OUT" "${PARTS[@]}" <<'PY'
import fnmatch, json, os, sys
out, parts = sys.argv[1], json.load(open(os.path.join(sys.argv[1], "report.json")))["parts"]
for spec in sys.argv[2:]:
    name, n, first = (spec.split(":") + ["1", "0"])[:3]
    if os.path.exists(os.path.join(out, name + ".stl")):
        found = [name]
    elif "*" in name:
        found = [k for k in parts if fnmatch.fnmatch(k, name)]
    else:
        found = [k for k in parts if k.startswith(name + "-")]
    if not found:
        sys.exit("no %s in %s: run build.py first" % (name, out))
    counts = [int(n) if "*" in name else 0] * len(found)
    for i in range(0 if "*" in name else int(n)):
        counts[(int(first) + i) % len(found)] += 1
    for k, c in zip(found, counts):
        if c:
            print("%s:%d" % (os.path.join(out, k + ".stl"), c))
PY
)"
specs=()
while IFS= read -r line; do specs+=("$line"); done <<<"$resolved"
python3 -I "$HERE/plate.py" "$LAY" --x-min "$X_MIN" --edge $((BRIM + 2)) --gap $((2 * BRIM + 2)) "${specs[@]}" >/dev/null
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
  --print-name "Golf ${LAYER}mm${FINE:+ fine}$NOZ_NAME (Textured PEI)" \
  --filament-name "Golf $MATERIAL" >/dev/null
# The plate keeps its own filament map, which the CLI leaves on "Auto For Flush": pin it to the same nozzle, so
# the app can't move the filament to the other one when it slices again.
python3 -I - "$T" "$EXTRUDER" <<'PY'
import os, re, sys, zipfile
path, ext = sys.argv[1], sys.argv[2]
tmp = path + ".tmp"
with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
    for i in zin.infolist():
        data = zin.read(i.filename)
        if i.filename == "Metadata/model_settings.config":
            t = data.decode()
            t = re.sub(r'(key="filament_map_mode" value=")[^"]*"', r'\g<1>Manual"', t)
            t = re.sub(r'(key="filament_maps" value=")([^"]*)"', lambda m: m.group(1) + " ".join(ext for _ in m.group(2).split()) + '"', t)
            data = t.encode()
        zout.writestr(i, data)
os.replace(tmp, path)
PY
cp "$T" "$OUT/$NAME.3mf"
echo "project: ${OUT#"$HERE"/}/$NAME.3mf"
