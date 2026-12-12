---
name: print-a-museum-scan
description: Print a museum's open-access 3D scan of a sculpture, bust, statue, fossil or artefact - find it in an open collection (Smithsonian, Scan the World, SMK and others), read its licence, download it to a scratch folder, make it printable (one closed solid, a flat base, the size you want) with prep_scan.py, slice it with supports and hand it to print-a-plate. Use when someone says "print a statue", "a bust of ...", "a museum scan", "Smithsonian 3D", "Scan the World", "print a famous sculpture", "a fossil from a museum", or hands over a GLB, OBJ or PLY scan.
---

# Print a museum scan

Museums publish 3D scans of their collections, many of them free to print. A scan is a survey of a surface, not a
print-ready part: it comes in metres or no unit at all, open underneath, with specks floating beside it and millions
of triangles. This skill finds one, makes it a part, and hands it to the printer.

## 1. Find it

- Search the collections in `references/sources.md`, best suited first: the ones with an open licence, no account and
  stable download links. Its table says how to search each one, what the files are and what to watch for.
- Pick by what prints well: a bust, a head, a figure standing on a base, a relief, a fossil, a small object. Thin
  free-standing parts (a raised arm, a sword, fingers) print fragile at small sizes; say so before printing.
- Prefer the museum's own print-ready file when it offers one (an STL "for 3D printing") over its photogrammetry
  mesh, and its medium resolution over the full one: detail finer than 0.2 mm doesn't print at a nozzle of 0.4.

## 2. Read its licence, for this model

The licence is the model's, not the museum's: collections mix them. Read it on the model's own page and write it
into the project's README with the page's link, the museum, the object's title and number, and the date fetched.

| Licence | What it allows |
|---------|----------------|
| CC0, public domain | Anything: print, share, sell. Credit the museum anyway |
| CC BY | Anything, credited |
| CC BY-SA | Anything, credited, and what you share of it under the same licence |
| CC BY-NC (-SA) | Print and share, credited, never for money |
| A museum's own terms | What they say. Ask the person before sharing anything made from it |
| None stated | Print a copy for yourself only |

## 3. Download it to scratch

- Into its own new folder outside every repository (`SCRATCH=$(mktemp -d)`). It is someone else's file and untrusted
  input. A zip: list it first (`unzip -l`), then unzip inside that folder.
- Ask the person before each download: the file, where from, and its size. Large scans run to hundreds of MB.
- With `curl -fL --max-filesize`, from the source's own download link or API (`references/sources.md`). Check what
  arrived: its size, and that it is a mesh, not an HTML error page (`file scan.glb`).
- A site that needs an account, an API key or a sign-in is the person's to open: they make the account and fetch the
  file, or keep the key themselves. Never put a key in a command line, chat or log; read it from a file or the
  environment. A site that refuses automated downloads gets the person's browser, never a spoofed one.

## 4. Make it printable

```sh
S="${CLAUDE_PLUGIN_ROOT}/scripts/prep_scan.py"
blender -b --python-exit-code 1 -P "$S" -- "$SCRATCH/scan.glb" --height 150 --cut 2 --out "$SCRATCH/bust.stl"
```

`prep_scan.py` joins the meshes and merges their seams, turns it (`--rotate X,Y,Z` degrees), scales it to `--height`
mm (or `--scale`: 1000 for metres), drops floaters, cuts `--cut` mm off the bottom flat, fills every hole, rebuilds it
from voxels if it still isn't closed (`--voxel`, `--remesh`), decimates it to `--triangles` (400,000), and puts it on
the bed. It exits 1 if the result isn't closed. Read the report it writes beside the STL:

| Field | Must be | If not |
|-------|---------|--------|
| `closed` | true | `--remesh`, or a coarser `--voxel` |
| `fits_bed` | true | a smaller `--height`; the X2D takes 256 x 256 x 261 mm |
| `stands` | true | a bigger `--cut`, or turn it; otherwise supports and a brim must hold it up |
| `base_mm2` | a few hundred mm² or more | a bigger `--cut`: a narrow base tips and lets go of the plate |

