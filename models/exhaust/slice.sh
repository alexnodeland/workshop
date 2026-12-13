#!/usr/bin/env bash
# Time and grams for the window vent (or a coupon), and a Bambu Studio project to open and print.
#   ./slice.sh                        # the vent, on its roof
#   PART=coupon-cuff ./slice.sh       # the cuff alone
#   PART=coupon-slot ./slice.sh       # a slice of the slot: the heel, the chute, the feet and the grate, before the vent
# Build the STL first (build.py). 0.24 mm layers (LAYER=0.20 for finer): the roof is 3 of them and the heel 2
# (build.py's SKIN and HEEL_T), and 45-degree faces print clean at 0.24 in PETG. PETG: it sits in sun and warm
# exhaust. Its walls are 0.84 mm, so five wall loops make them all perimeters. No brim: the roof puts 400 cm2 on the
# plate.
# No supports: build.py's checks keep every face at 45 degrees or steeper but level ceilings 5.9 mm wide at most (the
# heel's flats, the strip inside the hopper's point) and the bead's taper. bridge_angle=180 lays every bridge along
# x, which is across each of them. Bridges go at 30 mm/s with the part fan at 100 % (PETG Basic's own: 50 mm/s, 50 %).
# Arc fitting stays off: slice_check.py reads straight moves only.
# slice_check.py reads every part's G-code back: nothing may be laid over air for more than 8 mm, bridges included.
# For the vent it slices once more with supports on in critical regions only: they may touch nothing but the places
# build.py names (SUPPORT_CHECK=0 skips that slice). Ordinary supports prove nothing here: they prop every ceiling
# from the roof whatever bridge_no_support says.
# COLOUR picks the AMS slot: the project's colour nearest the loaded spool's.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOLS="$HERE/../../plugins/workshop/scripts" # the plugin's preset flattener and project fixer
BS=/Applications/BambuStudio.app/Contents/MacOS/BambuStudio
PART="${PART:-window-vent}"
COLOUR="${COLOUR:-#EEEEEE}"
MACHINE="Bambu Lab X2D 0.4 nozzle"
LAYER="${LAYER:-0.24}"
PROCESS="${LAYER}mm Standard @BBL X2D"
FILAMENT="Bambu PETG Basic @BBL X2D 0.4 nozzle"
P="$HERE/out/presets"
STL="$HERE/out/$PART.stl"
[ -f "$STL" ] || {
  echo "no $STL: run build.py first" >&2
  exit 1
}

flatten() { # flatten <dir> [--set ...]
  local dir="$1"
  shift
  python3 -I "$TOOLS/bambu_presets.py" --machine "$MACHINE" --process "$PROCESS" --filament "$FILAMENT" \
    --out "$P/$dir" "$@" >/dev/null
}
flatten stock
tuned() { # tuned <dir> [--set ...]
  local dir="$1"
  shift
  flatten "$dir" \
    --set process.curr_bed_type="Textured PEI Plate" \
    --set process.wall_loops=5 \
    --set process.brim_type=no_brim \
    --set process.enable_support=0 \
    --set process.bridge_angle=180 \
    --set process.enable_arc_fitting=0 \
    --set 'process.bridge_speed=["30","30","30","30","30","30"]' \
    --set 'filament.overhang_fan_speed=["100"]' \
    --set filament.filament_colour="$COLOUR" "$@"
}
tuned tuned

slice() { # slice <preset dir> <out dir>: prints "name plate N  h  g", leaves the 3MF and result.json
  local pre="$P/$1" dir="$2"
  rm -rf "$dir"
  mkdir -p "$dir"
  (cd "$dir" && "$BS" --debug 1 --slice 0 \
    --load-settings "$pre/machine.json;$pre/process.json" --load-filaments "$pre/filament.json" \
    --outputdir "$dir" --arrange 1 --export-3mf "$PART.3mf" "$STL" >log.txt 2>&1) || true
  python3 -I - "$dir/result.json" "$PART" <<'PY'
import json, os, sys
path, name = sys.argv[1], sys.argv[2]
if not os.path.exists(path):
    sys.exit("%s: no result.json; see %s" % (name, os.path.join(os.path.dirname(path), "log.txt")))
r = json.load(open(path))
if r["return_code"] != 0:
    sys.exit("%s: %s" % (name, r["error_string"]))
for p in r["sliced_plates"]:
    g = sum(f["total_used_g"] for f in p["filaments"])
    print("%-16s plate %d  %5.2f h  %6.1f g" % (name, p["id"], p["total_predication"] / 3600, g))
PY
}

DIR="$HERE/out/slice/$PART"
slice tuned "$DIR"
# Every part's G-code is read back, the coupons' too: both floors coupons that strung were sliced unchecked.
if [ "$PART" = window-vent ] && [ "${SUPPORT_CHECK:-1}" = 1 ]; then
  tuned critical --set process.enable_support=1 --set process.support_type="tree(auto)" \
    --set process.support_critical_regions_only=1 --set process.support_on_build_plate_only=0
  slice critical "$DIR-critical" >/dev/null
  python3 -I "$HERE/slice_check.py" "$HERE/out/report.json" "$PART" "$DIR" "$DIR-critical"
else
  python3 -I "$HERE/slice_check.py" "$HERE/out/report.json" "$PART" "$DIR"
fi
T="$DIR/$PART.3mf"
[ -f "$T" ] || {
  echo "$PART: no 3MF written" >&2
  exit 1
}
# Keep the tuned settings when Bambu Studio opens the project (keep-project-settings).
python3 -I "$TOOLS/project_presets.py" "$T" \
  --print "$P/stock/process.json" "$P/tuned/process.json" \
  --filament "$P/stock/filament.json" "$P/tuned/filament.json" \
  --print-name "Exhaust ${LAYER}mm (Textured PEI)" \
  --filament-name "Exhaust PETG Basic" >/dev/null
cp "$T" "$HERE/out/$PART.3mf"
echo "project: out/$PART.3mf"
