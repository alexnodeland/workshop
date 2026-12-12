#!/usr/bin/env bash
# Time and grams for the window vent (or its cuff coupon), and a Bambu Studio project to open and print.
#   ./slice.sh                        # the vent, lying on the slot's left end
#   PART=coupon-cuff ./slice.sh       # the cuff alone
# Build the STL first (build.py). 0.24 mm layers (LAYER=0.20 for finer): a vent needs no finish. PETG: it sits in
# sun and warm exhaust. Its walls are 0.84 mm, so five wall loops make them all perimeters; a 5 mm brim holds the
# slot's end and the cuff's rim, where it touches the plate, under a 250 mm tall part.
# Tree supports from the bed only: the cuff's square end leans 45 degrees with its rim on the bed, and its outer rim
# rises from the bed too flat to hold itself (build.py's ridge check names it). Two more slices check that: one with
# supports allowed everywhere must add nothing (nothing else hangs), one with none says what the support costs
# (SUPPORT_CHECK=0 skips both).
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
tuned() { # tuned <dir> <enable_support> <on build plate only>
  flatten "$1" \
    --set process.curr_bed_type="Textured PEI Plate" \
    --set process.wall_loops=5 \
    --set process.brim_type=outer_only \
    --set process.brim_width=5 \
    --set process.enable_support="$2" \
    --set process.support_type="tree(auto)" \
    --set process.support_threshold_angle=40 \
    --set process.support_on_build_plate_only="$3" \
    --set filament.filament_colour="$COLOUR"
}
tuned tuned 1 1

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
if [ "${SUPPORT_CHECK:-1}" = 1 ]; then
  tuned anywhere 1 0
  tuned none 0 0
  slice anywhere "$DIR-anywhere" >/dev/null
  slice none "$DIR-none" >/dev/null
  python3 -I - "$DIR/result.json" "$DIR-anywhere/result.json" "$DIR-none/result.json" <<'PY'
import json, sys
g = [sum(f["total_used_g"] for p in json.load(open(f))["sliced_plates"] for f in p["filaments"]) for f in sys.argv[1:]]
print("support from the bed: %.2f g; allowed anywhere it adds %+.2f g more (must be 0)" % (g[0] - g[2], g[1] - g[0]))
sys.exit(0 if abs(g[1] - g[0]) < 0.05 else 1)
PY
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
