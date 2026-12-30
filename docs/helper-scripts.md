# Helper scripts

The plugin carries eight Python scripts the skills run, in
[`plugins/workshop/scripts/`](../plugins/workshop/scripts/). Six use the standard library, and run with
`python3 -I`, which keeps out the working directory, `PYTHON*` environment variables and your user site-packages; two
of `measure_model.py`'s outputs need matplotlib or Pillow, and `label_parts.py`'s cut needs manifold3d, which uv
fetches for the run. `quick_render.py` and `prep_scan.py` run inside Blender. Inside Claude Code the skills call them
as `"${CLAUDE_PLUGIN_ROOT}/scripts/<name>.py"`. The `maker-project` skill copies the two preset scripts and
`label_parts.py` into each project, so its `slice.sh` runs without the plugin.

| Script | What it does | Used by |
|---|---|---|
| [`bambu_presets.py`](#bambu_presetspy) | Flattens Bambu Studio's system presets into complete files for its command-line slicer | `bambu-cli-slicing`, `keep-project-settings`, `materials-and-plates`, `fix-a-print`, `maker-project`, `doctor` |
| [`project_presets.py`](#project_presetspy) | Makes a 3MF exported by the command-line slicer keep its tuned settings in the app | `keep-project-settings`, `fix-a-print`, `maker-project` |
| [`bambu_studio_mcp_update.py`](#bambu_studio_mcp_updatepy) | Tells whether the `bambu-studio` server is behind the newest release, and restarts it onto it | `doctor` |
| [`measure_model.py`](#measure_modelpy) | Reads someone else's 3MF (title, designer, licence, description), takes its parts out as STLs, and measures them: height maps, pockets, sections | `remix-a-model` |
| [`quick_render.py`](#quick_renderpy) | Quick grey Blender renders of STLs: iso, top, underside, close-ups | `remix-a-model`, `print-a-museum-scan` |
| [`prep_scan.py`](#prep_scanpy) | Turns a downloaded 3D scan into a printable STL in Blender: one closed solid at a chosen height, a flat base, a report | `print-a-museum-scan` |
| [`inventory.py`](#inventorypy) | Checks the inventory's files, looks things up, says whether a job prints from one spool on hand, checks a project's needs, keeps the shopping list | `inventory`, `shopping-list`, `projects-from-stock`, `print-a-plate`, `doctor` |
| [`label_parts.py`](#label_partspy) | Debosses each test copy's label into the side facing up, clear of holes; checks a 3MF for test copies without one; the label check's hook | `fits-and-tolerances`, `maker-project`, `bambu-cli-slicing`, `print-a-plate` |

The same folder holds the four servers' launchers, `run-*.sh`, and `mcp-supervisor.mjs`, which runs the `bambu-studio`
server so that it can be restarted in place; [Servers](servers.md) describes them.

## `bambu_presets.py`

Bambu Studio's command-line slicer takes presets as complete JSON files. The app keeps its system presets in pieces:
each names the preset it `inherits` from, and many `include` templates (the start G-code, per-variant filament
arrays). This script resolves a preset the way the app does: the inherited preset first, then each included template
over it, then the preset's own keys over both.

Giving the slicer the unflattened files doesn't fail: it exits 0 and slices on the wrong settings. Flattening without
the `include` templates slices with a generic start G-code, and the time comes out short.

```sh
P=plugins/workshop/scripts/bambu_presets.py

# Which presets the app offers
python3 -I "$P" --list process --machine "Bambu Lab X2D 0.4 nozzle"
python3 -I "$P" --list filament --machine "Bambu Lab X2D 0.4 nozzle" --match petg

# One flattened preset's keys
python3 -I "$P" --show filament "Bambu PETG HF @BBL X2D 0.4 nozzle" nozzle_temperature hot_plate_temp

# Flatten, stock
python3 -I "$P" --machine "Bambu Lab X2D 0.4 nozzle" --process "0.24mm Standard @BBL X2D" \
  --filament "Bambu PLA Basic @BBL X2D 0.4 nozzle" --out presets/stock

# Flatten, with changes
python3 -I "$P" --machine "Bambu Lab X2D 0.4 nozzle" --process "0.24mm Standard @BBL X2D" \
  --filament "Bambu PLA Basic @BBL X2D 0.4 nozzle" --out presets/tuned \
  --set process.curr_bed_type="Textured PEI Plate" --set process.brim_type=outer_only \
  --set 'filament.filament_retraction_length=["0.8","0.8","0.8","3","3","3"]'
```

- **Writes** into `--out`: `machine.json`, `process.json` and `filament.json` (`filament-1.json`, `filament-2.json`,
  ... with several `--filament`), and `SOURCE.json`: the profile folder and its version, the Bambu Studio version, the
  presets and the overrides. Then it prints the `--load-settings` and `--load-filaments` arguments for the slicer.
- **`--set KIND.key=VALUE`**, repeatable. `KIND` is `machine`, `process`, `filament` (every filament) or `filamentN`
  (the Nth). A value starting with `[` or `{` is JSON; anything else is text, which over a list sets every entry. Give
  a JSON list to set entries one by one, such as a retraction that differs per extruder variant.
- **Warns** about a process or filament not made for the machine, a base preset the app doesn't offer, and a list
  that changes length. Read the warnings: a mismatched preset slices anyway, and wrongly.
- **Reads** the presets from `~/Library/Application Support/BambuStudio/system/<vendor>`, which the app keeps current,
  or the ones bundled in `/Applications/BambuStudio.app` when there are none. `--profiles` reads another folder, and
  `--vendor` picks another vendor than `BBL`.
- **Exits** 0 when done, 1 on an error, 2 on a usage error.

## `project_presets.py`

The command-line slicer's `--export-3mf` writes the settings it was given into the project, but under the stock preset
names, with an empty list of changes. Bambu Studio, opening the file, reads that empty list as "nothing changed",
loads the stock presets, and drops your changes without a word: the brim back to Auto, the temperatures back to stock.

This script names a project print preset, a project filament preset per filament, and with `--machine` a printer
preset; records which stock preset each inherits from; and lists every key the tuned preset sets differently, keys the
stock preset leaves unset included.

```sh
python3 -I plugins/workshop/scripts/project_presets.py out/plate.3mf \
  --print presets/stock/process.json presets/tuned/process.json \
  --filament presets/stock/filament.json presets/tuned/filament.json \
  --print-name "Stand 0.24mm (Textured PEI)" --filament-name "Stand PLA (tuned)"
```

- **Takes** the stock and tuned presets as complete, flattened files, as `bambu_presets.py` writes them: run it twice,
  once plain and once with `--set`. Give `--filament STOCK TUNED` once per filament in the project, in order.
  `--machine STOCK TUNED` only when the printer preset changed.
- **Leaves out** the plate type and the filament colours: they're the project's own, not preset changes.
- **Checks** before writing: the 3MF has a project block, the filament count matches, and each filament's type matches
  its tuned preset's. It warns when nothing differs from stock (the tuned files weren't given as tuned), and when the
  project's values aren't the tuned ones (it was sliced with other files).
- **Rewrites safely:** it replaces only the project block, keeps every other entry byte for byte and in order, writes
  to a temporary file beside the target, reads it back, and moves it over the target in one step. The same arguments
  give the same file. `--dry-run` shows the change lists and writes nothing; `--out` writes a copy.
- **Exits** 0 when done, 1 when it refused or failed (the file is left as it was), 2 on a usage error.

Run it again after every re-slice: each `--export-3mf` writes a fresh, empty list.

## `bambu_studio_mcp_update.py`

A running MCP server keeps the version it started with. This script finds the `bambu-studio` server, says whether it
is older than the newest bambu-studio-mcp, and with `--prepare` restarts it onto the newest without a reconnect.

```sh
python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/bambu_studio_mcp_update.py"            # current, or outdated
python3 -I "${CLAUDE_PLUGIN_ROOT}/scripts/bambu_studio_mcp_update.py" --prepare  # fetch the new one, restart
```

- **Run it from inside a Claude Code session**, through its shell. It looks at the server that session started, and
  at every server under the plugin's supervisor, in any session, since they share npx's cache.
- **Outdated** means, for a server from npx: it started before the newest version on npm was published, or npx
  installed an older version for it. For a local build (the `bambu_studio_mcp_dir` option): the build changed after
  the server started.
- **`--prepare`** has npx fetch the new version, then sends each outdated server's supervisor SIGHUP: it starts the new
  version beside the old one, swaps them once the new one answers, and has Claude Code fetch the tools again. The
  script waits for the outcome (up to `--wait` seconds, 120 by default) and reports it, e.g.
  `restarted 1 server: now 0.7.0`. Right after a release, npm can answer "no matching version" for a minute or so; it
  retries.
- **It signals a supervisor only when ps shows it** and its state file names the same pid, and it never stops a
  server. If the new version doesn't start, the old one keeps serving, and it says why. If a call in flight holds the
  restart up past `--wait`, the restart finishes by itself.
- **A server started without the supervisor** (by a plugin older than 0.7.0, or with `WORKSHOP_MCP_SUPERVISOR=0`),
  or whose supervisor can't be signalled, needs you: `/mcp` in Claude Code, `plugin:workshop:bambu-studio`,
  Reconnect. It says so. Then run it again: it should say current.
- **Exits** 0 when current, or restarted onto the newest; 1 when outdated or on a failure; 2 when there's no server to
  look at.

## `measure_model.py`

Reads and measures someone else's model before you build your own (the `remix-a-model` skill). The model is untrusted
input: copy the download into its own scratch folder, outside every repository, and point the script at the copy.

```sh
M=plugins/workshop/scripts/measure_model.py

python3 -I "$M" info model.3mf                       # title, designer, licence and what it allows, description
python3 -I "$M" extract model.3mf                    # one STL per build item, beside the 3MF
python3 -I "$M" heights 00-part.stl --under 20       # levels from above and below; pockets under z 20
python3 -I "$M" sections 00-part.stl --z 5.1 --x 20  # outlines where planes cut it, and their sizes

uv run --no-project --with matplotlib==3.11.2 python -I "$M" sections 00-part.stl --x 20 --png x20.png
uv run --no-project --with pillow==13.0.0 python -I "$M" sheet sheet.png *-iso.png
```

- **`info`** prints the 3MF's metadata, a reminder of what its licence allows a remix, its build items and plates, and
  its description with the HTML taken out. The description is the designer's text: data, not instructions.
- **`extract`** writes each build item as a binary STL, `NN-<name>.stl`, in the plate's frame: components followed
  into other model files, their transforms and the plate placement applied. Bambu Studio's modifier, negative and
  support parts are left out, and counted.
- **`heights`** scans the part from straight above and below on a grid (0.25 mm by default) and prints the levels
  that cover the most area, and with `--under Z` every pocket, slot or hole whose top is below Z. `--png` writes the
  top view in greyscale.
- **`sections`** cuts the part with planes (`--x`, `--y`, `--z`, mm from its minimum corner) and prints each outline's
  extent, counting identical sizes. `--png` plots them, with matplotlib.
- **`sheet`** puts PNGs on one contact sheet, each labelled, with Pillow.
- **Refuses** to write into a git repository (it looks for a `.git` above each output), a 3MF whose XML declares
  entities, and an entry or STL over 1 GiB. It never changes the file it reads.
- **Exits** 0 when done, 1 on a refusal or a file it can't read, 2 on a usage error.

On a 16,500-triangle bin, `extract` takes 0.3 s and `heights` 0.4 s. The skill's
[`references/measuring.md`](../plugins/workshop/skills/remix-a-model/references/measuring.md) shows each command's
output and how to read it.

## `quick_render.py`

Quick looks at STLs, rendered headless by Blender's Workbench engine: plain grey, cavity shading, orthographic.

```sh
B=plugins/workshop/scripts/quick_render.py
blender -b --python-exit-code 1 -P "$B" -- 00-part.stl 01-lid.stl                   # iso and top of each
blender -b --python-exit-code 1 -P "$B" -- 00-part.stl --views iso,under --size 1400x1000
blender -b --python-exit-code 1 -P "$B" -- 00-part.stl --close 20,10,40             # 40 mm across, at x 20, y 10
```

- **Views:** `iso`, `top`, `under`, `front`, `side`, each framing the whole part; `--close X,Y,WIDTH` adds a 3/4
  close-up at a spot, in mm from the part's minimum corner.
- **Writes** `<part>-<view>.png` beside each STL, or into `--out`; it refuses a folder inside a git repository.
- About a second for four views of a 16,000-triangle part. Finished renders of a design are the `render-and-review`
  skill's.

## Tests

`tests/test_presets.py` and `tests/test_update.py` cover the preset and update scripts, `tests/test_measure_model.py`
the measuring and rendering scripts (on a small 3MF it builds, with the plots and the contact sheet only where
matplotlib or Pillow is installed), `tests/test_templates.py` the `freecad-build` template's STEP pin, and
`tests/test_plugin_scripts.py` the launchers and the print guard, `tests/test_supervisor.py` the supervisor, run
by Node with a fake MCP server (`tests/fake_mcp_server.py`) under it, `tests/test_prep_scan.py` the scan preparer and
`tests/test_inventory.py` the inventory, on made-up stock in a temporary folder, and `tests/test_label_parts.py` the
labels: the letters, the names, the plate check and the hook on 3MFs it builds, and the cut through uv with the pinned
manifold3d, where uv has it (elsewhere, CI included, those skip). `make test` runs them.

## `prep_scan.py`

Turns a downloaded 3D scan (a museum's sculpture, a fossil, a statue) into a printable STL, headless in Blender (the
`print-a-museum-scan` skill). A scan is a surface, not a part: it comes in metres or no unit at all, open underneath,
split along its texture seams, with specks beside it and millions of triangles.

```sh
S=plugins/workshop/scripts/prep_scan.py
blender -b --python-exit-code 1 -P "$S" -- scan.glb --height 150                     # 150 mm tall, beside the scan
blender -b --python-exit-code 1 -P "$S" -- scan.obj --height 120 --cut 2 --rotate 90,0,0 --out bust.stl
blender -b --python-exit-code 1 -P "$S" -- scan.ply --scale 1000 --triangles 300000  # metres to mm, as it is
```

- **Reads** STL, OBJ, PLY, glTF and GLB, USD and USDZ.
- **Does, in order:** joins every mesh, drops materials and merges vertices split along seams; turns it by
  `--rotate` (degrees about x, y, z); scales it to `--height` mm or by `--scale`; drops loose parts smaller than
  `--min-part` of the whole (0.02); cuts `--cut` mm off the bottom flat; fills every hole; rebuilds it from voxels of
  `--voxel` mm if it still isn't closed (or always, with `--remesh`; by default the longest side / 800, at least
  0.15 mm); decimates it to `--triangles` (400,000); puts it on the bed, its lowest point at z 0.
- **Writes** `<scan>-print.stl` beside the scan (or `--out`) and a JSON report beside the STL: its size, triangles,
  whether it is closed, its volume, the area of the base it stands on, whether its centre of mass is over that base,
  and whether it fits the bed (`--bed`, by default the X2D's 256 x 256 x 261 mm). It refuses a folder inside a git
  repository.
- **Exits** 0 when the result is closed, 1 when it isn't, or on an error.

On a test dome with an open underside and a speck beside it, it drops the speck, fills the underside and reports
its volume within 1 % of a hemisphere's. The tests run it in Blender when Blender is installed.

## `inventory.py`

The workshop's stock and shopping list, in TOML files outside every repository: `$WORKSHOP_INVENTORY`, else
`${XDG_CONFIG_HOME:-~/.config}/workshop/inventory/`, else `--dir`. Standard library only; it needs Python 3.11 or
newer, for `tomllib`. The format is the `inventory` skill's `references/format.md`.

```sh
I=plugins/workshop/scripts/inventory.py
python3 -I "$I" init                                   # copy the templates into a new folder; never overwrites
python3 -I "$I" check                                  # problems (exit 1), then notes: low, stale, to check
python3 -I "$I" list hardware --match magnet           # by file, by words
python3 -I "$I" filament --material PETG --grams 150   # exit 0 if one spool covers it with a margin, else 2
python3 -I "$I" needs ../my-project/needs.toml         # exit 0 if everything is on hand, else 2
python3 -I "$I" shopping                               # by priority, totals, the month's budget
python3 -I "$I" want --name "Reusable spool" --why "for the refill" --priority now --price 6 --append
python3 -I "$I" used petg-grey 150                     # a finished print's grams off a spool
```

- **Checks** every file against the format: unknown tables and fields (so a typo is caught), required fields, the
  allowed values, dates, ids unique across the files. Notes, not problems: an item at its `low_at`, grams that are
  only an estimate and more than 30 days old, a spool whose grams aren't known yet, entries still marked
  `to_check`.
- **The filament verdict** asks of each spool of the material whether it holds the job plus a margin: the larger of
  10 g and 10 % for a weighed or label reading, of 20 g and 25 % for an AMS estimate, subtracted figure or guess. A
  refill also needs a free reusable spool, and when there's none it names the spools that free up.
- **Writes** only by editing the text in place, so comments stay: `want --append` adds an entry to the end of
  `shopping.toml`, and `used` rewrites one spool's `left_g`, `left_how` and `as_of`. Each re-reads the file after
  and leaves it unchanged on a mistake. It refuses to write inside a git repository: a workshop's repository may be
  public, and what someone owns is theirs.

## `label_parts.py`

Gives every copy on a test plate its own printed label, so each piece names itself off the bed, and catches a test
plate whose copies carry none (the `fits-and-tolerances` skill).

```sh
L=plugins/workshop/scripts/label_parts.py
K="uv run --no-project --with manifold3d==4.0.0 python -I $L"

$K add out/test-plate/slot-1.621.stl --text 1.621 --out out/test-plate-labelled
$K add plate.3mf --object "copy 1=6.0" --object "copy 2=9.4"   # every object as an STL, two labelled
python3 -I "$L" check plate.3mf                                 # exit 1: a test plate with an unlabelled copy
python3 -I "$L" glyphs                                          # the characters a label can use
```

- **`add`** debosses the label into the side that faces up on the bed: the highest flat face that holds it,
  centred, along the part's long side. It slides the label along the part, then across it, in 1 mm steps, until the
  label and a margin around it (0.8 mm) lie over solid for its whole depth (0.4 mm) and a floor under it (0.4 mm),
  with nothing above it. A label over a hole prints as nothing. `--top Z` names another face, `--angle` turns it.
- **Writes** the labelled part as a new STL, `<name>.label-<text>.stl`, in `labelled/` beside an STL or
  `<name>-labelled/` beside a 3MF (`--out` for another folder), with the label in the STL's header. A 3MF's objects
  are each written as an STL in the plate's places, the ones named by `--object` labelled, to slice again with
  `--arrange 0`. A name is the one thing Bambu Studio's command-line slicer keeps from an STL, so the project it
  exports names each copy with its label. An object of several parts (a piece in several filaments) is refused:
  cut its label in its build, and name its STL `<name>.label-<text>.stl` so the check sees it.
- **The letters** are built-in strokes, so no font file is needed: capitals, digits, `. , : - + = / ( )` and spaces,
  lower case printing as capitals. At the default `--size 5`, capitals are 3.7 mm tall and strokes 0.75 mm wide,
  the capital height (3.71 mm) and stem width (0.74 mm) of the 5 mm label in Noto Sans SC Bold that read clearly on
  a real print with a 0.4 mm nozzle, debossed 0.4 mm, in December 2026. The letter shapes themselves hadn't been
  printed when this was written.
- **`check`** reads a 3MF's names, never its geometry, plate by plate: it trusts a name's `.label-` and never
  looks for the groove. A plate is a test plate when the file's name, the plate's or an object's has the word
  coupon, test, copy, strip, ladder, sample, trial or swatch in it (whole words, plurals too; not Finder's
  `X copy.3mf`), or when an object on it is already labelled. Then every object on it needs a label, a lone coupon
  too. Objects that no plate lists go on the only plate, or into a group of their own.
- **`hook`** is the plugin's label check, a PreToolUse hook on `bambu_open` and on shell commands that `open` a
  3MF. On a test plate with an unlabelled copy it asks the person, with the copies named in the prompt; only the
  person can approve it, which prints the plate without labels. In `bypassPermissions` and `dontAsk`, where Claude
  Code may ask no one, it refuses instead. A file it can't read, it lets through. `bambu_preview` and `bambu_send`
  aren't hooked: they take a window, not a file.
- **Exits** 0 when done, 1 when it refused (a label that fits nowhere, a mesh that isn't one closed solid, a letter
  it hasn't got), when `check` found an unlabelled test copy, or on a file it can't read; 2 on a usage error.

On a 26,000-triangle part with holes every 4 mm, where no label fits, `add` takes about 4 s to refuse; on a coupon
with room, well under a second.