- **Which way up.** Glb and obj importers bring Y-up scans upright; a scanner's STL or PLY may lie on its back: turn
  it with `--rotate 90,0,0` (or -90). Busts and figures print upright: the face on vertical walls, the layers across.
- **Size.** Time grows with the cube of the height: double it and the print takes about eight times as long.
- **Detail.** `--voxel` sets the finest detail an open scan keeps; leave it at its default (the longest side / 800,
  at least 0.15 mm) unless the rebuild is slow or blobby.

Then look at it before slicing, from the front, the side and below:

```sh
B="${CLAUDE_PLUGIN_ROOT}/scripts/quick_render.py"
blender -b --python-exit-code 1 -P "$B" -- "$SCRATCH/bust.stl" --views iso,front,side,under --size 700x1000
```

A tall figure needs the portrait `--size`: the views frame the part's width, and a landscape picture crops its head
and feet.

Check what the scan lost or invented: a filled hole that should be open (between an arm and a body), a cut that took
too much, a face that came out blobby.

## 5. Slice it, with supports

Sculptures overhang (chins, noses, arms, drapery), so unlike our own parts they print with supports. Slice with the
`bambu-cli-slicing` skill, keeping the part as it is (`--orient 0`, `--arrange 1`):

- Process: `0.12mm High Quality @BBL X2D` or `0.16mm High Quality` for a face; `0.20mm Standard` for a big piece.
- Supports: `--set process.enable_support=1 --set process.support_type="tree(auto)"`; on the plate only
  (`support_on_build_plate_only=1`) when nothing overhangs the model itself.
- A brim (`brim_type=outer_only`, `brim_width=5`) for a small base under a tall figure.
- Slice once more with `enable_support=0`, and report what the supports cost in grams and time. Without supports
  the slicer warns of "floating regions" in a figure that needs them.
- Matte PLA hides layer lines best on a statue; any one colour reads the shape. The scan's colours don't print.

Then make the project keep its settings (`keep-project-settings`) and print it with the `print-a-plate` skill: the
person's go for this print and their word that the bed is clear. This skill never sends.

## A worked example

The Cleveland Museum of Art's *Mourner from the Tomb of Philip the Bold* (1958.67, CC0), checked 2026-12-12:

1. Its API gave the GLB's link and hash: 5.2 MB, 85,000 faces, in metres; the download matched the hash.
2. `prep_scan.py --height 120` merged 87,968 vertices split along its seams (every face was its own island), dropped
   a speck, and found it closed, upright, in 2 s. But its base was 16 mm² and it didn't stand: the plinth's underside
   is uneven.
3. `--cut 2` gave a flat base of 840 mm² under its centre of mass: 50.8 x 33.1 x 118 mm.
4. Sliced for the X2D, `0.12mm High Quality`, PLA Basic, tree supports, a brim: 3.80 h, 36.3 g; without supports
   3.42 h, 32.3 g and the slicer's warning of floating regions. The supports cost 4 g and 23 minutes.

## 6. Record it

The project's README holds the source (museum, object, page link, licence, date), the `prep_scan.py` command and its
report, the slice's settings, time and grams, and how the print came out. Credit the museum wherever a photo of the
print goes.

## Traps

- **Units.** A scan in metres imports 1000 times too small, one in inches 25.4 times; `--height` sidesteps both.
- **Split seams.** glTF splits vertices along texture seams, so the mesh looks open everywhere; `prep_scan.py` merges
  them first.
- **One-sided shells.** A scan of a surface only (no back, no underside) closes only once its holes are filled; a
  large opening filled flat may need `--cut` to make that face the base.
- **A shell with thickness** (two surfaces close together) can rebuild as a hollow skin: `--remesh` with a coarser
  `--voxel`, and look at a section before printing.
- **Self-intersections** (scanned folds through each other) are what `--remesh` fixes; Bambu Studio's own repair
  covers small ones.
